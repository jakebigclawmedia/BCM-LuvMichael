#!/usr/bin/env python3
"""Rebuild data.json for the Luv Michael dashboard from saved Meta ads tool results.

Usage (run from the repo root):
  python3 tools/refresh.py new-ads RAW_DIR        ad ids that still need a creative image
  python3 tools/refresh.py creative-ids RAW_DIR   creative ids for those ads
  python3 tools/refresh.py hashes RAW_DIR         image hashes for those creatives
  python3 tools/refresh.py build RAW_DIR          check the data and write data.json

RAW_DIR holds the raw tool results, saved under these names:
  insights_*.json     ad level, one row per ad per day (all pages)
  campaigns.json      campaign level totals for the same date range
  adcreatives_*.json  ad level lookup with creative_id   (only when there are new ads)
  creatives_*.json    creative lookup with image hashes  (only when there are new ads)
  images_*.json       image lookup with permalink_url    (only when there are new ads)

See tools/REFRESH.md for the full procedure.
"""
import datetime
import glob
import json
import os
import sys

CLIENT = "Luv Michael"
ACCOUNT_ID = "369912527602318"
DATA = "data.json"
CLIENT_LOGO = "https://images.squarespace-cdn.com/content/v1/673cc4e37f7bbb73f9c0bbd9/77e387cd-23bd-4c71-8d5d-d6c400a93d9a/LM+NOCIRCLE+LOGO+BLUE.png?format=500w"


def load(path, key):
    """Read one saved tool result and return the list stored under `key`."""
    d = json.load(open(path))
    v = d[key] if isinstance(d, dict) else d
    if isinstance(v, str):
        v = json.loads(v)
    return v


def load_all(raw, pattern, key):
    out = []
    for f in sorted(glob.glob(os.path.join(raw, pattern))):
        out += load(f, key)
    return out


def result_kind(indicator):
    i = (indicator or "").lower()
    if "meeting" in i or "schedule" in i or "appointment" in i:
        return "vol"    # calls booked
    if "lead" in i:
        return "fund"   # leads
    return None


def program(name, kind, warnings):
    n = name.lower()
    by_name = "vol" if "volunteer" in n else "fund" if "fundrais" in n else None
    if by_name and kind and by_name != kind:
        warnings.append("Campaign '%s' is named for one program but optimizes for the other's result. Filed by name." % name)
    if not by_name and not kind:
        warnings.append("Campaign '%s' has no program in its name and an unknown result type. Filed under Fundraising." % name)
    return by_name or kind or "fund"


def insights(raw):
    rows = load_all(raw, "insights_*.json", "ad_entities")
    if not rows:
        sys.exit("No insights_*.json rows found in %s" % raw)
    seen = set()
    for r in rows:
        k = (r["id"], r["date_start"])
        if k in seen:
            sys.exit("Duplicate row for ad %s on %s. A page was saved twice." % k)
        seen.add(k)
        if r["date_start"] != r["date_stop"]:
            sys.exit("Row is not a single day. Pull with time_increment 1.")
    return rows


def previous():
    return json.load(open(DATA)) if os.path.exists(DATA) else {"ads": {}}


def new_ads(raw):
    prev = previous()["ads"]
    ids = sorted({r["id"] for r in insights(raw)})
    return [i for i in ids if not (prev.get(i) or {}).get("img")]


def creative_lookup(raw):
    """ad id -> {'img': permalink or None, 'title': headline or None} for newly looked-up ads."""
    ad2cr = {a["id"]: a.get("creative_id") for a in load_all(raw, "adcreatives_*.json", "ad_entities")}
    creatives = {c["id"]: c for c in load_all(raw, "creatives_*.json", "ad_creatives")}
    images = {i["hash"]: i for i in load_all(raw, "images_*.json", "ad_images")}
    out = {}
    for ad, cid in ad2cr.items():
        c = creatives.get(cid)
        if not c:
            continue
        hs = hashes_of(c)
        have = [h for h in hs if h in images]
        square = [h for h in have if images[h].get("width") == images[h].get("height")]
        pick = (square or have or [None])[0]
        feed = c.get("asset_feed_spec") or {}
        title = c.get("title") or ((feed.get("titles") or [{}])[0]).get("text")
        out[ad] = {"img": images[pick].get("permalink_url") if pick else None, "title": title}
    return out


