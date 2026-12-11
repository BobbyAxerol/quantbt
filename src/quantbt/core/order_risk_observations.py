"""Explicit native order-risk price source; no valuation or timestamp refresh."""
from dataclasses import dataclass, field, replace
from typing import Literal

RECORDED_RISK_CAPABILITY = "order_recorded_gross_risk_v1"
RECORDED_LINEAR_PRODUCT_RISK_CAPABILITY = "order_recorded_gross_linear_product_risk_v1"
RECORDED_LINEAR_PRODUCT_RESTATEMENT_CAPABILITY = "order_recorded_gross_linear_product_restatement_v1"
RECORDED_LINEAR_PRODUCT_RETIREMENT_CAPABILITY = "order_recorded_linear_product_expiry_retirement_v1"
RECORDED_PRODUCT_CLAIM_BATCH_CAPABILITY = "order_recorded_product_claim_correction_batch_v1"
RECORDED_RISK_STATUS = "RECORDED_FACTS_WITH_COMMITTED_GROSS_MARGIN_V1"


@dataclass(frozen=True, slots=True)
class OrderRiskObservationPlan:
    source: Literal["committed_carry_prices_v1"] = "committed_carry_prices_v1"
    schema_version: int = field(default=1, init=False)

    def __post_init__(self):
        if type(self.source) is not str or self.source != "committed_carry_prices_v1":
            raise ValueError("unsupported order-risk observation source")

    def validate_bundle(self, bundle):
        risk = bundle.initial_risk
        if risk is None:
            raise ValueError("order-risk observations require initial_risk price/rule policies")
        if (bundle.recorded_reports or bundle.package_bundle is not None
                or bundle.algorithm_bundle is not None or bundle.liquidity_bundle is not None):
            raise ValueError("order-risk observations v1 require ordinary modeled orders")
        if (not risk.profiles or any(p.method != "gross" for p in risk.profiles)
                or risk.scenarios or risk.obligations or risk.horizons or risk.commitments
                or risk.planner is not None or risk.factor_bands):
            raise ValueError("order-risk observations v1 require bounded gross initial risk")


@dataclass(frozen=True, slots=True)
class OrderRiskObservationPlanV2:
    """Committed prices across modeled execution and native due-currency risk.

    This selects the source of prices, not a margin model or automatic action.
    Physical accounts and native gross/currency policies retain authority.
    """
    source: Literal["committed_carry_prices_v2"] = "committed_carry_prices_v2"
    schema_version: int = field(default=2, init=False)

    def __post_init__(self):
        if type(self.source) is not str or self.source != "committed_carry_prices_v2":
            raise ValueError("unsupported order-risk observation V2 source")

    def validate_bundle(self, bundle):
        risk = bundle.initial_risk
        if risk is None:
            raise ValueError("order-risk observations V2 require initial_risk price/rule policies")
        if bundle.recorded_reports:
            raise ValueError("order-risk observations V2 cannot reinterpret recorded facts")
        from .risk import (
            uses_bar1m_cross_margin, uses_binance_account_margin, uses_cross_margin, uses_portfolio_margin,
            uses_okx_account_margin, uses_okx_options_margin, uses_venue_linear,
        )
        pooled = uses_cross_margin(risk)
        if pooled and (bundle.package_bundle is not None
                       or (bundle.algorithm_bundle is not None and not uses_bar1m_cross_margin(bundle))):
            raise ValueError("cross gross order margin requires live V2 ordinary or depth orders")
        _validate_v2_policy(risk, allow_cross=pooled, allow_tiered=True,
                            allow_portfolio=uses_portfolio_margin(risk), allow_venue=uses_venue_linear(risk),
                            allow_binance_account=uses_binance_account_margin(risk),
                            allow_okx_options=uses_okx_options_margin(risk),
                            allow_okx_account=uses_okx_account_margin(risk))
        packages = getattr(bundle, 'package_bundle', None)
        for update in (() if packages is None else packages.risk_updates):
            _validate_v2_policy(update.request)
            if (update.request.frame.risk_currency != risk.frame.risk_currency
                    or len(update.request.frame.fx) != len(risk.frame.fx)
                    or len(update.request.frame.marks) != len(risk.frame.marks)):
                raise ValueError("live V2 policy update changes price identity/dimensions")


def _validate_v2_policy(risk, *, allow_cross=False, allow_tiered=False, allow_portfolio=False, allow_venue=False,
                        allow_binance_account=False, allow_okx_options=False, allow_okx_account=False):
    methods = ("gross",)
    if allow_cross:
        methods += ("cross_gross",)
    if allow_tiered:
        methods += ("tiered_gross",)
    if allow_portfolio:
        methods = ("cross_scenario",)
    if allow_venue:
        methods = ("venue_linear",)
    if allow_binance_account:
        methods = ("binance_account_margin",)
    if allow_okx_options:
        methods = ("okx_options_margin",)
    if allow_okx_account:
        methods = ("okx_account_margin",)
    if (not risk.profiles or any(p.method not in methods for p in risk.profiles)
            or bool(risk.scenarios) != (allow_portfolio or allow_okx_options) or risk.commitments or risk.planner is not None
            or risk.factor_bands):
        raise ValueError("order-risk observations V2 require native gross risk without scenario/factor/planner reinterpretation")


