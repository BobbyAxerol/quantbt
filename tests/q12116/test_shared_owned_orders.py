"""Independent native trees sharing collateral, with physical and client clocks."""

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ProfitTarget
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import template, task, observation, opportunity
from tests.risk_q12107.test_joint_portfolio_margin import order_root, pool
from tests.risk_q12107.test_venue_linear_admission import root as venue_root
from .test_hedge_funding_liquidation import _funded_case, _maintenance_case
from .test_modeled_immediate_match_frontier import _command, _quote, _event
from .test_oma_ordinary_margin import gross
from .test_oma_risk_recovery import cancel

BRACKETS = ((1000, "a"), (1100, "b"))
OWNERS = ((10, "a"), (20, "b"))


def plan(request, commands=OWNERS, openings=()):
    return SharedNettingV1.from_orders(financial_request=request, command_owners=commands, opening_owners=openings)


def fills(out):
    return [row for row in out.receipts if row.signed_lots]


def wallets(out):
    rows = out.physical.financial_audit_page("account.terminal_balances", 0)["rows"]
    return {(row["account"], row["currency"]): (row["available"], row["reserved"]) for row in rows}


def twins(oco="fill", last=85):
    tasks = []
    for i in range(2):
        tp = 110 + 5 * i
        parent = template(order_id=100 + 100 * i, task_id=77 + i, command_id=100 + 100 * i, demand_count=5)
        policy = AlgorithmBracket(
            activation="incremental",
            oco=oco,
            source="last",
            stop_ticks=90 - 5 * i,
            take_profits=(ProfitTarget(trigger_ticks=tp, limit_ticks=tp, lots=5),),
        )
        tasks.append(task(policy, place=parent, policy_id=i + 1, command_id_base=1000 + 100 * i))
    alg = ExecutionAlgorithmBundle(
        tasks=tuple(tasks), observations=(observation(1, 12, 110), observation(2, 21, last))
    )
    quotes = (
        opportunity(1, 6, 8),
        opportunity(2, 16, 2, side=-1, price=110),
        opportunity(3, 26, 9, side=-1, price=last),
    )
    base = gross((), quotes, horizon=100).financial
    return FinancialExecutionRequestV1(
        financial=replace(base, order_bundle=replace(base.order_bundle, algorithm_bundle=alg))
    )


@pytest.mark.parametrize("oco", ["trigger", "fill"])
@pytest.mark.parametrize("reverse", [True, False])
def test_two_gtc_brackets_keep_partial_parent_and_oco_ownership_with_late_receipts(oco, reverse):
    request = twins(oco)
    value = plan(request, BRACKETS[::-1] if reverse else BRACKETS)
    assert value.identity == plan(request, BRACKETS).identity
    out = value.simulate()
    assert out.plan_identity == value.identity
    assert [
        (r.owner, r.root_order_id, r.order_id, r.signed_lots, r.physical_realized_count) for r in fills(out)
    ] == [("a", 100, 100, 5, 0), ("b", 200, 200, 3, 0), ("a", 100, 101, -2, 20), ("b", 200, 201, -3, -45)]
    for at, a, b in [(8, 0, 0), (9, 5, 3), (18, 5, 3), (19, 3, 3), (28, 3, 3), (29, 3, 0), (100, 3, 0)]:
        assert out.received_lots(at) == {(0, 0, "net", "a"): a, (0, 0, "net", "b"): b}
    assert wallets(out) == {(0, 1): (19975, 0)}
    assert out.physical.nav == 19975
    assert [(r.order_id, r.report.economic_at) for r in out.receipts if r.report.kind == "Expired"] == [
        (102 if oco == "trigger" else 101, 90)
    ]
    assert [(r.order_id, r.report.economic_at) for r in out.receipts if r.report.kind == "Canceled"] == (
        [(101, 23), (200, 23)] if oco == "trigger" else [(200, 23)]
    )


def test_changing_later_stop_cannot_change_prefix():
    a, b = (plan(twins(last=px), BRACKETS).simulate() for px in (85, 100))
    assert [r for r in a.receipts if r.report.received_at < 21] == [
        r for r in b.receipts if r.report.received_at < 21
    ]
    assert b.received_lots(100)[0, 0, "net", "b"] == 3
    assert wallets(b) == {(0, 1): (20020, 0)}


