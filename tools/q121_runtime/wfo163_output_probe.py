"""Full-budget synthetic storage fixtures, explicitly not financial study evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from quantbt.core.research_audit import ColumnarResearchTableV1
from tools.q121_runtime.qualify import retained_bytes
from tools.q121_runtime.wfo163_pilot import LANE
from tools.q121_runtime.wfo163_queue_probe import save
from tools.q121_runtime.wfo163_study_archive import StudyEvidenceArchive


def identity(*parts):
    return hashlib.sha256("storage-fixture/".join(map(str, parts)).encode()).hexdigest()


def records(recipe, fold, count, *, undefined):
    days = 1582 if fold == 28 else 730
    start = pd.Timestamp("2020-01-01T00:00Z")+pd.Timedelta(days=30*fold)
    # Deliberately typed fixture values, not observations from the real market.
    end = start.value+np.arange(1, days+1, dtype=np.int64)*86_400_000_000_000
    flat = np.full(days, 20000., dtype=np.float64)
    for trial in range(count):
        params = ({"funding_lookback":3*(1+trial % 20), "entry_bps":.1*(trial % 21)}
                  if recipe == "carry" else {"channel":24+12*(trial % 19), "stop_atr":1+.25*(trial % 13)})
        detail = None
        if undefined:
            detail = dict(schema="financial-undefined-fixture", status="ZERO_VARIANCE",
                reason="EXPLICIT_SYNTHETIC_STORAGE_CONTROL_NOT_FINANCIAL_OUTCOME",
                metric_id=identity("metric"), score_identity=identity(recipe, fold, trial, "score"),
                source_identity=identity(recipe, fold, trial, "source"), fold_id=fold,
                opening_at_ns=start.value, opening_nav=20000., sample_count=days,
                end_times_ns=end.tolist(), nav=flat.tolist(), unit_nav=flat.tolist(),
                returns=np.zeros(days).tolist(), valid=np.ones(days, dtype=bool).tolist(),
                sample_status=["VALID"]*days, sample_reasons=[None]*days)
        yield dict(trial_id=trial, fold_id=fold, params=params,
            objective=-float("inf") if undefined else 1.+trial/137.,
            mean_is_sharpe=float("nan") if undefined else 1.+trial/137.,
            mean_oos_sharpe=float("nan"), mean_decay=float("nan"), std_decay=float("nan"),
            pruned=undefined, status="PRUNED" if undefined else "COMPLETE",
            selected=False, candidate_identity=identity(recipe, fold, trial, "candidate"),
            input_identity=identity(recipe, fold, "market"),
            fold_metrics=[] if undefined else [dict(fold_id=fold, is_sharpe=1.+trial/137.,
                annualized_volatility=.08+trial/10000., daily_count=days,
                original_fill_count=trial+1, max_drawdown=.02, financial_score_id=identity(recipe,fold,trial))],
            selection_metadata=dict(stage="synthetic-storage-control",
                financial_undefined_measurement=detail))


def run(output, *, resume_storage_fixtures=False):
    if output.exists() or output.is_symlink() or output.resolve().parent != LANE:
        raise ValueError("new output must stay in the registered lane")
    output.mkdir()
    scratch = LANE/"scratch/pytest/study-output-fixtures-v1"
    if resume_storage_fixtures:
        prior = json.loads((LANE/"study-admission-output-01/receipt.json").read_text())
        if prior["status"] != "FAIL_RETAINED" or not prior["source_unchanged"]:
            raise ValueError("storage continuation requires its unchanged-source failure receipt")
    else:
        scratch.mkdir(parents=True, exist_ok=False)
    started, cases = perf_counter(), {}
    for undefined in (False, True):
        name = "all_undefined" if undefined else "all_complete"
        store = (StudyEvidenceArchive.inspect_existing(scratch/name, maximum_bytes=128*1024**2)
                 if resume_storage_fixtures else
                 StudyEvidenceArchive(scratch/name, maximum_bytes=128*1024**2))
        for recipe in ("ta", "carry"):
            for fold in range(29):
                rows = list(records(recipe, fold, 256 if fold == 28 else 128, undefined=undefined))
                chunk = ColumnarResearchTableV1.from_records(table_name="attempts",
                    chunk_id=f"{recipe}:{fold:02d}", records=rows)
                record = store.append(chunk)
                if record["rows"] != len(rows):
                    raise AssertionError("a proposal disposition was lost")
        cases[name] = store.manifest()
        print(json.dumps(dict(case=name, attempts=cases[name]["row_count"],
            allocated_bytes=cases[name]["allocated_bytes"])), flush=True)
    existing = retained_bytes(LANE)
    measured = max(v["allocated_bytes"] for v in cases.values())
    # A declared planning allowance, NOT a measured history/audit/log bound.
    reserve = 32*1024**2
    result = dict(schema="quantbt.q121163.output_admission.v1",
        status="PASS_LOSSLESS_SYNTHETIC_FULL_BUDGET_STORAGE_ONLY", optimizer_proposals=0,
        measured_fixture_attempts_per_case=7680, synthetic_fixture_cases=cases,
        seconds=perf_counter()-started, existing_retained_bytes=existing,
        measured_attempt_storage_bytes=measured, attempt_planning_headroom=2,
        declared_unmeasured_history_audit_log_reserve_bytes=reserve,
        planned_total_retained_bytes=existing+2*measured+reserve,
        current_retained_cap_bytes=64*1024**2,
        admission="OWNER_REVIEW_AND_RUNTIME_AMENDMENT_REQUIRED",
        limitations=["NOT_REAL_TRIAL_RESULTS", "NOT_A_WORST_CASE_SIZE_PROOF",
            "NO_MODEL_OR_ACCOUNT_CHECKPOINT_RECOVERY", "ACTUAL_OUTPUT_GUARDS_STILL_REQUIRED"],
        cleanup="EXACT_REGISTERED_SCRATCH_AFTER_HASHED_MEASUREMENT_RECEIPT")
    save(output/"result.json", result)
    print(json.dumps({k:v for k,v in result.items() if k != "synthetic_fixture_cases"},
        sort_keys=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--resume-storage-fixtures", action="store_true")
    args = parser.parse_args()
    run(args.output.resolve(), resume_storage_fixtures=args.resume_storage_fixtures)
