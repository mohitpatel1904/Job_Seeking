"""Accuracy of the title classifier against hand-labelled titles.

labelled_titles.csv (145 titles, German postings, 30 Nov - 1 Dec 2026) was labelled by
hand before the rules were written; the rules were then built on it: 97.2%.

labelled_titles_holdout.csv (100 more German titles + 9 mobile titles from any country)
was labelled by hand after the rules were written. First run on it: 86.2% (94/109).
That is the honest estimate for unseen titles. A few general gaps it showed were fixed
afterwards (IT operations, flight software, role nouns before "AI"), giving 94.5%, but
that second number is no longer an unbiased estimate.

To measure again honestly, label a fresh sample that the rules have never seen.
"""

import csv
from collections import Counter
from pathlib import Path

import pytest

from jobmarket.roles import FIELDS, classify_field, seniority

DATA = Path(__file__).parent / "data"


def _load(name):
    with open(DATA / name, encoding="utf-8") as f:
        return [(r["title"], None if r["field"] == "none" else r["field"]) for r in csv.DictReader(f)]


def _accuracy(rows):
    wrong = [(t, want, classify_field(t)) for t, want in rows if classify_field(t) != want]
    return 1 - len(wrong) / len(rows), wrong


@pytest.mark.parametrize("name, minimum", [("labelled_titles.csv", 0.95), ("labelled_titles_holdout.csv", 0.85)])
def test_accuracy(name, minimum):
    rows = _load(name)
    assert all(f is None or f in FIELDS for _, f in rows), "unknown field name in the CSV"
    acc, wrong = _accuracy(rows)
    report = "\n".join(f"  want {w!s:22} got {g!s:22} {t}" for t, w, g in wrong)
    assert acc >= minimum, f"{name}: accuracy {acc:.1%}\n{report}"


def test_every_field_has_labelled_examples():
    seen = Counter(f for _, f in _load("labelled_titles.csv") + _load("labelled_titles_holdout.csv") if f)
    missing = [f for f in FIELDS if f not in seen]
    assert not missing, f"no labelled titles for {missing}"


@pytest.mark.parametrize(
    "title, expected",
    [
        ("Senior Data Engineer", "senior"),
        ("Principal Data Engineer", "lead"),
        ("Werkstudent Data Engineering (m/w/d)", "intern"),
        ("Umschulung zum Fachinformatiker für Systemintegration", "intern"),
        ("Junior ML Engineer", "junior"),
        ("Software Engineer, AI Systems (early career)", "junior"),
        ("Data Engineer", "not stated"),
    ],
)
def test_seniority(title, expected):
    assert seniority(title) == expected
