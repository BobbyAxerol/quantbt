"""Pair contract, source and resource admission; not a matching/account engine."""
from fractions import Fraction
from hashlib import sha256

from quantbt.backends.financial_family_adapter import validate_family_request
from quantbt.contracts._shared import canonical_json
from quantbt.core.financial_transport import FinancialExecutionRequestV1

from .stage2164_pair import make_pair_pilot, DEFINITIONS, Q, RULE_AGE


def require(condition,message):
    if not condition:raise ValueError(message)


def inspect_pair(market,pilot):
    request=pilot.request
    envelope=FinancialExecutionRequestV1(financial=request)
    envelope.validate_components()
    metadata=validate_family_request(pilot.spec,request,facade="arbitrage",arb_type="stat_arb_pair",input_mode="strategy")
    expected=make_pair_pilot(market,pilot.scenario)
    require(pilot==expected,"unregistered pair financial/policy/source override")
    bundle,plan=request.order_bundle,request.observation_plan
    plan.validate_horizon(request.as_of)
    for definition,binding in zip(DEFINITIONS,bundle.instruments,strict=True):
        for row in market.rows[definition.name].values():
            definition.ticks(row.opening);definition.ticks(row.closing)
        for quote in bundle.opportunities:
            if quote.symbol==definition.symbol:
                require(binding.lower_price_ticks<=quote.price_ticks<=binding.upper_price_ticks,
                    "source quote outside frozen prefix band")
        require(all(f.currency==0 and f.basis=="quote_notional" and f.rate=="0.0004"
                    for f in binding.maker_fees+binding.taker_fees),"explicit quote-paid fee required")
    for risk in (bundle.initial_risk,*(row.request for row in bundle.package_bundle.risk_updates)):
        require(risk.planner is None and tuple(p.account for p in risk.profiles)==(0,),"single physical account risk required")
        for price in risk.frame.fx:
            require(price.economic_at<=price.available_at<=risk.frame.as_of
                and risk.frame.as_of-price.economic_at<=price.maximum_age_ns,"stale/future pair risk valuation")
    require(0<pilot.principal_count<=pilot.capacity_count,"finite actual base credit required")
    short=pilot.policy_setup.short_symbol
    short_binding=bundle.instruments[short]
    worst_buyback=Fraction(pilot.policy_setup.maximum_buyback_lots)*Fraction(short_binding.quantity_quantum)*Fraction(short_binding.price_quantum)*short_binding.upper_price_ticks
    require(worst_buyback*Fraction(2501,2500)<=Fraction(2000),"buyback exceeds fee-inclusive budget")
    require(20_000*Q>=1000*Q+40000+2000*Q,"shared opening fee/cash headroom insufficient")
    terms=next(e for e in request.carry_bundle.events if e.kind=="borrow_terms")
    require(request.as_of-terms.available_at<=RULE_AGE,"stale base credit terms")
    snapshots=bundle.maximum_events+len(plan.grid_times)+2
    accounts,currencies=1,3
    cells=snapshots*(accounts+accounts*currencies+currencies)
    history=snapshots*(106+13*accounts+64*accounts*currencies+48*currencies)+32
    require(snapshots<=plan.maximum_snapshots and cells<=1_000_000,"complete history exceeds V1")
    encoded=canonical_json(request).encode()
    require(len(encoded)<=256*1024,"bounded pair input manifest required")
    return dict(status="PASS_PAIR_PURE_NOT_EXECUTED",family=pilot.family,scenario=pilot.scenario,
        request_sha256=sha256(encoded).hexdigest(),request_bytes=len(encoded),spec_sha256=pilot.spec.fingerprint,
        binding_status=metadata["family_binding_status"],required_capabilities=envelope.handshake.required_capabilities,
        carry_events=len(request.carry_bundle.events),opportunities=len(bundle.opportunities),
        package_plans=len(bundle.package_bundle.plans),risk_updates=len(bundle.package_bundle.risk_updates),
        conditional_snapshots_bound=snapshots,conditional_cells_bound=cells,conditional_history_numeric_bytes_bound=history,
        base_principal_count=pilot.principal_count,base_capacity_count=pilot.capacity_count,
        input_mode="strategy",dynamic_exit_max_commands=1,
        financial_accounting="NATIVE_PILOT_NOT_RUN",complete_clock_capacity="NATIVE_PILOT_NOT_RUN")
