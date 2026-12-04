"""Corrected-recipe forward timings and compact output admission, no optimizer."""
from __future__ import annotations

import argparse
from dataclasses import replace
import gc
import hashlib
import json
from pathlib import Path
from time import perf_counter

from examples.q121_public_carry import make_endpoint, make_provider, RECIPE_ID
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.optimization.meta_selection.observer import market_signature
from quantbt.wfo_execution import execute_window
from tools.q121_runtime.wfo163_pilot import CONTROLS, LANE
from tools.q121_runtime.wfo163_public_market import prepare
from tools.q121_runtime.wfo163_queue_forecast import runtime_forecast
from tools.q121_runtime.wfo163_queue_probe import save
from tools.q121_runtime.wfo163_risk_probe import original_calendar


def run(output):
    if output.exists() or output.is_symlink() or output.resolve().parent != LANE:
        raise ValueError("new admission output must stay in the registered lane")
    output.mkdir()
    frame, facts, market = prepare(LANE/"market-pack", LANE/"market-facts-review-v3.json",
        LANE/"market-pack/boundary-20240501-host", start=1577836800000, stop=1714521600000)
    endpoint = make_endpoint(make_provider(facts))
    folds = original_calendar(frame.index)
    previous = json.loads((LANE/"queue-output-forecast-final-v1.json").read_text())
    fixed = json.loads((LANE/"risk-observations-fixed-v2/result.json").read_text())
    if fixed["recipe"] != RECIPE_ID or fixed["market_identity"] != market.identity:
        raise ValueError("fixed controls are not the current recipe/market")
    cells = [r for r in previous["measured_cells"] if r["recipe"] == "ta"]
    for row in fixed["rows"]:
        if row["label"] == "audit":
            continue
        cells.append(dict(recipe="carry", scope="mode5" if row["label"] == "full" else "is",
            seconds=row["seconds"], executed=True, reused_exact_current_recipe=True))
    rows = []
    for origin in (0, 13, 27):
        index = folds[origin].test_index
        payload = FinancialWfoWindowV1(route="event_driven", index=index,
            provider=endpoint.config.wfo_financial_provider, params=CONTROLS["carry"][0],
            interval_ns=3_600_000_000_000, source_signature=market_signature(frame, index))
        started = perf_counter()
        result = execute_window(replace(endpoint.config.wfo_execution_config, report_level="score"),
            frame, payload, symbols=["ETHUSDT"])
        row = dict(recipe="carry", scope="forward", origin=origin, executed=True,
            seconds=perf_counter()-started, status=result.score.status.value,
            fills=result.score.original_fill_count, daily_samples=result.score.sample_count,
            nav=float(result.nav), raw_sharpe=result.score.raw_sharpe,
            path_sha256=hashlib.sha256(result.score.nav.tobytes()).hexdigest())
        save(output/f"forward-{origin}.json", row)
        rows.append(row)
        print(json.dumps(row, sort_keys=True, allow_nan=False), flush=True)
        del result, payload
        gc.collect()
    cells += rows
    forecast = runtime_forecast(previous["work"], cells)
    final = dict(schema="quantbt.q121163.corrected_runtime_admission.v1", recipe=RECIPE_ID,
        market_identity=market.identity, runtime=forecast, new_forward_controls=rows,
        optimizer_proposals=0, authorization="BOUNDED_ADMISSION_ONLY",
        long_queue_admission="PENDING_OUTPUT_AND_OWNER_TIMEOUT_AMENDMENT")
    save(output/"result.json", final)
    print(json.dumps(final, sort_keys=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output.resolve())
