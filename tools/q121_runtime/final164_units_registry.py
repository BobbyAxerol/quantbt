"""Closed typed U03 field units and admitted carry payload layouts."""
from dataclasses import fields
from enum import Enum
from types import MappingProxyType

from quantbt.core import carry as c, financial_replay as f, order_execution as o
from quantbt.core import package_events as pe, package_execution as p, risk as r
from quantbt.core import product_lifecycle as product
from quantbt.core.financial_observations import FinancialObservationPlan, FinancialObservationPlanV2
from quantbt.core.order_risk_observations import OrderRiskObservationPlan


class DimensionError(ValueError):
    """An unsealed dimension/profile cannot be treated as invariant."""


class Unit(Enum):
    EXACT = "identity/count/ticks/lots/clock/flag/label/dimensionless"
    CHILD = "typed nested record"
    CONTEXT = "explicit owner-dependent dimension"
    PHYSICAL = "physical derivative quantity per lot, not a currency amount"
    RATIO = "dimensionless multiplier/rate/factor"
    COUNTS = "integer native quantum counts, invariant"


def _registry():
    result = {}

    def row(cls, exact, child="", context=""):
        units = {name: unit for names, unit in ((exact, Unit.EXACT), (child, Unit.CHILD),
                 (context, Unit.CONTEXT)) for name in names.split()}
        if set(units) != {v.name for v in fields(cls)}:
            raise DimensionError("unregistered fields: " + cls.__name__)
        result[cls] = MappingProxyType(units)

    row(f.FinancialCurrency, "rounding principal_limit", context="quantum")
    row(f.FinancialInstrument, "settlement quantity_quantum multiplier product price_domain")
    row(f.FinancialPrice, "economic_at available_at revision maximum_age_ns", context="value")
    row(f.FinancialOpeningReservation, "reservation_id account parent_id package_id resources")
    row(f.FinancialOpeningTransferClaim, "claim_id source_account destination_account currency count")
    row(f.FinancialReplayRequest,
        "accounts as_of reporting_currency opening_balances haircuts locked_collateral profile_revision admission retention maximum_operations schema_version",
        "instruments opening_reservations opening_transfer_claims carry_bundle product_bundle risk_request order_bundle observation_plan",
        "currencies operations opening_positions fx marks")
    row(c.CarryBundle, "maximum_events max_events_per_timestamp max_microstep correction_policy schema_version", "events")
    row(c.CarryEvent, "event_id kind economic_at available_at source_id source_sequence rate law received_at microstep revision causes fees", context="payload reference")
    row(o.OrderExecutionFee, "currency basis minimum_count", context="rate")
    row(o.OrderExecutionInstrument,
        "symbol definition_revision kind minimum_lots maximum_lots minimum_quote_notional_count base quote instrument lower_price_ticks upper_price_ticks",
        context="price_quantum quantity_quantum maker_fees taker_fees")
    row(o.OrderExecutionProfile,
        "revision maximum_orders maximum_reports_per_order maximum_commands_per_callback submit_latency_ns cancel_latency_ns amend_latency_ns feedback_latency_ns report_mode")
    row(o.OrderExecutionCommand,
        "command_id action order_id task_id revision_id account symbol side style price_ticks tif expires_at demand_unit demand_count reduce_only post_only")
    row(o.OrderExecutionScheduledCommand, "event_id source_id source_sequence economic_at available_at received_at microstep", "command")
    row(o.OrderExecutionOpportunity, "event_id source_id source_sequence economic_at available_at received_at liquidity_id symbol side price_ticks lots role maximum_age_ns microstep")
    row(o.OrderExecutionBundle,
        "decision_times started_at maximum_events max_events_per_timestamp max_microstep schema_version",
        "profile instruments scheduled_commands opportunities initial_risk risk_observation_plan package_bundle",
        "fee_profiles definition_events liquidity_bundle algorithm_bundle recorded_reports business_response_plan")
    row(OrderRiskObservationPlan, "source schema_version")
    row(FinancialObservationPlan, "opening_at grid_times capture_events maximum_snapshots schema_version")
    row(FinancialObservationPlanV2, "opening_at grid_times capture_events maximum_snapshots maximum_cells schema_version")
    row(r.RiskFrame, "as_of risk_currency", context="fx marks")
    row(r.RiskRequest, "horizons schema_version", "frame profiles scenarios obligations", "commitments planner factor_bands")
    row(r.RiskProfile, "account profile_id revision effective_at available_at maximum_age_ns method", "collateral margin")
    row(r.CollateralSchedule, "currency mode locked_eligible", context="tiers")
    row(r.CollateralTier, "factor", context="upper_bound")
    row(r.MarginParameters, "initial_rate maintenance_rate", context="initial_floor maintenance_floor initial_addon maintenance_addon")
    row(r.RiskScenario, "scenario_id collateral_factors", "frame")
    row(r.RiskObligation, "obligation_id account currency count due_at available_at kind")
    row(p.PackageExecutionBundle, "schema_version", "plans risk_updates", "quotes hedge_updates")
    row(p.PackagePlan,
        "package_id profile_revision account starts_at deadline_at policy locus maximum_steps maximum_attempts retry_delay_ns recovery_policy target_units net_limit_count net_currency fees_included sweep_currency risk_recovery",
        "nodes", "hedge")
    row(p.PackageTrade, "node_id after not_before recovery", "command resource")
    row(p.PackageFinancial, "node_id after not_before reference_node recovery", "event resource")
    row(p.PackageResource, "from_node account currency maximum_count numerator denominator")
    row(pe.PackageRiskUpdate, "event_id source_id source_sequence economic_at available_at received_at microstep event_revision causes", "request")
    row(product.ProductBundle, "maximum_events max_events_per_timestamp max_microstep schema_version", "events")
    row(product.ProductEvent, "event_id kind payload economic_at available_at source_id source_sequence received_at microstep revision causes fees", "profile", "value risk")
    row(product.ProductProfile, "instrument kind quote_currency settlement_currency last_trade fixing_start fixing_end expires_at earliest_payment allow_early_termination exercise_style delivery_style", context="strike")
    for cls, names, unit in (
        (f.FinancialInstrument, "quantity_quantum", Unit.PHYSICAL),
        (f.FinancialInstrument, "multiplier", Unit.RATIO),
        (f.FinancialCurrency, "principal_limit", Unit.COUNTS),
        (r.CollateralTier, "factor", Unit.RATIO),
        (r.MarginParameters, "initial_rate maintenance_rate", Unit.RATIO),
        (c.CarryEvent, "rate", Unit.RATIO),
        (o.OrderExecutionFee, "minimum_count", Unit.COUNTS),
    ):
        units = dict(result[cls])
        units.update({name: unit for name in names.split()})
        result[cls] = MappingProxyType(units)
    return MappingProxyType(result)


FIELD_UNITS = _registry()
# Payload integers are never money amounts: counts retain their currency quantum.
CARRY_PAYLOAD_UNITS = MappingProxyType({
    "fx": ("currency", "age_ns"), "mark": ("instrument", "age_ns"),
    "funding_entitlement": ("account", "instrument", "currency"),
    "funding_payment": ("entitlement_event_id",),
    "borrow_terms": ("account", "currency", "period_ns", "free_count", "capacity_count", "grace_until", "age_ns"),
    "borrow": ("account", "currency", "count"), "accrue": ("account", "currency", "flag"),
    "repay": ("account", "currency", "count", "flag", "flag"),
})
