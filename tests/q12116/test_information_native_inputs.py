"""Pure Q12116.8 input preflight, not callback or native-account evidence."""

import ast
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest


S = 1_000_000_000
CASES = ("base", "future", "no-view")
OLD = tuple(map(Decimal, ("1", ".2", ".03", "50", ".1", ".5")))
CORRECTED = tuple(map(Decimal, ("1.1", ".4", ".05", "100", ".2", "1")))
FUTURE = tuple(map(Decimal, ("1.2", ".8", ".1", "150", ".3", "1.5")))


@pytest.fixture(scope="module")
def source():
    from tests.q12116 import test_information_native_public as public

    path = Path(public.__file__)
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return SimpleNamespace(**vars(public), tree=tree)


def selection(view, key, at, actor="client"):
    return view.as_of(key, actor=actor, effective_at_ns=at, knowledge_at_ns=at)


@pytest.mark.parametrize("case", CASES)
def test_all_plans_have_real_cold_inputs_and_pristine_independent_actors(source, case):
    row, fresh = source.plan(case), source.plan(case)
    assert source.S == S and source.CASES == CASES
    assert row["name"] == case
    assert type(row["request"]) is source.FinancialReplayRequest
    assert row["request"] == source.financial_request()
    assert row["request"] == fresh["request"]
    assert row["request"] is not fresh["request"]
    assert type(row["actor"]) is source.Policy
    assert row["actor"] is not fresh["actor"]
    assert row["actor"].use_information is (case != "no-view")
    assert row["actor"].entered is row["actor"].added is False
    assert row["actor"].trace == row["actor"].actions == []
    assert row["actor"].trace is not fresh["actor"].trace
    assert row["actor"].actions is not fresh["actor"].actions
    if case == "no-view":
        assert row["information"] is None
    else:
        assert type(row["information"]) is source.InformationViewV1
        assert row["information"].keys == source.keys()
        assert row["information"].source_binding == "explicit-synthetic-information-" + case
    with pytest.raises(ValueError, match="unknown fixed information control"):
        source.plan("unapproved-control")


def test_controls_change_information_not_native_financial_facts(source):
    rows = tuple(source.plan(case) for case in CASES)
    base = rows[0]["request"]
    assert all(row["request"] == base for row in rows)
    assert base.accounts == (0,)
    assert base.reporting_currency == 0 and base.as_of == 24*S
    assert base.admission == "model_proposal" and base.retention == "audit"
    assert base.operations == base.opening_positions == ()
    assert base.product_bundle is base.risk_request is None
    assert base.haircuts == ()
    assert base.fx == (source.FinancialPrice(1., 0, 0, maximum_age_ns=100*S),)
    assert base.marks == (source.FinancialPrice(100., 0, 0, maximum_age_ns=100*S),)
    assert base.instruments == (source.FinancialInstrument(0, "1"),)
    assert base.currencies == (source.FinancialCurrency(".01"),)
    assert rows[0]["information"].fingerprint != rows[1]["information"].fingerprint
    left, right = rows[0]["information"].revisions, rows[1]["information"].revisions
    assert len(left) == len(right) == 14
    assert left[0] == right[0]
    assert left[1].value == right[1].value == Decimal(".01")
    assert left[1].received_ns == 14*S and right[1].received_ns == 18*S
    assert left[2::2] == right[2::2]