def test_side_correct_funding_reductions_and_exact_fees():
    out = plan(_funded_case(), ((101, "a"), (102, "b"), (103, "a"), (104, "b"))).simulate()
    assert out.received_lots(12) == {(0, 0, "long", "a"): 10, (0, 0, "short", "b"): 0}
    assert out.received_lots(13) == {(0, 0, "long", "a"): 10, (0, 0, "short", "b"): -6}
    assert out.received_lots(27) == {(0, 0, "long", "a"): 6, (0, 0, "short", "b"): -4}
    assert [(row.position_side, row.payment.amount_counts, row.payment.received_at) for row in out.funding] == [
        ("long", (("a", -1000),), 19),
        ("short", (("b", 600),), 19),
    ]
    assert all(r.report.fees == ((0, 100),) for r in fills(out))
    assert wallets(out) == {(0, 0): (101600, 0)}
    assert out.physical.nav == 1066


@pytest.mark.parametrize("side,sign,px,owner,cash", [("long", -1, 65, "a", 2700), ("short", 1, 55, "b", 20700)])
def test_hedge_mandate_only_consumes_authorized_lots(side, sign, px, owner, cash):
    out = plan(_maintenance_case(side, sign, px, 60), ((101, "a"), (102, "b"), (301, owner))).simulate()
    (forced,) = [row for row in fills(out) if row.forced]
    assert (forced.position_side, forced.owner, forced.signed_lots) == (side, owner, sign * 2)
    assert wallets(out) == {(0, 0): (cash, 0)}
    assert out.received_lots(40) == {
        (0, 0, "long", "a"): 8 if sign < 0 else 10,
        (0, 0, "short", "b"): -6 if sign < 0 else -4,
    }


@pytest.mark.parametrize("venue,lots", [("okx", 3), ("binance", 5)])
@pytest.mark.parametrize("direction", [1, -1])
def test_venue_working_risk_rejects_second_owner_before_any_fill(venue, lots, direction):
    cmds = (_command(10, 1, 0, direction, lots, 100), _command(20, 2, 0, direction, 1, 100))
    req = venue_root(venue, cmds, (_quote(1, 6, direction, lots + 1, 100),), lots=0)
    out = plan(req).simulate()
    assert [(r.owner, r.report.kind) for r in out.receipts] == [
        ("a", "Accepted"),
        ("b", "Rejected"),
        ("a", "Filled"),
    ]
    assert fills(out)[0].signed_lots == lots * direction
    assert wallets(out) == {(0, 1): (58, 0)}


@pytest.mark.parametrize("trader", [0, 1])
def test_authorized_joint_scenario_repair_uses_native_stress_of_whole_pool(trader):
    out = plan(order_root(reduce_symbol=trader), ((50, "ab"[trader]),), ((0, 0, "a"), (1, 1, "b"))).simulate()
    assert out.received_lots(30) == {(0, 0, "net", "a"): 6 if trader == 0 else 10, (1, 1, "net", "b"): -6}
    assert pool(out.physical.native.risk_summary()["actual"])["maintenance_shortfall"] == (
        0 if trader == 0 else 20
    )
    assert wallets(out) == {(0, 1): (50, 0), (1, 1): (10, 0)}


def double():
    a = _command(10, 1, 0, 1, 2, 100)
    b = _command(20, 2, 0, -1, 3, 100)
    b = replace(b, command=replace(b.command, symbol=1))
    q = (_quote(1, 6, 1, 2, 100), replace(_quote(2, 8, -1, 3, 100), symbol=1))
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=1)
    root = gross((a, b), q, fees=(fee,)).financial
    book = root.order_bundle
    (binding,) = book.instruments
    other = (replace(fee, currency=0, minimum_count=2),)
    bindings = (binding, replace(binding, symbol=1, instrument=1, maker_fees=other, taker_fees=other))
    fx = (root.fx[0], replace(root.fx[1], value=2.0))
    risk = book.initial_risk
    risk = replace(risk, frame=replace(risk.frame, marks=root.marks * 2, fx=fx))
    carry = CarryBundle(
        (
            _event(501, 12, "funding_entitlement", (0, 0, 97), reference="100"),
            _event(502, 13, "funding_entitlement", (0, 1, 97), reference="100"),
            _event(503, 15, "funding_payment", (501,), rate="0.01", received=19, causes=(501,)),
            _event(504, 16, "funding_payment", (502,), rate="0.01", received=20, causes=(502,)),
        )
    )
    return FinancialExecutionRequestV1(
        financial=replace(
            root,
            marks=root.marks * 2,
            fx=fx,
            instruments=(*root.instruments, replace(root.instruments[0], settlement=0)),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)), *root.opening_balances),
            order_bundle=replace(book, instruments=bindings, initial_risk=risk),
            risk_request=replace(risk, frame=replace(risk.frame, as_of=root.as_of)),
            carry_bundle=carry,
        )
    )


