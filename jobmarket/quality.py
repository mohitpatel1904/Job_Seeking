"""Data quality gate between loading and transforming.

dbt tests check the modelled tables. These checks look at the raw data of the newest
fetch, before anything is built from it, so a broken API response stops the run instead
of quietly producing a dashboard with 50 postings.

Every result is written to the quality_checks table, passed or not.
"""

import json
import logging
import statistics
from dataclasses import dataclass

import duckdb

from .sources import get_source

log = logging.getLogger(__name__)

MIN_ROWS = 500              # Arbeitnow returns ~5,700; anything under 500 is a broken fetch
MIN_SHARE_OF_MEDIAN = 0.5   # newest fetch must have at least half the usual row count
MAX_EMPTY = {"title": 0.01, "company": 0.05, "description": 0.05}


class QualityError(RuntimeError):
    pass


@dataclass
class Check:
    name: str
    value: float
    threshold: float
    passed: bool


def _checks_for_file(con: duckdb.DuckDBPyConnection, source: str, file: str, n_rows: int, history: list[int]) -> list[Check]:
    checks = [Check("row_count", n_rows, MIN_ROWS, n_rows >= MIN_ROWS)]
    if len(history) >= 3:
        median = statistics.median(history)
        checks.append(Check("row_count_vs_median", n_rows / median, MIN_SHARE_OF_MEDIAN, n_rows >= MIN_SHARE_OF_MEDIAN * median))

    src = get_source(source)
    empty = dict.fromkeys(MAX_EMPTY, 0)
    unparsable = 0
    payloads = con.execute("SELECT payload FROM raw_jobs WHERE file = ?", [file]).fetchall()
    for (payload,) in payloads:
        try:
            p = src.parse(json.loads(payload))
        except Exception:
            unparsable += 1
            continue
        empty["title"] += not p.title
        empty["company"] += not p.company
        empty["description"] += not p.description_html.strip()
    n = max(len(payloads), 1)
    checks.append(Check("unparsable_share", unparsable / n, 0.0, unparsable == 0))
    for field, limit in MAX_EMPTY.items():
        share = empty[field] / n
        checks.append(Check(f"empty_{field}_share", share, limit, share <= limit))
    return checks


def check_latest(con: duckdb.DuckDBPyConnection, source: str) -> list[Check]:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS quality_checks (
            checked_at TIMESTAMP DEFAULT current_timestamp,
            source VARCHAR, file VARCHAR, check_name VARCHAR,
            value DOUBLE, threshold DOUBLE, passed BOOLEAN
        )
        """
    )
    files = con.execute(
        "SELECT file, n_rows FROM loaded_files WHERE file LIKE ? ORDER BY file DESC LIMIT 8", [f"{source}/%"]
    ).fetchall()
    if not files:
        raise QualityError(f"no loaded files for {source}")
    (file, n_rows), history = files[0], [n for _, n in files[1:]]

    checks = _checks_for_file(con, source, file, n_rows, history)
    con.executemany(
        "INSERT INTO quality_checks (source, file, check_name, value, threshold, passed) VALUES (?, ?, ?, ?, ?, ?)",
        [(source, file, c.name, c.value, c.threshold, c.passed) for c in checks],
    )
    failed = [c for c in checks if not c.passed]
    for c in checks:
        log.log(logging.INFO if c.passed else logging.ERROR, "%s %s: %.3f (limit %.3f) %s",
                source, c.name, c.value, c.threshold, "ok" if c.passed else "FAILED")
    if failed:
        raise QualityError(f"{source} {file}: " + ", ".join(c.name for c in failed))
    return checks
