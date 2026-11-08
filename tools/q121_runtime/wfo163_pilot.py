"""Fixed registered candidates only; no search, admission waiver or speedup claim."""
import argparse
import gc
import hashlib
import json
import math
from pathlib import Path
import resource
from time import perf_counter

import numpy as np
import pandas as pd

from examples import q121_public_ta as ta
from examples.q121_public_carry import make_provider
from quantbt import QuantBTEndpoint
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.optimization.meta_selection.observer import market_signature
from quantbt.wfo_execution import execute_window
from quantbt.core.wfo_failures import NonPositiveExecutionPrice
from tools.q121_runtime.wfo163_public_market import prepare

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-16-3/attempt-001"
CONTROLS = {
    "ta":({"channel_bars":24,"stop_atr_mult":1.},
        {"channel_bars":132,"stop_atr_mult":2.5},{"channel_bars":240,"stop_atr_mult":4.}),
    "carry":({"funding_lookback":3,"entry_bps":0.},
        {"funding_lookback":30,"entry_bps":1.},{"funding_lookback":60,"entry_bps":2.}),
}


def _finite(value):
    return None if value is None or not math.isfinite(float(value)) else float(value)


def _hash(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def run(kind,output):
    output = Path(output).absolute()
    if output.exists() or output.is_symlink() or not output.resolve().is_relative_to(LANE.resolve()):
        raise ValueError("new pilot output must be inside the registered retained lane")
    output.mkdir(parents=True,exist_ok=False)
    started = perf_counter()
    frame,facts,market = prepare(LANE/"market-pack",LANE/"market-facts-review-v3.json",
        LANE/"market-pack/boundary-20240501-host",start=1577836800000,stop=1714521600000)
    prep_seconds = perf_counter()-started
    print(json.dumps(dict(stage="PREPARATION_COMPLETED",seconds=prep_seconds)),flush=True)
    opening,closing = pd.Timestamp("2020-01-02T00:00Z"),pd.Timestamp("2022-01-01T00:00Z")
    index = frame.index[(frame.index > opening) & (frame.index <= closing)]
    if len(index) != 730*24:
        raise ValueError("pilot cannot shorten the approved730D IS")
    owner = make_provider(facts) if kind == "carry" else None
    report = dict(schema="quantbt.q121163.public_fixed_pilot.v1",status="INCOMPLETE",
        kind=kind,opening_at_ns=opening.value,closing_at_ns=closing.value,days=730,
        normalized_market_identity=market.identity,archive_custody_identity=market.custody_identity,
        preparation_seconds=prep_seconds,optimizer_proposals=0,controls=[],
        long_study_admission="NOT_IMPLIED_BY_FIXED_CONTROL",publication="NOT_AUTHORIZED")
    for i,params in enumerate(CONTROLS[kind]):
        case_start = perf_counter()
        if kind == "ta":
            config = ta.make_endpoint().config.wfo_execution_config
            try:
                window = ta.strategy(frame,params,index,index,None)
            except NonPositiveExecutionPrice as error:
                row = dict(control=i,params=params,status="INVALID_NONPOSITIVE_IS_INTENT",
                    failure=error.metadata(),prepare_execute_reduce_seconds=perf_counter()-case_start,
                    financial_executions=0)
                report["controls"].append(row)
                with (output/f"control-{i}.json").open("x") as stream:
                    json.dump(row,stream,sort_keys=True,indent=2,allow_nan=False)
                    stream.write("\n")
                print(json.dumps(row,sort_keys=True),flush=True)
                continue
            result = execute_window(config,frame,window,symbols=["ETHUSDT"])
            path = result.equity.to_numpy(dtype=float)
            summary = result.full_report()
            detail = dict(metric_contract="LEGACY_INTRABAR_ORIGINAL_RESULT",
                status="COMPLETE",nav=float(path[-1]),raw_sharpe=_finite(summary["sharpe"]),
                fill_count=int(result.metadata["fill_count"]),path_sha256=_hash(path),
                fees=float(result.fees.sum()),funding=float(result.funding.sum()))
        else:
            config = QuantBTEndpoint.event_driven(input_mode="strategy",backend="rust",profile="optimize",
                accounting_backend="native_currency_v1").config
            window = FinancialWfoWindowV1(route="event_driven",index=index,provider=owner,params=params,
                source_signature=market_signature(frame,index),interval_ns=3_600_000_000_000)
            print(json.dumps(dict(stage="CARRY_EXECUTION_START",control=i,params=params)),flush=True)
            result = execute_window(config,frame,window)
            score = result.score
            detail = dict(metric_contract=score.metric_identity,status=score.status.value,
                reason=score.reason,nav=_finite(result.nav),raw_sharpe=_finite(score.raw_sharpe),
                fill_count=score.original_fill_count,path_sha256=_hash(score.nav),
                score_identity=score.identity,physical_observations=len(score.physical_nav),
                daily_observations=score.sample_count,callback_invocations=result.metadata["callback_invocations"],
                terminal_position_lots=result.native.position_lots.tolist())
        row = dict(control=i,params=params,prepare_execute_reduce_seconds=perf_counter()-case_start,
            process_high_water_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,**detail)
        report["controls"].append(row)
        with (output/f"control-{i}.json").open("x") as stream:
            json.dump(row,stream,indent=2,sort_keys=True,allow_nan=False)
            stream.write("\n")
        print(json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
        del result,window
        gc.collect()
    report["status"] = "FIXED_CONTROLS_COMPLETED_NOT_LONG_STUDY_CERTIFICATION"
    report["wall_seconds"] = perf_counter()-started
    with (output/"pilot.json").open("x") as stream:
        json.dump(report,stream,indent=2,sort_keys=True,allow_nan=False)
        stream.write("\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind",choices=tuple(CONTROLS),required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    run(args.kind,args.output)


if __name__ == "__main__":
    main()
