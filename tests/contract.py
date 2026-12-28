"""Shared test vectors: documents that every reader must accept or reject alike.

contract.json holds a small valid document and a list of changes to it. A case is
valid when it has a `total`. See scripts/README.md in aws-ml-engineer.
"""

import copy
import json
from pathlib import Path

CONTRACT = json.loads(Path(__file__).with_name("contract.json").read_text(encoding="utf-8"))
SKIPPED = object()


def dump(data) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def change(data, path: str, value=SKIPPED) -> None:
    """Set the value at a path such as `domains/0/weight`, or remove it."""
    *parents, last = (int(part) if part.isdigit() else part for part in path.split("/"))
    for part in parents:
        data = data[part]
    if value is SKIPPED:
        del data[last]
    else:
        data[last] = value


def text_of(case: dict) -> str:
    if "text" in case:
        return case["text"]
    data = copy.deepcopy(CONTRACT["base"])
    for path, value in case.get("set", {}).items():
        change(data, path, value)
    for path in case.get("remove", []):
        change(data, path)
    text = dump(data)
    if "replace" in case:
        old, new = case["replace"]
        assert old in text, case["name"]
        text = text.replace(old, new, 1)
    return text


def cases() -> list[tuple[str, str, dict | None]]:
    """Name, document text, and the expected result, or None if it must be rejected."""
    return [
        (c["name"], text_of(c), {"total": c["total"], "areas": c["areas"]} if "total" in c else None)
        for c in CONTRACT["cases"]
    ]