@dataclass(frozen=True, slots=True)
class RecordedOrderRiskObservationPlanV1:
    """Use committed prices for gross risk on one recorded order owner."""

    source: Literal["recorded_committed_carry_prices_v1"] = "recorded_committed_carry_prices_v1"
    schema_version: int = field(default=1, init=False)

    def __post_init__(self):
        if type(self.source) is not str or self.source != "recorded_committed_carry_prices_v1":
            raise ValueError("unsupported recorded order-risk observation source")

    def validate_bundle(self, bundle):
        self.__post_init__()
        if bundle.initial_risk is None:
            raise ValueError("recorded order risk requires initial_risk price and rule policies")
        if (bundle.opportunities or bundle.liquidity_bundle is not None
                or bundle.algorithm_bundle is not None or bundle.package_bundle is not None
                or bundle.business_response_plan is not None or bundle.fee_profiles or bundle.definition_events):
            raise ValueError("recorded order risk requires ordinary recorded execution as the sole order fill source")
        from .risk import uses_cross_margin
        _validate_v2_policy(bundle.initial_risk, allow_cross=uses_cross_margin(bundle.initial_risk))


def risk_observation_capability(plan):
    return {
        OrderRiskObservationPlan: "order_risk_observations_v1",
        OrderRiskObservationPlanV2: "order_risk_observations_v2",
        RecordedOrderRiskObservationPlanV1: RECORDED_RISK_CAPABILITY,
    }.get(type(plan))


def validate_recorded_order_risk_continuity(predecessor, successor, opening_at, *, modeled=False):
    """Compare the immutable policy as it applies at the successor's frontier."""
    from .financial_action_cash import require

    first, current = predecessor.order_bundle, successor.order_bundle
    policy = OrderRiskObservationPlanV2 if modeled else RecordedOrderRiskObservationPlanV1
    label = 'modeled' if modeled else 'recorded'
    require(first is not None and current is not None
            and type(first.risk_observation_plan) is type(current.risk_observation_plan) is policy
            and first.initial_risk is not None and current.initial_risk is not None,
            f'imported V6 requires the original {label} order risk policy')
    if modeled:
        require(first.risk_observation_plan == current.risk_observation_plan,
                'imported V6 modeled risk observation plan differs from sealed predecessor')
    require(_recorded_order_risk_policy(first.initial_risk, opening_at)
            == _recorded_order_risk_policy(current.initial_risk, opening_at),
            f'imported V6 {label} risk policy differs from sealed predecessor')
    require(_valuation_collateral(predecessor) == _valuation_collateral(successor),
            'imported V6 valuation collateral policy differs from sealed predecessor')


def _recorded_order_risk_policy(risk, at):
    frame = risk.frame
    # The engine projects committed prices and honors the template's presence
    # mask and age caps. Elapsed due horizons collapse to the current time.
    ages = tuple(tuple(None if price is None else price.maximum_age_ns for price in prices)
                 for prices in (frame.fx, frame.marks))
    horizons = tuple(dict.fromkeys(max(horizon, at) for horizon in risk.horizons))
    rules = replace(risk, frame=replace(frame, as_of=0, fx=(), marks=()), horizons=horizons)
    return rules, ages


def _valuation_collateral(component):
    count = len(component.currencies)
    return (component.haircuts or (1.,) * count, component.locked_collateral or (False,) * count)


def recorded_linear_product_risk_capabilities(request):
    orders, products = request.order_bundle, request.product_bundle
    if products is None:
        return ()
    retires_orders = any(event.kind == 'expiry_retire_orders_v1' for event in products.events)
    if orders is None or type(orders.risk_observation_plan) is not RecordedOrderRiskObservationPlanV1:
        if retires_orders:
            from .risk import uses_okx_account_margin, uses_okx_options_margin

            if (orders is not None and type(orders.risk_observation_plan) is OrderRiskObservationPlanV2
                    and (uses_okx_options_margin(orders.initial_risk)
                         or uses_okx_account_margin(orders.initial_risk))):
                # The venue capability gate validates this separate lifecycle.
                return ()
            raise ValueError('product expiry retirement requires recorded gross order risk authority')
        return ()
    if any(event.kind not in ('definition', 'fixing', 'expiry', 'payment', 'authorize_fill_restatement_v3',
                              'expiry_retire_orders_v1')
           or event.kind == 'definition' and (event.profile is None or event.profile.kind != 'linear_future')
           for event in products.events):
        raise ValueError('recorded gross product risk requires ordinary linear futures expiry and payment')
    capabilities = (RECORDED_LINEAR_PRODUCT_RISK_CAPABILITY,)
    authorizations = tuple(event for event in products.events if event.kind == 'authorize_fill_restatement_v3')
    if authorizations:
        capabilities += (RECORDED_LINEAR_PRODUCT_RESTATEMENT_CAPABILITY,)
        from .order_recorded import OrderExecutionRecordedCorrectionBatchV1
        targets = {event.payload[0] for event in authorizations
                   if type(event.payload) is tuple and len(event.payload) == 1 and type(event.payload[0]) is int}
        if any(member.operation.operation_id in targets for report in orders.recorded_reports
               if type(report) is OrderExecutionRecordedCorrectionBatchV1
               for leg in report.legs for member in leg.members):
            capabilities += (RECORDED_PRODUCT_CLAIM_BATCH_CAPABILITY,)
    if retires_orders:
        capabilities += (RECORDED_LINEAR_PRODUCT_RETIREMENT_CAPABILITY,)
    return capabilities
