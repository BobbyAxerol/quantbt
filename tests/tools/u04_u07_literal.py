"""Hand-specified pilot histories for oracle tests; not an execution model."""
from fractions import Fraction
from types import SimpleNamespace as NS
import numpy as np

from tools.q121_runtime.pilot164.oracle import _LAYOUTS, DAY
from tools.q121_runtime.request164.preflight import all_cases


def array(rows=(), dtype="int64"):
    return np.asarray(rows, dtype=dtype)


def literal(key):
    case = next(c for c in all_cases() if c.key == key)
    r = case.request; opening = r.opening_balances[0][2]
    if case.tuple_id == "U06":
        n = NS(schema_version=1, nav=49.2, collateral_adjusted_value=49.2, status="COMPLETE",
            valuation_issues=[], risk_discrepancies=[], balance_keys=array([0, 0], "uint32"),
            balance_counts=array([15000, 0, 0, 10000, 80, 0, 0]),
            account_ids=array([0], "uint32"), account_nav=array([49.2], "float64"),
            account_nav_valid=array([True], "bool"), posting_metadata=array([606003, 606003, 3*DAY, 3*DAY, 0, 0, 4]),
            posting_counts=array([0, 80]), posting_count=1, audit_posting_rows=1,
            last_committed_operation=606003, order_execution=None,
            risk_summary=None, risk_unit_keys=array([], "uint32"), risk_unit_values=array([], "float64"),
            risk_unit_valid=array([], "bool"), carry_trace=array(case.expected["carry_trace"]).ravel(),
            carry_liquidity=array(case.expected["carry_liquidity"]).ravel(),
            carry_visited=4, carry_observations=1, carry_rejected=0, carry_shortfalls=0, carry_pending_events=0,
            lifecycle_status="OUTSTANDING_OR_CENSORED", carry_outstanding=[
                "account0/currency0: debt=10000,interest=80,claim=0,payable=0,locked=0,cash=15000"])
        for name, dtype in (("position_keys", "uint32"), ("position_lots", "int64"),
            ("position_basis", "float64"), ("position_realized_counts", "int64"),
            ("position_posting_keys", "int64"), ("position_posting_lots", "int64"),
            ("position_posting_basis", "float64")):
            setattr(n, name, array([], dtype))
        history = None
    else:
        rejected = key == "U04-cash-19"
        initial_lots = -2 if case.tuple_id == "U05" else 0
        mark = 100 if case.tuple_id == "U07" else 10
        wallet = lambda a, reserve=0: (a, reserve, 0, opening[3], 0, 0, 0)
        if rejected:
            steps, positions = [], []
            state = lambda t: (opening, 0)
        elif case.tuple_id == "U04":
            steps = [(10, 2, opening, wallet(3000))]
            positions = [(10, 2, 0, -1, 0., 10.)]
            state = lambda t: (wallet(3000), -1) if t >= 2 else (opening, 0)
        elif case.tuple_id == "U05":
            steps = [(10, 8, opening, wallet(650, 50)),
                (11, 10, wallet(650, 50), wallet(700)),
                (12, 10, wallet(700), wallet(675)), (13, 10, wallet(675), wallet(650, 25))]
            positions = [(12, 10, -2, -1, 10., 10.)]
            state = lambda t: (wallet(650, 25), -1) if t >= 10 else (
                (wallet(650, 50), -2) if t >= 8 else (opening, -2))
        else:
            steps = [(10, 1, opening, wallet(2300, 200)),
                (11, 5, wallet(2300, 200), wallet(2500)),
                (12, 5, wallet(2500), wallet(2400)), (13, 5, wallet(2400), wallet(2300, 100)),
                (14, 7, wallet(2300, 100), wallet(2400))]
            positions = [(12, 5, 0, 1, 0., 100.)]
            state = lambda t: ((wallet(2400), 1) if t >= 7 else (wallet(2300, 100), 1)
                if t >= 5 else (wallet(2300, 200), 0) if t >= 1 else (opening, 0))
        terminal, lots = state(r.as_of)
        nav = Fraction(sum(terminal[:3]) - terminal[3], 100) + (lots * mark if case.tuple_id == "U04" else 0)
        n = NS(schema_version=1, nav=float(nav), collateral_adjusted_value=float(nav), status="COMPLETE",
            valuation_issues=[], risk_discrepancies=[], balance_keys=array([0, 0], "uint32"),
            balance_counts=array(terminal), position_keys=array([0, 0] if lots else [], "uint32"),
            position_lots=array([lots] if lots else []), position_basis=array([float(mark)] if lots else [], "float64"),
            position_realized_counts=array([0] if lots else []), account_ids=array([0], "uint32"),
            account_nav=array([float(nav)], "float64"), account_nav_valid=array([True], "bool"),
            posting_metadata=array([(op, op, at, at, 0, 0, k) for op, at, old, new in steps
                for k in range(7) if old[k] != new[k]]).ravel(),
            posting_counts=array([(old[k], new[k]) for op, at, old, new in steps
                for k in range(7) if old[k] != new[k]]).ravel(),
            position_posting_keys=array([(op, op, at, at, 0, 0) for op, at, *_ in positions]).ravel(),
            position_posting_lots=array([(before, after) for op, at, before, after, *_ in positions]).ravel(),
            position_posting_basis=array([(before, after) for op, at, old, new, before, after in positions], "float64").ravel(),
            last_committed_operation=steps[-1][0] if steps else None)
        n.posting_count = n.audit_posting_rows = n.posting_counts.size // 2
        im, mm = ((20 * abs(lots), 10 * abs(lots)) if case.tuple_id == "U04" else
            (5 * abs(lots), 4 * abs(lots)) if case.tuple_id == "U05" else (12 * abs(lots), 5 * abs(lots)))
        values = [float(nav), float(nav), abs(lots) * mark, im, mm, float(max(im-nav, 0)), float(max(mm-nav, 0)), 0.]
        status = "MarginBreach" if values[5] or values[6] else "SolventAndLiquid"
        unit = dict(zip(("nav", "eligible_collateral", "gross_exposure", "initial_margin", "maintenance_margin",
            "initial_shortfall", "maintenance_shortfall", "currency_shortfall_risk_value"), values))
        unit.update(account=0, status=status, profile_id=1, profile_revision=1 if case.tuple_id == "U04" else 2,
            issues=[], method="Scenario" if case.tuple_id == "U04" else "Gross",
            scenarios=[dict(scenario_id=1, nav=float(nav)-20*abs(lots), loss=20*abs(lots))] if case.tuple_id == "U04" else [])
        n.risk_summary = dict(schema_version=1, as_of=r.as_of, risk_currency=0,
            actual=dict(status=status, flags=dict(unavailable=False), units=[unit]))
        n.risk_unit_keys=array([0], "uint32");n.risk_unit_values=array(values, "float64")
        n.risk_unit_valid=array([True]*8, "bool")
        n.order_execution = order_literal(case)
        history = history_literal(case, state, mark)
    for name, width in (("capital_flows", 6), ("transfer_claims", 5), ("reservation_resources", 3)):
        setattr(n, name, array([]))
    n.reservation_metadata_u64=array([], "uint64")
    if case.tuple_id == "U05":
        n.reservation_metadata_u64=array([13, 0, 100000, 0], "uint64")
        n.reservation_resources=array([13, 0, 25])
    return case, NS(native=n, metadata=dict(financial_contract="native_currency_v1", backend="rust",
        retention="audit", valuation_asof_ns=r.as_of), observation_history=history)


