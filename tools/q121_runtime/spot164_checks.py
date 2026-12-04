"""Cold contract/capacity checks, never a native dispatch or matching oracle."""
from decimal import Decimal
from hashlib import sha256

from quantbt.backends.financial_family_adapter import validate_family_request
from quantbt.contracts._shared import canonical_json
from quantbt.core.financial_transport import FinancialExecutionRequestV1

from .spot164_facts import ENTRY, EXIT, END, MS, START
from .spot164_request import AGE, Q, definitions


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inspect(pilot):
    request = pilot.request
    names, specs = definitions(pilot.family)
    envelope = FinancialExecutionRequestV1(financial=request)
    envelope.validate_components()
    metadata = validate_family_request(pilot.spec, request, facade="arbitrage", arb_type=pilot.family)
    bundle, plan = request.order_bundle, request.observation_plan
    plan.validate_horizon(request.as_of)
    require(request.accounts == (0,) and len(request.currencies) == len(names), "one declared shared wallet required")
    require(not request.instruments and not request.operations and not request.opening_positions
            and not request.opening_reservations and not request.opening_transfer_claims
            and request.product_bundle is None and not request.marks, "spot/no-debt/no-flow contract required")
    require(request.opening_balances == ((0, 0, (20_000*Q, 0, 0, 0, 0, 0, 0)),), "opening capital changed")
    require(all(c.quantum == "0.00000001" and c.rounding == "half_even" and c.principal_limit == 0
                for c in request.currencies), "explicit no-credit currency quanta required")
    require(request.retention == "audit" and request.as_of == END and plan.capture_events, "complete audit horizon required")
    require(bundle.profile.maximum_orders == 128 and bundle.profile.maximum_reports_per_order == 32,
            "registered order/report envelope changed")
    require(bundle.initial_risk.planner is None and bundle.risk_observation_plan is None, "no implicit credit/refresh")
    require(bundle.maximum_events == request.carry_bundle.maximum_events == 10_000,
            "one cumulative native clock ceiling required")
    sources = {}
    for row in bundle.opportunities:
        require(row.event_id not in sources and row.liquidity_id == row.event_id, "unique finite liquidity witness required")
        sources[row.event_id] = row
        require(ENTRY <= row.economic_at <= row.available_at <= row.received_at <= EXIT+2*MS,
                "opportunity clocks outside explicit source/frontier")
        require(row.maximum_age_ns == 2*MS and row.received_at-row.economic_at <= 2*MS,
                "no stale or timestamp-refreshed execution quote")
        require(row.lots > 0, "finite positive modeled capacity required")
    events = request.carry_bundle.events
    require(len({e.event_id for e in events}) == len(events), "duplicate valuation event")
    for event in events:
        require(event.kind == "fx" and event.payload[1] == AGE and Decimal(event.reference) > 0,
                "only positive explicit FX observations allowed")
        require(event.economic_at <= event.available_at == event.received_at <= END, "invalid FX availability")
    updates = bundle.package_bundle.risk_updates
    for row in updates:
        require(row.request.frame.as_of == row.available_at and row.request.planner is None, "risk source clock changed")
        for value in row.request.frame.fx:
            require(value.economic_at <= value.available_at <= row.available_at
                    and row.available_at-value.economic_at <= value.maximum_age_ns, "stale/future risk price")
    trades = [node for p in bundle.package_bundle.plans for node in p.nodes]
    require(len(trades) <= 128 and len(bundle.package_bundle.plans) <= 16, "order/plan envelope exceeded")
    for node in trades:
        require(node.command.account == 0 and node.command.symbol in range(3), "undeclared physical binding")
        require(node.command.style == "market" and node.command.price_ticks is None,
                "fixed policy must not prefill a limit with future execution price")
        if node.resource is not None:
            spec = specs[node.command.symbol]
            require(node.resource.currency == (spec.quote if node.command.side == 1 else spec.base),
                    "resource currency differs from actual consumed currency")
            require(node.command.side == -1 or node.command.demand_unit == "quote_fee_inclusive",
                    "resource-funded buy must budget quote-paid fees")
    require(all(view.available_at <= view.cutoff < ENTRY+i*86_400_000_000_000
                for i, (view, _digest) in enumerate(pilot.decisions)), "decision prefix/activation mismatch")
    # Source-reviewed collector bound: one post-dispatch snapshot per cumulative
    # clock entry, opening/closing, each grid; no external pre-flow rows here.
    snapshots = bundle.maximum_events+len(plan.grid_times)+2
    cells = snapshots*(1+2*len(names))  # one account, C wallets and C FX slots
    history_bytes = snapshots*(119+112*len(names))+32
    require(snapshots <= plan.maximum_snapshots and cells <= 1_000_000, "complete output envelope cannot fit V1")
    encoded = canonical_json(request).encode()
    return dict(family=pilot.family, scenario=pilot.scenario, status="PASS_COLD_STRUCTURAL_NOT_EXECUTED",
        request_sha256=sha256(encoded).hexdigest(), request_bytes=len(encoded),
        spec_sha256=pilot.spec.fingerprint, binding_status=metadata["family_binding_status"],
        required_capabilities=envelope.handshake.required_capabilities, carry_events=len(events),
        opportunities=len(sources), package_plans=len(bundle.package_bundle.plans), trade_nodes=len(trades),
        risk_updates=len(updates), grid_rows=len(plan.grid_times), conditional_snapshots_bound=snapshots,
        conditional_cells_bound=cells, conditional_history_numeric_bytes_bound=history_bytes,
        complete_clock_capacity="NATIVE_PILOT_NOT_RUN", financial_accounting="NATIVE_PILOT_NOT_RUN")
