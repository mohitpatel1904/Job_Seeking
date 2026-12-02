# Job market pipeline

Upload your resume as a PDF and see how your profile fits the German tech job market. The app finds your field (backend, data engineering, IT security, SAP and 13 others), shows what employers in that field ask for, which of those skills your resume is missing, and the live postings that fit you best.

Behind it is a daily data pipeline. Every morning it collects tech job postings in Germany, checks the new data, builds clean tables with dbt and publishes them to the dashboard.

I started this before moving to Germany for my master's. I wanted to know which skills German employers ask for, and I wanted a project that covers the data engineering side of my profile (ingestion, scheduling, deduplication, a warehouse, tests). Later I made it work for any tech resume, not only mine.

## How it works

```
                        DAILY PIPELINE (Airflow, 07:00 UTC)

Arbeitnow API --collect--> data/raw/<source>/<date>/<time>.jsonl.gz   (never edited)
                                  |
                                load          each file loaded once
                                  v
                          DuckDB: raw_jobs
                                  |
                            quality_check     stops the run if the new fetch looks broken
                                  v
                 dbt: stg_postings -> int_postings_enriched -> jobs, job_skills,
                      daily_snapshot, field_skill_demand, field_summary   (+ dbt tests)
                                  |
                               publish
                                  v
                        data/dashboard.duckdb
                                  |
                        RESUME CHECK (Streamlit)
                                  v
   resume PDF --> parse_resume --> rank_fields --> match_jobs --> report page
                  (skills,         (best field     (live postings
                   job titles)      from demand)    that fit)
```

### The pipeline

1. `collect` fetches every page from the Arbeitnow API and writes the jobs as they came, one gzipped JSON line per job. It writes to a temp file and renames it at the end, so a crash never leaves half a file.
2. `load` inserts raw files that are not loaded yet. Running it twice does nothing the second time.
3. `quality_check` looks at the newest fetch before anything is built from it: at least 500 rows, at least half the median of the last seven fetches, every payload parses, and almost no empty titles, companies or descriptions. If a check fails, the run stops and yesterday's dashboard stays up.
4. `dbt build` creates the models and runs their tests (`dbt/models`). `int_postings_enriched` is a dbt Python model that sorts each posting into a field from its title, finds the skills it asks for, and adds seniority, country, language, whether German is required and a deduplication key. `field_skill_demand` holds, for each field, the share of postings that ask for each skill over the last 30 days. `field_summary` has one row per field with counts, the share of remote and junior postings, and the top skills.
5. `publish` copies the warehouse to `data/dashboard.duckdb`. DuckDB allows one writing process per file, so the dashboard reads its own copy and never blocks the pipeline.

dbt rebuilds every model from `raw_jobs`, so a fix to the skill list or the title rules applies to all history at once.

Fields come from `jobmarket/roles.py`: 17 fields sorted by ordered title rules. On 109 hand-labelled titles that were not used to write the rules, the first run got 86% right. Skills come from `jobmarket/skills.py`: about 200 skills with English and German patterns, for example "Datenmodellierung" counts as data modelling and "SPS-Programmierung" as PLC. Duplicates (the same job posted again with a new id or a different gender tag) are found by company + title + city after cleanup.

### The resume check

- `jobmarket/resume.py` reads the PDF in memory, splits it into sections (English and German headings), and finds the skills and past job titles. A skill found in the experience or projects section counts as "used", a skill that only shows up in a skills list counts as "listed".
- `jobmarket/field_match.py` scores every field against the resume. For each field it takes the 30 skills its postings ask for most and measures how much of that demand the resume covers. Skills that almost every field asks for (Git, Python, CI/CD) get a low weight, so they cannot decide the field. A used skill counts fully, a listed skill half, and a past job title in the field adds a small bonus. When the resume has fewer than 4 known skills, or no field scores at least 0.10, the app says it cannot tell the field instead of guessing.
- `jobmarket/job_match.py` ranks the live postings of the chosen field by how much of each posting's skills the resume covers, again with rare skills weighted higher than common ones.
- The dashboard (`app/`) has a resume page (upload, field, missing skills, matching jobs) and a market page with the daily numbers for every field. If the detected field is not the one you want, you can pick another.

## Field detection results

`scripts/eval_field_detection.py` runs the resume check on 19 made-up resumes in `tests/fixtures/resumes/` (no real people). They cover 14 fields and use different layouts and section orders. One is written in German, one has German headings, one has its skills only in a skills list, and one is so thin that the app should not name a field. Each resume is turned into a PDF in memory and goes through the same code as an upload.