def order_literal(case):
    o = NS(array_schema=[], enum_schema=[("report_kind", [(2, "Rejected"), (3, "Filled"), (7, "Canceled")])],
        reports_available=True, callback_failed=False, correction_count=0)
    for name, (dtype, columns) in _LAYOUTS.items():
        o.array_schema.append((name, dtype, len(columns), columns));setattr(o, name, array([], dtype))
        if name in ("report_ids", "report_codes", "report_quantities", "order_ids", "reserve_ids"):
            o.array_schema.append((name+"_valid", "bool", len(columns), columns))
            setattr(o, name+"_valid", array([], "bool"))
    reports = ({"U04-cash-19": [(10000, 1, 2)], "U04-cash-20": [(10000, 1, 1), (10000, 2, 3)],
        "U05-partial-one-lot": [(100000, 8, 1), (100000, 10, 3)],
        "U07-main-cancel-remainder": [(10000, 1, 1), (200000, 2, 2), (10001, 3, 2), (10000, 5, 3), (10000, 7, 7)]}[case.key])
    reason = "order risk initial deficit requires a nonreversing risk reduction"
    o.report_ids=array([(i+1, 10000 if cmd == 10001 else cmd, 10000 if cmd == 10001 else cmd,
        cmd, 1, 0) for i, (cmd, at, kind) in enumerate(reports)], "uint64").ravel()
    o.report_times=array([(at, at, at) for _, at, _ in reports]).ravel()
    o.report_codes=array([(kind, 1 if kind == 3 else 0) for _, _, kind in reports], "uint8").ravel()
    o.report_quantities=array([(2, 1, 1, 0, 1) if kind == 3 else (0, 0, 0, 0, 0) for _, _, kind in reports]).ravel()
    o.report_sides=array([-1 if case.tuple_id == "U04" else 1]*len(reports), "int8")
    o.report_fill_delta_lots=array([int(kind == 3) for _, _, kind in reports])
    o.report_fill_price_ticks=array([100 if case.tuple_id == "U07" else 10]*len(reports))
    o.report_fill_price_valid=array([kind == 3 for _, _, kind in reports], "bool")
    o.report_reasons=[reason if kind in (2, 7) else None for _, _, kind in reports]
    for name in ("report_ids", "report_codes", "report_quantities"):
        setattr(o, name+"_valid", np.ones_like(getattr(o, name), dtype="bool"))
    o.report_count=len(reports);o.original_fill_count=sum(kind == 3 for _, _, kind in reports)
    o.rejected_count=sum(kind == 2 for _, _, kind in reports)
    fee=25 if case.tuple_id == "U05" else 100 if case.tuple_id == "U07" else 0
    for name, dtype, values in (("report_fee_report_ids", "uint64", [i+1 for i, (_, _, kind) in enumerate(reports) if kind == 3] if fee else []),
        ("report_fee_currencies", "uint32", [0] if fee else []), ("report_fee_counts", "int64", [fee] if fee else [])):
        setattr(o, name, array(values, dtype))
    ids = [100000] if case.tuple_id == "U05" else [10000, 200000] if case.tuple_id == "U07" else [10000]
    o.order_count=len(ids);o.order_ids=array([(oid, oid, 1, 13 if case.tuple_id == "U05" else 0, 0, 0) for oid in ids], "uint64").ravel()
    o.order_ids_valid=np.ones_like(o.order_ids, dtype="bool")
    o.order_quantities=array([(2, 2, 1, 1, 1, 0, 0, 1) if case.tuple_id == "U05" else
        (2, 2, 1, 1, 0, 0, 1, 1) if oid == 10000 and case.tuple_id == "U07" else (0,)*8 for oid in ids]).ravel()
    o.order_codes=array([(0, 1, 0, 3, 0, 0) if case.tuple_id == "U05" else (0, 1, 0, 4, 0, 2) for oid in ids], "uint8").ravel()
    if case.tuple_id == "U05":
        o.reserve_ids=array([100000, 13], "uint64");o.reserve_ids_valid=array([True, True], "bool")
        o.reserve_currencies=array([0], "uint32");o.reserve_counts=array([25])
    return o


