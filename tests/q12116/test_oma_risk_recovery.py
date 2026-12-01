"""Independent arithmetic over native recovery, commitments and debt."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialCurrency
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.core.risk import CollateralSchedule, CollateralTier
from tests.algorithms_q12110.test_q12110_public import reports

from .test_modeled_immediate_match_frontier import _command, _event, _fills
from .test_native_maintenance_price_grid import _simulate
from .test_oma_ordinary_margin import gross
from .test_oma_risk_actions import long_request
from .test_physical_action_durable_receipts import _advance
from .test_physical_action_partial_cancel import _order_state


def cancel(command_id, order_id, at):
    row = _command(command_id, at, 0, 1, 1, 50)
    return replace(row, command=OrderExecutionCommand(command_id=command_id, action="cancel", order_id=order_id))


def cancellation_request(horizon, *, probe_at=None):
    # The gross initial rate is 20% at mark 50. Ten actual lots require
    # 100, and the pending eight and three lots require 80 and 30.
    commands = [
        _command(10, 1, 0, 1, 8, 50),
        _command(20, 2, 0, 1, 3, 50),
        cancel(30, 10, 7),
        cancel(40, 20, 12),
        cancel(41, 20, 15),
    ]
    if probe_at is not None:
        commands.append(_command(50, probe_at, 0, 1, 1, 50))
    visible = sorted((row for row in commands if row.available_at <= horizon),
                     key=lambda row: (row.available_at, row.event_id))
    data = gross(tuple(visible), opening_lots=10, mark=50., horizon=horizon).financial
    events = (
        _event(101, 5, "funding_entitlement", (0, 0, 10), reference="50"),
        _event(102, 6, "funding_payment", (101,), rate="0.22", received=8, causes=(101,)),
    )
    return FinancialExecutionRequestV1(financial=replace(
        data, opening_balances=((0, 1, (220, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 10, 50., 0),),
        carry_bundle=replace(data.carry_bundle, events=tuple(row for row in events if row.available_at <= horizon)),
    ))


def cancel_snapshot(result):
    account, = result.native.risk_summary()["actual"]["units"]
    leaves = tuple(_order_state(result, order)[1] for order in (10, 20))
    signed_margin = account["eligible_collateral"] - account["initial_margin"] - 10 * sum(leaves)
    assert account["initial_margin"] == 100
    return account["nav"], leaves, signed_margin


@pytest.mark.parametrize("horizon,expected", (
    (5, (220, (8, 3), 10)),
    (8, (110, (8, 3), -100)),
    (9, (110, (0, 3), -20)),
    (13, (110, (0, 3), -20)),
    (14, (110, (0, 0), 10)),
))
def test_cancel_effective_releases_margin_in_two_recovery_steps(horizon, expected):
    result = _simulate(cancellation_request(horizon))
    assert cancel_snapshot(result) == expected
    assert _fills(result) == []


@pytest.mark.parametrize("submit_at,accepted", ((6, False), (8, False), (13, True)))
def test_native_admission_restricts_new_risk_until_both_cancels_effective(submit_at, accepted):
    result = _simulate(cancellation_request(submit_at + 2, probe_at=submit_at))
    assert _order_state(result, 50)[1:3] == ((1, "Working") if accepted else (0, "Terminal"))
    decision, = [row for row in reports(result) if row["command_id"] == 50]
    assert decision["report_kind"] == (1 if accepted else 2)


def test_cancel_recovery_restore_preserves_economic_and_receipt_clocks():
    root = cancellation_request(8)
    suffix = cancellation_request(21)
    schema = "oma.risk-recovery.cancel.v1"
    with NativeFinancialStreamSessionV2(root) as session:
        _advance(session)
        checkpoint = session.checkpoint(caller_schema=schema, caller_state=b"recovery")
    restored, caller = NativeFinancialStreamSessionV2.restore(
        root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=schema,
    )
    with restored:
        assert caller == b"recovery"
        restored.append(suffix, expected_generation=0)
        _advance(restored)
        result = restored.result(finalize=True)
    fresh = _simulate(suffix)
    assert cancel_snapshot(result) == cancel_snapshot(fresh) == (110, (0, 0), 10)
    assert reports(result) == reports(fresh)
    canceled = [row for row in reports(result) if row["report_kind"] == 7]
    assert [(row["order_id"], row["economic_at"], row["received_at"]) for row in canceled] == [
        (10, 9, 12), (20, 14, 17),
    ]
    assert len([row for row in reports(result) if row["command_id"] == 41]) == 1
    assert _fills(result) == []


def haircut_and_debt_request(horizon, factor):
    data = long_request(horizon, 75, depth=4, attempt_close=True).financial
    orders = data.order_bundle
    base = orders.initial_risk
    profile, = base.profiles
    collateral = CollateralSchedule(2, (CollateralTier(None, factor),))
    policy = replace(profile, collateral=(*profile.collateral, collateral))
    fx = (*data.fx, replace(data.fx[0], value=10.))
    initial_risk = replace(base, frame=replace(base.frame, fx=fx), profiles=(policy,))
    risk = replace(data.risk_request, frame=replace(data.risk_request.frame, fx=fx), profiles=(policy,))
    events = (*data.carry_bundle.events,
              _event(120, 1, "borrow_terms", (0, 0, 20, 0, 1000, 0, 1000)),
              _event(121, 4, "recall", (0, 0)),
              _event(122, 8, "repay", (0, 0, 600, 1, 1), causes=(121,)))
    events = tuple(sorted((row for row in events if row.available_at <= horizon),
                          key=lambda row: (row.available_at, row.event_id)))
    return FinancialExecutionRequestV1(financial=replace(
        data, fx=fx, currencies=(FinancialCurrency("1", principal_limit=1000), *data.currencies[1:],
                                 FinancialCurrency("1")),
        opening_balances=((0, 0, (0, 0, 0, 600, 0, 0, 0)),
                          (0, 1, (200, 0, 0, 0, 0, 0, 0)),
                          (0, 2, (100, 0, 0, 0, 0, 0, 0))),
        order_bundle=replace(orders, initial_risk=initial_risk), risk_request=risk,
        carry_bundle=replace(data.carry_bundle, events=events),
    ))


def risk_values(result):
    account, = result.native.risk_summary()["actual"]["units"]
    return tuple(account[key] for key in ("nav", "eligible_collateral", "maintenance_margin", "maintenance_shortfall"))


def test_haircut_changes_eligible_collateral_without_nav_or_debt_restatement():
    base = _simulate(haircut_and_debt_request(6, .8))
    stressed = _simulate(haircut_and_debt_request(6, .5))
    assert risk_values(base) == pytest.approx((350, 150, 7.5, 0))
    assert risk_values(stressed) == pytest.approx((350, -150, 7.5, 157.5))
    assert _fills(base) == _fills(stressed) == []
    assert base.financial_audit_page("account.terminal_balances", 0)["rows"] == (
        stressed.financial_audit_page("account.terminal_balances", 0)["rows"]
    )


def test_haircut_triggers_funded_partial_with_separate_unpayable_recalled_debt():
    base = _simulate(haircut_and_debt_request(11, .8))
    stressed = _simulate(haircut_and_debt_request(11, .5))
    assert _fills(base) == []
    assert _fills(stressed) == [(300, 0, 7, -4, "76")]
    assert risk_values(stressed) == pytest.approx((352, -148, 4.5, 152.5))
    account, = stressed.native.risk_summary()["actual"]["units"]
    assert account["flags"]["borrow_recall_pending"] and account["flags"]["currency_shortfall"]
    assert account["flags"]["margin_breach"]
    rows = stressed.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert [(row["currency"], row["available"], row["principal"]) for row in rows] == [
        (0, 0, 600), (1, 102, 0), (2, 100, 0),
    ]
    owed = [row for row in account["liquidity"] if row["currency"] == 0]
    assert owed and all(row["recalled"] and row["shortfall_count"] == 600 for row in owed)
    unsettled = [tuple(int(value) for value in row[[0, 6, 7, 8]])
                 for row in stressed.native.carry_trace.reshape(-1, 9) if row[0] in (121, 122)]
    assert unsettled == [(121, 0, 600, 2), (122, 0, 600, 2)]
    assert stressed.native.carry_shortfalls == 2


@pytest.mark.parametrize("horizon", (7, 8), ids=("before-repayment", "after-repayment"))
def test_recalled_debt_and_partial_fill_survive_restore(horizon):
    root = haircut_and_debt_request(horizon, .5)
    suffix = haircut_and_debt_request(11, .5)
    schema = "oma.risk-recovery.recall.v1"
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        checkpoint = owner.checkpoint(caller_schema=schema, caller_state=b"recall")
    restored, caller = NativeFinancialStreamSessionV2.restore(
        root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=schema,
    )
    with restored:
        assert caller == b"recall"
        restored.append(suffix, expected_generation=0)
        _advance(restored)
        resumed = restored.result(finalize=True)

    fresh = _simulate(suffix)
    assert _fills(resumed) == _fills(fresh) == [(300, 0, 7, -4, "76")]
    assert risk_values(resumed) == pytest.approx(risk_values(fresh))
    assert resumed.native.carry_shortfalls == fresh.native.carry_shortfalls == 2
    assert resumed.native.carry_trace.tolist() == fresh.native.carry_trace.tolist()
    for page in ("account.terminal_balances", "account.terminal_positions", "account.fees"):
        assert resumed.financial_audit_page(page, 0)["rows"] == fresh.financial_audit_page(page, 0)["rows"]
