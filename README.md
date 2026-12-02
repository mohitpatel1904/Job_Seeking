# Job market pipeline

A small data pipeline that collects tech job postings in Germany every day, sorts them into 17 fields, stores them in DuckDB, pulls out the skills each posting asks for, and shows the results in a Streamlit dashboard. The dashboard also compares my own skills (in `profile.json`) against what employers in a field ask for.

I built it for two reasons. I wanted to know which skills German employers want for these roles before I move there for my master's, and I wanted a project that covers the data engineering side of my profile (ingestion, scheduling, deduplication, a warehouse, tests). Most of my earlier projects were on the ML side.

## How it works

```
Arbeitnow API --collect--> data/raw/<source>/<date>/<time>.jsonl.gz      (never edited)
                                   |
                                 load        one transaction per file, each file loaded once
                                   v
                           DuckDB: raw_jobs
                                   |
                             quality_check   stops the run if the new fetch looks broken
                                   v
                    dbt: stg_postings -> int_postings_enriched (Python) -> jobs, job_skills, daily_snapshot
                                   |         19 dbt tests run with the models
                                publish      copy for the dashboard
                                   v
                          Streamlit dashboard
```

Airflow runs these steps every day at 07:00 UTC as one DAG (`airflow/dags/jobmarket_daily.py`), with retries on the network and build steps. Both Airflow and the dashboard run in Docker.

1. `collect` fetches every page the source returns and writes the jobs as they came, one gzipped JSON line per job. The file is written to a temp name first and renamed at the end, so a crash never leaves half a file behind.
2. `load` inserts raw files that are not in `loaded_files` yet. Running it twice does nothing the second time.
3. `quality_check` looks at the newest fetch before anything is built from it: at least 500 rows, at least half the median of the last seven fetches, every payload parses, and almost no empty titles, companies or descriptions. Results go to the `quality_checks` table. If a check fails, the run stops and yesterday's dashboard stays up.
4. `dbt build` creates the models and runs their tests (`dbt/models`):
   - `stg_postings` (SQL) has one row per posting, with the first and last day it was seen and the newest version of its payload.
   - `int_postings_enriched` is a dbt Python model. It sorts each posting into a tech field from its title (see below; non-tech postings are dropped) and adds seniority, country, language, whether German is required, the skills found, and a deduplication key. This part is in Python because HTML cleanup and regex matching are much easier to write and test there.
   - `jobs`, `job_skills` and `daily_snapshot` (SQL) flag duplicates, turn the skills into one row per posting and skill, and count live postings per day.
   - Tests check not-null columns, allowed values for field, seniority, country and German, one row per posting, skills that point to existing postings, and a warning if German tech postings move outside 5% to 50% of everything fetched. `dbt source freshness` warns when no new data has arrived for 30 hours.
5. `publish` copies the warehouse to `data/dashboard.duckdb` with DuckDB's `COPY FROM DATABASE`. DuckDB allows only one writing process per file, so the dashboard reads its own copy and never blocks the pipeline.

Since dbt rebuilds every model from `raw_jobs`, a fix to the skill catalog or the title rules applies to all history at once. At a few thousand postings that takes about 12 seconds.

### Fields

`jobmarket/roles.py` sorts titles into 17 fields with ordered rules (first match wins):

| Field | Unique postings in Germany, 30 Nov - 1 Dec 2026 |
|---|---|
| IT Systems, Network & Support | 128 |
| AI / ML Engineer | 76 |
| Software Engineer (general) | 57 |
| DevOps / Cloud / Platform | 56 |
| Embedded, Robotics & Automation | 49 |
| Backend Developer | 49 |
| SAP / ERP | 47 |
| Solutions / Forward-Deployed Engineer | 40 |
| IT Security | 39 |
| Full-stack Developer | 38 |
| Data Engineer | 33 |
| QA / Test Engineer | 28 |
| Frontend Developer | 17 |
| UI / UX Design | 17 |
| Data Analyst / BI | 15 |
| Data Scientist | 14 |
| Mobile Developer | 2 |

