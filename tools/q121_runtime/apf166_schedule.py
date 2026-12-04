"""Allowlist original native schedules; never expose forward outcomes to policy."""
from __future__ import annotations

import argparse
import hashlib
import json

import pandas as pd

from .fx166_probe import ROOT, save

SOURCES = {
    "TA": ("public-study-ta-mode4-v2", "894ce67d4a523ad7afe0c0df206f24b0555d96f8d18e186879ae66901dde86dc"),
    "CARRY": ("public-study-carry-mode4-v3", "34f833b8efa2ee43c489d5035467d6dc6e4552f8cc5066031031f2d980a6f52a"),
}


def project(payload):
    rows = sorted(payload["rows"], key=lambda r: int(r["fold_id"]))
    if [int(r["fold_id"]) for r in rows] != list(range(28)):
        raise ValueError("expected exactly 28 original native schedule rows")
    selected = []
    for row in rows[:24]:
        policy, clock = row["policies"]["native"], row["decision_clock"]
        params = policy["params"]
        # This is the original common.canonical/digest representation for
        # these JSON built-ins; source snapshot binds params_identity to anchor.
        identity = hashlib.sha256(json.dumps(params, sort_keys=True, separators=(",", ":"),
                                             allow_nan=False).encode()).hexdigest()
        if identity != policy["params_identity"]:
            raise ValueError("native parameter identity mismatch")
        cutoff, sealed, action = (pd.Timestamp(clock[k]) for k in ("cutoff", "sealed", "first_forward_action"))
        if (any(t.tzinfo is None for t in (cutoff, sealed, action))
                or not cutoff <= sealed <= action
                or action != pd.Timestamp(row["forward_start"])
                or action != cutoff + pd.Timedelta(hours=1)
                or cutoff != pd.Timestamp("2022-01-01", tz="UTC") + pd.DateOffset(months=int(row["fold_id"]))):
            raise ValueError("native decision chronology mismatch")
        selected.append({key: row[key] for key in ("fold_id", "task_id", "revision_id", "origin",
            "is_start", "is_end", "forward_start", "forward_end")} | {
                "decision_clock": {key: clock[key] for key in ("clock_mode", "cutoff", "sealed", "first_forward_action")},
                "params": params, "params_identity": identity, "candidate_id": policy["candidate_id"],
                "evaluation_id": policy["evaluation_id"]})
    return selected


def extract(*, clock_successor=False):
    output = ROOT / (".maturin/q121-16-6/attempt-001/packet-b-native-schedules-"
                     + ("02" if clock_successor else "01"))
    output.mkdir(exist_ok=False)
    schedules, witnesses = {}, {}
    for label, (name, expected) in SOURCES.items():
        parent = ROOT / ".maturin/q121-16-3/attempt-001" / name
        source = parent / "decision-report.json"
        if source.stat().st_size > 2 * 1024**2:
            raise ValueError("report exceeds bounded input")
        raw = source.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("original report source changed")
        schedules[label] = project(json.loads(raw)["payload"])
        for row in schedules[label]:
            path = parent / (f"origin-{int(row['fold_id']):02}.json")
            if path.stat().st_size > 64 * 1024:
                raise ValueError("origin metadata exceeds bound")
            raw_origin = path.read_bytes()
            original = json.loads(raw_origin)
            if any(original[key] != row[key] for key in ("task_id", "revision_id", "origin")):
                raise ValueError("native schedule origin/source mismatch")
            witnesses[str(path.relative_to(ROOT))] = hashlib.sha256(raw_origin).hexdigest()
        witnesses[str(source.relative_to(ROOT))] = expected
    result = {"schema": "quantbt.q121166.native_schedule.v1", "status": "RETAINED_PROJECTION_EXTRACTED",
              "rights": "EXPLORATORY_REVIEWED_RETROSPECTIVE_ONLY_NOT_BACKDATABLE",
              "selection": "ORIGINAL_NATIVE_CURRENT_IS_ANCHOR_NOT_APPLIED_META",
              "outcomes_exposed": False, "archive_payloads_decoded": 0, "optimizer_runs": 0,
              "schedule_rows": 48, "source_witnesses": witnesses, "schedules": schedules,
              "full_archive_task_crosscheck": "NOT_PERFORMED_UNVERIFIED_IMPORT_NOT_DEPLOYMENT_AUTHORITY"}
    save(output / "schedules.json", result)
    return {"status": result["status"], "rows": result["schedule_rows"], "output": str(output)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clock-successor", action="store_true")
    print(json.dumps(extract(clock_successor=parser.parse_args().clock_successor), sort_keys=True))
