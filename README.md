# Singapore F&B lifespan tracker

Each month (18th, 11:00 SGT) a GitHub Action downloads data.gov.sg's *ACRA Information on Corporate Entities* collection, keeps the F&B businesses (primary SSIC 56) that are live, and compares them with last month's list.

- `data/snapshot.json`: live F&B businesses at the latest ACRA update (UEN → registration date | S = sole prop/partnership, C = company). Git history keeps every month.
- `data/monthly_closures_by_age.csv` / `.xlsx`: one row per month with closures (live last month, closed now) by years registered, new registrations and live count.

Run it any time from **Actions → Monthly F&B closure tracker → Run workflow**. An optional `DATAGOVSG_API_KEY` repository secret raises data.gov.sg rate limits; it isn't needed.

Limits: age is measured to the middle of each monthly window; a business that opens and closes within one window is missed; `missing_from_file` counts businesses that vanished from the files instead of changing status.

## Public dashboard

`index.html` (with `shim.js`) is a static dashboard served by GitHub Pages from the repo root. It reads the CSVs in `data/sources/` (snapshots of the government datasets listed on the page, downloaded 22 Dec 2026) and `data/monthly_closures_by_age.csv`, so each monthly workflow run updates the "Closures under 3 years old" chart automatically.
