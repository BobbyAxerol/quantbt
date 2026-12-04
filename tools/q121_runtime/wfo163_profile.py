"""Bounded fixed-input profiling, never a reduced substitute for the730D study."""
import argparse
import cProfile
import json
import pstats
from time import perf_counter

import pandas as pd

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_wfo_adapter import execute_financial_wfo_account
from quantbt.metrics.financial_wfo import score_financial_wfo,financial_wfo_request_identity
from quantbt.financial_wfo import FinancialWfoWindowV1
from examples.q121_public_carry import make_provider
from tools.q121_runtime.wfo163_pilot import LANE
from tools.q121_runtime.wfo163_public_market import prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days",type=int,choices=(30,90,730),required=True)
    parser.add_argument("--prepare-only",action="store_true")
    args = parser.parse_args()
    profile = cProfile.Profile()
    profile.enable()
    started = perf_counter()
    frame,facts,_market = prepare(LANE/"market-pack",LANE/"market-facts-review-v3.json",
        LANE/"market-pack/boundary-20240501-host",start=1577836800000,stop=1714521600000)
    owner = make_provider(facts)
    opening = pd.Timestamp("2020-01-02T00:00Z")
    closing = opening+pd.Timedelta(days=args.days)
    index = frame.index[(frame.index > opening)&(frame.index <= closing)]
    window = FinancialWfoWindowV1(route="event_driven",index=index,provider=owner,
        params={"funding_lookback":3,"entry_bps":0.},source_signature="a"*64,
        interval_ns=3_600_000_000_000)
    staged = perf_counter()
    execution = window.prepare("score")
    request = execution.request
    signature = financial_wfo_request_identity(request)
    prepared = perf_counter()
    print(json.dumps(dict(stage="PREPARED",source_and_reference_seconds=staged-started,
        request_and_hash_seconds=prepared-staged,days=args.days,request_identity=signature,
        carry_events=len(request.carry_bundle.events),opportunities=len(request.order_bundle.opportunities),
        decisions=len(request.order_bundle.decision_times))),flush=True)
    if not args.prepare_only:
        endpoint = QuantBTEndpoint.event_driven(input_mode="strategy",backend="rust",profile="optimize",
            accounting_backend="native_currency_v1")
        result = execute_financial_wfo_account(endpoint,request,strategy=execution.strategy_factory())
        executed = perf_counter()
        print(json.dumps(dict(stage="EXECUTED",native_adapter_seconds=executed-prepared,
            callbacks=result.metadata["callback_invocations"],fills=result.native.order_execution.original_fill_count)),flush=True)
        score = score_financial_wfo(result,request,request.observation_plan.grid_times,request.observation_plan.opening_at)
        print(json.dumps(dict(stage="SCORED",reduction_seconds=perf_counter()-executed,
            status=score.status.value,reason=score.reason,daily_samples=score.sample_count,
            physical_samples=len(score.physical_nav))),flush=True)
    profile.disable()
    pstats.Stats(profile).strip_dirs().sort_stats("cumulative").print_stats(45)


if __name__ == "__main__":
    main()
