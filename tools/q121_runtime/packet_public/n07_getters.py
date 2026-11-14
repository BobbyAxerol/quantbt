"""Pack authored N07 tables into fresh canonical getter trees.

This is a finite table projector: it has no price matching, policy decisions,
request construction, native imports or account execution. IDs are replaceable
labels, allowing the independent cold audit to bind actual generated identities.
"""
from copy import deepcopy
from types import SimpleNamespace as NS

from ..limited165.combined_goldens import ALGORITHM_SCHEMA, HISTORY_LAYOUT, ORDER_SCHEMA, _frozen, _soa
from .n07_facts import GRID, KINDS, ROLE, facts

ENUMS = [
    ("report_kind", list(enumerate(("Submitted", "Accepted", "Rejected", "Filled", "Corrected",
        "Reconciled", "CancelPending", "Canceled", "AmendPending", "Amended", "Expired")))),
    ("command_kind", list(enumerate(("Place", "Cancel", "Amend")))),
    ("demand_unit", list(enumerate(("Lots", "TradeNotional", "FeeInclusive")))),
    ("style", list(enumerate(("Market", "Limit")))),
    ("tif", list(enumerate(("Gtc", "Ioc", "Fok", "Gtd")))),
    ("lifecycle", list(enumerate(("Created", "Submitted", "Working", "PartiallyFilled", "Terminal")))),
    ("terminal_reason", list(enumerate(("Filled", "Rejected", "Canceled", "Expired")))),
    ("pending_action", list(enumerate(("None", "Submit", "Amend", "Cancel")))),
    ("liquidity_role", list(enumerate(("Maker", "Taker")))),
    ("report_mode", list(enumerate(("Incremental", "Cumulative")))),
    ("instrument_kind", list(enumerate(("Spot", "Position")))),
    ("fee_basis", list(enumerate(("QuoteNotional", "BaseQuantity", "NativePerLot")))),
]


class Labels:
    """Opaque fixture identities; neither these values nor their order is native."""
    def __init__(self, bindings=None, *, salt=0):
        self.values = dict(bindings or {})
        self.salt = salt

    def __call__(self, domain, label):
        key = (domain, label)
        if key not in self.values:
            index = sum(k[0] == domain for k in self.values)
            # Operations intentionally descend, exercising canonical, not ID order.
            base = {"event": 1 << 57, "report": 1 << 40,
                    "operation": 1 << 61, "ordinal": 1 << 30}[domain]
            self.values[key] = base + self.salt*10000 + (4096-index if domain == "operation" else 10+index*7)
        return self.values[key]


def _command_text(c):
    if not c.side:
        return f"Command(OrderCommandV1 {{ command_id: {c.cid}, kind: Cancel {{ order_id: {c.oid} }} }})"
    tif = "Gtc" if c.expiry is None else f"Gtd {{ expires_at: {c.expiry} }}"
    return (f"Command(OrderCommandV1 {{ command_id: {c.cid}, kind: Place(OrderPlaceV1 {{ "
            f"order_id: {c.oid}, task_id: 77, revision_id: 1, account: AccountId(0), symbol: 0, "
            f"side: {c.side}, style: Limit {{ price_ticks: {c.price} }}, tif: {tif}, demand: Lots({c.lots}), "
            f"reduce_only: {'true' if c.side < 0 else 'false'}, post_only: false }}) }})")


def _trace(row, at, commands, ids):
    kind, oid, cid, report, price, aux, known, text = row
    rid = None if report is None else ids("report", report)
    if kind == "command":
        text = _command_text(commands[cid])
    elif kind == "report":
        text = f"Report {{ report_id: {rid}, kind: {text} }}"
    elif kind == "observation":
        text = f"Observation {{ source: Last, price_ticks: {price} }}"
    elif kind == "protection_evaluation":
        text = f"ProtectionEvaluation {{ source: Last, price_ticks: {price}, observed_at: {known} }}"
    elif kind == "trigger":
        text = f"Trigger {{ role: {text}, price_ticks: {price} }}"
    elif kind == "cancel_request":
        text = f"CancelRequested {{ cause: {text} }}"
    elif kind == "stopped":
        text = f'Stopped {{ reason: "{text}" }}'
    return ((1, oid or 0, cid or 0, rid or 0), (True, oid is not None, cid is not None, rid is not None),
            (at, price or 0, aux or 0, known or 0, 0, 0),
            (True, price is not None, aux is not None, known is not None, False, False), kind, text)


