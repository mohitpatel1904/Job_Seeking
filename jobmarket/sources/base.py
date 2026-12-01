from dataclasses import dataclass
from datetime import datetime
from typing import Iterator, Protocol


@dataclass
class Posting:
    """The fields every source has to fill in. Anything else stays in the raw payload."""

    title: str
    company: str
    location: str
    remote: bool | None
    url: str
    posted_at: datetime | None
    description_html: str
    tags: list[str]


class Source(Protocol):
    name: str

    def fetch(self, max_pages: int) -> Iterator[dict]:
        """Yield raw job dicts exactly as the API returned them."""

    def source_id(self, raw: dict) -> str:
        """Stable id of a posting inside this source."""

    def parse(self, raw: dict) -> Posting:
        """Turn one raw job dict into a Posting."""
