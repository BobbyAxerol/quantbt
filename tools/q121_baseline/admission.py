"""Join actual worker receipts, source and retained artifacts before reporting."""

from __future__ import annotations

import json
from pathlib import Path
import re

from .capture import probe_command, source_inventory
from .catalogue import digest


CASE_IDS = {"ISS68-DAILY", "ISS68-ALIAS", "ISS69-SPOT-DEBT", "ISS70-TRIANGLE",
            "ISS71A-RECEIPT", "ISS71B-JOINT", "ISS72-APF"}
LABELS = ("b0-identity", "b0-identity-repeat", "b1-identity", "b1-identity-repeat",
          "b0-observations", "b1-observations")


def artifact_hashes(root: Path) -> dict:
    folder = root / ".maturin/release120-20261023"
    paths = [folder / "public-core/quantbt_engine-1.2.0-py3-none-any.whl",
             folder / "public-native/quantbt_native-0.4.3-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl"]
    return {path.name: digest(path) for path in paths}


def without_peak(value: dict) -> dict:
    return {key: item for key, item in value.items() if key != "peak_rss_bytes"}


def financial_rows(value: dict) -> list:
    return [{key: item for key, item in row.items() if key != "elapsed_seconds"} for row in value["results"]]


def admit_capture(root: Path, capture: dict, receipts: dict) -> dict:
    def require(condition, reason):
        if not condition:
            raise ValueError("capture admission: " + reason)
    require(capture.get("schema") == "quantbt.q121.baseline_capture.v1", "unknown schema")
    require(capture.get("status") == "BASELINE_CAPTURED_NO_CAPABILITY_PROMOTION", "unsuccessful capture")
    require(capture.get("fresh_process_identity_repeated") is True, "missing repeated fresh identities")
    require(capture.get("b0_b1_observations_equal") is True, "false B0/B1 equality")
    require(bool(re.fullmatch(r"[a-f0-9]{40}", capture.get("source_commit", ""))), "missing source commit")
    require(capture.get("protected_runtime_source") == source_inventory(root), "runtime source changed since capture")
    require(set(receipts) == set(LABELS), "incomplete/extra worker receipt roster")
    payloads = {}
    for label in LABELS:
        receipt = receipts[label]
        require(receipt.get("label") == label and receipt.get("exit_code") == 0, "failed/mislabeled worker")
        require(receipt.get("script_unchanged") is True, "producer changed during worker")
        script = "identity_probe.py" if "identity" in label else "repros.py"
        require(receipt.get("script_sha256") == digest(root / "tools/q121_baseline" / script), "producer script changed since capture")
        require(receipt.get("cwd") == "/tmp", "worker did not run outside checkout")
        expected_role = "NONE_INSTALLED_B0" if label.startswith("b0-") else "EXPLICIT_B1_ONLY"
        require(receipt.get("source_path_injection") == expected_role, "wrong source/import role")
        command = receipt.get("command", [])
        require(bool(command), "missing worker command")
        expected_command = probe_command(command[0], root, script[:-3], checkout=label.startswith("b1-"), identity="identity" in label)
        require(command == expected_command, "wrong isolated producer command")
        try:
            payloads[label] = json.loads(receipt["stdout"])
        except (KeyError, ValueError) as error:
            raise ValueError("capture admission: malformed worker output") from error
    for prefix in ("b0", "b1"):
        identity = without_peak(payloads[prefix + "-identity"])
        require(identity == without_peak(payloads[prefix + "-identity-repeat"]), "fresh identity mismatch")
        require(identity == capture.get(prefix), "summary differs from actual identity receipt")
        require(identity.get("imported_core_version") == "1.2.0", "wrong baseline core")
        native = identity.get("native", {})
        require(all(native.get(key) is True for key in ("available", "compatible", "executable")), "native unavailable or incompatible")
        require(native.get("version") == "0.4.3" and bool(native.get("binary_sha256")), "wrong/missing native identity")
    b0 = capture["b0"]
    require(b0.get("distributions", {}).get("quantbt-engine", {}).get("editable") is False, "editable installed baseline")
    origin = Path(b0.get("modules", {}).get("quantbt", "/not-an-import"))
    require(origin.is_relative_to(Path(b0["prefix"])) and not origin.is_relative_to(root), "B0 imports checkout or outside prefix")
    require(Path(capture["b1"]["modules"]["quantbt"]).is_relative_to(root / "src/quantbt"), "B1 does not import explicit checkout")
    observed0, observed1 = payloads["b0-observations"], payloads["b1-observations"]
    for value in (observed0, observed1):
        rows = value.get("results", [])
        require(len(rows) == 7 and {row.get("id") for row in rows} == CASE_IDS, "missing/duplicate issue observations")
        require(all(row.get("actual") and row.get("expected") for row in rows), "empty observation")
    require(financial_rows(observed0) == financial_rows(observed1), "actual B0/B1 observation mismatch")
    require(observed1 == capture.get("observations"), "summary differs from worker observations")
    expected_artifacts = artifact_hashes(root)
    artifacts = capture.get("artifacts", [])
    require(len(artifacts) == 2 and {row.get("filename") for row in artifacts} == set(expected_artifacts), "missing/duplicate exact artifacts")
    for row in artifacts:
        require(row.get("sha256") == expected_artifacts[row["filename"]], "retained artifact hash mismatch")
        require(row.get("status") == "LOCAL_RETAINED_ARTIFACT_MATCH" and row.get("installed_members_checked", 0) > 0,
                "artifact not matched or empty inventory")
        require(row.get("installed_mismatches") == [] and row.get("source_differences") == [], "artifact/source mismatch")
    return {"status": "PASS_CAPTURE_PROVENANCE_ONLY", "worker_receipts": 6, "issue_observations_per_baseline": 7,
            "actuals_joined_to_source_and_producer_hashes": True, "release_or_financial_capability_certified": False}


def load_receipts(folder: Path) -> dict:
    return {label: json.loads((folder / f"{label}-command.json").read_text()) for label in LABELS}
