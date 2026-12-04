"""Slow Q121-04 test oracle, never a production financial authority.

Only stdlib Decimal arithmetic and synthetic supplied facts are used. Balances
are resummed from the posting prefix at every observation. Linear average-cost
attribution uses pro-rata depletion of price cohorts, not Rust PositionBook.
No matching, admission, accrual calendar, margin, settlement, or TWR is modeled.

Fixture API: load_fixture(path), reference_trace(case), verify_case(case).
Expected dictionaries are explicit field witnesses, not complete native schemas.
The full returned snapshots can also be compared with a native trace adapter.
Nothing executes on import; verification must wait for the parent's resource plan.
"""

from decimal import Decimal, InvalidOperation, localcontext
import json
from pathlib import Path


ZERO = Decimal("0")
ONE = Decimal("1")
LEDGERS = (
    "assets", "principal", "interest", "receivable", "payable", "reserved",
    "fees", "interest_expense", "realized", "funding", "external",
)
NAV_SIGNS = {"assets": 1, "principal": -1, "interest": -1,
             "receivable": 1, "payable": -1}


def decimal(value):
    """Reject binary-float inputs and nonfinite financial amounts."""
    if not isinstance(value, (str, Decimal)):
        raise ValueError("financial amounts must be decimal strings or Decimal")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("invalid decimal amount") from exc
    if not result.is_finite():
        raise ValueError("finite decimal required")
    return result


def load_fixture(path):
    def reject_float(value):
        raise ValueError(f"JSON financial numbers must be strings: {value}")

    document = json.loads(Path(path).read_text(encoding="utf-8"),
                          parse_float=reject_float)
    if document["schema"] != "q12104.reference.v1":
        raise ValueError("unsupported reference fixture schema")
    return document


def _balances(opening, postings):
    totals = {name: {asset: decimal(amount) for asset, amount in
                     opening.get(name, {}).items()} for name in LEDGERS}
    for ledger, asset, amount in postings:
        totals[ledger][asset] = totals[ledger].get(asset, ZERO) + amount
    return totals


def _linear_pool(opening, fills, multiplier):
    # Retain entry cohorts and deplete every cohort proportionally on a close.
    lots = []
    if opening:
        lots.append((decimal(opening["quantity"]), decimal(opening["basis"])))
    realized = ZERO
    for fill in fills:
        quantity, price = decimal(fill["quantity"]), decimal(fill["price"])
        if not quantity or price <= ZERO:
            raise ValueError("nonzero contracts and positive fill price required")
        held = sum((q for q, _ in lots), ZERO)
        if held * quantity >= ZERO:
            lots.append((quantity, price))
            continue
        basis = sum((q * p for q, p in lots), ZERO) / held
        closed = min(abs(held), abs(quantity))
        sign = ONE if held > ZERO else -ONE
        realized += closed * sign * multiplier * (price - basis)
        retained = (abs(held) - closed) / abs(held)
        lots = [(q * retained, p) for q, p in lots if q * retained]
        residual = quantity + sign * closed
        if residual:
            lots.append((residual, price))
    quantity = sum((q for q, _ in lots), ZERO)
    basis = sum((q * p for q, p in lots), ZERO) / quantity if quantity else ZERO
    return quantity, basis, realized


def _fee(event):
    amount = decimal(event.get("fee_amount", "0"))
    if not amount:
        return []
    asset = event["fee_asset"]
    return [("assets", asset, -amount), ("fees", asset, amount)]