def test_exact_keys_units_signal_roles_and_revision_lineage(source):
    keys = source.keys()
    assert len(keys) == len(set(keys)) == 8
    estimate, final = keys[:2]
    assert estimate.kind == final.kind == "funding_rate"
    assert estimate.instrument_id == final.instrument_id == "position-0"
    assert estimate.role == "estimate" and final.role == "final"
    assert estimate.unit == final.unit == "per_event_decimal"
    assert estimate.source_id == final.source_id == "funding-information"
    assert estimate.basis_ref == final.basis_ref == "settlement-10s"
    assert source.replace(estimate, role="final") == final
    assert tuple((k.instrument_id, k.kind, k.component, k.role, k.unit, k.basis_ref)
                 for k in keys[2:]) == (
        ("external-fx", "fx", "rate", "conversion", "USD_per_EUR", "explicit-pair"),
        ("external-model", "greek", "delta", "sensitivity", "delta", "supplied-greek-model"),
        ("USD", "borrow_rate", "rate", "borrow", "per_year_decimal", "Actual365"),
        ("USD", "borrow_capacity", "capacity", "borrow", "USD", "finite-credit-signal"),
        ("USD", "haircut", "haircut", "risk_estimate", "fraction", "supplied-risk-signal"),
        ("external-model", "ratio", "ratio", "feature", "ratio", "supplied-ratio-model"),
    )
    assert all(k.source_id == "signal-only-source" for k in keys[2:])
    assert all(k.clock_role == "strategy_information" and k.max_staleness_ns == 100*S
               and set(k.actors) == {"client", "exchange_native"} for k in keys)
    for case in ("base", "future"):
        view = source.information(case)
        assert len({r.revision_id for r in view.revisions}) == 14
        assert all(r.observation == "synthetic" and r.value.is_finite() for r in view.revisions)
        for number, key in enumerate(keys[2:]):
            old, new = tuple(r for r in view.revisions if r.key == key)
            assert (old.value, new.value) == (OLD[number], (FUTURE if case == "future" else CORRECTED)[number])
            assert old.observation_id == new.observation_id == "signal-" + str(number)
            assert old.revision == 0 and old.supersedes is None
            assert new.revision == 1 and new.supersedes == old.revision_id
            assert old.revision_id == old.observation_id + "-v0"
            assert new.revision_id == new.observation_id + "-v1"
            assert (old.economic_ns, old.effective_from_ns, old.effective_to_ns) == (S, S, 100*S)
            assert (new.economic_ns, new.effective_from_ns, new.effective_to_ns) == (S, S, 100*S)
            assert (old.known_ns, old.available_ns, old.received_ns) == (S, 2*S, 4*S)
            assert (new.known_ns, new.available_ns, new.received_ns) == (11*S, 12*S, 14*S)


@pytest.mark.parametrize("case,receipt", (("base", 14), ("future", 18)))
def test_estimate_precedes_settlement_and_final_waits_for_client_receipt(source, case, receipt):
    view = source.information(case)
    estimate, final = view.keys[:2]
    prediction, settlement = view.revisions[:2]
    assert (prediction.economic_ns, prediction.effective_from_ns, prediction.effective_to_ns) == (S, S, 10*S)
    assert (prediction.known_ns, prediction.available_ns, prediction.received_ns) == (S, 2*S, 4*S)
    assert prediction.value == Decimal(".005")
    assert (settlement.economic_ns, settlement.effective_from_ns, settlement.effective_to_ns) == (10*S, 10*S, 100*S)
    assert (settlement.known_ns, settlement.available_ns, settlement.received_ns) == (10*S, 11*S, receipt*S)
    for at in (0, S, 2*S, 4*S-1):
        assert selection(view, estimate, at).status == "MISSING"
    for at in (4*S, 5*S, 8*S, 10*S-1):
        assert selection(view, estimate, at).value == Decimal(".005")
    assert selection(view, estimate, 10*S).status == "MISSING"
    for at in (0, 8*S, 10*S, 11*S, 12*S, receipt*S-1):
        hidden = selection(view, final, at)
        assert hidden.status == "MISSING" and hidden.selected is hidden.value is None
    assert selection(view, final, 11*S-1, "exchange_native").status == "MISSING"
    assert selection(view, final, 11*S, "exchange_native").value == Decimal(".01")
    assert selection(view, final, receipt*S).value == Decimal(".01")


