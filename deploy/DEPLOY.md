# Putting the app online

The app runs for free on Streamlit Community Cloud. The cloud copy cannot reach your
laptop, so it reads a small data file that lives in the repo: `deploy/market.duckdb`.
When `data/dashboard.duckdb` is missing (as it is on the cloud), the app falls back to
this file.

The file holds the mart tables `jobs` (without the long `description` column),
`job_skills`, `daily_snapshot`, `field_skill_demand` and `field_summary`, limited to
postings last seen in the 60 days before the newest fetch. On 2 December 2026 it was
1.85 MB with 820 postings.

## First deploy

1. Make sure the local pipeline has run today (Airflow, or `python -m jobmarket run`).
2. Refresh the snapshot:

   ```
   python -m jobmarket snapshot
   ```

3. Commit and push it:

   ```
   git add deploy/market.duckdb
   git commit -m "Refresh market snapshot"
   git push
   ```

4. Go to https://share.streamlit.io and sign in with your GitHub account.
5. Click **Create app** (older screens say **New app**) and choose to deploy from GitHub.
6. Fill in:
   - Repository: `mohitpatel1904/Job_Seeking`
   - Branch: `main`
   - Main file path: `app/dashboard.py`
7. Open **Advanced settings** and pick Python **3.12** (the version the project is tested on).
8. Click **Deploy**. The first build takes a few minutes while the packages install.

## Updating the data later

1. Let the pipeline run (it now writes the snapshot itself, after `publish`).
   To do it by hand: `python -m jobmarket snapshot`.
2. Commit and push `deploy/market.duckdb`.
3. Streamlit Cloud sees the new commit and redeploys the app on its own.

Every refresh adds about 2 MB to the git history. Refreshing once a week keeps the repo
small. Daily refreshes for a year would add several hundred MB, so do not commit every run.

## What the online app cannot do

- It does not collect new postings by itself. The daily collection runs only on your
  laptop (Airflow in Docker). The online data is only as new as the last snapshot you pushed.
- It has no `description` text for postings, so anything that needs the full text only
  works on your laptop.
- Free apps go to sleep when nobody has visited for a while. The next visitor sees a
  button to wake the app and waits a short time while it starts again.

## Privacy

- An uploaded resume is read in memory to find its skills and field. It is not written
  to disk, stored or sent anywhere, and it is gone when the browser tab closes.
- Upload size is capped at 5 MB (`.streamlit/config.toml`). Streamlit usage statistics
  are turned off.
- The job data comes from the Arbeitnow job board API (https://www.arbeitnow.com).
  It is used here under their terms for non-commercial use, and the app links back to
  each original posting on Arbeitnow.

## Requirements: a proposed split (not applied)

`requirements.txt` installs cleanly on Linux with Python 3.12 (checked with a pip dry
run: 82 packages, all prebuilt wheels). So the deploy works as it is.

But the online app only needs `streamlit`, `pandas`, `altair`, `duckdb` and `pypdf`.
About 30 of the 82 packages are there only for dbt (`dbt-core`, `metricflow`, `sqlglot`,
`agate`, `networkx` and others), plus `pytest`. They make the cloud build slower, and
`dbt` and `streamlit` both depend on `protobuf`, so a future release of either could
make the install fail.

A safer layout, if you want it:

- `requirements.txt` (what Streamlit Cloud installs): `duckdb`, `pandas`, `streamlit`,
  `altair`, `pypdf`
- `requirements-pipeline.txt`: `-r requirements.txt`, `requests`, `dbt-duckdb`
- `requirements-dev.txt`: `-r requirements-pipeline.txt`, `pytest`, `fpdf2`
- `docker/Dockerfile` must then install `requirements-pipeline.txt` instead of
  `requirements.txt`, and local setup uses `pip install -r requirements-dev.txt`.
