"""Pure work/storage forecasts; no optimizer, financial execution or admission waiver."""
from __future__ import annotations

import gzip
import hashlib
import json
from math import isfinite


def encoded_size(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    packed = gzip.compress(raw, mtime=0)
    if gzip.decompress(packed) != raw:
        raise AssertionError("lossless evidence roundtrip failed")
    return {"json_bytes": len(raw), "gzip_bytes": len(packed),
            "sha256": hashlib.sha256(raw).hexdigest()}


def work_inventory(folds, *, attempts=128, mode5_attempts=256):
    if not folds or attempts != 128 or mode5_attempts != 256:
        raise ValueError("forecast must preserve the approved work budget")
    rows = []
    for i, fold in enumerate(folds):
        train_days = (fold.train_index[-1].value-fold.train_index[0].value)//86_400_000_000_000+1
        if train_days != 730:
            raise ValueError("forecast cannot shorten the approved IS")
        matured = sum(old.test_index[-1].value+1_000_000_000 < fold.train_index[-1].value
                      for old in folds[:i])
        rows.append({"fold_id": int(fold.fold_id), "train_start": fold.train_index[0].isoformat(),
            "cutoff": fold.train_index[-1].isoformat(), "first_action": fold.test_index[0].isoformat(),
            "forward_close": fold.test_index[-1].isoformat(), "train_days": int(train_days),
            "forward_days": int(len(fold.test_index)//24),
            "calendar_matured_upper_bound": matured,
            "calendar_fit_possible_not_label_support": matured >= 12})
    n = len(rows)
    # The current panel is cap16 plus required winners, never a reduced quota.
    # Two extra union entries is a conservative bound, not a changed panel policy.
    per_recipe = dict(proposal_slots=n*attempts, physical_is_upper_bound=n*attempts,
        logical_is_and_full_shard=n*attempts*2, medoid_auxiliary_is=0,
        selected_forward=n, observer_forward_upper_bound=n*18,
        continuous_accounts_and_audit_replays=4,
        mode5_proposal_slots=mode5_attempts, mode5_final_and_audit=2)
    per_recipe["physical_account_upper_bound"] = sum(per_recipe[k] for k in (
        "physical_is_upper_bound", "selected_forward", "observer_forward_upper_bound",
        "continuous_accounts_and_audit_replays", "mode5_proposal_slots", "mode5_final_and_audit"))
    possible = [r for r in rows if r["calendar_fit_possible_not_label_support"]]
    return dict(folds=rows, recipes=2, per_recipe=per_recipe,
        proposal_slots_total=2*(per_recipe["proposal_slots"]+mode5_attempts),
        physical_account_upper_bound_total=2*per_recipe["physical_account_upper_bound"],
        calendar_fit_origins_upper_bound=len(possible),
        support_claim="CALENDAR_ONLY_NOT_VALID_LABELS_OR_MATURE_FIT",
        observer_elapsed_seconds_not_in_calendar_bound=True,
        retention="ALL_ATTEMPT_DISPOSITIONS_AND_UNCHANGED_PANEL_UNION",
        exact_full_wfo_resume="NOT_CERTIFIED")


def runtime_forecast(work, cells):
    estimates = {}
    for recipe in ("ta", "carry"):
        def times(scope):
            result = [r["seconds"] for r in cells if r["recipe"] == recipe
                      and r["scope"] == scope and r["executed"]]
            if not result or any(not isfinite(v) or v <= 0 for v in result):
                raise ValueError(f"missing measured runtime cell: {recipe}/{scope}")
            return min(result), max(result)
        is_time, fwd_time, full_time = times("is"), times("forward"), times("mode5")
        count = work["per_recipe"]
        low = count["physical_is_upper_bound"]*is_time[0]
        high = count["physical_is_upper_bound"]*is_time[1]
        fwd_count = count["selected_forward"]+count["observer_forward_upper_bound"]
        low += fwd_count*fwd_time[0]
        high += fwd_count*fwd_time[1]
        # Full-development controls also conservatively price final deployment;
        # this is an estimate, not a proof of worst-case policy-switch churn.
        full_count = count["mode5_proposal_slots"]+count["mode5_final_and_audit"]+4
        low += full_count*full_time[0]
        high += full_count*full_time[1]
        estimates[recipe] = dict(measured_account_seconds=[low, high],
            operational_headroom_factor=1.5, planning_seconds=1.5*high,
            estimated_mode4_fold_seconds=128*is_time[1]+19*fwd_time[1],
            calibration_scalar_and_model_seconds="NOT_MEASURED_IN_THIS_FIXED_CONTROL",
            tail_or_worst_case_guarantee=False)
    return dict(recipes=estimates,
        serial_planning_seconds=sum(v["planning_seconds"] for v in estimates.values()),
        interpretation="CONDITIONAL_FIXED_CONTROL_EXTRAPOLATION_NOT_ETA_OR_CI",
        excludes="new mutation matrices, failed-command retries, source qualification and cleanup")


def storage_forecast(work, cells, samples, *, existing_bytes):
    measured = [c for c in cells if c["executed"] and not c.get("historical_receipt_reuse")]
    if len(measured) != len(samples):
        raise ValueError("storage unit sample lineage is incomplete")
    rows = []
    for recipe in ("ta", "carry"):
        for scope in ("is", "mode5"):
            units = [s for c, s in zip(measured, samples, strict=True)
                     if c["recipe"] == recipe and c["scope"] == scope]
            if not units:
                raise ValueError("storage forecast cannot invent missing measurements")
            attempts = work["per_recipe"]["proposal_slots" if scope == "is" else "mode5_proposal_slots"]
            raw, packed = max(s["json_bytes"] for s in units), max(s["gzip_bytes"] for s in units)
            # Explicit planning reserve, NOT measured trial-table or writer size.
            overhead = 8192
            rows.append(dict(recipe=recipe, scope=scope, attempts=attempts,
                largest_measured_payload_json_bytes=raw,
                largest_measured_payload_gzip_bytes=packed,
                lineage_reserve_bytes_per_attempt=overhead,
                planned_json_bytes=attempts*(raw+overhead),
                planned_lossless_bytes=attempts*(packed+overhead)))
    packed = sum(row["planned_lossless_bytes"] for row in rows)
    return dict(rows=rows, existing_retained_bytes=existing_bytes,
        planned_attempt_json_bytes=sum(row["planned_json_bytes"] for row in rows),
        planned_attempt_lossless_bytes=packed,
        existing_plus_planned_attempt_bytes=existing_bytes+packed,
        current_retained_limit_bytes=64*1024**2,
        fits_even_before_remaining_outputs=existing_bytes+packed <= 64*1024**2,
        excluded_not_zero="final audit buffers, history/model exports, logs and qualification receipts",
        interpretation="MEASURED_PAYLOAD_PLUS_DECLARED_RESERVE_NOT_COMPLETE_WRITER_CERTIFICATE",
        strategy="common history checkpoints once; snapshots reference IDs; lossless daily evidence; canonical arrays once",
        admission="NOT_ADMITTED_NO_OUTPUT_DROPPED_OR_LIMIT_RAISED")