def _wallet(rows):
    return [(0, c, list(v)) for c, v in enumerate(rows)]


def _policy(orders, actions, at, stopped, activated, triggered):
    children = list(orders.values())
    entry = next((r for r in children if r.command.side == 1), None)
    filled = 0 if entry is None else entry.filled
    entry_commit = 0 if entry is None else entry.working + entry.submitted
    exited = sum(r.filled for r in children if r.command.side < 0)
    committed = sum(r.working+r.submitted for r in children if r.command.side < 0)
    stop_commit = sum(r.working+r.submitted for r in children if r.command.side < 0 and r.command.price == 94)
    open_lots = filled-exited
    status = "Incomplete" if stopped else "Complete" if filled == 10 and open_lots == 0 else "Running"
    reason = stopped or ("KNOWN_TARGET_FILLED" if status == "Complete" else None)
    pending = entry_commit if entry is not None and entry.pending is not None else 0
    quantity = [10, filled, entry_commit-pending, pending, 10-filled-entry_commit if not stopped else 0,
                10-filled-entry_commit if stopped else 0, filled, exited]
    protection = [open_lots, open_lots if activated else 0, committed,
                  max(0, open_lots-stop_commit) if triggered else 0, actions]
    return (1, at, status, reason, quantity, protection)


def _frontier(event, orders, known_orders, wallet, received, operation, policy, ids):
    report = event.reports[-1] if event.reports else None
    phase = "client_report_applied" if event.action == "feedback" else (
        "corrective_dispatch_completed" if event.action == "wake" else "native_report_applied")
    actor = "client" if event.action == "feedback" else "native"
    o, requests, terminals = [], [], []
    for oid, row in orders.items():
        c = row.command
        state = row.terminal or ("Submitted" if row.submitted else "PartiallyFilled" if row.filled else "Working")
        pending = None if row.pending is None else list(row.pending)
        o.append((oid, 77, 1, state, pending,
                  [c.lots, row.accepted, row.filled, row.accepted-row.filled,
                   row.working, row.submitted, row.remainder], row.filled, row.reservation,
                  [] if row.reservation is None else [(0 if c.side > 0 else 1,
                       row.working*c.price if c.side > 0 else row.working)]))
        requests.append((oid, 0, 0, c.side, "limit", "gtc" if c.expiry is None else "gtd", c.expiry,
                         "lots", c.lots, c.price, [c.side < 0, False]))
        if row.terminal:
            terminals.append((oid, row.terminal, [row.closed_at]*3, row.ordinal))
    children = [(1, oid, ROLE[0] if r.command.side > 0 else ROLE[1] if r.command.price == 110 else ROLE[2],
                 r.filled, r.working, r.working+r.submitted,
                 None if r.pending is None else r.pending[1], r.terminal is not None)
                for oid, r in known_orders.items()]
    return NS(schema_version=1, event_id=event.source[0] if event.source else ids("event", event.label),
              report_id=None if report is None else ids("report", report.label), at=event.at,
              microstep=event.step, phase=phase, actor=actor, clocks=[event.at]*3,
              dispatch_clocks=[event.at]*3, committed_operation_id=operation,
              balances=_wallet(wallet), known_balances=_wallet(received), positions=[], known_positions=[],
              orders=o, order_requests=requests, order_terminals=terminals,
              policies=[] if actor == "client" else [deepcopy(policy)],
              children=[] if actor == "client" else children)


