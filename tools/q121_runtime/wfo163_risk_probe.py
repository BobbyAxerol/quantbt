"""Six fixed public carry controls after risk-source integration; no optimizer."""
from __future__ import annotations

import argparse
from dataclasses import replace
import gc
import hashlib
import json
from time import perf_counter

from examples.q121_public_carry import make_endpoint, make_provider, RECIPE_ID
from examples import q121_public_ta as ta
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.optimization.meta_selection.observer import market_signature
from quantbt.walkforward import WalkForwardEngine
from quantbt.wfo_execution import execute_window
from tools.q121_runtime.wfo163_carry_fill_oracle import audit_actual_carry
from tools.q121_runtime.wfo163_pilot import CONTROLS, LANE
from tools.q121_runtime.wfo163_public_market import prepare
from tools.q121_runtime.wfo163_queue_forecast import encoded_size, work_inventory
from tools.q121_runtime.wfo163_queue_probe import calendar_only_scorer, save


def original_calendar(index):
    # Reuse the already-qualified shared calendar-only planner, not a fake
    # financial scorer that cannot implement undefined-IS trial disposition.
    return WalkForwardEngine(strategy=ta.strategy, config=ta.make_endpoint().config.walkforward_config,
        scorer=calendar_only_scorer).build_folds(index)


def run(output):
    if output.exists() or output.is_symlink() or output.resolve().parent != LANE:
        raise ValueError("new output must be inside the registered lane")
    output.mkdir()
    frame, facts, market = prepare(LANE/"market-pack", LANE/"market-facts-review-v3.json",
        LANE/"market-pack/boundary-20240501-host", start=1577836800000, stop=1714521600000)
    endpoint = make_endpoint(make_provider(facts))
    folds = original_calendar(frame.index)
    previous = json.loads((LANE/"queue-output-forecast-final-v1.json").read_text())["work"]
    if len(folds) != 28 or work_inventory(folds) != previous:
        raise AssertionError("fixed proof cannot change the registered calendar")
    rows = []
    roster = [("first", 0, p, folds[0].train_index, "score") for p in CONTROLS["carry"]]
    roster += [("late", 27, CONTROLS["carry"][0], folds[27].train_index, "score"),
        ("full", -1, CONTROLS["carry"][0], frame.index, "score"),
        ("audit", 0, CONTROLS["carry"][0], folds[0].train_index, "audit")]
    for label, origin, params, index, retention in roster:
        row = dict(label=label, origin=origin, params=params, retention=retention)
        payload = FinancialWfoWindowV1(route="event_driven", index=index,
            provider=endpoint.config.wfo_financial_provider, params=params,
            interval_ns=3_600_000_000_000, source_signature=market_signature(frame, index))
        config = replace(endpoint.config.wfo_execution_config, report_level=retention)
        started = perf_counter()
        result = execute_window(config, frame, payload, symbols=["ETHUSDT"])
        row.update(seconds=perf_counter()-started, status=result.score.status.value,
            fills=result.score.original_fill_count, daily_samples=result.score.sample_count,
            nav=float(result.nav), raw_sharpe=result.score.raw_sharpe,
            path_sha256=hashlib.sha256(result.score.nav.tobytes()).hexdigest(),
            risk_status=result.metadata["risk_execution_status"],
            risk_source=result.metadata["risk_observation_source"],
            sample_payload=encoded_size(result.full_report()))
        # Persist the financial result before an independent checker can fail.
        save(output/f"{len(rows)}-{label}.json", row)
        if retention == "audit":
            oracle = audit_actual_carry(result, payload.prepare(retention).request, facts)
            save(output/"actual-fill-oracle.json", oracle)
            row["oracle"] = oracle
        rows.append(row)
        print(json.dumps(row, sort_keys=True, allow_nan=False), flush=True)
        del result, payload
        gc.collect()
    for key in ("fills", "nav", "path_sha256"):
        if rows[0][key] != rows[-1][key]:
            raise AssertionError("score/audit accounting differs on the same control")
    final = dict(schema="quantbt.q121163.risk_fixed_proof.v1", recipe=RECIPE_ID,
        status="PASS_BOUNDED_NATIVE_PROOF", rows=rows, optimizer_proposals=0,
        market_identity=market.identity, archive_custody_identity=market.custody_identity,
        long_queue_admission="NOT_ADMITTED_OUTPUT_AND_COMMAND_BUDGETS_OPEN",
        economic_superiority="NOT_EVALUATED", publication="NOT_AUTHORIZED")
    save(output/"result.json", final)
    return final


if __name__ == "__main__":
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.output.resolve()), sort_keys=True, allow_nan=False))
