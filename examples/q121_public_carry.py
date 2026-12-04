"""Public daily cash-and-carry financial WFO example, not a private alpha."""
from types import SimpleNamespace

from quantbt import QuantBTEndpoint
from quantbt.core.financial_wfo import FinancialWfoExecutionV1,FinancialWfoPeriodV1,FinancialWfoPolicyV1,FinancialWfoProviderV1
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.optimization.meta_selection.observer import market_signature

from ._q121_carry_inputs import CarryFacts,make_request
from ._q121_carry_policy import CarryPolicy,DAY,HOUR,validate_params

PARAM_RANGES = {"funding_lookback":(3,60,3),"entry_bps":(0.,2.,.1)}
RECIPE_ID = "q121-public-carry-committed-risk-v3"


def make_provider(facts):
    if type(facts) is not CarryFacts:
        raise TypeError("P-CARRY requires prepared immutable facts, never provider I/O")
    start = facts.perpetual[0][0]
    period = FinancialWfoPeriodV1(opening_at_ns=start,closing_at_ns=start+2*DAY,
        interval_ns=HOUR,first_action_at_ns=start+HOUR)
    reference = make_request(facts,SimpleNamespace(period=period,
        policies=(FinancialWfoPolicyV1(period=period,params={}),),retention="score"))
    def build(value):
        for policy in value.policies:
            validate_params(policy.params)
        request = make_request(facts,value)
        return FinancialWfoExecutionV1(request=request,
            strategy_factory=lambda:CarryPolicy(facts,value.policies))
    return FinancialWfoProviderV1(provider_id=RECIPE_ID,
        economics_id=financial_wfo_economics_identity(reference),build=build)


def make_strategy(provider):
    class PublicCarry:
        strategy_version = RECIPE_ID

        def build_signal(self,*,data,params,train_index,test_index,fold):
            return FinancialWfoWindowV1(route="event_driven",index=test_index,provider=provider,
                params=params,interval_ns=HOUR,source_signature=market_signature(data,test_index))
    return PublicCarry


def make_endpoint(provider,*,meta_mode="off",trials=128):
    if meta_mode not in {"off","shadow","active"}:
        raise ValueError("P-CARRY meta mode must be explicit")
    execution = QuantBTEndpoint.event_driven(input_mode="strategy",backend="rust",profile="optimize",
        accounting_backend="native_currency_v1")
    options = dict(is_subperiods=1,top_is_fraction=.10,flat_selector="medoid",
        flat_eps=.15,flat_min_samples=3,use_scalar_trial_scoring=False,
        financial_retention="score",metadata={"deterministic_is_shard_reuse":"no_rng_v1",
            "financial_undefined_is_policy":"prune_undefined_v1"})
    if meta_mode != "off":
        options["meta_selection"] = dict(mode=meta_mode,label_observer=True,full_ranking=True,
            min_matured_origins=12,lambda_reg=10.,q_hat_floor=-.10)
    import pandas as pd
    return QuantBTEndpoint.walk_forward(make_strategy(provider),split_mode=pd.Timestamp("2022-01-01T01:00:00Z"),
        split_frequency="monthly",window_mode="rolling",train_window="730D",target_mode="event_driven",
        calendar_contract="exact_v2",fold_boundary_position_policy="carry",
        execution_endpoint=execution,financial_wfo_provider=provider,
        optimization_mode="mode_4_is_only_robust",optimization_schedule="per_fold_causal",
        optuna_trials=trials,random_seed=731,optimization_config=options)