def project(f, ids):
    """Project supplied snapshots and operation deltas, never decide or match."""
    commands = {c.cid: c for c in f.commands}
    orders, known_orders, reports, traces, snapshots, history, postings = {}, {}, [], [], [], [], []
    wallet = [[2000, 0, 0, 0, 0, 0, 0], [0]*7]
    received = deepcopy(wallet)
    operation, stopped, activated, triggered, known_at, actions = None, None, False, False, None, 0
    report_effects = {}
    history.append((0, 0, (0, 0, 0), deepcopy(wallet)))
    grids = iter(GRID)
    grid = next(grids, None)
    for event in f.events:
        while grid is not None and grid < event.at:
            history.append((grid, 4, (0, 0, 0), deepcopy(wallet)))
            grid = next(grids, None)
        if event.stop:
            stopped = event.stop
        for row in event.trace:
            if row[0] == "protection_activation":
                activated = True
            if row[0] == "trigger" and row[4] == 95:
                triggered = True
            traces.append(_trace(row, event.at, commands, ids))
        for cid in event.commands:
            c = commands[cid]
            actions += 1
            if c.side:
                orders[c.oid] = NS(command=c, accepted=0, filled=0, working=0, submitted=c.lots,
                    remainder=0, pending=(cid, "submit"), terminal=None, closed_at=None, ordinal=None,
                    reservation=None)
            else:
                orders[c.oid].pending = (cid, "cancel")
            known_orders = deepcopy(orders)
            traces.append(_trace(("command", None, cid, None, None, None, None, None), event.at, commands, ids))
        before = deepcopy(wallet)
        for label, changes in event.operations:
            operation = ids("operation", label)
            for c, bucket, old, new in changes:
                if wallet[c][bucket] != old:
                    raise ValueError("N07 authored posting continuity: "+label)
                wallet[c][bucket] = new
                postings.append((operation, operation, event.at, event.at, 0, c, bucket, old, new))
        if event.action != "feedback":
            for report in event.reports:
                r = orders[report.oid]
                r.accepted, r.filled, r.working, r.remainder = report.accepted, report.filled, report.working, report.remainder
                r.submitted, r.pending = 0, None
                if report.kind in (7, 10) or (report.kind == 2 and report.accepted == 0) or (
                        report.accepted and report.filled == report.accepted):
                    r.terminal = KINDS[report.kind]
                    r.closed_at, r.ordinal = event.at, ids("ordinal", report.label)
                if report.kind != 2:
                    reserve_labels = [label for label, _ in event.operations if "reserve" in label]
                    r.reservation = ids("operation", reserve_labels[-1]) if r.working and reserve_labels else None
                reports.append(report)
                report_effects[report.label] = [[wallet[c][b]-before[c][b] for b in range(7)] for c in range(2)]
                # Each report's effects are its own committed packet, not the
                # aggregate match event. The two future fills need separate deltas.
                if event.label == "match.future" and f.case == "G01":
                    lots = report.delta
                    report_effects[report.label] = [[lots*120, 0, 0, 0, 0, 0, 0],
                                                   [0, -lots, 0, 0, 0, 0, 0]]
            if event.reports:
                known_orders = deepcopy(orders)
        else:
            for report in event.reports:
                delta = report_effects[report.label]
                for c in range(2):
                    for b in range(7):
                        received[c][b] += delta[c][b]
        if event.action == "wake" or event.observed or (event.reports and event.action != "feedback"):
            known_at = event.at
        policy = _policy(known_orders, actions, known_at, stopped, activated, triggered)
        if f.variant != "default" and (event.action == "wake" or event.action == "feedback" or (
                event.action in ("arrival", "response", "expiry") and event.reports)):
            snapshots.append(_frontier(event, orders, known_orders, wallet, received, operation, policy, ids))
        identity = event.source or (ids("event", event.label), (1 << 63) | ids("event", event.label), 0)
        history.append((event.at, 1, identity, deepcopy(wallet)))
    while grid is not None:
        history.append((grid, 4, (0, 0, 0), deepcopy(wallet)))
        grid = next(grids, None)
    history.append((100, 5, (0, 0, 0), deepcopy(wallet)))
    return NS(orders=orders, reports=reports, traces=traces, frontiers=snapshots, history=history,
              postings=postings, wallet=wallet, policy=policy, actions=actions, labels=ids)


