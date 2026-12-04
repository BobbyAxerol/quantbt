"""Independent public-synthetic Q121-06 arithmetic, not a runtime ledger.

API: load_fixture(path), reference_case(case). Nothing runs on import.
Each result is calculated from supplied inputs, never from literal ``expected``
witnesses. Financial results are exact decimal strings or reduced fractions;
clocks/counts are integers. This module imports only the standard library.
Expected objects are subset witnesses; compare numeric strings by rational
value rather than by decimal/fraction spelling, and compare array order exactly.

No QuantBT imports, matching, strategy, market download, venue rules, margin,
calendar, correction/replay engine, or qualification is implemented here.
The two-state European model is an explicitly synthetic, zero-rate, equal-weight
payoff average. It is not Black-Scholes, a calibrated surface, or an executable
quote. Finite differences freeze positions, wallet, liabilities and model inputs.
Literal expectations and reference arithmetic are NOT evidence of runtime PASS.
Execution, including any comparison with these fixtures, is deliberately deferred.
"""

from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
import json
from pathlib import Path


SCHEMA = "q12106.reference.v1"
ZERO = Fraction(0)


def rational(value):
    """Accept exact strings/Decimal/Fraction, never floats or implicit units."""
    if isinstance(value, Fraction):
        return value
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("NONFINITE_AMOUNT")
        return Fraction(value)
    if not isinstance(value, str):
        raise ValueError("EXACT_STRING_REQUIRED")
    try:
        result = Fraction(value)
    except (ValueError, ZeroDivisionError, InvalidOperation) as exc:
        raise ValueError("INVALID_EXACT_AMOUNT") from exc
    return result


def _positive(value):
    result = rational(value)
    if result <= ZERO:
        raise ValueError("STRICT_POSITIVE_REQUIRED")
    return result


def _nonnegative(value):
    result = rational(value)
    if result < ZERO:
        raise ValueError("NONNEGATIVE_REQUIRED")
    return result


