"""Joint scenario pooling uses actual books and the native order risk owner."""
from dataclasses import fields, replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import FinancialInstrument
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.risk import (
    PORTFOLIO_MARGIN_CAPABILITY, CollateralSchedule, CollateralTier, MarginParameters,
    PortfolioMarginRiskProfileV1, RiskCommitment, RiskProfile,
)
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.risk_q12107.support import balance, endpoint, fill, operation, profile, request, scenario, schedule

POOL = 71


def pooled(row):
    attributes = {item.name: getattr(row, item.name) for item in fields(RiskProfile)
                  if item.name != "method"}
    return PortfolioMarginRiskProfileV1(pool_id=POOL, **attributes)


def pool(snapshot):
    result, = snapshot["margin_pools"]
    assert (result["pool_id"], result["physical_accounts"]) == (POOL, [0, 1])
    return result


def fixed_root():
    terms = MarginParameters(1.5, 1., initial_addon=7., maintenance_addon=3.)
    return request(accounts=(0, 1), fx=(1, 2), marks=(100, 100),
        instruments=(FinancialInstrument(0, "1"), FinancialInstrument(0, "1")),
        opening_balances=(balance(available=300), balance(1, 1, available=20)),
        opening_positions=((0, 0, 10, 100., 0), (1, 1, -8, 100., 0)),
        profiles=(pooled(profile(0, margin=terms)),
                  pooled(profile(1, collateral=(schedule(), schedule(1, factor=.75)), margin=terms))),
        scenarios=(scenario(1, (80, 75), fx=(1, 1.5), factors=(1, .8)),
                   scenario(2, (125, 130), fx=(1, 3))),
        commitments=(RiskCommitment(90, 1, (fill(50, 1, 4, account=1),),
                                    initial_charge=4., maintenance_charge=2.),))


def public(root):
    result = endpoint().simulate(financial_request=FinancialExecutionRequestV1(financial=root))
    return result, result.summary()["risk"]


def test_joint_scenario_offsets_and_haircut_are_combined_before_the_maximum():
    result, report = public(fixed_root())
    actual = pool(report["actual"])
    assert (actual["nav"], actual["eligible_collateral"]) == pytest.approx((340, 330))
    assert [(row["scenario_id"], row["nav_loss"], row["collateral_loss"], row["loss"])
            for row in actual["scenarios"]] == [(1, 10, 12, 12), (2, 0, 0, 0)]
    assert (actual["initial_margin"], actual["maintenance_margin"]) == (29, 17)
    assert [row["scenarios"][0]["loss"] for row in report["actual"]["units"]] == [200, 0]
    projected = pool(report["projected"]["snapshot"])
    assert (projected["initial_margin"], projected["maintenance_margin"]) == (175, 115)
    assert result.native.posting_count == 0
    for account in (0, 1):
        assert result.portfolio_risk_snapshot(account=account, required_profile="scenario").actual.margin_pool_id == POOL


def test_joint_portfolio_refuses_edited_member_terms_and_unavailable_fx():
    root = fixed_root()
    risk = root.risk_request
    first, second = risk.profiles
    mismatch = replace(second, margin=replace(second.margin, initial_addon=8))
    with pytest.raises(ValueError, match="inconsistent margin policy"):
        public(replace(root, risk_request=replace(risk, profiles=(first, mismatch))))
    low, high = risk.scenarios
    missing = replace(low, frame=replace(low.frame, fx=(low.frame.fx[0], None)))
    _, report = public(replace(root, risk_request=replace(risk, scenarios=(missing, high))))
    actual = pool(report["actual"])
    assert actual["initial_margin"] is None and report["actual"]["flags"]["unavailable"]