def _history(rows):
    data = {name: [] for name, *_ in HISTORY_LAYOUT}
    for key in ("account_offsets", "wallet_offsets", "position_offsets", "price_offsets"):
        data[key] = [0]
    for at, kind, identity, wallet in rows:
        nav = sum(wallet[0][:3])+100*sum(wallet[1][:3])
        data["clocks"].append((at,)*4)
        data["identities"].append(identity)
        for key, value in (("kinds", kind), ("nav", nav), ("valid", True), ("account_ids", 0),
                           ("account_nav", nav), ("account_valid", True), ("flow_counts", 0)):
            data[key].append(value)
        data["account_offsets"].append(len(data["account_ids"]))
        data["wallet_keys"].extend(((0, 0), (0, 1)))
        data["wallet_counts"].extend(deepcopy(wallet))
        data["wallet_offsets"].append(len(data["wallet_keys"]))
        data["position_offsets"].append(0)
        data["price_keys"].extend(((0, 0), (0, 1)))
        data["price_clocks"].extend(((0, 0, 1000),)*2)
        data["price_revisions"].extend((0, 0))
        data["price_values"].extend((1.0, 100.0))
        data["price_offsets"].append(len(data["price_keys"]))
    buffers = {name: _frozen(data[name], dtype, width, matrix=width > 1)
               for name, dtype, width in HISTORY_LAYOUT}
    header = dict(schema_version=1, complete=True, issues=[[] for _ in rows])
    return NS(header=header, buffers=buffers), NS(**deepcopy(header), **{k: v.reshape(-1) for k, v in buffers.items()})


