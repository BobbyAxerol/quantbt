"""Transcode already-certified storage bytes; no regenerated trials or finance."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from time import perf_counter

from tools.q121_runtime.qualify import retained_bytes
from tools.q121_runtime.wfo163_pilot import LANE
from tools.q121_runtime.wfo163_queue_probe import save
from tools.q121_runtime.wfo163_study_archive import StudyEvidenceArchive


def run(output):
    if output.exists() or output.is_symlink() or output.resolve().parent != LANE:
        raise ValueError("new output must stay in the registered lane")
    output.mkdir()
    evidence = LANE/"study-admission-output-v2/result.json"
    receipt = json.loads((LANE/"study-admission-output-02/receipt.json").read_text())
    if receipt["status"] != "PASS" or not receipt["source_unchanged"]:
        raise ValueError("original storage fixture has no passing source-bound receipt")
    source = json.loads(evidence.read_text())
    cases, started = {}, perf_counter()
    for name, original in source["synthetic_fixture_cases"].items():
        store = StudyEvidenceArchive(LANE/f"scratch/pytest/study-output-xz-{name}-v1",
            maximum_bytes=64*1024**2, codec="xz")
        for key, entry in original["chunks"].items():
            path = LANE/"scratch/pytest/study-output-fixtures-v1"/name/entry["file"]
            packed = path.read_bytes()
            if hashlib.sha256(packed).hexdigest() != entry["gzip_sha256"]:
                raise ValueError("original compressed fixture bytes differ")
            raw = gzip.decompress(packed)
            if hashlib.sha256(raw).hexdigest() != entry["sha256"] or len(raw) != entry["raw_bytes"]:
                raise ValueError("original canonical fixture bytes differ")
            new = store.append_encoded(raw, key=key, table=entry["table"],
                rows=entry["rows"], logical_digest=entry["logical_digest"])
            if new["sha256"] != entry["sha256"]:
                raise ValueError("lossless codec changed logical source bytes")
        cases[name] = store.manifest()
        if cases[name]["row_count"] != 7680:
            raise AssertionError("storage codec omitted attempts")
        print(json.dumps(dict(case=name, allocated_bytes=store.allocated_bytes)), flush=True)
    measured = max(case["allocated_bytes"] for case in cases.values())
    existing, reserve = retained_bytes(LANE), 32*1024**2
    final = dict(schema="quantbt.q121163.output_codec_admission.v1",
        status="PASS_EXACT_XZ_BYTES_NOT_A_FINANCIAL_STUDY", optimizer_proposals=0,
        source_result_sha256=hashlib.sha256(evidence.read_bytes()).hexdigest(), cases=cases,
        seconds=perf_counter()-started, existing_retained_bytes=existing,
        measured_attempt_storage_bytes=measured, planning_headroom=2,
        declared_unmeasured_history_audit_log_reserve_bytes=reserve,
        planned_total_retained_bytes=existing+2*measured+reserve,
        approved_retained_cap_bytes=128*1024**2,
        fits_approved_cap=existing+2*measured+reserve <= 128*1024**2,
        claim="LOSSLESS_STORAGE_FIXTURES_NOT_A_WORST_CASE_PROOF_REAL_GUARDS_REQUIRED")
    save(output/"result.json", final)
    print(json.dumps({k:v for k,v in final.items() if k != "cases"}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output.resolve())
