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