def _orders(f, p, ids, audit):
    rows = {name: [] for name, *_ in ORDER_SCHEMA}
    def add(data, masks=None):
        for name, value in data.items():
            rows[name].append(value)
            if masks and name in masks:
                rows[name+"_valid"].append(masks[name])
    for c in f.commands:
        place = bool(c.side)
        add(dict(command_ids=(c.cid, c.oid, 77 if place else 0, 1 if place else 0),
            command_keys=(0, 0), command_times=(c.at, c.expiry or 0), command_counts=(c.lots, c.price),
            command_codes=(0 if place else 1, 0, int(place), 3 if c.expiry else 0),
            command_sides=c.side, command_flags=(c.side < 0, False)),
            dict(command_ids=(True, True, place, place), command_keys=(place, place),
                 command_times=(True, c.expiry is not None), command_counts=(place, place),
                 command_codes=(True, place, place, place), command_sides=place, command_flags=(place, place)))
    for oid, r in p.orders.items():
        c = r.command
        reason = {"Filled": 0, "Rejected": 1, "Canceled": 2, "Expired": 3}[r.terminal]
        add(dict(order_ids=(oid, 77, 1, 0, 0, r.ordinal), order_keys=(0, 0), order_sides=c.side,
            order_flags=(c.side < 0, False), order_terms=(c.lots, c.price),
            order_quantities=(c.lots, r.accepted, r.filled, r.accepted-r.filled, 0, 0, r.remainder, r.filled),
            order_times=(c.expiry or 0, r.closed_at, r.closed_at, r.closed_at),
            order_codes=(0, 1, 3 if c.expiry else 0, 4, 0, reason)),
            dict(order_ids=(True, True, True, False, False, True), order_terms=(True, True),
                 order_quantities=(True,)*8, order_times=(c.expiry is not None, True, True, True), order_codes=(True,)*6))
    watermark = {}
    for r in p.reports:
        rid = ids("report", r.label)
        if r.delta:
            watermark[r.oid] = rid
        mark = watermark.get(r.oid)
        add(dict(report_ids=(rid, r.oid, 77, r.cid, 1, mark or 0), report_keys=(0, 0), report_times=(r.at,)*3,
            report_quantities=(r.accepted, r.filled, r.working, r.remainder, r.filled),
            report_fill_delta_lots=r.delta, report_fill_price_ticks=r.price, report_fill_price_valid=bool(r.delta),
            report_codes=(r.kind, 1 if r.delta else 0), report_sides=1 if r.oid == 10000 else -1),
            dict(report_ids=(True,)*5+(mark is not None,), report_keys=(True, True), report_quantities=(True,)*5,
                 report_codes=(True, bool(r.delta)), report_sides=True))
        rows["report_definitions"].append((rid, 1))
    rows.update(instrument_revisions=[1], instrument_keys=[(0, 1, 0, 0)],
        instrument_keys_valid=[(True, True, True, False)], instrument_kinds=[0],
        instrument_counts=[(1, 100, 0, 1, 125)], instrument_counts_valid=[(True,)*5],
        instrument_quantum_coefficients=[(1, 1)], instrument_quantum_valid=[(True, True)],
        instrument_quantum_scales=[(0, 0)], account_operation_ptr=[0], definition_keys=[0],
        definition_ids=[1], definition_times=[(0, 0)], definition_tick_multiples=[1])
    value = _soa(ORDER_SCHEMA, rows, schema_version=1, profile_revision=1, report_mode_code=0,
        report_mode="Incremental", maximum_orders=32, maximum_reports_per_order=32,
        maximum_commands_per_callback=16, submit_latency_ns=0, cancel_latency_ns=2, amend_latency_ns=0,
        feedback_latency_ns=0, command_count=len(f.commands), order_count=len(p.orders), instrument_count=1,
        report_count=len(p.reports), original_fill_count=sum(bool(r.delta) for r in p.reports),
        correction_count=0, rejected_count=sum(r.kind == 2 for r in p.reports), callback_failed=False,
        reports_available=audit, account_report_count=0, delivered_account_report_count=0,
        command_early_rejections=[None]*len(f.commands), report_reasons=[r.reason for r in p.reports],
        instrument_quantum_exact=["1", "1"], fee_rate_exact=[], definition_aliases=["symbol:0"],
        enum_schema=deepcopy(ENUMS), packages=None, liquidity=None,
        business_responses=None if f.variant == "default" else deepcopy(f.responses),
        report_frontiers=None if f.variant == "default" else p.frontiers, algorithms=_algorithm(p, audit))
    if not audit:
        for name, *_ in ORDER_SCHEMA:
            if name.startswith(("report_", "account_report_", "account_operation_")):
                setattr(value, name, None)
        value.report_reasons = None
    return value


def _algorithm(p, audit):
    _, at, status, reason, q, protection = p.policy
    open_lots, virtual, committed, pending_stop, actions = protection
    rows = dict(task_ids=[(1, 1, 77, 10000, 10000, 1)], task_times=[(0, 0, 100, at, 100)],
        task_time_valid=[(True,)*5], task_values=[(10, q[1], q[6], q[2], q[3], q[4], q[5], q[7],
            open_lots, virtual, committed, pending_stop, 10, 10, q[7], 0, 0, 0, 0, actions)],
        child_ids=[(1, oid) for oid in p.orders],
        child_values=[(r.accepted, r.filled, r.filled, r.working, r.working+r.submitted) for r in p.orders.values()],
        trace_ids=[r[0] for r in p.traces], trace_id_valid=[r[1] for r in p.traces],
        trace_values=[r[2] for r in p.traces], trace_valid=[r[3] for r in p.traces])
    result = _soa(ALGORITHM_SCHEMA, rows, schema_version=1, audit_available=audit, locus=["native_modeled"],
        quantity_unit=["lots"], policy_kind=["bracket"], known_status=[status], actual_status=["COMPLETE"],
        reasons=[reason], trace_dropped=[0 if audit else len(p.traces)],
        child_roles=[ROLE[0] if r.command.side > 0 else ROLE[1] if r.command.price == 110 else ROLE[2]
                     for r in p.orders.values()], trace_kinds=[r[4] for r in p.traces],
        trace_descriptions=[r[5] for r in p.traces])
    if not audit:
        for name in ("child_ids", "child_values", "child_roles", "trace_ids", "trace_id_valid",
                     "trace_values", "trace_valid", "trace_kinds", "trace_descriptions"):
            setattr(result, name, None)
    return result