Accuracy was measured on hand-labelled titles in `tests/data/`. On 109 titles labelled after the rules were written, the first run got 86.2% right. Most misses were titles a person would also hesitate on ("SAP Functional Director", "Senior Software Engineer (Data & Platform)"). A few general gaps from that run were fixed afterwards, so the 94.5% the tests now report on that file is optimistic; 86% is the fair number until a fresh sample is labelled.

### Deduplication

The same job is often posted again under a new id, or with a different gender tag (`(m/w/d)` versus `(f/m/x)`). The key is company + title + city after cleanup: legal forms like GmbH are removed, umlauts are written out (ü becomes ue), gender tags are dropped, and Munich/München are mapped to one name. Postings with the same key keep only the earliest one; the others are marked `is_duplicate`.

### Skill extraction

`jobmarket/skills.py` has 203 skills in 28 categories, covering every field the pipeline sorts postings into: languages, frontend, backend, mobile, DevOps, IT systems, SAP, security, testing, embedded, design, analytics and the data and AI skills. Each has English and German patterns (for example "Datenmodellierung" counts as data modelling, "SPS-Programmierung" as PLC and "Testfälle" as manual testing). The patterns use custom word boundaries so that "Sparkasse" is not Spark, "MySQL" is not SQL and "Auftrag" is not RAG. Some words needed extra rules: "react quickly" is not React, "SWIFT payments" is not Swift, "spring 2027" is not Spring, "you excel at" is not Excel, and "embedded in our team" is not embedded systems. The tests in `tests/test_skills.py` cover these cases, including several false matches found by reading real postings.

German requirement is marked as `required` when the posting asks for German (in either language) or is itself written in German, `nice to have` when it says German is a plus, and `not mentioned` otherwise.

## Running it

### With Docker (Airflow + dashboard)

```powershell
docker compose up -d --build
```

- Airflow: http://localhost:8080 (local only, no login). Turn on the `jobmarket_daily` DAG, or trigger it by hand.
- Dashboard: http://localhost:8501

Docker Desktop has to be running at 07:00 UTC for the daily run. Airflow's own state lives in the `airflow-home` volume; the project folder, including `data/`, is mounted into both containers.

### Without Docker

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m jobmarket run
.venv\Scripts\streamlit run app\dashboard.py
```

`run` does collect, load, check, transform and publish in one go. Each step is also its own command (`collect`, `load`, `check`, `transform`, `freshness`, `publish`), and `stats` prints a short summary. Logs go to `data/logs/pipeline.log`.

## Data source

[Arbeitnow](https://www.arbeitnow.com) has a free job board API with no key. Their terms ask for non-commercial use, reasonable request rates and a link back to the site. The collector waits 3 seconds between pages, backs off when it gets HTTP 429, and sends a User-Agent that names this project. One run fetches about 5,700 postings in 28 pages.

I also looked at the Bundesagentur für Arbeit job search API. Its public key is documented by the bundesAPI project, but my test requests got HTTP 403 in November 2026, so it is not used yet. New sources go in `jobmarket/sources/` and only need `fetch`, `source_id` and `parse`.

## Limits

- Field and seniority come from the title alone. A posting titled just "Engineer" or "Consultant" gets no field, and a "Software Engineer" who really does data work lands in the general software field.
- Skill extraction is pattern matching. It counts a skill as soon as it is mentioned, including in "nice to have" lists.
- Arbeitnow is one board, and it is not only German: about half of its postings are in the UK, France, Switzerland or the Netherlands. Only postings guessed to be in Germany are analysed (`jobmarket/geo.py`; a town on neither list counts as German, "remote" without a country is left out). Some fields are thin: on 1 Dec 2026 there were 2 mobile, 14 data scientist and 15 data analyst postings in Germany, against 128 in IT systems. A second source would help most.

## Tests

```powershell
.venv\Scripts\python -m pytest
```

The Python tests cover the title rules, skill patterns, country guesses, the quality checks and a full load + dbt build on small fake data. The dbt tests run on the real data as part of every `dbt build`.
