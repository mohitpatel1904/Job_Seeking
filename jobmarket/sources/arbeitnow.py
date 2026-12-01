"""Arbeitnow job board API (https://www.arbeitnow.com/blog/job-board-api).

Free, no key. Their terms: non-commercial use, don't hammer it, link back to arbeitnow.com.
The feed holds current postings across all fields, newest first, 300 per page.
"""

import logging
import time
from datetime import datetime, timezone
from typing import Iterator

import requests

from ..config import USER_AGENT
from .base import Posting

log = logging.getLogger(__name__)

BASE_URL = "https://www.arbeitnow.com/api/job-board-api"


class ArbeitnowSource:
    name = "arbeitnow"

    def __init__(self, pause_seconds: float = 3.0, timeout: float = 30, retries: int = 3):
        self.pause_seconds = pause_seconds
        self.timeout = timeout
        self.retries = retries
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT

    def _get(self, page: int) -> dict:
        for attempt in range(1, self.retries + 1):
            try:
                r = self.session.get(BASE_URL, params={"page": page}, timeout=self.timeout)
                if r.status_code == 429 or r.status_code >= 500:
                    raise requests.HTTPError(f"HTTP {r.status_code}")
                r.raise_for_status()
                return r.json()
            except (requests.RequestException, ValueError) as e:
                if attempt == self.retries:
                    raise
                wait = 5 * attempt
                log.warning("page %s failed (%s), retry in %ss", page, e, wait)
                time.sleep(wait)
        raise RuntimeError("unreachable")

    def fetch(self, max_pages: int = 100) -> Iterator[dict]:
        for page in range(1, max_pages + 1):
            body = self._get(page)
            jobs = body.get("data") or []
            log.info("arbeitnow page %s: %s jobs", page, len(jobs))
            yield from jobs
            if not jobs or not (body.get("links") or {}).get("next"):
                return
            time.sleep(self.pause_seconds)
        log.warning("stopped at max_pages=%s, the feed may have more", max_pages)

    def source_id(self, raw: dict) -> str:
        return str(raw["slug"])

    def parse(self, raw: dict) -> Posting:
        created = raw.get("created_at")
        posted_at = datetime.fromtimestamp(int(created), tz=timezone.utc).replace(tzinfo=None) if created else None
        remote = raw.get("remote")
        return Posting(
            title=(raw.get("title") or "").strip(),
            company=(raw.get("company_name") or "").strip(),
            location=(raw.get("location") or "").strip(),
            remote=bool(remote) if remote is not None else None,
            url=raw.get("url") or "",
            posted_at=posted_at,
            description_html=raw.get("description") or "",
            tags=list(raw.get("tags") or []),
        )