def _strings(value):
    if isinstance(value, Fraction):
        remaining, twos, fives = value.denominator, 0, 0
        while remaining % 2 == 0:
            remaining //= 2
            twos += 1
        while remaining % 5 == 0:
            remaining //= 5
            fives += 1
        if remaining != 1:
            return str(value)
        with localcontext() as context:
            context.prec = max(96, len(str(abs(value.numerator))) + twos + fives + 2)
            rendered = format(Decimal(value.numerator) / Decimal(value.denominator), "f")
        return rendered.rstrip("0").rstrip(".") if "." in rendered else rendered
    if isinstance(value, dict):
        return {key: _strings(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_strings(item) for item in value]
    return value


def load_fixture(path):
    """Read JSON only; loading never calculates or validates runtime behavior."""
    def reject_number(value):
        raise ValueError("JSON financial numbers must be exact strings: " + value)

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key: " + key)
            result[key] = value
        return result

    document = json.loads(Path(path).read_text(encoding="utf-8"),
                          parse_float=reject_number, parse_constant=reject_number,
                          object_pairs_hook=unique_object)
    if document["schema"] != SCHEMA:
        raise ValueError("UNSUPPORTED_FIXTURE_SCHEMA")
    return document


def _claim_fields(claim):
    return {"signed_claim": claim, "receivable": max(ZERO, claim),
            "payable": max(ZERO, -claim)}


def linear_snapshot(wallet, quantity, multiplier, basis, mark, claim=ZERO):
    """Linear signed-price law only; profile domain admission is separate."""
    cash, q, m = rational(wallet), rational(quantity), _positive(multiplier)
    price, pending = rational(mark), rational(claim)
    cost = rational(basis) if basis is not None else None
    if q and cost is None:
        raise ValueError("MISSING_BASIS")
    upl = q * m * (price - cost) if q else ZERO
    return dict(wallet=cash, available_cash=cash, contracts=q, basis=cost,
                upl=upl, nav=cash + pending + upl, **_claim_fields(pending))


def _linear(case):
    inputs = case["inputs"]
    cash, q = rational(inputs["wallet"]), rational(inputs["contracts"])
    m, basis = _positive(inputs["base_per_contract"]), rational(inputs["basis"])
    opening, mark, claim = cash, basis, ZERO
    fills, rows = inputs["opening_fill_count"], []
    for event in case["events"]:
        cash_delta = recognized = ZERO
        kind = event["kind"]
        if kind == "mark":
            mark = rational(event["price"])
        elif kind == "variation":
            mark = rational(event["price"])
            recognized = q * m * (mark - basis)
            basis = mark
            if event["payment"] == "IMMEDIATE":
                cash_delta = recognized
            elif event["payment"] == "DEFERRED":
                claim += recognized
            else:
                raise ValueError("UNSUPPORTED_PAYMENT_CONVENTION")
        elif kind == "payment":
            cash_delta = rational(event["amount"])
            if cash_delta * claim < ZERO or abs(cash_delta) > abs(claim):
                raise ValueError("PAYMENT_EXCEEDS_SIGNED_CLAIM")
            claim -= cash_delta
        elif kind == "close":
            mark = rational(event["price"])
            cash_delta = q * m * (mark - basis)
            q, basis, fills = ZERO, None, fills + 1
        else:
            raise ValueError("UNSUPPORTED_LINEAR_REFERENCE_EVENT")
        cash += cash_delta
        snapshot = linear_snapshot(cash, q, m, basis, mark, claim)
        rows.append(dict(event_id=event["event_id"], cash_delta=cash_delta,
                         recognized_variation=recognized, fill_count=fills,
                         campaign_id=inputs["campaign_id"],
                         pnl_since_open=snapshot["nav"] - opening, **snapshot))
    return {"rows": rows}


def inverse_snapshot(wallet_base, face_quote, basis, price):
    wallet, face = rational(wallet_base), rational(face_quote)
    cost, spot = _positive(basis), _positive(price)
    upl = face * (1 / cost - 1 / spot)
    return dict(wallet_base=wallet, basis=cost, price=spot, upl_base=upl,
                total_base=wallet + upl, nav_quote=spot * (wallet + upl),
                delta_quote_per_price=wallet + face / cost,
                native_upl_derivative=face / (spot * spot))


def _inverse(case):
    inputs = case["inputs"]
    wallet, face, basis = (rational(inputs[key]) for key in
                           ("wallet_base", "signed_face_quote", "basis"))
    settlement = _positive(inputs["settlement_price"])
    amount = face * (1 / _positive(basis) - 1 / settlement)
    before = [inverse_snapshot(wallet, face, basis, price) for price in inputs["prices"]]
    after = [inverse_snapshot(wallet + amount, face, settlement, price)
             for price in inputs["prices"]]
    fd = []
    for price in inputs["prices"]:
        for step in inputs["bumps"]:
            before_delta = central_difference(
                lambda bumped: inverse_snapshot(wallet, face, basis, bumped)["nav_quote"], price, step)
            after_delta = central_difference(
                lambda bumped: inverse_snapshot(wallet + amount, face, settlement, bumped)["nav_quote"], price, step)
            fd.append(dict(price=rational(price), step=rational(step),
                           before_delta=before_delta, after_delta=after_delta))
    return dict(before=before, settlement_native=amount,
                settlement_before=inverse_snapshot(wallet, face, basis, settlement),
                settlement_after=inverse_snapshot(wallet + amount, face, settlement, settlement),
                after=after, finite_difference=fd)


def european_unit_payoff(right, spot, strike):
    price, exercise = _nonnegative(spot), _positive(strike)
    if right == "CALL":
        return max(price - exercise, ZERO)
    if right == "PUT":
        return max(exercise - price, ZERO)
    raise ValueError("UNSUPPORTED_OPTION_RIGHT")


def _option(case):
    inputs = case["inputs"]
    cash, opening = rational(inputs["wallet"]), rational(inputs["wallet"])
    q, m = rational(inputs["contracts"]), _positive(inputs["base_per_contract"])
    entry, mark = _nonnegative(inputs["entry_premium"]), _nonnegative(inputs["pre_expiry_mark"])
    style = inputs["financial_model"]
    if style not in {"PREMIUM_PAID", "FUTURES_STYLE"}:
        raise ValueError("UNSUPPORTED_FINANCIAL_MODEL")
    basis = ZERO if style == "PREMIUM_PAID" else entry
    premium_cash = -q * m * entry if style == "PREMIUM_PAID" else ZERO
    cash += premium_cash
    rows = []

    def append(stage, value, pending=ZERO, cash_delta=ZERO, variation=ZERO, active=True):
        nav = None if value is None or pending is None else cash + value + pending
        fields = ({"signed_claim": None, "receivable": None, "payable": None}
                  if pending is None else _claim_fields(pending))
        rows.append(dict(stage=stage, wallet=cash, available_cash=cash,
                         contracts=q if active else ZERO,
                         settlement_basis=basis if style == "FUTURES_STYLE" else None,
                         position_value=value, cash_delta=cash_delta,
                         recognized_settlement=variation, nav=nav,
                         pnl_since_open=None if nav is None else nav - opening,
                         **fields))

    append("entry", q * m * (entry - basis), cash_delta=premium_cash)
    append("before_expiry", q * m * (mark - basis))
    if style == "FUTURES_STYLE":
        variation = q * m * (mark - basis)
        cash += variation
        basis = mark
        append("interim_variation_paid", ZERO, cash_delta=variation, variation=variation)
    append("expired_fixing_not_known", None, pending=None, active=False)
    payoff = european_unit_payoff(inputs["right"], inputs["fixing"], inputs["strike"])
    claim = q * m * (payoff - basis)
    append("expiry_recognized", ZERO, pending=claim, variation=claim, active=False)
    cash += claim
    append("expiry_paid", ZERO, cash_delta=claim, active=False)
    return dict(unit_payoff=payoff, signed_gross_payoff=q * m * payoff,
                premium_cashflow=premium_cash, rows=rows)


def _inverse_option_count(value, quantum):
    """Nearest count, ties to even, using exact signed rational arithmetic."""
    units = rational(value) / quantum
    count, remainder = divmod(units.numerator, units.denominator)
    if 2 * remainder > units.denominator or (2 * remainder == units.denominator and count % 2):
        count += 1
    return count


def _inverse_option(case):
    """Bounded European coin-cash law; exact economics and posted counts apart.

    Marks/premiums/basis are BASE per contract. The multiplier is BASE payout
    scale per contract, multiplied by intrinsic QUOTE/BASE divided by the
    official fixing QUOTE/BASE. A known final BASE claim is never refixed when
    payment FX changes. This explicit profile does not alter old guard tuples.
    """
    inputs = case["inputs"]
    quantum = _positive(inputs["quantum_base"])
    if quantum != Fraction(1, 10**12) or inputs["rounding"] != "ROUND_HALF_EVEN":
        raise ValueError("UNSUPPORTED_INVERSE_OPTION_BOOKING_POLICY")
    opening = wallet = rational(inputs["wallet_base"])
    opening_count = wallet_count = _inverse_option_count(opening, quantum)
    if opening_count * quantum != opening:
        raise ValueError("OPENING_WALLET_OFF_QUANTUM")
    q = rational(inputs["contracts"])
    multiplier = _positive(inputs["payout_base_per_contract"])
    entry = _nonnegative(inputs["entry_premium_base_per_contract"])
    mark = _nonnegative(inputs["pre_expiry_mark_base_per_contract"])
    entry_fx = _positive(inputs["entry_price"])
    pre_fx = _positive(inputs["pre_expiry_price"])
    recognition_fx = _positive(inputs["recognition_price"])
    payment_fx = _positive(inputs["payment_price"])
    style = inputs["financial_model"]
    if style not in {"PREMIUM_PAID", "FUTURES_STYLE"}:
        raise ValueError("UNSUPPORTED_FINANCIAL_MODEL")
    basis = ZERO if style == "PREMIUM_PAID" else entry
    premium = -q * entry if style == "PREMIUM_PAID" else ZERO
    premium_count = _inverse_option_count(premium, quantum)
    wallet += premium
    wallet_count += premium_count
    analytic_rows, rounded_rows = [], []

    def append(stage, fx, value, claim=ZERO, claim_count=0, cash_delta=ZERO,
               cash_count=0, recognized=ZERO, recognized_count=0, active=True):
        total = None if value is None or claim is None else wallet + value + claim
        nav = None if total is None else total * fx
        booked_nav = (None if value is None or claim_count is None
                      else ((wallet_count + claim_count) * quantum + value) * fx)
        analytic_rows.append(dict(
            stage=stage, fx_quote_per_base=fx, contracts=q if active else ZERO,
            settlement_basis_base_per_contract=basis if style == "FUTURES_STYLE" else None,
            wallet_base=wallet, wallet_quote=wallet * fx, position_value_base=value,
            signed_claim_base=claim, total_base=total, nav_quote=nav,
            cash_delta_base=cash_delta, recognized_settlement_base=recognized,
        ))
        rounded_rows.append(dict(
            stage=stage, wallet_base_counts=wallet_count, signed_claim_base_counts=claim_count,
            unposted_position_value_base=value, cash_delta_base_counts=cash_count,
            recognized_settlement_base_counts=recognized_count, nav_quote=booked_nav,
            nav_minus_analytic_quote=None if nav is None else booked_nav - nav,
        ))

    append("entry", entry_fx, q * (entry - basis), cash_delta=premium, cash_count=premium_count)
    append("before_expiry", pre_fx, q * (mark - basis))
    interim = ZERO
    interim_count = 0
    if style == "FUTURES_STYLE":
        interim = q * (mark - basis)
        interim_count = _inverse_option_count(interim, quantum)
        wallet += interim
        wallet_count += interim_count
        basis = mark
        append("interim_variation_paid", pre_fx, ZERO, cash_delta=interim,
               cash_count=interim_count, recognized=interim, recognized_count=interim_count)
    append("expired_fixing_not_known", _positive(inputs["expiry_observed_price"]), None,
           claim=None, claim_count=None, active=False)
    fixing = _positive(inputs["fixing_price"])
    unit_payoff = multiplier * european_unit_payoff(inputs["right"], fixing, inputs["strike"]) / fixing
    final_settlement = q * (unit_payoff - basis)
    final_count = _inverse_option_count(final_settlement, quantum)
    append("terminal_value_before_claim_transfer", recognition_fx, final_settlement, active=False)
    append("expiry_recognized", recognition_fx, ZERO, claim=final_settlement,
           claim_count=final_count, recognized=final_settlement, recognized_count=final_count, active=False)
    recognition_nav = analytic_rows[-1]["nav_quote"]
    append("payment_before", payment_fx, ZERO, claim=final_settlement, claim_count=final_count, active=False)
    wallet += final_settlement
    wallet_count += final_count
    append("expiry_paid", payment_fx, ZERO, cash_delta=final_settlement, cash_count=final_count, active=False)
    native_pnl = wallet - opening
    return dict(
        analytic=dict(unit_payoff_base_per_contract=unit_payoff,
                      signed_gross_payoff_base=q * unit_payoff, premium_cashflow_base=premium,
                      interim_variation_base=interim, final_settlement_base=final_settlement,
                      final_wallet_base=wallet, native_pnl_base=native_pnl,
                      opening_nav_quote=opening * entry_fx,
                      wallet_fx_pnl_to_recognition_quote=opening * (recognition_fx - entry_fx),
                      native_pnl_at_recognition_quote=native_pnl * recognition_fx,
                      recognition_pnl_quote=recognition_nav - opening * entry_fx,
                      rows=analytic_rows),
        rounded=dict(quantum_base=quantum, rounding="ROUND_HALF_EVEN",
                     premium_cashflow_base_counts=premium_count,
                     signed_gross_payoff_base_counts=_inverse_option_count(q * unit_payoff, quantum),
                     interim_variation_base_counts=interim_count, final_settlement_base_counts=final_count,
                     final_wallet_base_counts=wallet_count, native_pnl_base_counts=wallet_count - opening_count,
                     final_settlement_rounding_error_base=final_count * quantum - final_settlement,
                     final_wallet_rounding_error_base=wallet_count * quantum - wallet,
                     rows=rounded_rows),
    )


def _payoff_grid(case):
    inputs = case["inputs"]
    scale = rational(inputs["contracts"]) * _positive(inputs["base_per_contract"])
    return {"rows": [dict(price=rational(price),
                          unit_payoff=european_unit_payoff(inputs["right"], price, inputs["strike"]),
                          signed_payoff=scale * european_unit_payoff(inputs["right"], price, inputs["strike"]))
                     for price in inputs["prices"]]}


def _units_fx(case):
    inputs = case["inputs"]
    quantity, price = _positive(inputs["buy_base"]), _positive(inputs["quote_per_base"])
    cash = rational(inputs["wallet_quote"]) - quantity * price
    if case["kind"] == "base_fee":
        actual = quantity - _nonnegative(inputs["fee_base"])
        if actual < ZERO:
            raise ValueError("FEE_EXCEEDS_RECEIVED_BASE")
        exact_lot = _positive(inputs["hedge_lot_base"])
        floor_hedge = (actual // exact_lot) * exact_lot
        nav = cash + actual * price
        return dict(wallet_quote=cash, actual_base=actual, nav_quote=nav,
                    naive_hedge_residual_base=actual - quantity,
                    floor_hedge_base=-floor_hedge,
                    floor_hedge_residual_base=actual - floor_hedge,
                    nav_reporting=nav * _positive(inputs["reporting_per_quote"]))
    token = rational(inputs["wallet_fee_token"]) - rational(inputs["fee_token"])
    nav = cash + quantity * price + token * _positive(inputs["quote_per_fee_token"])
    return dict(wallet_quote=cash, actual_base=quantity, wallet_fee_token=token,
                nav_quote=nav,
                nav_reporting=nav * _positive(inputs["reporting_per_quote"]),
                shocked_nav_reporting=nav * _positive(inputs["shocked_reporting_per_quote"]))


def two_state_call(spot, strike, half_move):
    """Frozen zero-rate equal-probability terminal move, prices kept positive."""
    price, move = _positive(spot), _positive(half_move)
    _positive(price - move)
    return (european_unit_payoff("CALL", price - move, strike)
            + european_unit_payoff("CALL", price + move, strike)) / 2


def central_difference(value, spot, step):
    price, h = _positive(spot), _positive(step)
    _positive(price - h)
    return (value(price + h) - value(price - h)) / (2 * h)


def _nonlinear(case):
    inputs = case["inputs"]
    cash, hedge, basis = (rational(inputs[key]) for key in
                           ("wallet_quote", "hedge_base", "hedge_basis"))
    spot = _positive(inputs["spot"])
    scale = rational(inputs["option_contracts"]) * _positive(inputs["base_per_contract"])
    if abs(spot - _positive(inputs["strike"])) >= _positive(inputs["half_move"]):
        raise ValueError("LOCAL_POINT_OUTSIDE_TWO_STATE_LINEAR_INTERIOR")

    def value(price):
        return cash + scale * two_state_call(price, inputs["strike"], inputs["half_move"]) + hedge * (price - basis)

    return dict(option_value=scale * two_state_call(spot, inputs["strike"], inputs["half_move"]),
                nav_quote=value(spot), local_delta_quote_per_price=scale / 2 + hedge,
                local_gamma_quote_per_price_squared=ZERO,
                fd=[dict(step=rational(h), delta=central_difference(value, spot, h)) for h in inputs["bumps"]],
                shocks=[dict(price=rational(price), nav_quote=value(rational(price)),
                             pnl_quote=value(rational(price)) - value(spot)) for price in inputs["shock_prices"]])


def _expiry_greeks(case):
    """Terminal FIXING-argument sensitivity, not a fixed claim's spot delta."""
    inputs = case["inputs"]
    spot, strike = _positive(inputs["spot"]), _positive(inputs["strike"])
    right = inputs["right"]
    scale = rational(inputs["contracts"]) * _positive(inputs["base_per_contract"])
    if right not in {"CALL", "PUT"}:
        raise ValueError("UNSUPPORTED_OPTION_RIGHT")
    if spot == strike:
        left, right_delta = ((ZERO, Fraction(1)) if right == "CALL" else (Fraction(-1), ZERO))
        delta = gamma = None
        status = "NONDIFFERENTIABLE"
    else:
        delta = Fraction(int(spot > strike)) if right == "CALL" else -Fraction(int(spot < strike))
        left = right_delta = delta
        gamma, status = ZERO, "PIECEWISE_SMOOTH_SPOT_ONLY"
    value = lambda price: scale * european_unit_payoff(right, price, strike)
    return dict(status=status, delta=None if delta is None else scale * delta,
                gamma=None if gamma is None else scale * gamma,
                left_delta=scale * left, right_delta=scale * right_delta,
                theta=None, theta_status="UNDEFINED_AT_EXPIRY",
                vega=None, vega_status="NOT_DEFINED_BY_PAYOFF_ONLY_CONTRACT",
                fd=[dict(step=rational(h), central=central_difference(value, spot, h)) for h in inputs["bumps"]])


def _fx(case):
    inputs = case["inputs"]
    q, price, fx = (rational(inputs[key]) for key in ("base", "price", "fx"))
    dp, dx = rational(inputs["price_shock"]), rational(inputs["fx_shock"])
    nav, shocked = q * price * fx, q * (price + dp) * (fx + dx)
    return dict(nav_reporting=nav, delta_price=q * fx, delta_fx=q * price,
                shocked_nav_reporting=shocked, pnl_reporting=shocked - nav,
                price_term=q * fx * dp, fx_term=q * price * dx, cross_term=q * dp * dx)


def _mixed(case):
    inputs = case["inputs"]
    cash, hedge, basis = (rational(inputs[key]) for key in
                           ("wallet_after_premium", "hedge_base", "hedge_basis"))
    spot, fixing = _positive(inputs["opening_spot"]), _positive(inputs["fixing"])
    expiry_mark = _positive(inputs["expiry_underlying_mark"])
    if abs(spot - _positive(inputs["strike"])) >= _positive(inputs["half_move"]):
        raise ValueError("LOCAL_POINT_OUTSIDE_TWO_STATE_LINEAR_INTERIOR")
    option = two_state_call(spot, inputs["strike"], inputs["half_move"])
    payoff = european_unit_payoff("CALL", fixing, inputs["strike"])
    recognition_upl = hedge * (_positive(inputs["recognition_hedge_mark"]) - basis)
    payment_upl = hedge * (_positive(inputs["payment_hedge_mark"]) - basis)
    return {"rows": [
        dict(stage="before_expiry", wallet=cash, option_contracts=Fraction(1), option_value=option,
             hedge_base=hedge, hedge_upl=hedge * (spot - basis), signed_claim=ZERO,
             nav=cash + option + hedge * (spot - basis), local_delta=Fraction(1, 2) + hedge),
        dict(stage="expired_fixing_not_known", wallet=cash, option_contracts=ZERO, option_value=None,
             hedge_base=hedge, hedge_upl=hedge * (expiry_mark - basis), signed_claim=None, nav=None),
        dict(stage="expiry_recognized", wallet=cash, option_contracts=ZERO, option_value=ZERO,
             hedge_base=hedge, hedge_upl=recognition_upl, signed_claim=payoff,
             nav=cash + payoff + recognition_upl, local_delta=hedge),
        dict(stage="expiry_paid", wallet=cash + payoff, option_contracts=ZERO, option_value=ZERO,
             hedge_base=hedge, hedge_upl=payment_upl, signed_claim=ZERO,
             nav=cash + payoff + payment_upl, local_delta=hedge),
        dict(stage="later_no_unwind", wallet=cash + payoff, option_contracts=ZERO, option_value=ZERO,
             hedge_base=hedge, hedge_upl=hedge * (_positive(inputs["later_spot"]) - basis),
             signed_claim=ZERO,
             nav=cash + payoff + hedge * (_positive(inputs["later_spot"]) - basis), local_delta=hedge),
    ]}


def _guard(case):
    inputs, operation = case["inputs"], case["operation"]
    if operation == "profile":
        if (inputs["exercise"], inputs["delivery"], inputs["payout"]) != ("EUROPEAN", "CASH", "LINEAR_QUOTE"):
            raise ValueError("UNSUPPORTED_ORACLE_CONVENTION")
    elif operation == "domain":
        validators = {"STRICT_POSITIVE": _positive, "NONNEGATIVE": _nonnegative, "SIGNED": rational}
        validators[inputs["policy"]](inputs["value"])
    elif operation == "quantity":
        if rational(inputs["contracts"]) % _positive(inputs["contract_step"]):
            raise ValueError("OFF_CONTRACT_GRID")
    elif operation == "fixing":
        if inputs["official_fixing"] is None:
            raise ValueError("MISSING_OFFICIAL_FIXING_NO_CLOSE_FALLBACK")
        if inputs["known_second"] > inputs["asof_second"]:
            raise ValueError("FIXING_NOT_YET_KNOWN")
        _nonnegative(inputs["official_fixing"])
    elif operation == "bump":
        central_difference(lambda price: price, inputs["spot"], inputs["step"])
    else:
        raise ValueError("UNSUPPORTED_GUARD_OPERATION")
    return {"status": "ACCEPTED_BY_BOUNDED_ORACLE"}


def reference_case(case):
    """Calculate only a supplied tiny case; no expected witness is consulted.

    This is not a test runner. Future consumers must compare expected witnesses
    to runtime outputs separately and retain their own actual evidence.
    """
    calculators = {"linear": _linear, "inverse": _inverse, "option": _option,
                   "inverse_option": _inverse_option,
                   "payoff_grid": _payoff_grid, "base_fee": _units_fx, "token_fee": _units_fx,
                   "nonlinear": _nonlinear, "expiry_greeks": _expiry_greeks,
                   "fx": _fx, "mixed": _mixed, "guard": _guard}
    try:
        result = calculators[case["kind"]](case)
    except ValueError as exc:
        if case["kind"] != "guard":
            raise
        return {"status": "REJECTED", "reason": str(exc)}
    return _strings(result)