def test_two_settlement_wallets_never_sum_unconverted_counts():
    out = plan(double()).simulate()
    assert out.received_lots(60) == {(0, 0, "net", "a"): 2, (0, 1, "net", "b"): -3}
    assert [(r.owner, r.settlement, r.report.fees) for r in fills(out)] == [
        ("a", 1, ((1, 1),)),
        ("b", 0, ((0, 2),)),
    ]
    assert [(r.settlement, r.payment.amount_counts) for r in out.funding] == [(1, (("a", -2),)), (0, (("b", 3),))]
    assert wallets(out) == {(0, 0): (1001, 0), (0, 1): (19997, 0)}
    assert out.physical.nav == 1001 + 2 * 19997


@pytest.mark.parametrize(
    "owners", [(), ((True, "a"),), ((1000, "a"), (1000, "b")), BRACKETS + ((99, "a"),), ((1000, "a"), (1100, " "))]
)
def test_ambiguous_identity_is_rejected_before_native(owners):
    with pytest.raises(ValueError):
        plan(twins(), owners)


def test_owner_relabel_changes_binding_and_cross_owner_actions_are_refused():
    a = _command(10, 1, 0, 1, 2, 100)
    b = _command(20, 2, 0, 1, 2, 100)
    ctrl = cancel(30, 10, 7)
    req = gross((a, b, ctrl), (_quote(1, 6, 1, 1, 100), _quote(2, 12, 1, 3, 100)))
    with pytest.raises(ValueError, match="amend/cancel"):
        plan(req, OWNERS + ((30, "b"),))
    accepted = plan(req, OWNERS + ((30, "a"),))
    assert accepted.identity != plan(req, ((10, "b"), (20, "a"), (30, "b"))).identity
    assert accepted.simulate().received_lots(60) == {(0, 0, "net", "a"): 1, (0, 0, "net", "b"): 2}
    for reduce in (False, True):
        with pytest.raises(ValueError, match="consume"):
            plan(gross((a, _command(20, 2, 0, -1, 2, 100, reduce_only=reduce))))
    with pytest.raises(ValueError, match="consume"):
        plan(_maintenance_case("long", -1, 65, 60), ((101, "a"), (102, "b"), (301, "b")))


@pytest.mark.parametrize("cut", [12, 17])
def test_hedge_rebuild_after_funding_and_before_received_clock(cut):
    from hashlib import sha256
    from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
    from .test_physical_action_durable_receipts import _advance

    value = plan(_funded_case(), ((101, "a"), (102, "b"), (103, "a"), (104, "b")))
    prefix = _funded_case(cut)
    schema = "quantbt.test.owned-orders.v1"
    with NativeFinancialStreamSessionV2(prefix) as runner:
        _advance(runner)
        packet = runner.checkpoint(caller_schema=schema, caller_state=value.identity.encode())
    restored, saved = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema
    )
    with restored:
        restored.append(value.financial_request, expected_generation=0)
        _advance(restored)
        out = value.reconcile(restored.result(finalize=True), expected_plan_identity=saved.decode())
    baseline = value.simulate()
    assert (out.receipts, out.funding, wallets(out)) == (baseline.receipts, baseline.funding, wallets(baseline))
    other = plan(value.financial_request, ((101, "b"), (102, "a"), (103, "b"), (104, "a")))
    with pytest.raises(ValueError, match="saved ownership"):
        other.reconcile(out.physical, expected_plan_identity=saved.decode())


