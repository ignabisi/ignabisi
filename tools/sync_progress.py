#!/usr/bin/env python3
"""Update the study progress shown in README.md.

Reads the public progress.json of the learning repository and rewrites only the
text between the progress markers. On any error, README.md is left untouched.
"""

from __future__ import annotations

import argparse
import http.client
import sys
import urllib.request
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from pathlib import Path

from study_plan import (
    MAX_BYTES,
    ProgressError,
    domain_progress,
    exclusive,
    overall_progress,
    parse,
    percent,
    read,
    replace_block,
    write_files,
)

SOURCE = "https://raw.githubusercontent.com/ignabisi/aws-ml-engineer/main/progress.json"
README = Path(__file__).resolve().parent.parent / "README.md"


def fetch(source: str) -> bytes:
    """Read an https URL or a local file, up to the size limit."""
    if not source.startswith("https://"):
        return read(Path(source))
    try:
        request = urllib.request.Request(source, headers={"User-Agent": "progress-sync"})
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.read(MAX_BYTES + 1)  # parse() rejects anything over the limit.
    except (OSError, http.client.HTTPException) as exc:  # Includes URLError and timeouts.
        status = f" (HTTP {exc.code})" if hasattr(exc, "code") else ""
        raise ProgressError(f"cannot download the study plan: {type(exc).__name__}{status}") from exc


@dataclass(frozen=True)
class Summary:
    certification: str
    exam_code: str
    updated: date | None
    areas: list[tuple[str, int, Fraction]]  # Name, exam weight, progress from 0 to 1.
    total: Fraction


def summarize(raw: bytes) -> Summary:
    data = parse(raw)
    updated = data["last_updated"]
    return Summary(
        certification=data["certification"]["name"],
        exam_code=data["certification"]["exam_code"],
        updated=date.fromisoformat(updated) if updated else None,
        areas=[(d["short_name"], d["weight"], domain_progress(d)) for d in data["domains"]],
        total=overall_progress(data),
    )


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=SOURCE, help="https URL or local path")
    parser.add_argument("--readme", type=Path, default=README)
    parser.add_argument("--dry-run", action="store_true", help="show the result, write nothing")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    readme = args.readme.resolve()
    try:
        content = render(summarize(fetch(args.source)))
        with nullcontext() if args.dry_run else exclusive(readme.parent):
            original = read(readme)
            updated = replace_block(original.decode("utf-8"), "study", content, readme.name).encode()
            if updated != original and not args.dry_run:
                write_files({readme: (original, updated)})
    except (ProgressError, OSError, UnicodeDecodeError) as exc:
        print(f"error: {exc}. README.md was not changed.", file=sys.stderr)
        return 1
    print(content)
    if updated == original:
        print("Already up to date.")
    else:
        print("Dry run: README.md would change." if args.dry_run else "README.md updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
