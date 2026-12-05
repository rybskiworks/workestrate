#!/usr/bin/env python3
"""Validate every skill in this directory.

Checks each skill directory has a SKILL.md with YAML frontmatter containing
`name` and `description`, that `name` is unique, that the body is substantive,
and that local relative links resolve.

Exit status is 0 when clean, 1 when any error is found. Warnings never fail.

Usage:
    python3 validate_skills.py [ROOT] [--json]

ROOT defaults to the directory containing this script. Pass a different
directory to validate another skills tree without copying the script.
"""
from __future__ import annotations

import json
import os
import re
import sys

def _resolve_root(argv: list[str]) -> str:
    for arg in argv:
        if not arg.startswith("-"):
            return os.path.abspath(arg)
    return os.path.dirname(os.path.abspath(__file__))
SKIP = {".git", "__pycache__", "node_modules"}
LINK_RE = re.compile(r"\]\(([^)]+)\)")
SCHEME_RE = re.compile(r"^(https?:|mailto:|#)")
# A description must say when the skill applies; that is what an agent matches on.
TRIGGER_RE = re.compile(r"\b(use|load|invoke|apply|reach)\b[^.]{0,80}?\b(for|when|as|after|before|only)\b", re.I)


FENCE_RE = re.compile(r"^\s*(```|~~~).*?^\s*\1\s*$", re.M | re.S)
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")


def strip_code(text: str) -> str:
    """Drop fenced blocks and inline code spans before scanning for links.

    Documentation skills show link syntax as examples inside fences or
    backticks; those targets are not meant to resolve. Scanning them produces
    warnings that hide real broken links.
    """
    return INLINE_CODE_RE.sub("", FENCE_RE.sub("", text))


def parse_frontmatter(text: str) -> str | None:
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    return None if end < 0 else text[3:end]


def validate(ROOT: str) -> dict[str, list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    seen: dict[str, str] = {}

    skills = sorted(
        d for d in os.listdir(ROOT)
        if os.path.isdir(os.path.join(ROOT, d)) and d not in SKIP
    )

    for skill in skills:
        path = os.path.join(ROOT, skill, "SKILL.md")
        if not os.path.isfile(path):
            errors.append(f"{skill}: missing SKILL.md")
            continue

        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()

        frontmatter = parse_frontmatter(text)
        if frontmatter is None:
            errors.append(f"{skill}: missing YAML frontmatter")
            continue

        name = re.search(r"^name:\s*(.+)$", frontmatter, re.M)
        desc = re.search(r"^description:\s*(.+)$", frontmatter, re.M)
        if not name:
            errors.append(f"{skill}: frontmatter has no name")
        if not desc:
            errors.append(f"{skill}: frontmatter has no description")

        block = re.search(r"^description:\s*(.*?)(?=^[a-zA-Z_]+:|\Z)", frontmatter, re.M | re.S)
        desc_text = " ".join((block.group(1) if block else "").split())
        desc_text = desc_text.lstrip("|").strip()
        if desc and not TRIGGER_RE.search(desc_text):
            warnings.append(f"{skill}: description does not say when to use the skill")

        if name:
            value = name.group(1).strip().strip("\"'")
            if value in seen:
                errors.append(f"{skill}: duplicate name {value!r} (also {seen[value]})")
            seen[value] = skill
            if value != skill:
                warnings.append(f"{skill}: name {value!r} differs from directory")

        body_start = text.find("\n---", 3)
        body = text[body_start + 4:] if body_start > 0 else ""
        if len([ln for ln in body.splitlines() if ln.strip()]) < 5:
            errors.append(f"{skill}: body is too short to be useful")

        for link in LINK_RE.findall(strip_code(text)):
            target = link.strip()
            if not target or SCHEME_RE.match(target):
                continue
            if target.startswith("/"):
                continue  # site-absolute doc reference, not a repo path
            resolved = os.path.normpath(os.path.join(ROOT, skill, target))
            if not os.path.exists(resolved):
                warnings.append(f"{skill}: unresolved relative link {target!r}")

    return {"skills": len(skills), "errors": errors, "warnings": warnings}


def main() -> int:
    report = validate(_resolve_root(sys.argv[1:]))
    if "--json" in sys.argv:
        print(json.dumps(report, indent=1))
    else:
        print(f"skills checked: {report['skills']}")
        for error in report["errors"]:
            print(f"ERROR   {error}")
        for warning in report["warnings"]:
            print(f"WARNING {warning}")
        print(f"errors: {len(report['errors'])}  warnings: {len(report['warnings'])}")
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