@pytest.mark.parametrize("rate,counts", [("0.01", (-2, -3)), ("-0.01", (2, 3))])
def test_two_gtc_partial_legs_split_funding_from_actual_fills_only(rate, counts):
    root = gross((_command(10, 1, 0, 1, 2, 100), _command(20, 2, 0, 1, 8, 100)), (_quote(1, 6, 1, 5, 100),))
    carry = CarryBundle(
        (
            _event(501, 12, "funding_entitlement", (0, 0, 97), reference="100"),
            _event(502, 15, "funding_payment", (501,), rate=rate, received=19, causes=(501,)),
        )
    )
    req = FinancialExecutionRequestV1(financial=replace(root.financial, carry_bundle=carry))
    out = plan(req).simulate()
    (bill,) = out.funding
    assert bill.payment.entitled_lots == (("a", 2), ("b", 3))
    assert bill.payment.amount_counts == (("a", counts[0]), ("b", counts[1]))
    assert wallets(out) == {(0, 1): (20000 + sum(counts), 0)}
    assert fills(out)[-1].report.working == 5


def test_wrong_request_or_changed_wallet_or_report_cannot_reconcile(monkeypatch):
    from quantbt.alpha_portfolio import _owned_readback
    from quantbt.core.outcome_source import OutcomeInvalid

    value = plan(double())
    result = value.simulate()
    with pytest.raises(OutcomeInvalid, match="bind"):
        value.reconcile(plan(twins(), BRACKETS).simulate().physical, expected_plan_identity=value.identity)
    audit = _owned_readback._audit
    identity, pages, clock = audit(result.physical, value.financial_request)
    for name, key in [
        ("account.cash_postings", "after_count"),
        ("account.fees", "count"),
        ("account.position_postings", "after_lots"),
        ("account.terminal_positions", "lots"),
        ("account.terminal_balances", "available"),
        ("carry.execution_links", "report_id"),
    ]:

        class Edited:
            def rows(self, group):
                rows = pages.rows(group)
                if group == name:
                    return tuple({**row, key: row[key] + 1} for row in rows)
                return rows

        monkeypatch.setattr(_owned_readback, "_audit", lambda *_: (identity, Edited(), clock))
        with pytest.raises(OutcomeInvalid):
            value.reconcile(result.physical, expected_plan_identity=value.identity)


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("fee_rate", ["0.01", "-0.01"])
def test_amend_total_includes_partial_and_leaves_other_owner_resting(sign, fee_rate):
    from quantbt.core.order_execution import OrderExecutionCommand

    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate=fee_rate, minimum_count=0)
    change = replace(
        cancel(30, 10, 7),
        command=OrderExecutionCommand(
            command_id=30,
            action="amend",
            order_id=10,
            revision_id=2,
            demand_unit="lots",
            demand_count=3,
            price_ticks=100,
        ),
    )
    value = gross(
        (_command(10, 1, 0, sign, 6, 100), _command(20, 2, 0, sign, 1, 100 - 10 * sign), change),
        (_quote(1, 6, sign, 2, 100), _quote(2, 13, sign, 4, 100)),
        fees=(fee,),
    )
    with pytest.raises(ValueError, match="amend/cancel"):
        plan(value, OWNERS + ((30, "b"),))
    out = plan(value, OWNERS + ((30, "a"),)).simulate()
    assert out.received_lots(60) == {(0, 0, "net", "a"): 3 * sign, (0, 0, "net", "b"): 0}
    assert [r.report.working for r in out.receipts if r.report.kind == "Amended"] == [1]
    charges = 1 if fee_rate == "0.01" else -1
    assert [r.report.fees for r in fills(out)] == [((1, 2 * charges),), ((1, charges),)]
    assert out.physical.nav == 20000 - 3 * charges


def test_split_ownership_cannot_cover_generated_command_or_order():
    for order, command in [(101, 500), (500, 1001)]:
        req = twins()
        cmd = _command(order, 1, 0, 1, 1, 100)
        extra = replace(cmd, command=replace(cmd.command, command_id=command))
        with pytest.raises(ValueError, match="(?i)range|conflict|overlap|reserved|collision"):
            orders = replace(req.financial.order_bundle, scheduled_commands=(extra,))
            plan(
                FinancialExecutionRequestV1(financial=replace(req.financial, order_bundle=orders)),
                BRACKETS + ((command, "c"),),
            )