def _operation_postings(event):
    kind = event["kind"]
    if kind == "spot_fill":
        quantity, price = decimal(event["quantity"]), decimal(event["price"])
        if not quantity or price <= ZERO or event["base"] == event["quote"]:
            raise ValueError("signed nonzero base quantity and positive quote price required")
        postings = [("assets", event["base"], quantity),
                    ("assets", event["quote"], -quantity * price)] + _fee(event)
        release = decimal(event.get("release_reserved", "0"))
        if release:
            postings.append(("reserved", event["quote"], -release))
        return postings
    asset, amount = event["asset"], decimal(event["amount"])
    if kind == "fee":
        return [("assets", asset, -amount), ("fees", asset, amount)]
    if kind == "funding_cashflow":
        return [("assets", asset, amount), ("funding", asset, amount)]
    if amount <= ZERO:
        raise ValueError("positive operation amount required")
    coefficients = {
        "borrow": {"assets": 1, "principal": 1},
        "accrue_interest": {"interest": 1, "interest_expense": 1},
        "capitalize_interest": {"principal": 1, "interest": -1},
        "pay_interest": {"assets": -1, "interest": -1},
        "repay_principal": {"assets": -1, "principal": -1},
        "reserve": {"reserved": 1},
        "release": {"reserved": -1},
        "recognize_receivable": {"receivable": 1},
        "pay_receivable": {"assets": 1, "receivable": -1},
    }
    return [(ledger, asset, amount * sign)
            for ledger, sign in coefficients[kind].items()]


def _snapshot(case, postings, fills, fx, marks):
    balances = _balances(case["opening"], postings)
    native = {}
    for ledger, sign in NAV_SIGNS.items():
        for asset, amount in balances[ledger].items():
            native[asset] = native.get(asset, ZERO) + sign * amount
    positions, missing = {}, set()
    for instrument, profile in case.get("linear_instruments", {}).items():
        quantity, basis, realized = _linear_pool(
            case.get("opening_positions", {}).get(instrument),
            [row for row in fills if row.get("instrument") == instrument
             and row["kind"] == "linear_fill"],
            decimal(profile["multiplier"]),
        )
        upl = ZERO
        if quantity:
            if instrument not in marks:
                missing.add("mark:" + instrument)
                upl = None
            else:
                upl = quantity * decimal(profile["multiplier"]) * (marks[instrument] - basis)
        if upl is not None:
            asset = profile["settlement_asset"]
            native[asset] = native.get(asset, ZERO) + upl
        positions[instrument] = dict(quantity=quantity, basis=basis, upl=upl,
                                     realized=realized)
    nav = ZERO
    for asset, amount in native.items():
        if amount:
            if asset not in fx:
                missing.add("fx:" + asset)
            else:
                nav += amount * fx[asset]
    available = {asset: balances["assets"].get(asset, ZERO)
                 - balances["reserved"].get(asset, ZERO)
                 for asset in balances["assets"].keys() | balances["reserved"].keys()}
    return dict(**balances, available=available, positions=positions,
                net_native=native, nav=None if missing else nav,
                valuation_status="MISSING_INPUT" if missing else "VALID",
                missing_inputs=sorted(missing), fill_count=len(fills))