def result(case="G01", *, variant="literal", retention="audit", bindings=None, salt=0):
    if retention not in ("audit", "score", "compact"):
        raise ValueError("N07 unregistered retention")
    f, ids = facts(case, variant), Labels(bindings, salt=salt)
    p = project(f, ids)
    history, alias = _history(p.history)
    nav = sum(p.wallet[0][:3])+100*sum(p.wallet[1][:3])
    audit = retention == "audit"
    operations = [op for event in f.events for op, _ in event.operations]
    native = NS(schema_version=1, status="COMPLETE", nav=float(nav), collateral_adjusted_value=float(nav),
        valuation_issues=[], risk_discrepancies=[], accepted_operations=len(operations), duplicate_operations=0,
        posting_count=len(p.postings), audit_posting_rows=len(p.postings) if audit else 0,
        last_committed_operation=ids("operation", operations[-1]), order_execution=_orders(f, p, ids, audit),
        observation_history=alias, risk_summary=None, carry_visited=len(f.events), carry_observations=0,
        carry_shortfalls=0, carry_rejected=0, carry_pending_events=0,
        lifecycle_status="NO_OUTSTANDING_OBLIGATIONS", carry_outstanding=[], product_status=[],
        product_risk_as_of=None, product_risk_event_id=None, product_risk_base_nav=None,
        withdrawable_status="UNAVAILABLE_WITHOUT_QUALIFIED_RISK_PROFILE",
        available_margin_status="UNAVAILABLE_WITHOUT_QUALIFIED_RISK_PROFILE",
        fx_validity_schema=[("fx_validity_ids", "uint64", ["asset", "event_id", "source_id", "source_sequence"]),
            ("fx_validity_metadata", "int64", ["economic_at", "available_at", "received_at", "revision", "invalid_reason"])])
    for dtype, names in (
        ("int64", "position_lots position_realized_counts position_posting_keys position_posting_lots "
         "reservation_metadata reservation_resources capital_flows transfer_claims carry_trace carry_liquidity "
         "fx_validity_metadata product_trace_metadata product_pending_claims product_risk_metadata product_profile_metadata"),
        ("uint64", "reservation_metadata_u64 fx_validity_ids product_scenario_ids"),
        ("uint32", "position_keys product_basis_keys risk_unit_keys"),
        ("float64", "position_basis position_posting_basis risk_unit_values product_trace_basis product_trade_basis "
         "product_risk_values product_scenario_values product_profile_strike"),
        ("bool", "risk_unit_valid product_risk_valid product_scenario_valid")):
        for name in names.split():
            setattr(native, name, _frozen((), dtype))
    for name, dtype, values in (
        ("balance_keys", "uint32", [(0, 0), (0, 1)]), ("balance_counts", "int64", p.wallet),
        ("liquidity_counts", "int64", [(v[0], v[0], v[1], 0, 0) for v in p.wallet]),
        ("carry_liquidity", "int64", [(0, c, v[0], v[1], 0, 0, 0, 0, 0, 0)
                                     for c, v in enumerate(p.wallet)]),
        ("account_ids", "uint32", [0]), ("account_nav", "float64", [nav]),
        ("account_nav_valid", "bool", [True]),
        ("posting_metadata", "int64", [r[:7] for r in p.postings] if audit else []),
        ("posting_counts", "int64", [r[7:] for r in p.postings] if audit else [])):
        setattr(native, name, _frozen(values, dtype))
    return NS(native=native, observation_history=history, exception=None, capture_errors=[],
              metadata=dict(evidence="N07_AUTHORED_COMPLETE_SYNTHETIC_NOT_NATIVE", case=case,
                            variant=variant, retention=retention))
