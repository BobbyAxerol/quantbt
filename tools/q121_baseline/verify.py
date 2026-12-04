"""Read-only final Q121-01 check. Never builds, installs or starts a workflow."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

from .admission import admit_capture, load_receipts
from .capture import ROOT
from .catalogue import digest
from .coverage import validate_manifests
from .policy import performance_plan


def strict_json(path: Path):
    def invalid(value):
        raise ValueError(f"non-finite JSON constant: {value}")
    return json.loads(path.read_text(), parse_constant=invalid)


def verify(capture_path: Path, folder: Path) -> dict:
    capture = strict_json(capture_path)
    admission = admit_capture(ROOT, capture, load_receipts(capture_path.parent))
    documents = {path.name: strict_json(path) for path in folder.glob("*.json")}
    errors = validate_manifests(ROOT, documents)
    if documents["baseline_manifest.json"]["evidence_admission"] != admission:
        errors.append("public manifest does not reflect actual capture admission")
    raw = documents["issue_repro_matrix.json"]["observations"]
    if raw != capture["observations"]:
        errors.append("public issue observations differ from captured outcomes")
    amendment = documents.get("benchmark_binding_amendment.json")
    if amendment is not None:
        current = next(row for row in performance_plan()["workloads"] if row["id"] == amendment["workload_id"])
        if (amendment["supersedes_plan_sha256"] != digest(folder / "benchmark_plan.json")
                or amendment["corrected_binding_id"] != current["binding_id"]
                or amendment["workload_status"] != "NOT_MEASURED"):
            errors.append("renderer workload amendment does not match retained/current plans")
        for source in [*amendment["actual_renderers"], amendment["public_entry"]]:
            target = (ROOT / source["path"]).resolve()
            if not target.is_relative_to(ROOT) or digest(target) != source["sha256"]:
                errors.append("renderer amendment source mismatch")
    unchanged = subprocess.run(["git", "diff", "--quiet", "626805e88da14c92057f2db113c6766a923ea40f", "--",
                                "src", "rust", "contracts", "pyproject.toml", "uv.lock"], cwd=ROOT).returncode == 0
    if not unchanged:
        errors.append("financial source/locks differ from approved baseline")
    if subprocess.check_output(["git", "ls-files", "--", "upgrade/alphas"], cwd=ROOT):
        errors.append("private alpha source is tracked")
    if "artifact_index.json" in documents:
        for name, expected in documents["artifact_index.json"]["sha256"].items():
            target = (folder / name).resolve()
            if not target.is_relative_to(folder.resolve()) or not target.is_file() or digest(target) != expected:
                errors.append("public artifact hash mismatch: " + name)
    if errors:
        raise ValueError(errors)
    return {"status": "PASS_Q121_01_BASELINE_SCOPE_ONLY", "manifest_documents": len(documents),
            "source_bindings": len(documents["source_binding_map.json"]["routes"]),
            "requirements_registered": 310, "work_packages_registered": 96,
            "financial_source_unchanged": unchanged,
            "full_requirement_passes_claimed": 0, "new_capabilities_promoted": 0,
            "remote_actions": [], "release_certified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--manifest-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.capture, args.manifest_dir), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
