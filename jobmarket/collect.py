"""Step 1: pull everything a source returns today and write it untouched to data/raw.

Raw files are never edited. If parsing logic changes later, the warehouse is rebuilt from them.
"""

import gzip
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from .config import RAW_DIR
from .sources import get_source

log = logging.getLogger(__name__)


def collect(source_name: str, max_pages: int = 100, raw_dir: Path | None = None) -> tuple[Path, int]:
    source = get_source(source_name)
    raw_dir = raw_dir or RAW_DIR
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    out_dir = raw_dir / source_name / now.strftime("%Y-%m-%d")
    out_dir.mkdir(parents=True, exist_ok=True)
    final = out_dir / f"{now.strftime('%H%M%S')}.jsonl.gz"
    tmp = final.with_suffix(".tmp")

    n = 0
    # Write to a temp file first so a crash mid-run never leaves a half file that the loader would pick up.
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        for raw in source.fetch(max_pages=max_pages):
            record = {
                "source": source_name,
                "source_id": source.source_id(raw),
                "fetched_at": now.isoformat(timespec="seconds"),
                "payload": raw,
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            n += 1
    if n == 0:
        tmp.unlink()
        raise RuntimeError(f"{source_name} returned no jobs, nothing written")
    tmp.replace(final)
    log.info("wrote %s jobs to %s", n, final)
    return final, n