def reference_trace(case):
    """Return opening plus one snapshot per row, in explicit tape order.

    Positive spot quantities buy base; positive linear quantities buy contracts.
    FX is reporting currency per asset unit. Fees are supplied signed costs.
    Funding is a supplied signed cash receipt, never a calculated entitlement.
    Capital transfer endpoints define externality relative to scope_members.
    Failure markers describe expected boundaries; they do not simulate faults.
    """
    with localcontext() as context:
        context.prec = 50
        report = case["reporting_asset"]
        fx = {asset: decimal(rate) for asset, rate in case.get("fx", {}).items()}
        if report in fx and fx[report] != ONE:
            raise ValueError("reporting asset FX must equal one")
        fx[report] = ONE
        if any(rate <= ZERO for rate in fx.values()):
            raise ValueError("positive FX required")
        marks = {name: decimal(mark) for name, mark in case.get("marks", {}).items()}
        postings, fills, seen, discrepancies = [], [], {}, []
        capital_reporting = ZERO
        audit_status = "COMPLETE"
        opening = _snapshot(case, postings, fills, fx, marks)
        baseline = opening["nav"]
        opening.update(operation_id="opening", status="OPENING", audit_status=audit_status,
                       external_flow_reporting=ZERO,
                       pnl_ex_external=ZERO if baseline is not None else None,
                       risk_discrepancies=[], postings=[])
        trace, previous = [opening], None
        for event in case["events"]:
            posting_start = len(postings)
            order = event["timestamp_ns"], event["sequence"]
            if any(type(part) is not int for part in order) or (previous is not None and order <= previous):
                raise ValueError("strictly ordered integer timestamp/sequence required")
            previous = order
            kind = event["kind"]
            source = event.get("source_event_id", event["operation_id"])
            signature = {key: value for key, value in event.items() if key not in
                         {"operation_id", "timestamp_ns", "sequence", "expected", "note"}}
            status = "COMMITTED"
            if source in seen:
                if signature != seen[source]:
                    raise ValueError("conflicting source revision requires explicit correction")
                status = "DUPLICATE_IGNORED"
            else:
                seen[source] = signature
                if kind == "fx":
                    rate = decimal(event["reporting_per_unit"])
                    if rate <= ZERO or (event["asset"] == report and rate != ONE):
                        raise ValueError("positive FX and identity reporting rate required")
                    fx[event["asset"]] = rate
                    status = "VALUED"
                elif kind == "mark":
                    price = decimal(event["price"])
                    if price <= ZERO:
                        raise ValueError("positive linear mark required")
                    marks[event["instrument"]] = price
                    status = "VALUED"
                elif kind == "capital_flow":
                    members = set(case["scope_members"])
                    direction = int(event["destination"] in members) - int(event["source"] in members)
                    asset, amount = event["asset"], decimal(event["amount"])
                    if amount <= ZERO:
                        raise ValueError("positive transfer amount required")
                    if direction:
                        postings.extend([("assets", asset, direction * amount),
                                         ("external", asset, direction * amount)])
                        capital_reporting += direction * amount * fx[asset]
                elif kind == "linear_fill":
                    profile = case["linear_instruments"][event["instrument"]]
                    before = _snapshot(case, postings, fills, fx, marks)
                    fills.append(event)
                    after = _snapshot(case, postings, fills, fx, marks)
                    instrument, asset = event["instrument"], profile["settlement_asset"]
                    realized = after["positions"][instrument]["realized"] - before["positions"][instrument]["realized"]
                    postings.extend([("assets", asset, realized), ("realized", asset, realized)])
                    postings.extend(_fee(event))
                elif kind in {"proposal_rejected", "precommit_failure", "audit_failure"}:
                    status = {"proposal_rejected": "REJECTED",
                              "precommit_failure": "ROLLED_BACK",
                              "audit_failure": "AUDIT_INCOMPLETE"}[kind]
                    if kind == "audit_failure":
                        audit_status = "AUDIT_INCOMPLETE"
                else:
                    postings.extend(_operation_postings(event))
                    if kind == "spot_fill":
                        fills.append(event)
                if kind in {"linear_fill", "spot_fill"} and event.get("risk_discrepancy"):
                    discrepancies.append(source)
                    status = "COMMITTED_WITH_RISK_DISCREPANCY"
            state = _snapshot(case, postings, fills, fx, marks)
            pnl = state["nav"] - baseline - capital_reporting if state["nav"] is not None and baseline is not None else None
            state.update(operation_id=event["operation_id"], status=status,
                         audit_status=audit_status, external_flow_reporting=capital_reporting,
                         pnl_ex_external=pnl, risk_discrepancies=list(discrepancies),
                         postings=[dict(ledger=ledger, asset=asset, amount=amount)
                                   for ledger, asset, amount in postings[posting_start:]])
            trace.append(state)
        return trace


def _compare(actual, expected, path):
    if isinstance(expected, dict):
        for key, value in expected.items():
            if key not in actual:
                raise AssertionError(f"{path}.{key}: missing field")
            _compare(actual[key], value, f"{path}.{key}")
    elif isinstance(actual, Decimal):
        if actual != decimal(expected):
            raise AssertionError(f"{path}: expected {expected}, got {actual}")
    elif actual != expected:
        raise AssertionError(f"{path}: expected {expected!r}, got {actual!r}")


def verify_case(case):
    """Check explicit hand witnesses; return full trace for native comparison."""
    trace = reference_trace(case)
    _compare(trace[0], case["opening_expected"], case["case_id"] + ".opening")
    for state, event in zip(trace[1:], case["events"]):
        _compare(state, event["expected"], case["case_id"] + "." + event["operation_id"])
    return trace
