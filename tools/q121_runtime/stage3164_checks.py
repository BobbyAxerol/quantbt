"""Pure registered-intent admission; no financial execution certificate."""
from fractions import Fraction
from hashlib import sha256

from quantbt.backends.financial_family_adapter import validate_family_request
from quantbt.contracts._shared import canonical_json
from quantbt.core.financial_transport import FinancialExecutionRequestV1

from .stage3164_calendar import make_calendar
from .stage3164_shared import make_shared
from .stage3164_request import Q


def require(condition,message):
    if not condition:raise ValueError(message)


def inspect(market,pilot):
    expected=(make_calendar if pilot.family=='calendar_spread' else make_shared)(market,pilot.scenario)
    require(pilot==expected,'unregistered Stage3 request/policy/source override')
    request=pilot.request;bundle=request.order_bundle;plan=request.observation_plan
    envelope=FinancialExecutionRequestV1(financial=request);envelope.validate_components()
    calendar=pilot.family=='calendar_spread'
    meta=validate_family_request(pilot.spec,request,facade='arbitrage' if calendar else 'portfolio',
        arb_type=pilot.family if calendar else None,input_mode='strategy')
    require(request.accounts==(0,),'one physical account required, not summed standalone results')
    plan.validate_horizon(request.as_of)
    require(bundle.profile.feedback_latency_ns>0 and bundle.profile.cancel_latency_ns>0,
        'received feedback and pending cancellation clocks required')
    require(all(request.as_of-e.economic_at>=0 and e.economic_at<=e.available_at==e.received_at
        for e in request.carry_bundle.events),'supplied carry frontier invalid')
    risks=(bundle.initial_risk,)+(() if bundle.package_bundle is None else
        tuple(e.request for e in bundle.package_bundle.risk_updates))
    for packet in risks:
        require(packet.planner is None and len(packet.profiles)==1,'no implicit liquidation/credit planner')
        for price in packet.frame.fx+packet.frame.marks:
            require(price.economic_at<=price.available_at<=packet.frame.as_of
                and packet.frame.as_of-price.economic_at<=price.maximum_age_ns,'stale/future risk price')
    for binding in bundle.instruments:
        require(all(f.rate=='0.0004' and f.currency==0 and f.basis=='quote_notional'
            for f in binding.maker_fees+binding.taker_fees),'fee contract changed')
        for quote in bundle.opportunities:
            if quote.symbol==binding.symbol:
                require(binding.lower_price_ticks<=quote.price_ticks<=binding.upper_price_ticks,
                    'source outside prefix-frozen band')
                require(quote.lots>0 and quote.economic_at<=quote.available_at<=request.as_of,
                    'unbounded/future execution source')
    if calendar:
        profiles=tuple(e.profile for e in request.product_bundle.events)
        require(all(e.kind=='definition' for e in request.product_bundle.events),
            'real fixing/payment not admitted; definitions only')
        require(request.as_of<min(p.expires_at for p in profiles),'pre-expiry horizon exceeded')
        require(tuple(p.expires_at for p in profiles)==tuple(d.expires_at for d in market.definitions),
            'actual distinct expiry identities required')
        require(bundle.risk_observation_plan is None,'product-managed marks require explicit risk updates')
        require(bundle.package_bundle.plans[0].locus=='native','primary execution locus must be explicit native')
        lots=pilot.policy_setup.maximum_primary_lots
        worst=sum(Fraction(b.quantity_quantum)*lots*Fraction(b.price_quantum)*b.upper_price_ticks
            for b in bundle.instruments)
        require(worst*Fraction(2501,2500)<20_000,'joint gross risk/fees not affordable at frozen bounds')
        opening_nav_count=request.opening_balances[0][2][0]
    else:
        require(not request.instruments and request.product_bundle is None,'shared spot is not a derivative proxy')
        balances={c:row for a,c,row in request.opening_balances}
        quote=balances[0]
        opening_nav_count=sum(quote[:3])-sum(quote[3:5])+quote[5]-quote[6]
        opening_nav_count+=int(Fraction(balances[1][0])*Fraction(str(request.fx[1].value)))
        require(opening_nav_count==20_000*Q,'opening gross cash mistaken for net NAV')
        require(quote[3]==500*Q and request.currencies[0].principal_limit==500*Q,'finite opening debt required')
        require(not any(e.kind in ('borrow','repay') for e in request.carry_bundle.events),
            'no extra credit or terminal debt erasure')
        require(quote[0]>=pilot.policy_setup.budget_count,'cannot admit first policy budget')
        require((quote[0]>=2*pilot.policy_setup.budget_count)==(pilot.scenario=='base'),
            'base funds both policies; adverse intentionally tests shared cash shortage')
        require(bundle.risk_observation_plan is not None,'explicit committed-price source required')
    require(opening_nav_count==20_000*Q,'opening net capital must be 20000')
    snapshots=bundle.maximum_events+len(plan.grid_times)+2
    currencies=len(request.currencies);positions=len(request.instruments)
    cells=snapshots*(1+2*currencies+positions)
    history=snapshots*(119+112*currencies+57*positions)+32
    require(snapshots<=plan.maximum_snapshots and cells<=1_000_000,'V1 history capacity insufficient')
    encoded=canonical_json(request).encode()
    require(len(encoded)<=256*1024,'bounded request manifest required')
    return dict(status='PASS_STAGE3_PURE_NOT_EXECUTED',family=pilot.family,scenario=pilot.scenario,
        request_sha256=sha256(encoded).hexdigest(),request_bytes=len(encoded),spec_sha256=pilot.spec.fingerprint,
        binding_status=meta['family_binding_status'],required_capabilities=envelope.handshake.required_capabilities,
        opening_net_nav_count=opening_nav_count,opportunities=len(bundle.opportunities),
        carry_events=len(request.carry_bundle.events),conditional_snapshots_bound=snapshots,
        conditional_cells_bound=cells,conditional_history_numeric_bytes_bound=history,
        financial_accounting='NATIVE_PILOT_NOT_RUN',capture_completeness='NATIVE_PILOT_NOT_RUN',
        limits=pilot.limits)
