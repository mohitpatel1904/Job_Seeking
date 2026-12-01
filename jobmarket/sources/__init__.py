from .arbeitnow import ArbeitnowSource
from .base import Posting, Source

# Add new sources here. The key must match the source's `name`.
SOURCES = {
    "arbeitnow": ArbeitnowSource,
}


def get_source(name: str) -> Source:
    try:
        return SOURCES[name]()
    except KeyError:
        raise ValueError(f"unknown source {name!r}, known: {', '.join(SOURCES)}") from None


__all__ = ["SOURCES", "Posting", "Source", "get_source"]
