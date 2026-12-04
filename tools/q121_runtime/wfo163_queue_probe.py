"""Bounded deterministic queue admission controls; zero optimizer proposals."""
from __future__ import annotations

import argparse
from dataclasses import replace
import gc
import hashlib
import json
from pathlib import Path
import resource
from time import perf_counter

import numpy as np

from examples import q121_public_ta as ta
from examples.q121_public_carry import make_endpoint, make_provider
from quantbt.backends.financial_wfo_scorer import FinancialWfoMeasurementError
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.metrics.financial_wfo import financial_wfo_request_identity
from quantbt.optimization.meta_selection.observer import market_signature
from quantbt.walkforward import WalkForwardEngine
from quantbt.wfo_execution import execute_window
from tools.q121_runtime.wfo163_account_bridge import audit_bridge
from tools.q121_runtime.wfo163_carry_admission import exit_controls
from tools.q121_runtime.wfo163_pilot import CONTROLS, LANE
from tools.q121_runtime.wfo163_public_market import prepare
from tools.q121_runtime.wfo163_queue_forecast import encoded_size, runtime_forecast, work_inventory

HOUR = 3_600_000_000_000


def calendar_only_scorer(**_kwargs):
    raise AssertionError("calendar admission must not invoke a financial scorer")


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def run(output):
    if output.exists() or output.is_symlink() or output.resolve().parent != LANE:
        raise ValueError("new admission output must be directly inside the registered lane")
    output.mkdir()
    frame, facts, market = prepare(LANE/"market-pack", LANE/"market-facts-review-v3.json",
        LANE/"market-pack/boundary-20240501-host", start=1577836800000, stop=1714521600000)
    endpoints = {"ta": ta.make_endpoint(), "carry": make_endpoint(make_provider(facts))}
    cfg = endpoints["ta"].config.walkforward_config
    folds = WalkForwardEngine(strategy=ta.strategy, config=cfg,
        scorer=calendar_only_scorer).build_folds(frame.index)
    if len(folds) != 28:
        raise AssertionError("admission must not change the registered 28-fold calendar")
    work = work_inventory(folds)
    save(output/"work.json", work)
    policy = exit_controls()
    save(output/"policy-exit-controls.json", policy)
    print(json.dumps(dict(stage="WORK_AND_POLICY", proposal_slots=work["proposal_slots_total"],
        policy=policy["status"])), flush=True)

    def window(recipe, index, params):
        if recipe == "ta":
            return ta.strategy(frame, params, index, index, None)
        return FinancialWfoWindowV1(route="event_driven", index=index,
            provider=endpoints[recipe].config.wfo_financial_provider, params=params,
            interval_ns=HOUR, source_signature=market_signature(frame, index))

    preflight, cells, storage = [], [], []
    for recipe in endpoints:
        for fold in folds:
            for scope, index in (("is", fold.train_index), ("forward", fold.test_index)):
                row = dict(recipe=recipe, fold_id=fold.fold_id, scope=scope)
                try:
                    payload = window(recipe, index, CONTROLS[recipe][0])
                    if recipe == "carry":
                        request = payload.prepare("score").request
                        row.update(request_identity=financial_wfo_request_identity(request),
                            carry_events=len(request.carry_bundle.events),
                            opportunities=len(request.order_bundle.opportunities),
                            decisions=len(request.order_bundle.decision_times))
                        del request
                    row["status"] = "PREPARATION_PASS_NOT_EXECUTION"
                    del payload
                except (ValueError, NotImplementedError) as error:
                    row.update(status="BLOCKED", reason=str(error), error_type=type(error).__name__)
                preflight.append(row)
    save(output/"window-preflight.json", preflight)
    print(json.dumps(dict(stage="CALENDARS_PREPARED", windows=len(preflight),
        blocked=sum(row["status"] == "BLOCKED" for row in preflight))), flush=True)

    def measure(recipe, scope, origin, params, index, *, audit=False):
        label = f"{recipe}-{scope}-{origin}-{'audit' if audit else 'minimal'}-{len(cells)}"
        row = dict(recipe=recipe, scope=scope, origin=origin, params=params, executed=False,
            retention="audit" if audit else ("score" if recipe == "carry" else "minimal"))
        config = replace(endpoints[recipe].config.wfo_execution_config, report_level=row["retention"])
        started = perf_counter()
        try:
            payload = window(recipe, index, params)
            result = execute_window(config, frame, payload, symbols=["ETHUSDT"])
            row.update(seconds=perf_counter()-started, executed=True)
            if recipe == "carry":
                score = result.score
                row.update(status=score.status.value, reason=score.reason,
                    nav=None if result.nav is None else float(result.nav),
                    fills=score.original_fill_count, daily_samples=score.sample_count,
                    original_observation_bytes=sum(a.nbytes for a in result.observation_history.buffers.values()),
                    score_daily_bytes=sum(a.nbytes for a in (score.end_times_ns, score.nav,
                        score.unit_nav, score.returns, score.valid)),
                    path_sha256=hashlib.sha256(score.nav.tobytes()).hexdigest())
                if score.status.value in {"ZERO_VARIANCE", "INSUFFICIENT"}:
                    detail = FinancialWfoMeasurementError(score,
                        context="anti-leakage in-sample search", fold_id=origin).undefined_is_metadata()
                    if detail is None:
                        raise AssertionError("undefined outcome has no exact original evidence")
                    storage.append(dict(recipe=recipe, population="undefined_trial", **encoded_size(detail)))
                else:
                    detail = result.full_report()
                    storage.append(dict(recipe=recipe, population="valid_trial_summary", **encoded_size(detail)))
                if audit:
                    row["independent_accounting"] = audit_bridge(result, payload.prepare("audit").request, facts)
            else:
                row.update(status="COMPLETE", fills=int(result.metadata["fill_count"]),
                    nav=float(result.equity.iloc[-1]),
                    path_sha256=hashlib.sha256(result.equity.to_numpy().tobytes()).hexdigest(),
                    daily_samples=None, original_observation_bytes=None)
                # Storage forecast only: mandatory trial/lineage fields are budgeted
                # separately; no engine metric is changed by this representation.
                detail = dict(params=params, path_sha256=row["path_sha256"],
                    fills=row["fills"], final_equity=row["nav"])
                storage.append(dict(recipe=recipe, population="valid_trial_summary", **encoded_size(detail)))
            row["process_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        except (ValueError, NotImplementedError) as error:
            row.update(seconds=perf_counter()-started, status="BLOCKED", reason=str(error),
                error_type=type(error).__name__)
        save(output/f"{label}.json", row)
        print(json.dumps(row, sort_keys=True), flush=True)
        cells.append(row)
        gc.collect()

    for recipe in endpoints:
        # Reuse completed first-fold timings; never rerun its optimizer/pilot.
        if recipe == "ta":
            old = json.loads((LANE/"public-ta-pilot-v3/pilot.json").read_text())
            for control in old["controls"]:
                if control.get("status") == "INVALID_NONPOSITIVE_IS_INTENT":
                    continue
                cells.append(dict(recipe=recipe, scope="is", origin=0, params=control["params"],
                    executed=True, seconds=control["prepare_execute_reduce_seconds"],
                    status=control["status"], historical_receipt_reuse=True))
        else:
            for params in CONTROLS[recipe]:
                measure(recipe, "is", 0, params, folds[0].train_index)
        for origin in (13, 27):
            for params in CONTROLS[recipe]:
                measure(recipe, "is", origin, params, folds[origin].train_index)
        for origin in (0, 13, 27):
            measure(recipe, "forward", origin, CONTROLS[recipe][0], folds[origin].test_index)
        measure(recipe, "mode5", -1, CONTROLS[recipe][0], frame.index)
    measure("carry", "audit", 0, CONTROLS["carry"][0], folds[0].train_index, audit=True)
    save(output/"storage-unit-samples.json", storage)
    try:
        forecast = runtime_forecast(work, cells)
    except ValueError as error:
        forecast = dict(status="INCOMPLETE_MEASURED_CELLS", reason=str(error))
    blocked = [row for row in preflight+cells if row.get("status") == "BLOCKED"]
    result = dict(schema="quantbt.q121163.queue_admission.v1", status="NOT_ADMITTED",
        reasons=([policy["status"]] if policy["status"] != "CONTROL_PASS" else [])
            +["P_CARRY_STATIC_INITIAL_RISK_FRAME_NOT_QUALIFIED_FOR_LONG_ECONOMICS",
              "LONG_COMMAND_TIMEOUT_AND_STORAGE_POLICY_REVIEW_REQUIRED"],
        work=work, runtime=forecast, measured_cells=cells, source_preflight_blockers=blocked,
        market_identity=market.identity, archive_custody_identity=market.custody_identity,
        actual_optimizer_proposals=0, future_subphase="NOT_AUTHORIZED", publication="NOT_AUTHORIZED")
    save(output/"forecast.json", result)
    print(json.dumps(dict(stage="FORECAST_RETAINED", status=result["status"],
        blockers=len(blocked), optimizer_proposals=0)), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)


if __name__ == "__main__":
    main()
