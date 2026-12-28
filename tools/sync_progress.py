#!/usr/bin/env python3
"""Update the study progress shown in README.md.

Reads the public progress.json of the learning repository and rewrites only the
text between the progress markers. On any error, README.md is left untouched.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from pathlib import Path

SOURCE = "https://raw.githubusercontent.com/ignabisi/aws-ml-engineer/main/progress.json"
README = Path(__file__).resolve().parent.parent / "README.md"
START, END = "<!-- progress:study:start -->", "<!-- progress:study:end -->"
MAX_BYTES = 1_000_000


class SyncError(Exception):
    pass


def fetch(source: str) -> bytes:
    """Read an https URL or a local file."""
    try:
        if source.startswith("https://"):
            request = urllib.request.Request(source, headers={"User-Agent": "progress-sync"})
            with urllib.request.urlopen(request, timeout=20) as response:
                raw = response.read(MAX_BYTES + 1)
        else:
            raw = Path(source).read_bytes()
    except OSError as exc:  # Includes URLError, HTTPError and timeouts.
        raise SyncError(f"cannot read {source}: {exc}") from exc
    if len(raw) > MAX_BYTES:
        raise SyncError("source is too large")
    return raw


@dataclass(frozen=True)
class Summary:
    certification: str
    exam_code: str
    updated: date | None
    areas: list[tuple[str, int, Fraction]]  # Name, exam weight, progress from 0 to 1.

    @property
    def total(self) -> Fraction:
        return sum((weight * value for _, weight, value in self.areas), Fraction()) / 100


def _label(value: str) -> str:
    """Accept plain text only, because it is inserted into Markdown."""
    if not re.fullmatch(r"[\w ,.()–-]{1,100}", value):
        raise SyncError(f"unexpected characters in {value!r}")
    return value


def summarize(raw: bytes) -> Summary:
    """Calculate progress the same way as progress.py in the learning repository.

    That script also performs the full validation. Only what is used here is checked.
    """
    try:
        data = json.loads(raw.decode("utf-8"))
        if data["schema_version"] != 1:
            raise SyncError(f"unsupported schema_version {data['schema_version']!r}")
        updated = data["last_updated"]
        areas = []
        for domain in data["domains"]:
            weight = domain["weight"]
            if type(weight) is not int or weight <= 0:
                raise SyncError("invalid domain weight")
            entries = [s for task in domain["tasks"] for s in task["skills"]] + domain["labs"]
            for entry in entries:
                if entry["completed"] is not None:
                    date.fromisoformat(entry["completed"])
            done = sum(entry["completed"] is not None for entry in entries)
            areas.append((_label(domain["short_name"]), weight, Fraction(done, len(entries))))
        summary = Summary(
            certification=_label(data["certification"]["name"]),
            exam_code=_label(data["certification"]["exam_code"]),
            updated=None if updated is None else date.fromisoformat(updated),
            areas=areas,
        )
    except (ValueError, KeyError, TypeError, AttributeError, ZeroDivisionError) as exc:
        raise SyncError(f"invalid progress data: {type(exc).__name__}: {exc}") from exc
    if (weights := sum(weight for _, weight, _ in areas)) != 100:
        raise SyncError(f"domain weights add up to {weights}, expected 100")
    return summary


def percent(value: Fraction) -> str:
    tenths = int(value * 1000)  # Rounded down: 100% means everything is done.
    return f"{tenths // 10}%" if tenths % 10 == 0 else f"{tenths / 10:.1f}%"


def render(summary: Summary) -> str:
    updated = summary.updated
    lines = [
        f"**{summary.certification} ({summary.exam_code})**",
        "",
        f"**Study progress · {percent(summary.total)}**  ",  # Two spaces: line break.
        f"Updated {updated.day} {updated:%B %Y}" if updated else "Not started yet",
        "",
        "| Study area | Exam weight | Completed |",
        "| --- | ---: | ---: |",
    ]
    lines += [f"| {name} | {weight}% | {percent(value)} |" for name, weight, value in summary.areas]
    return "\n".join(lines)


def replace_block(text: str, content: str) -> str:
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise SyncError("README.md: expected exactly one ordered pair of progress markers")
    before, rest = text.split(START)
    _, after = rest.split(END)
    newline = "\r\n" if "\r\n" in text else "\n"
    block = newline.join([START, *content.split("\n"), "", END])
    return f"{before}{block}{after}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=SOURCE, help="https URL or local path")
    parser.add_argument("--readme", type=Path, default=README)
    parser.add_argument("--dry-run", action="store_true", help="show the result, write nothing")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        content = render(summarize(fetch(args.source)))
        original = args.readme.read_bytes().decode("utf-8")
        updated = replace_block(original, content)
    except (SyncError, OSError, UnicodeDecodeError) as exc:
        print(f"error: {exc}. README.md was not changed.", file=sys.stderr)
        return 1
    print(content)
    if updated == original:
        print("Already up to date.")
    elif args.dry_run:
        print("Dry run: README.md would change.")
    else:
        args.readme.write_bytes(updated.encode("utf-8"))
        print("README.md updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