def order_root(*, horizon=30, reduce_symbol=0, orders=True, stale=False):
    base = gross((), horizon=horizon).financial
    book = base.order_bundle
    first, = book.instruments
    instruments = (first, replace(first, symbol=1, instrument=1))
    risk = book.initial_risk
    terms = MarginParameters(1., 1.)
    policy, = risk.profiles
    profiles = tuple(pooled(replace(policy, account=account, margin=terms)) for account in (0, 1))
    scenario_mark = replace(risk.frame.marks[0], value=80., maximum_age_ns=3 if stale else 1000)
    stress = replace(risk.frame, marks=(scenario_mark, scenario_mark))
    joint = replace(risk, profiles=profiles, frame=replace(risk.frame, marks=base.marks * 2),
                    scenarios=(replace(scenario(1), frame=stress, collateral_factors=(1., 1.)),))
    terminal = replace(joint, frame=replace(joint.frame, as_of=horizon),
                       scenarios=tuple(replace(s, frame=replace(s.frame, as_of=horizon)) for s in joint.scenarios))
    # The market owns two native symbols. The side plus quote authorizes exactly
    # four lots. The right-leg buy would increase stress rather than repair it.
    account = reduce_symbol
    side = -1 if account == 0 else 1
    action = maintenance_check(event_id=400, source_id=400, source_sequence=0, at=5,
        account=account, symbol=reduce_symbol, order_id=50, task_id=50, command_id=50,
        maximum_lots=4, limit_ticks=100)
    quote = replace(_quote(1, 5, side, 4, 100), symbol=reduce_symbol)
    carry = CarryBundle((action,) if orders and horizon >= 5 else ())
    return FinancialExecutionRequestV1(financial=replace(
        base, accounts=(0, 1), instruments=base.instruments * 2, marks=base.marks * 2,
        opening_balances=((0, 1, (50, 0, 0, 0, 0, 0, 0)), (1, 1, (10, 0, 0, 0, 0, 0, 0))),
        opening_positions=((0, 0, 10, 100., 0), (1, 1, -6, 100., 0)),
        order_bundle=replace(book, profile=replace(book.profile, submit_latency_ns=0),
                             initial_risk=joint, instruments=instruments,
                             opportunities=(quote,) if orders and horizon >= 5 else ()),
        carry_bundle=carry, risk_request=terminal,
    ))


@pytest.mark.parametrize("reduce_symbol,expected", ((0, (6, -6)), (1, (10, -6))))
def test_maintenance_projects_joint_risk_before_posting_either_leg(reduce_symbol, expected):
    root = order_root(reduce_symbol=reduce_symbol)
    assert PORTFOLIO_MARGIN_CAPABILITY in root.handshake.required_capabilities
    result = _simulate(root)
    _assert_positions(result, expected)
    actual = pool(result.native.risk_summary()["actual"])
    assert actual["maintenance_shortfall"] == (0 if reduce_symbol == 0 else 20)
    assert [(row["account"], row["available"]) for row in _rows(result, "account.terminal_balances")] == [(0, 50), (1, 10)]


def _assert_positions(result, expected):
    assert [(row["account"], row["instrument"], row["lots"])
            for row in _rows(result, "account.terminal_positions")] == [(0, 0, expected[0]), (1, 1, expected[1])]


def test_joint_maintenance_holds_for_stale_scenario_and_restore_recomputes():
    _assert_positions(_simulate(order_root(stale=True)), (10, -6))
    initial, terminal = order_root(horizon=4), order_root()
    with NativeFinancialStreamSessionV2(initial) as stream:
        _advance(stream)
        packet = stream.checkpoint(caller_schema="test.joint-portfolio", caller_state=b"pending")
        stream.append(terminal, expected_generation=0)
        _advance(stream)
        warm = stream.result(finalize=True)
    restored, state = NativeFinancialStreamSessionV2.restore(
        initial, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema="test.joint-portfolio",
    )
    assert state == b"pending"
    with restored:
        restored.append(terminal, expected_generation=0)
        _advance(restored)
        cold = restored.result(finalize=True)
    expected = _simulate(terminal)
    for result in (expected, warm, cold):
        _assert_positions(result, (6, -6))
    assert cold.native.risk_summary() == warm.native.risk_summary() == expected.native.risk_summary()


