"""Independent, stdlib-only Q121-05 expected-value arithmetic.

API: load_fixture(path), reference_trace(case), verify_case(case).
Nothing runs on import. Execution/qualification awaits the parent's resource plan.
All financial inputs/outputs are Decimal strings; integer clocks/counts are exact.

This is a bounded synthetic reference, not a second production ledger. It has no
native/QuantBT imports, matcher, scheduler, strategy, admission, currency routing,
checkpoint implementation, or financial API. Explicit rows supply their own
before-state; pending-operation rows supply both snapshots, not executable orders.
The 120-day schedule is an analytical expansion of a declared constant-rate law.
Its output is plain expected data for a later native/public-route adapter.
Literal fixture witnesses are distinct from calculated rows. Self-consistency of
these witnesses is not evidence that any native implementation has passed.
"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, ROUND_DOWN, localcontext
import json
from pathlib import Path


PRECISION = 512
ZERO = Decimal("0")
ONE = Decimal("1")
ROUNDINGS = {"ROUND_HALF_EVEN": ROUND_HALF_EVEN, "ROUND_DOWN": ROUND_DOWN}


def decimal(value):
    """Reject binary floats, implicit numeric units, NaN, and infinity."""
    if not isinstance(value, (str, Decimal)):
        raise ValueError("financial values must be Decimal or decimal strings")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("invalid decimal string") from exc
    if not result.is_finite():
        raise ValueError("finite decimal required")
    return result


def _positive(value):
    result = decimal(value)
    if result <= ZERO:
        raise ValueError("positive value required")
    return result


def _nonnegative(value):
    result = decimal(value)
    if result < ZERO:
        raise ValueError("nonnegative value required")
    return result


def _rounded(value, case, field="amount_quantum"):
    quantum = _positive(case[field])
    return (value / quantum).quantize(ONE, rounding=ROUNDINGS[case["rounding"]]) * quantum


def _strings(value):
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dict):
        return {key: _strings(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_strings(item) for item in value]
    return value


def load_fixture(path):
    """Read plain JSON only; do not execute calculations or import a runtime."""
    def reject_number(value):
        raise ValueError(f"noninteger JSON numbers must be decimal strings: {value}")

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    document = json.loads(
        Path(path).read_text(encoding="utf-8"), parse_float=reject_number,
        parse_constant=reject_number, object_pairs_hook=unique_object,
    )
    if document["schema"] != "q12105.reference.v1":
        raise ValueError("unsupported carry reference schema")
    if document["numeric_contract"]["intermediate_decimal_precision"] != PRECISION:
        raise ValueError("fixture precision differs from reference precision")
    return document


def _funding(case):
    rows, seen, total = [], {}, ZERO
    for event in case["events"]:
        row = {"event_id": event["event_id"], "economic_second": event["economic_second"],
               "sequence": event["sequence"]}
        if event["rate_unit"] != "decimal_per_event":
            raise ValueError("funding rate must be explicitly decimal_per_event")
        if event["kind"] == "rate_observation":
            decimal(event["rate"])
            if event["available_second"] > event["economic_second"]:
                raise ValueError("observation is not available at this event")
            row.update(status="OBSERVED_ONLY", amount=ZERO, cash_delta=ZERO)
        elif event["kind"] == "funding_settlement":
            if max(event["entitlement_second"], event["final_rate_available_second"]) > event["economic_second"]:
                raise ValueError("settlement precedes its supplied entitlement/rate fact")
            quantity = decimal(event["actual_eligible_contracts"])
            requested = decimal(event["requested_contracts"])
            multiplier = _positive(event["base_per_contract"])
            price = _positive(event["quote_per_base"])
            rate = decimal(event["final_rate"])
            raw = -quantity * multiplier * price * rate
            booked = _rounded(raw, case)
            intended = _rounded(-requested * multiplier * price * rate, case)
            identity = tuple(event[key] for key in (
                "run_id", "account_id", "instrument_id", "settlement_id", "profile_id"))
            signature = tuple(event[key] for key in (
                "revision", "currency", "actual_eligible_contracts", "requested_contracts",
                "base_per_contract", "quote_per_base", "final_rate", "rate_unit",
                "entitlement_second", "final_rate_available_second"))
            if identity in seen:
                if signature != seen[identity]:
                    raise ValueError("conflicting settlement requires an explicit correction")
                amount, status = ZERO, "DUPLICATE_IGNORED"
            else:
                seen[identity] = signature
                amount, status = booked, "SETTLED"
            row.update(status=status, raw_amount=raw, entitled_amount=booked,
                       amount=amount, cash_delta=amount,
                       requested_counterfactual_amount=intended,
                       completion_shortfall_amount=intended - booked)
        else:
            raise ValueError("unsupported funding reference event")
        total += row["cash_delta"]
        row.update(funding_total=total, cash=_nonnegative(case["opening_cash"]) + total)
        rows.append(row)
    return rows


def _debt_snapshot(cash, principal, interest, expense):
    return dict(cash=cash, principal=principal, interest=interest,
                expense_total=expense, debt_total=principal + interest,
                nav=cash - principal - interest)


def _daily_debt(case):
    """Closed-form daily witnesses, not an accrual loop shared with native code."""
    count = case["days"]
    if type(count) is not int or not 1 <= count <= 120:
        raise ValueError("this reference is bounded to 1..120 daily events")
    if case["rate_unit"] != "decimal_per_day":
        raise ValueError("explicit decimal_per_day required, not APR/APY")
    principal, rate = _positive(case["principal"]), _nonnegative(case["daily_rate"])
    cash, capitalized = _nonnegative(case["opening_cash"]), case["daily_capitalization"]
    if type(capitalized) is not bool:
        raise ValueError("daily_capitalization must be a boolean")
    rows = []
    for day in range(1, count + 1):
        prior = principal * (ONE + rate) ** (day - 1) if capitalized else principal
        raw = prior * rate
        amount = _rounded(raw, case)
        if capitalized and amount != raw:
            raise ValueError("closed-form capitalization requires exact per-event lattice")
        interest = amount if capitalized else amount * day
        expense = prior + amount - principal if capitalized else interest
        state = _debt_snapshot(cash, prior, interest, expense)
        row = dict(event_id=f"day-{day:03d}-accrue", day=day,
                   economic_second=day * 86400, sequence=0, kind="accrue",
                   raw_amount=raw, amount=amount, cash_delta=ZERO,
                   nav_delta=-amount, **state)
        if not capitalized:
            row.update(raw_prefix_interest=raw * day,
                       aggregate_rounded_interest=_rounded(raw * day, case))
        rows.append(row)
        if capitalized:
            rows.append(dict(
                event_id=f"day-{day:03d}-capitalize", day=day,
                economic_second=day * 86400, sequence=1, kind="capitalize",
                amount=amount, cash_delta=ZERO, nav_delta=ZERO,
                **_debt_snapshot(cash, prior + amount, ZERO, expense),
            ))
    return rows


def _debt_event(case, event):
    if case["rate_unit"] != "decimal_per_day":
        raise ValueError("explicit decimal_per_day required, not APR/APY")
    before = event["before"]
    cash, principal, interest, expense = (
        _nonnegative(before[key]) for key in ("cash", "principal", "interest", "expense_total"))
    old_nav = cash - principal - interest
    rate = _nonnegative(before["daily_rate"])
    amount = interest_paid = principal_paid = ZERO
    status = "APPLIED"
    if event["kind"] == "accrue":
        days = event["elapsed_days"]
        if type(days) is not int or days <= 0:
            raise ValueError("positive integer elapsed_days required")
        daily = principal * rate
        # Only aggregate an interval when every daily posting is exactly on-grid.
        if _rounded(daily, case) != daily:
            raise ValueError("interval is not daily-rounding-equivalent; supply daily rows")
        amount = daily * days
        interest += amount
        expense += amount
    elif event["kind"] == "rate_change":
        rate = _nonnegative(event["new_daily_rate"])
        status = "RATE_CHANGED_NO_POSTING"
    elif event["kind"] == "repay_interest_first":
        requested = _positive(event["requested_payment"])
        if requested != _rounded(requested, case):
            raise ValueError("payment must lie on the currency lattice")
        if requested > cash:
            status = "BLOCKED_CURRENCY_SHORTFALL"
        elif requested > principal + interest:
            raise ValueError("overpayment is outside this reference profile")
        else:
            interest_paid = min(requested, interest)
            principal_paid = requested - interest_paid
            cash -= requested
            interest -= interest_paid
            principal -= principal_paid
            amount = requested
    else:
        raise ValueError("unsupported debt witness operation")
    state = _debt_snapshot(cash, principal, interest, expense)
    return dict(status=status, amount=amount, daily_rate=rate,
                interest_paid=interest_paid, principal_paid=principal_paid,
                nav_delta=state["nav"] - old_nav, **state)


def _yield_value(state, price):
    underlying = (state["units"] * state["ratio"] + state["base_cash"]
                  + state["reward_claim"] - state["base_debt"])
    return underlying * price, underlying + state["hedge_base"]


def _yield_event(case, event):
    state = {key: decimal(event["before"][key]) for key in (
        "units", "ratio", "base_cash", "reward_claim", "base_debt", "hedge_base")}
    if any(state[key] < ZERO for key in state if key != "hedge_base") or state["ratio"] <= ZERO:
        raise ValueError("invalid synthetic receipt state")
    price = _positive(case["quote_per_base"])
    before_nav, before_delta = _yield_value(state, price)
    reward = payment = ZERO
    if event["kind"] == "growth":
        rate = _nonnegative(event["period_yield_decimal"])
        model = case["yield_model"]
        if model == "distribution":
            reward = _rounded(state["units"] * state["ratio"] * rate, case)
            state["reward_claim"] += reward
        elif model == "rebase":
            units = _rounded(state["units"] * (ONE + rate), case, "unit_quantum")
            reward = (units - state["units"]) * state["ratio"]
            state["units"] = units
        elif model == "share_rate":
            ratio = _rounded(state["ratio"] * (ONE + rate), case, "ratio_quantum")
            reward = state["units"] * (ratio - state["ratio"])
            state["ratio"] = ratio
        else:
            raise ValueError("unsupported yield model")
    elif event["kind"] == "ratio_update":
        if case["yield_model"] != "share_rate":
            raise ValueError("ratio updates require the fixed-unit/share-rate profile")
        ratio = _positive(event["new_ratio"])
        if ratio != _rounded(ratio, case, "ratio_quantum"):
            raise ValueError("published ratio must lie on its declared lattice")
        reward = state["units"] * (ratio - state["ratio"])
        state["ratio"] = ratio
    elif event["kind"] == "payment":
        if case["yield_model"] != "distribution":
            raise ValueError("no duplicate cash reward for rebase/share growth")
        payment = _positive(event["paid_base"])
        if payment > state["reward_claim"] or payment != _rounded(payment, case):
            raise ValueError("payment exceeds claim or is off-grid")
        state["reward_claim"] -= payment
        state["base_cash"] += payment
    elif event["kind"] != "valuation_only":
        raise ValueError("unsupported receipt witness")
    nav, delta = _yield_value(state, price)
    return dict(**state, recognized_yield_base=reward, payment_base=payment,
                spendable_base=state["base_cash"], nav=nav, nav_delta=nav - before_nav,
                delta_base=delta, delta_change=delta - before_delta)


def _pending_value(case, state):
    values = {key: _nonnegative(value) for key, value in state.items()}
    if case["operation_family"] == "transfer":
        if set(values) != {"source_available", "source_locked", "claim", "destination_available"}:
            raise ValueError("transfer snapshot needs four disjoint ownership buckets")
        units = sum(values.values(), ZERO)
        spendable = {"source": values["source_available"],
                     "destination": values["destination_available"]}
        claim = values["claim"]
    elif case["operation_family"] == "redemption":
        if set(values) != {"receipt_available", "receipt_locked", "claim_base", "underlying_available"}:
            raise ValueError("redemption snapshot needs four disjoint ownership buckets")
        units = ((values["receipt_available"] + values["receipt_locked"])
                 * _positive(case["base_per_receipt"]) + values["claim_base"]
                 + values["underlying_available"])
        spendable = {"receipt": values["receipt_available"],
                     "underlying": values["underlying_available"]}
        claim = values["claim_base"]
    else:
        raise ValueError("unsupported pending-operation family")
    return units * _positive(case["quote_per_base"]), spendable, claim


def _pending_event(case, event):
    before_nav, _, _ = _pending_value(case, event["before"])
    nav, spendable, claim = _pending_value(case, event["after"])
    fee = _nonnegative(event["fee_base"])
    if fee != _rounded(fee, case):
        raise ValueError("fee must lie on the base-asset lattice")
    row = dict(nav=nav, nav_delta=nav - before_nav, spendable=spendable,
               outstanding_claim_base=claim, fee_base=fee,
               conservation_residual=nav - before_nav + fee * _positive(case["quote_per_base"]))
    if "spend_request" in event:
        request = event["spend_request"]
        available = spendable[request["bucket"]]
        requested = _positive(request["amount"])
        row.update(spend_allowed=requested <= available,
                   shortfall=max(ZERO, requested - available))
    return row


def reference_trace(case):
    """Calculate expected rows only; never call or mutate a native account."""
    with localcontext() as context:
        context.prec = PRECISION
        context.rounding = ROUND_HALF_EVEN
        kind = case["kind"]
        if kind == "funding":
            rows = _funding(case)
        elif kind == "daily_debt":
            rows = _daily_debt(case)
        else:
            calculator = {"debt_events": _debt_event, "yield": _yield_event,
                          "pending": _pending_event}[kind]
            rows = [dict(event_id=event["event_id"], economic_second=event["economic_second"],
                         sequence=event["sequence"], **calculator(case, event))
                    for event in case["events"]]
        previous, ids = None, set()
        for row in rows:
            order = row["economic_second"], row["sequence"]
            if any(type(value) is not int for value in order) or (previous is not None and order <= previous):
                raise ValueError("explicit strictly increasing clock/phase order required")
            if row["event_id"] in ids:
                raise ValueError("witness row IDs must be unique, including replay deliveries")
            previous = order
            ids.add(row["event_id"])
        return _strings(rows)


def _assert_witness(actual, expected, path):
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            raise AssertionError(f"{path}: expected a mapping")
        for key, value in expected.items():
            if key not in actual:
                raise AssertionError(f"{path}.{key}: missing field")
            _assert_witness(actual[key], value, f"{path}.{key}")
    elif isinstance(expected, str) and isinstance(actual, str):
        try:
            equal = decimal(actual) == decimal(expected)
        except ValueError:
            equal = actual == expected
        if not equal:
            raise AssertionError(f"{path}: {actual!r} != {expected!r}")
    elif type(actual) is not type(expected) or actual != expected:
        raise AssertionError(f"{path}: {actual!r} != {expected!r}")


def verify_case(case):
    """Check literal witnesses when execution is approved; not a native test."""
    rows = reference_trace(case)
    by_id = {row["event_id"]: row for row in rows}
    for event in case.get("events", []):
        _assert_witness(by_id[event["event_id"]], event["expected"],
                        case["case_id"] + ":" + event["event_id"])
    for event_id, witness in case.get("schedule_witnesses", {}).items():
        _assert_witness(by_id[event_id], witness, case["case_id"] + ":" + event_id)
    if "expected_row_count" in case and len(rows) != case["expected_row_count"]:
        raise AssertionError(f"{case['case_id']}: unexpected expanded row count")
    return rows
