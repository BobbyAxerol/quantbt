"""Verify the private, exact-node receipt required alongside hosted Core."""

from __future__ import annotations

import argparse
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from xml.etree import ElementTree


MANIFEST = "tests/core_archive_roster.json"
MAX_EVIDENCE_BYTES = 96 * 2**20
COMMIT = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")


def _git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=root, timeout=20)


def _evidence_bytes(root: Path, path: str, digest: str) -> bytes:
    locator = Path(path)
    if locator.is_absolute() or ".." in locator.parts or not DIGEST.fullmatch(digest):
        raise ValueError("invalid local archive evidence reference")
    file = root / locator
    if file.resolve() != file or not file.is_file() or file.stat().st_size > MAX_EVIDENCE_BYTES:
        raise ValueError(f"missing, redirected or oversized archive evidence: {path}")
    raw = file.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"archive evidence digest mismatch: {path}")
    return raw


def _junit_pass(xml: bytes, node: str) -> None:
    file, name = node.split("::", 1)
    classname = file.removesuffix(".py").replace("/", ".")
    matches = [
        row for row in ElementTree.fromstring(xml).iter("testcase")
        if row.get("classname") == classname and row.get("name") == name
    ]
    if len(matches) != 1 or any(
        child.tag in {"failure", "error", "skipped"} for child in matches[0]
    ):
        raise ValueError(f"archive JUnit requires one explicit PASS for {node}")


def verify(root: Path, evidence_root: Path, proof: dict, commit: str, tree: str) -> dict:
    if not COMMIT.fullmatch(commit) or not COMMIT.fullmatch(tree):
        raise ValueError("archive gate requires full candidate commit and tree")
    if _git(root, "rev-parse", f"{commit}^{{tree}}").decode().strip() != tree:
        raise ValueError("archive gate candidate tree mismatch")
    raw = _git(root, "show", f"{commit}:{MANIFEST}")
    manifest = json.loads(raw)
    if manifest["schema"] != "quantbt.test-core-archive.v1":
        raise ValueError("unknown Core archive roster schema")
    digest = sha256(raw).hexdigest()
    if (proof["schema"], proof["commit"], proof["tree"], proof["manifest_sha256"]) != (
        "quantbt.core-archive-receipt.v1", commit, tree, digest,
    ):
        raise ValueError("local archive receipt does not bind the candidate and roster")

    @cache
    def source_sha(snapshot: str, file: str) -> str:
        if not COMMIT.fullmatch(snapshot):
            raise ValueError("archive source must name a full Git commit")
        return sha256(_git(root, "show", f"{snapshot}:{file}")).hexdigest()

    xmls: dict[tuple[str, str], bytes] = {}
    verified_custody = set()
    expected = {}
    for file, entry in manifest["files"].items():
        path = Path(file)
        if (path.is_absolute() or path.parts[:1] != ("tests",) or ".." in path.parts
                or source_sha(commit, file) != entry["sha256"]):
            raise ValueError(f"unreviewed Core archive test source: {file}")
        for name in entry["nodes"]:
            node = f"{file}::{name}"
            if node in expected:
                raise ValueError(f"duplicate Core archive selector: {node}")
            accepted_sources = {entry["sha256"], *entry.get("legacy_source_sha256", {}).get(name, ())}
            expected[node] = (entry.get("interpreter", {}).get(name), accepted_sources)
    if not expected or len(expected) != manifest["historical_count"]:
        raise ValueError("Core archive roster case count differs from its manifest")
    local = proof["results"]
    if local.keys() != expected.keys():
        missing = sorted(expected.keys() - local.keys())
        extra = sorted(local.keys() - expected.keys())
        raise ValueError(f"Core archive proof roster mismatch: missing={missing}, extra={extra}")

    for node, (interpreter, accepted_sources) in expected.items():
        result = local[node]
        if result["status"] != "PASS":
            raise ValueError(f"Core archive gate has no PASS verdict for {node}")
        if interpreter is not None and result.get("interpreter") != interpreter:
            raise ValueError(f"Core archive interpreter mismatch for {node}")
        file, _ = node.split("::", 1)
        if (result["source_sha256"] not in accepted_sources
                or source_sha(result["source_commit"], file) != result["source_sha256"]):
            raise ValueError(f"Core archive source digest mismatch for {node}")
        record = result["junit"]
        xml_key = (record["path"], record["sha256"])
        if xml_key not in xmls:
            xmls[xml_key] = _evidence_bytes(evidence_root, *xml_key)
        _junit_pass(xmls[xml_key], node)
        if not result["custody"]:
            raise ValueError(f"missing archive custody for {node}")
        for reference in result["custody"]:
            key = (reference["path"], reference["sha256"])
            if key not in verified_custody:
                _evidence_bytes(evidence_root, *key)
                verified_custody.add(key)
    return {"status": "PASS_CORE_ARCHIVE_LOCAL", "commit": commit, "tree": tree,
            "manifest_sha256": digest, "local_cases": len(local)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--tree", required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    try:
        raw = args.receipt.read_bytes()
        verdict = verify(
            Path.cwd().resolve(), args.evidence_root.resolve(strict=True),
            json.loads(raw), args.commit, args.tree,
        )
    except (OSError, KeyError, TypeError, ValueError, ElementTree.ParseError, subprocess.SubprocessError) as error:
        print(f"Core archive gate failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(verdict | {"receipt_sha256": sha256(raw).hexdigest()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
