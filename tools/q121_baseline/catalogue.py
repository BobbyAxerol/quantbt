"""Read the pinned guide's original requirement rows without inventing tests."""

from __future__ import annotations

import ast
from functools import lru_cache
import hashlib
import re
from pathlib import Path


GUIDE = "QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md"
GUIDE_SHA = "436752f1b60877f24bfe8453b9e99f9abdf34bade345839b4cb7ab3f633955bc"
COMPANION = "QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md"
COMPANION_SHA = "25dd71769e22a01894c1fe8144bf7b98356994929c06f5d46ed38a97dddf55fa"
FAMILIES = {"T": 80, "I72-": 22, "API-": 40, "E121-": 48,
            "R121-": 16, "A121-": 24, "HDA-": 16, "LEG-": 12,
            "ATM-": 12, "CAU-": 16, "ECO-": 12, "ACC-": 12}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@lru_cache(maxsize=32)
def _definitions(text: str) -> tuple:
    rows = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            rows.append(("def", node.name, node.lineno))
        elif isinstance(node, ast.ClassDef):
            rows.append(("class", node.name, node.lineno))
        elif isinstance(node, ast.Assign):
            rows.extend(("assignment", target.id, node.lineno) for target in node.targets if isinstance(target, ast.Name))
    return tuple(rows)


def guide_records(path: Path) -> list[dict]:
    if digest(path) != GUIDE_SHA:
        raise ValueError("Q121 guide bytes differ from the approved baseline")
    rows = {}
    expected = {f"{prefix}{n:02}" for prefix, count in FAMILIES.items()
                for n in range(1, count + 1)}
    for line_no, line in enumerate(path.read_text().splitlines(), 1):
        if not line.startswith("|"):
            continue
        columns = [part.strip() for part in line.strip("|").split("|")]
        if columns[0] not in expected:
            continue
        key = columns[0]
        if key in rows:
            raise ValueError(f"duplicate guide requirement: {key}")
        rows[key] = {"id": key, "guide_line": line_no, "guide_cells": columns[1:],
                     "status": "NOT_RUN", "evidence_class": "REQUIREMENT_NOT_RECEIPT"}
    if set(rows) != expected:
        raise ValueError(f"incomplete guide catalogue: {sorted(expected - set(rows))}")
    return list(rows.values())


def guide_work_packages(path: Path) -> list[dict]:
    rows = []
    for line_no, line in enumerate(path.read_text().splitlines(), 1):
        match = re.match(r"^\| (Q121-\d{2}-W\d{2})\b[^|]*\|(.+)\|(.+)\|$", line)
        if match:
            rows.append({"id": match[1], "phase": match[1][:7], "guide_line": line_no,
                         "work": match[2].strip(), "acceptance": match[3].strip(),
                         "status": "PLANNED"})
    expected = [f"Q121-{phase:02}-W{wp:02}" for phase in range(1, 17) for wp in range(1, 7)]
    if [row["id"] for row in rows] != expected:
        raise ValueError("guide work packages are not the original ordered96")
    return rows


def checked_binding(root: Path, path: str, symbol: str) -> dict:
    relative = Path(path)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("source binding must be repository-relative")
    target = (root / relative).resolve()
    if not target.is_relative_to(root.resolve()) or not target.is_file():
        raise ValueError(f"source binding outside approved source or absent: {path}")
    text = target.read_text()
    lines = text.splitlines()
    if target.suffix == ".py":
        definition = re.match(r"(def|class) (\w+)", symbol)
        definitions = _definitions(text)
        if definition:
            matches = [line for kind, name, line in definitions if kind == definition[1] and name == definition[2]]
        else:
            matches = [line for kind, name, line in definitions if kind == "assignment" and name == symbol]
    else:
        matches = [i for i, line in enumerate(lines, 1)
                   if symbol in line and not line.lstrip().startswith(("//", "/*", "*"))]
    if not matches:
        raise ValueError(f"source symbol is absent: {path}:{symbol}")
    return {"path": path, "symbol": symbol, "line": matches[0], "sha256": digest(target)}