def hashes_of(c):
    hs = []
    if c.get("image_hash"):
        hs.append(c["image_hash"])
    hs += [i["image_hash"] for i in c.get("images") or [] if i.get("image_hash")]
    hs += [i["hash"] for i in (c.get("asset_feed_spec") or {}).get("images") or [] if i.get("hash")]
    ld = (c.get("object_story_spec") or {}).get("link_data") or {}
    if ld.get("image_hash"):
        hs.append(ld["image_hash"])
    return list(dict.fromkeys(hs))


def build(raw):
    rows = insights(raw)
    prev = previous()
    looked_up = creative_lookup(raw)
    camp_rows = load(os.path.join(raw, "campaigns.json"), "ad_entities")
    camp_status = {c["id"]: c.get("effective_status") for c in camp_rows}
    camp_spend = sum(float(c["amount_spent"]["value"]) for c in camp_rows)

    warnings, camps, ads, out = [], {}, {}, []
    for r in rows:
        if r["amount_spent"].get("unit", "USD") != "USD":
            sys.exit("Unexpected currency: %s" % r["amount_spent"].get("unit"))
        res = r.get("results") or {}
        n = 0
        if "values" in res:
            vals = [v for v in res["values"] if v.get("attribution_windows") == ["default"]]
            if len(vals) != 1:
                sys.exit("Unexpected results shape for ad %s on %s" % (r["id"], r["date_start"]))
            n = int(float(vals[0]["value"]))
        cid = r["campaign_id"]
        if cid not in camps:
            camps[cid] = {"name": r["campaign_name"],
                          "program": program(r["campaign_name"], result_kind(res.get("indicator")), warnings),
                          "status": camp_status.get(cid) or "PAUSED"}
        old = prev["ads"].get(r["id"]) or {}
        new = looked_up.get(r["id"]) or {}
        ads[r["id"]] = {"name": r["name"], "adset": r.get("adset_name"), "cid": cid,
                        "status": r.get("effective_status"),
                        "img": new.get("img") or old.get("img"),
                        "title": new.get("title") or old.get("title")}
        out.append([r["date_start"], r["id"], round(float(r["amount_spent"]["value"]), 2),
                    int(r.get("impressions") or 0), int(r.get("link_click") or 0), n])
    out.sort(key=lambda x: (x[0], x[1]))

    total = sum(x[2] for x in out)
    if camp_spend <= 0 or abs(total - camp_spend) / camp_spend > 0.01:
        sys.exit("Spend check failed: daily rows add to $%.2f but campaigns report $%.2f. "
                 "A page is probably missing. data.json was not changed." % (total, camp_spend))

    data = {"client": CLIENT, "agency": "Big Claw Media", "currency": "USD", "account_id": ACCOUNT_ID,
            "client_logo": prev.get("client_logo") or CLIENT_LOGO,
            "updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "from": out[0][0], "through": out[-1][0], "campaigns": camps, "ads": ads, "rows": out}
    json.dump(data, open(DATA, "w"), separators=(",", ":"), ensure_ascii=False)

    res = {"vol": 0, "fund": 0}
    for x in out:
        res[camps[ads[x[1]]["cid"]]["program"]] += x[5]
    no_img = [a["name"] for a in ads.values() if not a["img"]]
    print(json.dumps({"from": data["from"], "through": data["through"], "rows": len(out), "ads": len(ads),
                      "campaigns": len(camps), "spend": round(total, 2), "campaign_spend_check": round(camp_spend, 2),
                      "calls_booked": res["vol"], "leads": res["fund"],
                      "ads_without_image": no_img, "warnings": warnings}, indent=1))


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    cmd, raw = sys.argv[1], sys.argv[2]
    if cmd == "new-ads":
        print(json.dumps(new_ads(raw)))
    elif cmd == "creative-ids":
        print(json.dumps(sorted({a["creative_id"] for a in load_all(raw, "adcreatives_*.json", "ad_entities") if a.get("creative_id")})))
    elif cmd == "hashes":
        hs = []
        for c in load_all(raw, "creatives_*.json", "ad_creatives"):
            hs += hashes_of(c)
        print(json.dumps(list(dict.fromkeys(hs))))
    elif cmd == "build":
        build(raw)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