def test_six_corrected_signals_cannot_rewrite_client_prefix_before_fourteen(source):
    base, future = source.information("base"), source.information("future")
    for at in (0, S, 2*S, 4*S-1, 4*S, 8*S, 11*S, 12*S, 14*S-1):
        for index, key in enumerate(base.keys[2:]):
            left, right = selection(base, key, at), selection(future, key, at)
            assert left == right
            assert left.value == (OLD[index] if at >= 4*S else None)
            if left.selected is not None:
                assert left.selected.revision == 0
    for view, expected in ((base, CORRECTED), (future, FUTURE)):
        for at in (14*S, 18*S, 24*S):
            for index, key in enumerate(view.keys[2:]):
                selected = selection(view, key, at)
                assert selected.status == "VALID" and selected.value == expected[index]
                assert selected.selected.revision == 1


@pytest.mark.parametrize("case,add_lots,fees,nav", (
    ("base", 1, ".3", "19997.7"),
    ("future", 2, ".4", "19997.6"),
    ("no-view", 1, ".3", "19997.7"),
))
def test_independent_fees_actual_entitlement_and_zero_price_pnl(source, case, add_lots, fees, nav):
    row = source.plan(case)
    request = row["request"]
    instrument = request.order_bundle.instruments[0]
    entitlement, payment = request.carry_bundle.events
    assert type(request.carry_bundle) is source.CarryBundle
    assert type(entitlement) is type(payment) is source.CarryEvent
    assert entitlement.kind == "funding_entitlement" and entitlement.payload == (0, 0, 7)
    assert payment.kind == "funding_payment" and payment.payload == (entitlement.event_id,)
    assert (entitlement.event_id, payment.event_id) == (100001, 100002)
    assert entitlement.economic_at == entitlement.available_at == payment.economic_at == payment.available_at == 10*S
    assert entitlement.source_id == payment.source_id == 20
    assert (entitlement.source_sequence, payment.source_sequence) == (0, 1)
    assert request.carry_bundle.correction_policy == "retain_observed_entitlement_v1"
    assert entitlement.reference == "100" and payment.rate == ".01"
    assert instrument.maker_fees == () and len(instrument.taker_fees) == 1
    fee = instrument.taker_fees[0]
    assert (fee.currency, fee.basis, fee.rate, fee.minimum_count) == (0, "quote_notional", ".001", 0)
    quantity = Decimal(instrument.quantity_quantum)
    fill_price = Decimal(100) * Decimal(instrument.price_quantum)
    actual_entitled_lots = 2
    total_lots = actual_entitled_lots + add_lots
    funding = -Decimal(actual_entitled_lots) * quantity * Decimal(request.instruments[0].multiplier) * Decimal(entitlement.reference) * Decimal(payment.rate)
    assert actual_entitled_lots != entitlement.payload[2]
    assert funding == Decimal("-2")
    total_fees = sum(Decimal(lots) * quantity * fill_price * Decimal(fee.rate)
                     for lots in (actual_entitled_lots, add_lots))
    assert total_fees == Decimal(fees) == Decimal(row["expected_fees"])
    quantum = Decimal(request.currencies[0].quantum)
    opening_cash = Decimal(request.opening_balances[0][2][0]) * quantum
    mark = Decimal(str(request.marks[0].value))
    unrealized_pnl = Decimal(total_lots) * quantity * (mark - fill_price)
    assert opening_cash == Decimal(20000) and unrealized_pnl == 0
    ending_nav = opening_cash + funding - total_fees + unrealized_pnl
    assert ending_nav == Decimal(nav) == Decimal(str(row["expected_nav"]))
    assert total_lots == row["expected_lots"] == (4 if case == "future" else 3)
    assert funding / quantum == -200 and total_fees / quantum == (40 if case == "future" else 30)


