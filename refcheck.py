"""Offline reference checks. No network access and no source file changes."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

_PREFIX = re.compile(r"(?:doi\s*:\s*)?(?:https?://(?:dx\.)?doi\.org/)?", re.I)
_SHAPE = re.compile(r"10\.[0-9]{4,9}/[a-zA-Z0-9._;()/+:\-]+")
_MARKER = re.compile(
    r"(?<![\w/])(?:doi\s*:\s*(?:https?://(?:dx\.)?doi\.org/)?"
    r"|https?://(?:dx\.)?doi\.org/|(?=10\.[0-9]+/))\S*", re.I
)


@dataclass(frozen=True)
class Reference:
    """A source record identified by its first physical line, numbered from 1."""

    line: int
    title: str = ""
    doi: str = ""


def normalize_doi(value: str) -> str | None:
    """Return a lowercase key for supported DOI shapes, otherwise None."""
    bare = _PREFIX.sub("", value.strip(), count=1)
    return bare.lower() if _SHAPE.fullmatch(bare) else None


def title_key(title: str) -> str:
    """Keep punctuation, accents, symbols and word boundaries significant."""
    return " ".join(unicodedata.normalize("NFC", title).lower().split())


def _read_text(lines: Iterable[str]) -> Iterator[Reference]:
    for number, raw in enumerate(lines, 1):
        if not raw.strip():
            continue
        candidates = [m.group() for m in _MARKER.finditer(raw)]
        if len(candidates) > 1:
            raise ValueError(f"line {number}: multiple DOI candidates, use one per record")
        # A citation may include authors and dates. Never infer its title.
        value = candidates[0] if candidates else ""
        yield Reference(number, doi=value)


def _read_csv(lines: Iterable[str]) -> Iterator[Reference]:
    reader = csv.reader(lines, strict=True)
    header = [name.strip().lower() for name in next(reader, [])]
    if not {"title", "doi"}.intersection(header):
        raise ValueError("CSV header must contain title or doi")
    if len(set(header)) != len(header) or "" in header:
        raise ValueError("CSV column names must be unique and non-empty")
    while True:
        number = reader.line_num + 1
        row = next(reader, None)
        if row is None:
            break
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"line {number}: expected {len(header)} fields, found {len(row)}")
        fields = dict(zip(header, row))
        title = fields.get("title", "").strip()
        doi = fields.get("doi", "").strip()
        if not (title or doi):
            raise ValueError(f"line {number}: empty title and DOI")
        yield Reference(number, title, doi)


def read_references(lines: Iterable[str], fmt: str) -> Iterator[Reference]:
    """Read lines of text or CSV. Empty or malformed inputs raise ValueError."""
    if fmt not in {"csv", "text"}:
        raise ValueError(f"unsupported input format: {fmt}")
    source = iter(lines)
    first = next(source, "").removeprefix("\ufeff")

    def all_lines() -> Iterator[str]:
        yield first
        yield from source

    records = _read_csv(all_lines()) if fmt == "csv" else _read_text(all_lines())
    try:
        first_record = next(records, None)
        if first_record is None:
            raise ValueError("no references found")
        yield first_record
        yield from records
    except csv.Error as exc:
        raise ValueError(f"malformed CSV: {exc}") from exc


def check(references: Iterable[Reference], *, require_doi: bool = False) -> dict:
    """Build a JSON-compatible report. Count repeated keys by group, not pair."""
    by_doi = defaultdict(list)
    by_title = defaultdict(list)
    issues = []
    total = missing = unsupported = 0
    for ref in references:
        total += 1
        doi = normalize_doi(ref.doi)
        title = title_key(ref.title)
        if not ref.doi.strip():
            missing += 1
            if require_doi:
                issues.append({"code": "missing_doi", "lines": [ref.line]})
        elif doi is None:
            unsupported += 1
            issues.append({"code": "unsupported_doi", "lines": [ref.line], "value": ref.doi})
        else:
            by_doi[doi].append((ref.line, title))
        if title:
            by_title[title].append((ref.line, doi))

    for key, groups in (("doi", by_doi), ("title", by_title)):
        for value, members in groups.items():
            if len(members) < 2:
                continue
            alternatives = {other for _, other in members if other}
            conflict = len(alternatives) > 1
            issues.append({
                "code": f"repeated_{key}",
                "lines": [line for line, _ in members],
                "value": value,
                "conflict": conflict,
            })
    return {
        "records": total,
        "missing_doi": missing,
        "unsupported_doi": unsupported,
        "distinct_dois": len(by_doi),
        "issues": issues,
    }


def render(report: dict) -> str:
    """Format a compact review list with source line numbers."""
    rows = [
        "{records} records | {distinct_dois} distinct DOI keys | "
        "{missing_doi} missing | {unsupported_doi} unsupported".format(**report)
    ]
    for issue in report["issues"]:
        lines = ", ".join(map(str, issue["lines"]))
        description = issue["code"].replace("_", " ")
        if "value" in issue:
            description += " " + json.dumps(issue["value"], ensure_ascii=False)
        if issue.get("conflict"):
            other = "titles" if issue["code"] == "repeated_doi" else "DOIs"
            description += f" (conflicting {other})"
        rows.append(f"  [{lines}] {description}")
    rows.append(f"{len(report['issues'])} findings (offline checks only)")
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Review reference lists offline for DOI and title issues.")
    parser.add_argument("file", help="UTF-8 file or - for standard input")
    parser.add_argument("--format", choices=["text", "csv"], help="default: CSV for .csv, otherwise text")
    parser.add_argument("--require-doi", action="store_true", help="report records with no DOI candidate")
    parser.add_argument("--json", action="store_true", help="write a JSON report to standard output")
    args = parser.parse_args(argv)
    fmt = args.format or ("csv" if Path(args.file).suffix.lower() == ".csv" else "text")

    def inspect(lines: Iterable[str]) -> dict:
        return check(read_references(lines, fmt), require_doi=args.require_doi)

    try:
        if args.file == "-":
            report = inspect(sys.stdin)
        else:
            with open(args.file, encoding="utf-8", newline="") as source:
                report = inspect(source)
    except (OSError, ValueError) as exc:
        print(f"refcheck: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False) if args.json else render(report))
    return int(bool(report["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
