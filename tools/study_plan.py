"""Validation, calculation and safe file updates for progress.json.

This file is identical in the aws-ml-engineer and ignabisi repositories, so the
profile accepts exactly the documents that the study plan accepts.

Error messages name the field but never quote its content: the profile downloads
the document, and messages end up in public logs.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
from contextlib import contextmanager
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

SCHEMA_VERSION = 1
MAX_BYTES = 1_000_000
LOCK_NAME = ".progress.lock"

# Weight and number of skills per task in the official exam guide. Without this,
# deleting a skill from progress.json would silently raise the percentage.
OFFICIAL_OUTLINES = {
    "MLA-C02": [(28, [9, 9, 7]), (24, [8, 9, 10]), (24, [8, 11, 11]), (24, [6, 10, 9])],
}

# Plain text only, because it is inserted into Markdown.
TEXT = re.compile(r"[A-Za-z0-9À-ÖØ-öø-ÿ][A-Za-z0-9À-ÖØ-öø-ÿ ,.()&'/:+–-]{0,119}")
AUTOLINK = re.compile(r"www\.|://", re.I)


class ProgressError(Exception):
    """The operation was refused. The message is safe to print."""


# --- Validation ------------------------------------------------------------


def _unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ProgressError("progress.json: duplicate key")
    return result


def parse(raw: bytes) -> dict:
    """Decode and fully validate a document."""
    if len(raw) > MAX_BYTES:
        raise ProgressError(f"progress.json: larger than {MAX_BYTES} bytes")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys)
    except json.JSONDecodeError as exc:
        raise ProgressError(
            f"progress.json: invalid JSON at line {exc.lineno}, column {exc.colno}"
        ) from exc
    except (UnicodeDecodeError, RecursionError, ValueError) as exc:
        raise ProgressError("cannot read progress.json: not a valid UTF-8 JSON document") from exc
    validate(data)
    return data


def _fields(value, expected: dict, where: str) -> None:
    """Require exactly the expected keys, each with the expected type."""
    if not isinstance(value, dict):
        raise ProgressError(f"{where}: expected an object")
    if missing := expected.keys() - value.keys():
        raise ProgressError(f"{where}: missing {', '.join(sorted(missing))}")
    if value.keys() - expected.keys():
        raise ProgressError(f"{where}: unknown field, expected only {', '.join(expected)}")
    for key, kind in expected.items():
        # type() rather than isinstance(): True must not pass as an integer.
        if kind is not object and type(value[key]) is not kind:
            raise ProgressError(f"{where}.{key}: expected {kind.__name__}")
        if kind is list and not value[key]:
            raise ProgressError(f"{where}.{key}: must not be empty")


def _text(value: str, where: str) -> None:
    if not TEXT.fullmatch(value) or value.endswith(" ") or AUTOLINK.search(value):
        raise ProgressError(f"{where}: expected 1 to 120 characters of plain text without links")


def _date(value, where: str) -> date | None:
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{3}-[0-9]{2}-[0-9]{2}", value):
        raise ProgressError(f"{where}: expected null or a YYYY-MM-DD date")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ProgressError(f"{where}: this date does not exist") from exc
    # One day of tolerance: CI runs in UTC and may be behind the local date.
    if parsed > date.today() + timedelta(days=1):
        raise ProgressError(f"{where}: is in the future")
    return parsed


def validate(data) -> None:
    _fields(
        data,
        {"schema_version": int, "certification": dict, "last_updated": object, "domains": list},
        "progress.json",
    )
    if data["schema_version"] != SCHEMA_VERSION:
        raise ProgressError(f"schema_version: expected {SCHEMA_VERSION}")
    exam = data["certification"]
    _fields(exam, {"name": str, "exam_code": str, "guide_url": str}, "certification")
    _text(exam["name"], "certification.name")
    if not re.fullmatch(r"[A-Z0-9-]{3,12}", exam["exam_code"]):
        raise ProgressError("certification.exam_code: expected 3 to 12 of A-Z, 0-9 and -")
    if not re.fullmatch(r"https://[A-Za-z0-9./_-]{1,300}", exam["guide_url"]):
        raise ProgressError("certification.guide_url: expected an https URL")
    updated = _date(data["last_updated"], "last_updated")

    completed: list[date] = []
    lab_ids: set[str] = set()
    for number, domain in enumerate(data["domains"], 1):
        where = f"domains[{number}]"
        _fields(
            domain,
            {
                "number": int, "name": str, "short_name": str, "weight": int,
                "tasks": list, "labs": list,
            },
            where,
        )  # fmt: skip
        if domain["number"] != number:
            raise ProgressError(f"{where}.number: expected {number}")
        _text(domain["name"], f"{where}.name")
        _text(domain["short_name"], f"{where}.short_name")
        if not 0 < domain["weight"] <= 100:
            raise ProgressError(f"{where}.weight: expected 1 to 100")
        skill_ids: set[str] = set()
        for position, task in enumerate(domain["tasks"], 1):
            task_id = f"{number}.{position}"
            _fields(task, {"id": str, "title": str, "skills": list}, f"task {task_id}")
            if task["id"] != task_id:
                raise ProgressError(f"{where}.tasks[{position}].id: expected {task_id}")
            _text(task["title"], f"{task_id}.title")
            for index, skill in enumerate(task["skills"], 1):
                skill_id = f"{task_id}.{index}"
                _fields(skill, {"id": str, "title": str, "completed": object}, f"skill {skill_id}")
                if skill["id"] != skill_id:
                    raise ProgressError(f"task {task_id}, skill {index}: expected id {skill_id}")
                _text(skill["title"], f"{skill_id}.title")
                skill_ids.add(skill_id)
                completed.append(_date(skill["completed"], f"{skill_id}.completed"))
        for index, lab in enumerate(domain["labs"], 1):
            lab_where = f"{where}.labs[{index}]"
            _fields(lab, {"id": str, "title": str, "skills": list, "completed": object}, lab_where)
            if not re.fullmatch(r"lab-[0-9]{2}", lab["id"]):
                raise ProgressError(f"{lab_where}.id: expected lab-NN")
            if lab["id"] in lab_ids:
                raise ProgressError(f"{lab_where}.id: duplicate")
            lab_ids.add(lab["id"])
            _text(lab["title"], f"{lab_where}.title")
            if not all(isinstance(ref, str) and ref in skill_ids for ref in lab["skills"]):
                raise ProgressError(f"{lab_where}.skills: unknown skill in domain {number}")
            if len(set(lab["skills"])) != len(lab["skills"]):
                raise ProgressError(f"{lab_where}.skills: repeated skill")
            completed.append(_date(lab["completed"], f"{lab_where}.completed"))

    total = sum(domain["weight"] for domain in data["domains"])
    if total != 100:
        raise ProgressError(f"domain weights add up to {total}, expected 100")
    outline = [(d["weight"], [len(t["skills"]) for t in d["tasks"]]) for d in data["domains"]]
    if outline != OFFICIAL_OUTLINES.get(exam["exam_code"], outline):
        raise ProgressError("domains: weights or skill counts differ from the official exam guide")
    dates = [value for value in completed if value]
    if dates and (updated is None or updated < max(dates)):
        raise ProgressError("last_updated is older than the latest completed item")


# --- Calculation -----------------------------------------------------------


def items(domain: dict) -> list[dict]:
    return [skill for task in domain["tasks"] for skill in task["skills"]] + domain["labs"]


def domain_progress(domain: dict) -> Fraction:
    entries = items(domain)
    return Fraction(sum(entry["completed"] is not None for entry in entries), len(entries))


def overall_progress(data: dict) -> Fraction:
    return sum((d["weight"] * domain_progress(d) for d in data["domains"]), Fraction()) / 100


def percent(value: Fraction) -> str:
    """One decimal, rounded down, so 100% appears only when everything is done."""
    tenths = int(value * 1000)
    return f"{tenths // 10}%" if tenths % 10 == 0 else f"{tenths / 10:.1f}%"


# --- Files -----------------------------------------------------------------


def read(path: Path) -> bytes:
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    except OSError as exc:
        raise ProgressError(f"cannot read {path.name}: {exc.strerror or 'read error'}") from exc
    if len(raw) > MAX_BYTES:
        raise ProgressError(f"{path.name}: larger than {MAX_BYTES} bytes")
    return raw


def replace_block(text: str, name: str, content: str, where: str) -> str:
    """Replace the text between two markers, and nothing else."""
    start, end = f"<!-- progress:{name}:start -->", f"<!-- progress:{name}:end -->"
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        raise ProgressError(f"{where}: expected exactly one ordered pair of '{name}' markers")
    before, rest = text.split(start)
    _, after = rest.split(end)
    newline = "\r\n" if "\r\n" in text else "\n"
    block = newline.join([start, *content.split("\n"), "", end])
    return f"{before}{block}{after}"


@contextmanager
def exclusive(directory: Path, timeout: float = 10):
    """Let only one of these scripts update a directory at a time.

    The operating system releases the lock if the process dies. The empty lock file
    stays, because deleting it would let two processes lock different files.
    """
    with (directory / LOCK_NAME).open("a+b") as stream:
        stream.seek(0)
        deadline = time.monotonic() + timeout
        while True:
            try:
                if os.name == "nt":
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if time.monotonic() > deadline:
                    raise ProgressError("another update is running; try again") from exc
                time.sleep(0.05)
        try:
            yield
        finally:
            if os.name == "nt":
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)


def _replace(source: Path, target: Path) -> None:
    for attempt in range(10):
        try:
            return os.replace(source, target)
        except PermissionError:  # Windows: another program has the file open.
            if attempt == 9:
                raise
            time.sleep(0.05)


def write_files(changes: dict[Path, tuple[bytes, bytes]]) -> None:
    """Replace files, given as {path: (content when read, new content)}.

    Everything is written to temporary files first, so a full disk changes nothing.
    Each file is then replaced atomically, unless another program changed it.
    """
    staged: dict[Path, Path] = {}
    replaced = 0
    try:
        for path, (_, new) in changes.items():
            handle, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
            staged[path] = Path(name)
            with os.fdopen(handle, "wb") as stream:
                stream.write(new)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(name, path.stat().st_mode)
        for path, (old, _) in changes.items():
            if read(path) != old:
                raise ProgressError(f"{path.name} was changed by another program")
        for path, (old, _) in changes.items():
            if read(path) != old:
                raise ProgressError(f"{path.name} was changed by another program")
            _replace(staged[path], path)
            replaced += 1
    except (OSError, ProgressError) as exc:
        reason = str(exc) if isinstance(exc, ProgressError) else exc.strerror or "write error"
        state = f"{replaced} of {len(changes)} files were updated" if replaced else "nothing was changed"
        raise ProgressError(f"cannot save: {reason}; {state}") from exc
    finally:
        for temporary in staged.values():
            temporary.unlink(missing_ok=True)
