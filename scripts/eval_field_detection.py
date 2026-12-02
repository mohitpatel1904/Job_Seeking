"""Measure how well the resume check finds a person's field.

Each file in tests/fixtures/resumes/ is a made-up resume in plain text with a small header:

    ---
    expected: backend            (a field from jobmarket/roles.py, or "none")
    enough_information: false    (optional, default true)
    note: free text
    ---

The script turns each resume into a PDF in memory, reads it back with parse_resume, ranks
the fields with rank_fields against `field_skill_demand`, and prints top-1 and top-3
accuracy, the misses, and a determinism check. Nothing is written to disk.

    python scripts/eval_field_detection.py
    python scripts/eval_field_detection.py --db "C:/path/to/dashboard.duckdb"
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from jobmarket.field_match import rank_fields  # noqa: E402
from jobmarket.resume import parse_resume  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "resumes"
DEFAULT_DB = ROOT / "data" / "dashboard.duckdb"


@dataclass
class Fixture:
    name: str
    expected: str | None  # None means no field should be named
    enough_information: bool
    text: str


@dataclass
class Result:
    name: str
    expected: str | None
    top3: list[tuple[str, float]]
    enough_information: bool
    expected_enough: bool

    @property
    def top1_hit(self) -> bool:
        return bool(self.top3) and self.top3[0][0] == self.expected

    @property
    def top3_hit(self) -> bool:
        return self.expected in [role for role, _ in self.top3]


def parse_fixture(path: Path) -> Fixture:
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"{path.name}: missing header")
    end = lines.index("---", 1)
    header = {}
    for line in lines[1:end]:
        key, _, value = line.partition(":")
        header[key.strip()] = value.strip()
    expected = header.get("expected", "").lower()
    enough = header.get("enough_information", "true").lower() != "false"
    return Fixture(
        name=path.stem,
        expected=None if expected in ("", "none") else expected,
        enough_information=enough,
        text="\n".join(lines[end + 1 :]).strip(),
    )


def load_fixtures(folder: Path = FIXTURES) -> list[Fixture]:
    return [parse_fixture(p) for p in sorted(folder.glob("*.txt"))]


def render_pdf(text: str) -> bytes:
    """A plain one-column PDF with a text layer, like a resume exported from Word."""
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    for line in text.splitlines():
        # The core fonts only know Latin-1. German umlauts are in it, anything else is replaced.
        line = line.encode("latin-1", "replace").decode("latin-1")
        if line.strip():
            pdf.multi_cell(0, 5, line, new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.ln(3)
    return bytes(pdf.output())


def evaluate(fixtures: list[Fixture], demand: pd.DataFrame) -> list[Result]:
    results = []
    for fx in fixtures:
        profile = parse_resume(render_pdf(fx.text))
        ranking = rank_fields(profile, demand)
        results.append(
            Result(
                name=fx.name,
                expected=fx.expected,
                top3=[(f.role, f.score) for f in ranking.fields[:3]],
                enough_information=ranking.enough_information,
                expected_enough=fx.enough_information,
            )
        )
    return results


@dataclass
class Summary:
    n_field: int  # resumes with an expected field
    top1: int
    top3: int
    n_total: int
    enough_ok: int  # enough_information matches what the fixture expects

    @property
    def top1_rate(self) -> float:
        return self.top1 / self.n_field if self.n_field else 0.0

    @property
    def top3_rate(self) -> float:
        return self.top3 / self.n_field if self.n_field else 0.0


def summarize(results: list[Result]) -> Summary:
    with_field = [r for r in results if r.expected]
    return Summary(
        n_field=len(with_field),
        top1=sum(r.top1_hit for r in with_field),
        top3=sum(r.top3_hit for r in with_field),
        n_total=len(results),
        enough_ok=sum(r.enough_information == r.expected_enough for r in results),
    )


def _fmt_top3(top3: list[tuple[str, float]]) -> str:
    return ", ".join(f"{role} {score:.2f}" for role, score in top3)


def report(results: list[Result], deterministic: bool, source: str) -> str:
    s = summarize(results)
    out = [
        f"Field detection on {s.n_total} test resumes ({s.n_field} with an expected field)",
        f"Demand data: {source}",
        f"Run date: {date.today().isoformat()}",
        "",
        f"Top-1 accuracy: {s.top1}/{s.n_field} = {s.top1_rate:.0%}",
        f"Top-3 accuracy: {s.top3}/{s.n_field} = {s.top3_rate:.0%}",
        f"enough_information as expected: {s.enough_ok}/{s.n_total}",
        f"Deterministic (two runs, same output): {'yes' if deterministic else 'NO'}",
        "",
    ]
    misses = [r for r in results if (r.expected and not r.top1_hit) or r.enough_information != r.expected_enough]
    if misses:
        out.append("Misses:")
        for r in misses:
            tag = "top-3" if r.top3_hit else "miss"
            if r.expected is None or r.top1_hit:
                tag = "info"
            out.append(
                f"  {r.name}: expected {r.expected or 'no field'}, got [{_fmt_top3(r.top3)}], "
                f"enough_information={r.enough_information} ({tag})"
            )
    else:
        out.append("No misses.")
    return "\n".join(out)


def load_demand(db_path: Path) -> pd.DataFrame:
    import duckdb

    con = duckdb.connect(str(db_path), read_only=True)
    try:
        return con.sql("select role, skill, share from field_skill_demand").df()
    finally:
        con.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="DuckDB file with field_skill_demand")
    parser.add_argument("--fixtures", type=Path, default=FIXTURES)
    args = parser.parse_args(argv)

    if not args.db.exists():
        print(f"No database at {args.db}. Run the pipeline first or pass --db.", file=sys.stderr)
        return 2
    demand = load_demand(args.db)
    fixtures = load_fixtures(args.fixtures)
    first = evaluate(fixtures, demand)
    second = evaluate(fixtures, demand)
    print(report(first, first == second, str(args.db)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