Run on 2 December 2026 against the real data (799 postings in the 30-day window):

| | Result |
|---|---|
| Resumes | 19 (18 with an expected field, 1 thin) |
| Top-1 accuracy | 18 of 18 (100%) |
| Top-3 accuracy | 18 of 18 (100%) |
| Thin resume gets "not enough information" | yes |
| Same output on two runs | yes |

Do not read too much into 100%. I wrote the test resumes myself, they are clean, and most of them state the job in a title ("Data Engineer", "QA Engineer"). Real resumes are messier. Two things make me trust it a little more: with all job titles removed, all 18 still come out right, and in most cases the gap between the first and second field is wide. The closest call is a Java/Spring backend resume, where backend beats full-stack by 0.01 without the title bonus. Expect real accuracy to be lower, especially for people between two fields.

```powershell
.venv\Scripts\python scripts\eval_field_detection.py
.venv\Scripts\python scripts\eval_field_detection.py --db path\to\dashboard.duckdb
```

## Running it

### With Docker (Airflow + dashboard)

```powershell
docker compose up -d --build
```

- Airflow: http://localhost:8080 (local only, no login). Turn on the `jobmarket_daily` DAG, or trigger it by hand.
- Dashboard: http://localhost:8501

Docker Desktop has to be running at 07:00 UTC for the daily run. The project folder, including `data/`, is mounted into both containers.

### Without Docker

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m jobmarket run
.venv\Scripts\streamlit run app\dashboard.py
```

`run` does collect, load, check, transform and publish in one go. Each step is also its own command (`collect`, `load`, `check`, `transform`, `freshness`, `publish`), and `stats` prints a short summary. Logs go to `data/logs/pipeline.log`.

### Online

The app can also run on Streamlit Community Cloud. The cloud copy cannot reach the daily pipeline on my laptop, so it reads a small snapshot of the market tables that is committed to the repo (`deploy/market.duckdb`, made with `python -m jobmarket snapshot`). The steps are in [deploy/DEPLOY.md](deploy/DEPLOY.md). The online data is only as new as the last snapshot I pushed.

## Data source and terms

All postings come from the [Arbeitnow](https://www.arbeitnow.com) job board API, which is free and needs no key. Their terms ask for non-commercial use, reasonable request rates and a link back to Arbeitnow. This project is non-commercial, the collector waits 3 seconds between pages and backs off on HTTP 429, and the dashboard names Arbeitnow as the source.

I also tried the Bundesagentur für Arbeit job search API, but my test requests got HTTP 403 in November 2026, so it is not used yet. New sources go in `jobmarket/sources/`.

## Privacy

Resumes are never stored. The uploaded PDF is read in memory, and only the list of skills and past job titles is kept in your browser session, so the page does not parse the file again when you switch fields. The resume text is not written to disk, to the database or to the logs. The evaluation script and the tests also build their PDFs in memory.

## Limits

- One source. Arbeitnow is one board, and only about half of its postings are in Germany, so some fields are thin. On 2 December 2026 there were 3 mobile and 15 data scientist postings in the window, against 141 in IT systems. A second source would help most.
- Fields come from the posting title only. A posting titled just "Engineer" gets no field, and a "Software Engineer" who does data work lands in the general software field.
- Skill matching is pattern matching. A skill counts as soon as it is mentioned, including in "nice to have" lists. Some short names are skipped to avoid false matches: "Go" is only found when written as "Golang".
- Scanned PDFs do not work. There is no OCR, so a resume that is only an image gives an error asking for a text PDF. Two-column layouts are read, but sections can get mixed up, and the app shows a warning.
- Tech fields only. A resume for nursing, sales or teaching gets "not enough information", because the pipeline only collects tech postings.

## Tests

```powershell
.venv\Scripts\python -m pytest
```

The Python tests cover the title rules, skill patterns, country guesses, the quality checks, a full load + dbt build on small fake data, the resume parser, field and job matching, and field detection on the test resumes. That last test (`tests/test_eval_resumes.py`) uses a small demand table built inside the test, so it needs no real data. It asks for at least 16 of 18 resumes in the top 3 and 14 of 18 in first place. That leaves room for one or two close calls to move when the scoring changes, but fails if a whole group of fields breaks. The dbt tests run on the real data as part of every `dbt build`.