@pytest.mark.parametrize("case,add_at,fill_at", (
    ("base", 14, 15), ("future", 18, 19), ("no-view", 14, 15),
))
def test_clock_opportunity_finite_reservation_and_no_debt_feasibility(source, case, add_at, fill_at):
    row = source.plan(case)
    request, orders = row["request"], row["request"].order_bundle
    instrument, profile, risk = orders.instruments[0], orders.profile, orders.initial_risk
    assert type(orders) is source.OrderExecutionBundle and type(risk) is source.RiskRequest
    assert orders.started_at == risk.frame.as_of == 0
    assert orders.decision_times == tuple(t*S for t in (0, 5, 8, 12, 14, 18, 21))
    assert orders.scheduled_commands == orders.recorded_reports == ()
    assert (instrument.lower_price_ticks, instrument.upper_price_ticks) == (1, 125)
    assert (instrument.minimum_lots, instrument.maximum_lots) == (1, 10)
    assert (instrument.kind, instrument.symbol, instrument.instrument) == ("position", 0, 0)
    assert profile.submit_latency_ns == profile.amend_latency_ns == 0
    assert profile.cancel_latency_ns == S and profile.feedback_latency_ns == 2*S
    assert profile.maximum_orders == 8 and profile.maximum_commands_per_callback == 2
    assert tuple(o.received_at for o in orders.opportunities) == (9*S, 15*S, 19*S)
    for number, opportunity in enumerate(orders.opportunities, 1):
        assert opportunity.event_id == opportunity.liquidity_id == number
        assert (opportunity.source_id, opportunity.source_sequence) == (100+number, 0)
        assert opportunity.economic_at == opportunity.available_at == opportunity.received_at
        assert (opportunity.symbol, opportunity.side, opportunity.price_ticks,
                opportunity.lots, opportunity.role, opportunity.maximum_age_ns) == (0, 1, 100, 10, "taker", 0)
    assert 8*S in orders.decision_times and add_at*S in orders.decision_times
    assert 8*S + profile.submit_latency_ns < 9*S < 10*S < add_at*S
    assert add_at*S + profile.submit_latency_ns < fill_at*S
    assert fill_at*S + profile.feedback_latency_ns < request.as_of
    assert risk.frame.fx == request.fx and risk.frame.marks == request.marks
    assert risk.planner is None and risk.obligations == risk.commitments == risk.scenarios == ()
    assert risk.factor_bands == () and len(risk.profiles) == 1
    rp = risk.profiles[0]
    assert (rp.account, rp.method, rp.effective_at, rp.available_at, rp.maximum_age_ns) == (0, "gross", 0, 0, 100*S)
    assert rp.collateral == (source.CollateralSchedule(0, (source.CollateralTier(None, 1.),)),)
    assert rp.margin == source.MarginParameters(.1, .005)
    assert request.opening_balances == ((0, 0, (2_000_000, 0, 0, 0, 0, 0, 0)),)
    assert request.currencies[0].principal_limit == 0
    assert request.opening_reservations == request.opening_transfer_claims == ()
    # Conservative bound, not a substitute for native admission or reservations.
    worst_notional = Decimal(row["expected_lots"]) * Decimal(125)
    worst_charge = worst_notional * (Decimal(str(rp.margin.initial_rate)) + Decimal(".001"))
    assert worst_charge + Decimal(2) < Decimal(20000)


def test_policy_place_flags_are_constructor_valid_without_invoking_callback(source):
    policy = next(node for node in source.tree.body if isinstance(node, ast.ClassDef) and node.name == "Policy")
    commands = [node for node in ast.walk(policy) if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name) and node.func.id == "OrderExecutionCommand"]
    assert len(commands) == 1
    keywords = {item.arg: item.value for item in commands[0].keywords}
    for flag in ("reduce_only", "post_only"):
        value = keywords.get(flag)
        assert isinstance(value, ast.Constant) and type(value.value) is bool, (
            f"Policy place command omits explicit boolean {flag}; "
            "OrderExecutionCommand.__post_init__ rejects None before submit"
        )
