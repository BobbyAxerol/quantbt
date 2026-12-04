"""Dedicated cold records; the caller installs the import/call guard first."""

from quantbt.core.order_algorithms import (
    AlgorithmBracket, ExecutionAlgorithmBundle, ExecutionAlgorithmTask, ProfitTarget,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee,
    OrderExecutionInstrument, OrderExecutionProfile,
)
from quantbt.core.order_execution_rules import (
    OrderExecutionDefinition, OrderExecutionFeeProfile, OrderExecutionFeeSchedule,
    OrderExecutionFeeTier,
)
from quantbt.core.package_events import PackageQuote, PackageRiskUpdate
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from quantbt.core.risk import RiskFrame, RiskRequest


def bracket(**changes):
    values = dict(activation="incremental", oco="fill", source="last",
                  stop_ticks=95, take_profits=())
    values.update(changes)
    return AlgorithmBracket(**values)


def profit_target(trigger_ticks):
    return ProfitTarget(trigger_ticks=trigger_ticks, limit_ticks=trigger_ticks, lots=1)


def place(**changes):
    values = dict(command_id=2000, order_id=2000, task_id=20, revision_id=1,
                  action="place", account=0, symbol=0, side=1, style="limit",
                  price_ticks=100, tif="gtc", demand_unit="lots", demand_count=5,
                  reduce_only=False, post_only=False)
    values.update(changes)
    return OrderExecutionCommand(**values)


def algorithm_task(**changes):
    values = dict(policy_id=1, profile_revision=1, locus="client", starts_at=0,
                  submit_at=1, deadline_at=20, maximum_actions=8,
                  command_id_base=2000, template=place(), policy=bracket())
    values.update(changes)
    return ExecutionAlgorithmTask(**values)


def profile(**changes):
    values = dict(revision=1, maximum_orders=32, maximum_reports_per_order=64,
                  maximum_commands_per_callback=8, submit_latency_ns=0,
                  cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0)
    values.update(changes)
    return OrderExecutionProfile(**values)


def instrument(**changes):
    values = dict(symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
                  price_quantum="1", quantity_quantum="1", minimum_lots=1,
                  maximum_lots=1000, minimum_quote_notional_count=0)
    values.update(changes)
    return OrderExecutionInstrument(**values)


def order_bundle(*, task=None, **changes):
    algorithms = None if task is None else ExecutionAlgorithmBundle(tasks=(task,))
    values = dict(profile=profile(), instruments=(instrument(),),
                  algorithm_bundle=algorithms)
    values.update(changes)
    return OrderExecutionBundle(**values)


def fee(**changes):
    values = dict(currency=1, basis="base_quantity", rate="0.001", minimum_count=0)
    values.update(changes)
    return OrderExecutionFee(**values)


def definition(binding):
    return OrderExecutionDefinition(
        event_id=1, source_id=1, source_sequence=0, economic_at=1, available_at=1,
        received_at=1, binding=binding, display_alias="BASE/QUOTE", price_tick_multiple=1,
    )


def fee_profile(*, maker_fees=None, taker_fees=None):
    tier = OrderExecutionFeeTier(minimum_committed_count=0,
                                maker_fees=maker_fees, taker_fees=taker_fees)
    schedule = OrderExecutionFeeSchedule(revision=1, effective_at=0, available_at=0,
                                         tiers=(tier,))
    return OrderExecutionFeeProfile(account=0, currency=0, opening_volume_count=0,
                                   schedules=(schedule,))


def package_trade(**changes):
    values = dict(node_id=1, command=place(command_id=1000, order_id=1000, task_id=10))
    values.update(changes)
    return PackageTrade(**values)


def package_plan(**changes):
    values = dict(package_id=1, profile_revision=1, account=0, starts_at=0,
                  deadline_at=20, policy="sequential", nodes=(package_trade(),),
                  maximum_steps=1, maximum_attempts=1)
    values.update(changes)
    return PackagePlan(**values)


def package_bundle(*, plan=None, **changes):
    values = dict(plans=(package_plan() if plan is None else plan,))
    values.update(changes)
    return PackageExecutionBundle(**values)


def package_quote():
    return PackageQuote(
        event_id=1, source_id=1, source_sequence=0, economic_at=1, available_at=1,
        received_at=1, quote_id=1, profile_revision=1, account=0, package_id=1,
        firm=True, revoked=False, valid_until=20, minimum_units=1, maximum_units=1,
        net_currency=0, net_price_count=500, fees_included=False, ratios=(5,), prices=(100,),
    )


def package_risk_update():
    # Only supplied structure is needed for the setup-time guard, not a valued account.
    request = RiskRequest(frame=RiskFrame(as_of=1, risk_currency=0, fx=(None,)),
                          profiles=())
    return PackageRiskUpdate(event_id=1, source_id=1, source_sequence=0,
                             economic_at=1, available_at=1, received_at=1, request=request)
