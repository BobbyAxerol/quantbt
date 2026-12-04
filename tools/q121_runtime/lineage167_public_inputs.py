"""Authenticated literal fixture definitions; no account execution on import."""
import ast
from dataclasses import replace
from datetime import datetime,timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[2]
FIXTURE=ROOT/"tests/financial_wfo_q121163/test_public_runtime.py"
NAMES=("build","provider","LiteralStrategy")
DAY=86_400_000_000_000
HOUR=3_600_000_000_000
PATTERN=(3,-2,4,-1,2)
# Literal admitted calendar, independent of planner/output labels.
JAN=int(datetime(2021,1,1,tzinfo=timezone.utc).timestamp())*1_000_000_000
FEB=JAN+31*DAY
MAR=FEB+28*DAY
APR=MAR+31*DAY


def admitted_windows(kind):
    if kind=="public-fixed":
        return ((JAN,FEB,"score"),(FEB,MAR,"score"),(JAN,MAR,"score"),
            (MAR,APR,"score"),(FEB,APR,"score"),(FEB,APR,"score"),(FEB,APR,"audit"))
    if kind=="exact-alias":return ((JAN,FEB,"score"),(JAN,MAR,"score"))
    raise ValueError("unknown admitted public lineage control")


def admitted_tasks(kind):
    admitted_windows(kind)
    rows=[]
    for fold,closing in enumerate((FEB,MAR)):
        if kind=="public-fixed":
            rows.extend((("candidate_is",fold,JAN,closing,"in-sample scoring",None),
                ("counterfactual_forward",fold,closing,(MAR,APR)[fold],"out-of-sample scoring",None)))
        else:
            rows.extend((("candidate_is",fold,JAN,closing,"anti-leakage in-sample search",None),
                ("candidate_is",fold,JAN,closing,"is-only robustness subperiod 0",2*fold+1)))
    if kind=="public-fixed":
        rows.extend((("deployment",None,FEB,APR,None,None),
            ("selected_replay",None,FEB,APR,"score",None),
            ("selected_replay",None,FEB,APR,"audit",None)))
    return tuple(rows)


def admitted_request(kind,ordinal):
    """Construct the authorization from literals, never the captured request."""
    from quantbt.core.financial_observations import FinancialObservationPlan
    from quantbt.core.financial_replay import FinancialCurrency,FinancialOperation,FinancialPrice,FinancialReplayRequest
    from quantbt.core.order_execution import OrderExecutionBundle,OrderExecutionInstrument,OrderExecutionProfile
    windows=admitted_windows(kind)
    if type(ordinal) is not int or not 1<=ordinal<=len(windows):
        raise ValueError("one-based admitted invocation ordinal required")
    opening,closing,retention=windows[ordinal-1]
    grid=tuple(range(opening+DAY,closing+1,DAY))
    operations=[]
    for number,at in enumerate(grid,1):
        amount=PATTERN[(at//DAY)%5]
        operations.append(FinancialOperation(number,number,
            "accrue_receivable" if amount>0 else "accrue_interest",(0,0,abs(amount)),at-HOUR,at-HOUR))
    return FinancialReplayRequest(accounts=(0,),currencies=(FinancialCurrency("1"),FinancialCurrency("1")),
        operations=tuple(operations),as_of=closing,reporting_currency=0,
        fx=(FinancialPrice(1.,opening,opening,maximum_age_ns=closing-opening),
            FinancialPrice(10.,opening,opening,maximum_age_ns=closing-opening)),
        opening_balances=((0,0,(20000,0,0,0,0,0,0)),),retention=retention,
        order_bundle=OrderExecutionBundle(profile=OrderExecutionProfile(revision=1,maximum_orders=128,
            maximum_reports_per_order=64,maximum_commands_per_callback=4,submit_latency_ns=0,
            cancel_latency_ns=0,amend_latency_ns=0,feedback_latency_ns=0),
            instruments=(OrderExecutionInstrument(symbol=0,definition_revision=1,kind="spot",base=1,
                quote=0,price_quantum="1",quantity_quantum="1",minimum_lots=1,maximum_lots=100,
                minimum_quote_notional_count=0),),started_at=opening),
        observation_plan=FinancialObservationPlan(opening_at=opening,grid_times=grid,capture_events=True))


def definitions():
    from quantbt.core.financial_observations import FinancialObservationPlan
    from quantbt.core.financial_replay import FinancialCurrency,FinancialOperation,FinancialPrice,FinancialReplayRequest
    from quantbt.core.financial_wfo import FinancialWfoExecutionV1,FinancialWfoProviderV1
    from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
    from quantbt.core.order_execution import OrderExecutionBundle,OrderExecutionInstrument,OrderExecutionProfile
    from quantbt.financial_wfo import FinancialWfoWindowV1
    namespace={name:value for name,value in locals().items() if name.startswith("Financial") or name.startswith("Order")}
    namespace.update(__name__=__name__,__file__=str(FIXTURE),np=np,pd=pd,DAY=DAY,HOUR=HOUR,
        BUILDS=[],SimpleNamespace=SimpleNamespace,financial_wfo_economics_identity=financial_wfo_economics_identity)
    tree=ast.parse(FIXTURE.read_bytes())
    nodes=[node for node in tree.body if getattr(node,"name",None) in NAMES]
    if tuple(node.name for node in nodes)!=NAMES:raise ValueError("exact three literal fixture definitions required")
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(FIXTURE),"exec"),namespace)
    return namespace