def test_joint_admission_includes_the_other_members_working_remainder():
    from tests.q12116.test_physical_action_partial_cancel import _order_state

    root = order_root(orders=False).financial
    first = _command(1, 2, 0, 1, 1, 100)
    second = _command(2, 3, 1, 1, 1, 100)
    second = replace(second, command=replace(second.command, symbol=1))
    quote = _quote(1, 10, 1, 1, 100)
    book = replace(root.order_bundle, scheduled_commands=(first, second), opportunities=(quote,))
    root = replace(root, order_bundle=book, opening_positions=(),
                   opening_balances=((0, 1, (15, 0, 0, 0, 0, 0, 0)), (1, 1, (15, 0, 0, 0, 0, 0, 0))))
    result = _simulate(FinancialExecutionRequestV1(financial=root))
    assert _order_state(result, 1)[:3] == (1, 0, "Terminal")
    assert _order_state(result, 2)[:3] == (0, 0, "Terminal")
    assert "order risk worsens pooled maintenance deficit" in result.native.order_execution.report_reasons
    assert [(row["account"], row["lots"]) for row in _rows(result, "account.terminal_positions")] == [(0, 1)]
    assert pool(result.native.risk_summary()["actual"])["maintenance_margin"] == 20


def test_live_portfolio_readback_uses_committed_mark_without_rewriting_stress():
    root = order_root(orders=False).financial
    mark = CarryEvent(401, "mark", (0, 100), 6, 6, 401, 0, reference="110", received_at=7)
    live = replace(root, carry_bundle=CarryBundle((mark,)))
    result = _simulate(FinancialExecutionRequestV1(financial=live))
    report = result.native.risk_summary()
    assert report["actual_price_basis"] == "committed_carry_prices_v2"
    actual = pool(report["actual"])
    assert (actual["nav"], actual["maintenance_margin"], actual["maintenance_shortfall"]) == (160, 180, 20)
    assert actual["scenarios"][0]["nav"] == -20
    _assert_positions(result, (10, -6))


def test_joint_portfolio_requires_typed_envelope_and_coherent_frontier():
    root = fixed_root()
    with pytest.raises(ValueError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        endpoint().simulate(financial_request=root)
    risk = root.risk_request
    low, high = risk.scenarios
    future = replace(low, frame=replace(low.frame, as_of=root.as_of + 1))
    with pytest.raises(ValueError, match="scenario frontier differs"):
        public(replace(root, risk_request=replace(risk, scenarios=(future, high))))


def test_joint_margin_tiers_apply_to_collateral_and_debt_stays_a_full_liability():
    root = fixed_root()
    risk = root.risk_request
    first, second = risk.profiles
    tiers = CollateralSchedule(1, (CollateralTier(10., .9), CollateralTier(None, .5)))
    second = replace(second, collateral=(schedule(), tiers))
    # Fee is one reporting-currency unit. Margin never moves either cash wallet.
    fee = operation(99, "fee", (0,), fees=((0, 100, 17),))
    root = replace(
        root, operations=(fee,), risk_request=replace(risk, profiles=(first, second), commitments=()),
        opening_balances=(balance(available=300), balance(1, 1, available=20, principal=3, interest=1)),
    )
    result, report = public(root)
    actual = pool(report["actual"])
    assert (actual["nav"], actual["eligible_collateral"]) == pytest.approx((331, 319))
    low = actual["scenarios"][0]
    assert (low["nav_loss"], low["collateral_loss"], low["loss"]) == pytest.approx((8, 9.2, 9.2))
    assert (actual["initial_margin"], actual["maintenance_margin"]) == pytest.approx((20.8, 12.2))
    assert result.native.balance_counts.reshape(-1, 7)[:, 0].tolist() == [29900, 2000]