def history_literal(case, state, mark):
    r=case.request
    from tools.q121_runtime.request164.preflight import input_events
    timeline=[(0, 0, 0, 0, 0, (0, 0, 0), 0)]
    for e in input_events(r):
        if e.available_at <= r.as_of:
            timeline.append((e.available_at, 1, e.economic_at, e.available_at, e.received_at,
                (e.event_id, e.source_id, e.source_sequence), e.available_at-1))
            timeline.append((e.available_at, 1, e.available_at, e.available_at, e.available_at,
                None, e.available_at))
    if case.tuple_id == "U05":
        timeline.append((8, 1, 8, 8, 8, None, 8))
    for t in r.observation_plan.grid_times:
        timeline.append((t, 4, t, t, t, (0, 0, 0), t))
    timeline.append((r.as_of, 5, r.as_of, r.as_of, r.as_of, (0, 0, 0), r.as_of))
    timeline.sort(key=lambda row: (row[0], row[1]))
    b={name: [] for name in ("clocks", "identities", "kinds", "nav", "valid", "flow_counts",
        "wallet_keys", "wallet_counts", "position_keys", "position_lots", "position_basis", "position_value", "position_valid",
        "account_ids", "account_nav", "account_valid", "price_keys", "price_clocks", "price_values", "price_revisions")}
    for name in ("wallet", "position", "account", "price"):
        b[name+"_offsets"]=[0]
    generated = 0
    for at, kind, econ, avail, recv, ident, state_at in timeline:
        if ident is None:
            event_id = (2 << 56) | generated
            ident = (event_id, (1 << 63) | event_id, 0)
            generated += 1
        wallet, lots=state(state_at)
        value=lots*mark if case.tuple_id == "U04" else 0.
        nav=(sum(wallet[:3])-wallet[3])/100+value
        b["clocks"].append((at, econ, avail, recv));b["identities"].append(ident);b["kinds"].append(kind)
        b["nav"].append(nav);b["valid"].append(True);b["flow_counts"].append(0)
        b["wallet_keys"].append((0, 0));b["wallet_counts"].append(wallet)
        b["account_ids"].append(0);b["account_nav"].append(nav);b["account_valid"].append(True)
        if lots:
            for name, val in (("position_keys", (0, 0)), ("position_lots", lots), ("position_basis", float(mark)),
                ("position_value", value), ("position_valid", True)):
                b[name].append(val)
        opening_product = case.tuple_id == "U04" and kind == 0
        witnesses = (r.fx[0],) if opening_product else (r.fx[0], r.marks[0])
        b["price_keys"].extend([(0, 0)] if opening_product else [(0, 0), (1, 0)])
        b["price_values"].extend([1.] if opening_product else [1., float(mark)])
        b["price_clocks"].extend([(p.economic_at, p.available_at, p.maximum_age_ns) for p in witnesses])
        b["price_revisions"].extend([p.revision for p in witnesses])
        for name, field in (("wallet", "wallet_keys"), ("position", "position_lots"), ("account", "account_ids"), ("price", "price_values")):
            b[name+"_offsets"].append(len(b[field]))
    for name, rows in b.items():
        dtype=("uint64" if name in ("identities", "price_revisions", "flow_counts") else "uint32"
            if name in ("wallet_keys", "position_keys", "account_ids", "price_keys") else "uint8" if name == "kinds"
            else "bool" if name.endswith("valid") else "float64" if name in (
                "nav", "account_nav", "position_basis", "position_value", "price_values") else "int64")
        b[name]=array(rows, dtype)
    return NS(buffers=b, header=dict(schema_version=1, complete=True, issues=[[] for _ in timeline]))