def market():
    index=pd.date_range("2021-01-01T01:00Z","2021-04-01T00:00Z",freq="h")
    return pd.DataFrame({"close":np.arange(len(index),dtype=float)+100.},index=index)


def endpoint(namespace):
    from quantbt import QuantBTEndpoint
    provider=namespace["provider"]()
    class Bound(namespace["LiteralStrategy"]):
        pass
    Bound.owner=provider
    execution=QuantBTEndpoint.event_driven(input_mode="orders",profile="optimize",
        backend="rust",accounting_backend="native_currency_v1")
    return QuantBTEndpoint.walk_forward(Bound,split_mode=pd.Timestamp("2021-02-01T01:00Z"),
        split_frequency="monthly",target_mode="event_driven",execution_endpoint=execution,
        financial_wfo_provider=provider,optimization_mode="none",optimization_schedule="global",
        optuna_trials=0,optimization_config=dict(is_subperiods=1,flat_min_samples=1,
            financial_retention="score",research_retention="full_trial_ledger"))


def alias_configuration(config):
    # A positive configured budget is required by the causal config validator;
    # the caller invokes evaluate_params_is directly, never an optimizer.
    return replace(config,optimization_mode="mode_4_is_only_robust",optuna_trials=1,
        optimization_schedule="per_fold_causal",candidate_selection_metric="is_only_robust",
        metadata={**config.metadata,"deterministic_is_shard_reuse":"no_rng_v1",
            "wfo_execution_reuse":"off"})


def expected_counts(request):
    opening=request.observation_plan.opening_at
    times=tuple(request.observation_plan.grid_times)
    closing=request.as_of
    if (type(opening) is not int or type(closing) is not int or any(type(at) is not int for at in times)
            or opening%DAY or closing%DAY
            or closing<=opening or times!=tuple(range(opening+DAY,closing+1,DAY))):
        raise ValueError("exact consecutive complete UTC daily grid from opening through closing required")
    increments=[PATTERN[(at//DAY)%len(PATTERN)] for at in times]
    claims=sum(max(value,0) for value in increments)
    interest=sum(max(-value,0) for value in increments)
    return dict(cash=20000,claims=claims,interest=interest,nav=20000+claims-interest,
        opening_at_ns=opening,grid_times=times,increments=tuple(increments))
