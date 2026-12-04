"""Synthetic multi-TP WFO conformance example, not a trading recommendation."""
import numpy as np
import pandas as pd

from quantbt import ExecutionContract, IntrabarSameBarPolicy, QuantBTEndpoint
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.wfo_intrabar_plan import MULTI_TP_WINDOW_SCHEMA
from quantbt.core.wfo_intrabar_policy import MULTI_TP_POLICY_KEY, MULTI_TP_POLICY
from quantbt.wfo_execution import WfoExecutionWindow


def strategy(*, data, params, train_index, test_index, fold):
    ordinal=test_index.asi8//(86400*10**9)
    intent=pd.DataFrame(dict(entry_signal=np.where(ordinal%7==0,8.,0.),
        stop_value=85.,technical_exit=ordinal%7==4),index=test_index)
    distance=int(params["distance"])
    targets=tuple(MultiTpTargetV1(LevelSpecV1("distance_ticks",distance*level),
        QuantitySpecV1("share",1,8),RoundingMode.EXACT) for level in (1,2,3,4))
    return WfoExecutionWindow("intrabar",test_index,intent=intent,schema=MULTI_TP_WINDOW_SCHEMA,
        multi_tp=IntrabarMultiTpPlanV1.for_bars(targets,len(test_index)))


def make_endpoint(*,mode="mode_4_is_only_robust"):
    mode5=mode=="mode_5_full_robust"
    if mode not in {"mode_4_is_only_robust","mode_5_full_robust"}:
        raise ValueError("example supports explicit Mode4 or retrospective Mode5")
    financial=QuantBTEndpoint.intrabar_bracket_rust(initial_capital=1000.,leverage=2.,fee_rate=.001,
        use_funding=False,symbols=["X"],qty_step=1.,tick_size=1.,report_level="audit",level_mode="absolute_price",
        metadata={MULTI_TP_POLICY_KEY:MULTI_TP_POLICY},execution_contract=ExecutionContract.intrabar_bracket_chronological(
            same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH,close_on_last_bar=False))
    return QuantBTEndpoint.walk_forward(strategy,execution_endpoint=financial,target_mode="intrabar",
        split_mode="2021-03-01",split_frequency="monthly",window_mode="rolling",train_window="59D",
        optimization_mode=mode,optimization_schedule="global" if mode5 else "per_fold_causal",
        optuna_trials=2,optuna_early_stopping=None,random_seed=731,
        optimization_config=dict(candidate_selection_metric="full_robust" if mode5 else "is_only_robust",
            flat_min_samples=1,flat_eps=1.,is_subperiods=1,use_scalar_trial_scoring=False,
            native_prepared_wfo="off",research_retention="full_trial_ledger"))


if __name__=="__main__":
    from examples.wfo_meta_execution import market
    result=make_endpoint().backtest(data=market(end="2021-04-30"),param_ranges={"distance":(1,2)})
    print(result.metadata["wfo_execution_window"])
    print(result.full_report()["closed_outcomes_v1"])
