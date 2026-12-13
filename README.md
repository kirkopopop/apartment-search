# apartment-search

Data feed for Kirill and Tanya's "Our apartment search" dashboard on Claude.

- `fetch.py` reads condo listings in Copenhagen and neighbouring municipalities from Boligsiden (daily) and recent sale prices from Boliga (Mondays).
- `.github/workflows/fetch.yml` runs it every day and commits the CSVs in `data/`.
- A Claude scheduled task then reads `data/` and updates the dashboard.

Run by hand: Actions → "Fetch apartment data" → Run workflow (tick "Also refresh Boliga sale prices" to refresh sale prices too).
