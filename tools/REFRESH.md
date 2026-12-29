# Refreshing the dashboard data

This is the procedure a Claude session follows to update `data.json`. It only reads from Meta. It never changes campaigns, ad sets, ads, or budgets. The only file it changes in this repo is `data.json`.

- Ad account: `369912527602318` (Luv Michael)
- Tools: the Meta ads connector (`ads_get_ad_entities`, `ads_get_creatives`, `ads_get_ad_images`)
- Work from the repo root. Keep raw results in a scratch folder outside the repo, for example `RAW=$(mktemp -d)`.

Every Meta call below uses `_save_result_to_file: true`. Copy each saved result into `$RAW` under the name given. If a result comes back inline instead of as a file, write it to that file exactly as returned.

## 1. Daily rows per ad

Call `ads_get_ad_entities` with:

- `ad_account_id`: `369912527602318`
- `level`: `ad`
- `date_preset`: `last_90d`
- `time_increment`: `"1"`
- `fields`: `name, campaign_name, campaign_id, adset_name, effective_status, amount_spent, impressions, link_click, results, cost_per_result`
- `filtering`: `[{"field": "amount_spent", "operator": "GREATER_THAN", "value": ["0"]}]`
- `limit`: `5000`
- `include_additional_context`: `false`

Save as `$RAW/insights_1.json`. While the result has `pagination.next_cursor`, call again with that `cursor` and every other parameter unchanged, saving `insights_2.json`, `insights_3.json`, and so on. Stop when there is no `next_cursor`. Expect several pages.

## 2. Campaign totals

Call `ads_get_ad_entities` with `level`: `campaign`, `date_preset`: `last_90d`, `fields`: `name, effective_status, amount_spent`, and the same `filtering`. Save as `$RAW/campaigns.json`.

## 3. Creatives for new ads

Run `python3 tools/refresh.py new-ads $RAW`. If it prints `[]`, skip to step 4.

Otherwise:

1. Call `ads_get_ad_entities` with `level`: `ad`, `date_preset`: `last_90d`, `fields`: `name, creative_id`, and `object_ids` set to the printed ad ids. Save as `$RAW/adcreatives_1.json`.
2. Run `python3 tools/refresh.py creative-ids $RAW`. Call `ads_get_creatives` with those `creative_ids` (100 per call at most) and `fields`: `id, image_hash, images, asset_feed_spec, object_story_spec, body, title`. Save as `$RAW/creatives_1.json`, `creatives_2.json`, and so on.
3. Run `python3 tools/refresh.py hashes $RAW`. Call `ads_get_ad_images` with `ad_account_id`, those `hashes`, and `fields`: `hash, name, width, height, url, permalink_url`. Save as `$RAW/images_1.json`.

## 4. Build and check

Run `python3 tools/refresh.py build $RAW`.

- If it exits with an error, stop. Do not push. Report the error.
- It prints a summary. `through` should be yesterday's date. `spend` should match `campaign_spend_check`.

## 5. Publish

```
git add data.json
git commit -m "Refresh data through YYYY-MM-DD"
git push origin main
```

The live page at https://jakebigclawmedia.github.io/BCM-LuvMichael/ picks up the new file about a minute later.

## 6. Report

Give the date range, total spend, calls booked, leads, and anything listed under `warnings` or `ads_without_image`.

## Notes

- Campaigns are filed under Volunteering or Fundraising by name. A campaign with neither word in its name is filed by its result type and shows up under `warnings` if that is unclear.
- Creative images use Meta's permanent image links. They are looked up once per ad and kept in `data.json`.
