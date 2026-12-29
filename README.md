# Luv Michael Meta ads dashboard

Client dashboard prepared by Big Claw Media. Hosted on GitHub Pages.

## Files

- `index.html` is the whole dashboard: layout, styles, charts. No build step and no outside libraries.
- `data.json` is the data the page reads. Replace this file to update the numbers.
- `assets/bcm-logo.png` is the Big Claw Media logo in the header.

## Views

- Overview: both programs together.
- Volunteering: campaigns optimized for calls booked.
- Fundraising: campaigns optimized for leads.

Add `#vol` or `#fund` to the URL to open straight on a program tab.

## data.json

- `from` and `through` are the first and last dates covered.
- `client_logo` is the URL of the client logo shown in the header.
- `campaigns` maps campaign id to name, status, and program (`vol` or `fund`).
- `ads` maps ad id to name, ad set, campaign id, status, headline (`title`), and creative image link (`img`).
- `rows` is one entry per ad per day: `[date, ad id, spend, impressions, link clicks, results]`.

Results are counted on each campaign's own attribution setting in Meta.
Creative images load from Meta's permanent ad image links. They are not stored in this repo.

## Turning on Pages

Repo Settings, then Pages. Set the source to "Deploy from a branch", pick `main` and `/ (root)`, and save.
