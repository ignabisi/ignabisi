#!/usr/bin/env python3
"""Check Markdown, SVG files and workflows, and scan for secrets and email addresses.

Offline by default. Pass --external to also request every https link.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote

SECRETS = {
    "AWS access key": r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "API key": r"\bsk-[A-Za-z0-9_-]{20,}",
    "assigned secret": r"(?i)\b(?:password|secret|token|api_key)\b[\"']?\s*[:=]\s*[\"'][^\"'\s]{8,}[\"']",
}
EMAIL = re.compile(r"[\w.+\[\]-]+@[\w-]+(?:\.[\w-]+)+")
ALLOWED_EMAIL = re.compile(r"@(?:users\.noreply\.github\.com|example\.(?:com|org))$")
LINK = re.compile(r"!?\[[^\]]*\]\(<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\)")
HTML_LINK = re.compile(r"\b(?:href|src|srcset)=\"([^\"]+)\"")
SVG_ELEMENTS = {
    "svg", "title", "desc", "defs", "style", "g", "path", "rect", "circle", "line",
    "polyline", "polygon", "ellipse", "text", "tspan", "marker", "linearGradient",
    "radialGradient", "stop", "use", "animate", "animateMotion", "animateTransform", "mpath",
}  # fmt: skip


def tracked_files(root: Path) -> list[Path]:
    """Files that are, or could be, committed."""
    output = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root, check=True, capture_output=True,
    ).stdout.decode("utf-8")  # fmt: skip
    return sorted(root / name for name in set(output.split("\0")) if name and (root / name).is_file())


def without_code(text: str) -> str:
    text = re.sub(r"^```.*?^```[ \t]*$", "", text, flags=re.S | re.M)
    return re.sub(r"`[^`\n]*`", "", text)


def anchors(text: str) -> set[str]:
    """Anchors that GitHub generates for headings."""
    found: set[str] = set()
    text = re.sub(r"^```.*?^```[ \t]*$", "", text, flags=re.S | re.M)
    for heading in re.findall(r"^#{1,6}\s+(.+?)\s*$", text, re.M):
        heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        candidate, count = slug, 0
        while candidate in found:
            count += 1
            candidate = f"{slug}-{count}"
        found.add(candidate)
    return found


def links(text: str) -> list[str]:
    text = without_code(text)
    return LINK.findall(text) + HTML_LINK.findall(text)


def check_markdown(root: Path, path: Path, text: str) -> list[str]:
    errors = []
    if len(re.findall(r"^```", text, re.M)) % 2:
        errors.append("unclosed code fence")
    headings = re.findall(r"^(#{1,6})\s", re.sub(r"^```.*?^```", "", text, flags=re.S | re.M), re.M)
    for previous, current in zip(headings, headings[1:]):
        if len(current) > len(previous) + 1:
            errors.append(f"heading level jumps from {len(previous)} to {len(current)}")
    names = re.findall(r"<!-- progress:([\w-]+:(?:start|end)) -->", text)
    if names != [f"{n.split(':')[0]}:{edge}" for n in names[::2] for edge in ("start", "end")]:
        errors.append("unbalanced progress markers")
    for target in links(text):
        if re.match(r"(?:https|mailto):", target):
            continue
        if re.match(r"[a-z][a-z0-9+.-]*:|/", target, re.I):
            errors.append(f"use https or a relative path: {target}")
            continue
        name, _, anchor = unquote(target).partition("#")
        destination = (path.parent / name).resolve() if name else path
        if not destination.is_relative_to(root) or not destination.exists():
            errors.append(f"broken link: {target}")
        elif anchor and destination.suffix == ".md":
            if anchor not in anchors(destination.read_text(encoding="utf-8")):
                errors.append(f"missing anchor: {target}")
    return errors


def check_svg(text: str) -> list[str]:
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        return ["DOCTYPE and ENTITY are not allowed"]
    try:
        tree = ET.fromstring(text)
    except ET.ParseError as exc:
        return [f"invalid XML: {exc}"]
    errors = []
    names = [element.tag.rpartition("}")[2] for element in tree.iter()]
    if names[0] != "svg" or "viewBox" not in tree.attrib:
        errors.append("the root must be <svg> with a viewBox")
    if "title" not in names:
        errors.append("missing <title> for accessibility")
    if unknown := set(names) - SVG_ELEMENTS:
        errors.append(f"element not allowed: {', '.join(sorted(unknown))}")
    for element in tree.iter():
        for key, value in element.attrib.items():
            key = key.rpartition("}")[2]
            if key.lower().startswith("on") or (key == "href" and not value.startswith("#")):
                errors.append(f"attribute not allowed: {key}")
    if re.search(r"@import|url\(\s*['\"]?(?!#)", text):
        errors.append("external resources are not allowed")
    if re.search(r"animation|<animate", text) and "prefers-reduced-motion" not in text:
        errors.append("animation must respect prefers-reduced-motion")
    return errors


def check_workflow(text: str) -> list[str]:
    errors = []
    if not re.search(r"^permissions:", text, re.M):
        errors.append("missing top-level permissions")
    if "pull_request_target" in text or "write-all" in text:
        errors.append("pull_request_target and write-all are not allowed")
    broad = r"git commit\b[^\n]*\s(?:-\w*a\w*|--all)\b|git add\s+(?:-A|--all|-u|\.)(?:\s|$)"
    if re.search(broad, text, re.M):
        errors.append("list the files to commit explicitly")
    for action in re.findall(r"uses:\s*(\S+)", text):
        if not action.startswith("./") and not re.search(r"@[0-9a-f]{40}$", action):
            errors.append(f"action not pinned to a commit: {action}")
    return errors


def check_private(text: str) -> list[str]:
    # Values are never printed, so CI logs do not leak them.
    errors = [f"possible {name}" for name, pattern in SECRETS.items() if re.search(pattern, text)]
    # `package@1.2.3` style strings are not addresses.
    found = [m for m in EMAIL.findall(text) if not re.search(r"\.\d+$", m)]
    if any(not ALLOWED_EMAIL.search(email) for email in found):
        errors.append("possible personal email address")
    return errors


def check(root: Path, files: list[Path]) -> list[str]:
    errors = []
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # Binary file.
        found = check_private(text)
        name = path.relative_to(root).as_posix()
        if path.suffix == ".md":
            found += check_markdown(root, path, text)
        elif path.suffix == ".svg":
            found += check_svg(text)
        elif name.startswith(".github/workflows/"):
            found += check_workflow(text)
        errors += [f"{name}: {message}" for message in found]
    return errors


def request(url: str) -> str | None:
    """Return a problem description, or None if the link works."""
    headers = {"User-Agent": "Mozilla/5.0 (compatible; link-check)"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15):
            return None
    except (urllib.error.URLError, OSError) as exc:
        return f"{url}: {exc}"


def check_external(files: list[Path]) -> list[str]:
    urls = {
        target.partition("#")[0]
        for path in files if path.suffix == ".md"
        for target in links(path.read_text(encoding="utf-8")) if target.startswith("https:")
    }  # fmt: skip
    with ThreadPoolExecutor(8) as pool:
        return [problem for problem in pool.map(request, sorted(urls)) if problem]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--external", action="store_true", help="also request https links")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    files = tracked_files(root)
    errors = check(root, files)
    if args.external:
        errors += check_external(files)
    for error in errors:
        print(error, file=sys.stderr)
    print(f"{len(files)} files checked, {len(errors)} problems found.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
