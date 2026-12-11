"""Bounded hedge profile and source-ordered funding cash oracles."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core import financial_hedge
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.risk import RiskScenario

from .test_hedge_financial_ledger import replay, request as recorded_hedge
from .test_hedge_funding_liquidation import _ledger
from .test_hedge_order_lifecycle import hedge_case, run_hedge
from .test_modeled_immediate_match_frontier import _event
from .test_oma_joint_funding_risk import _rows
from .test_physical_action_durable_receipts import _advance


@pytest.mark.parametrize(("route", "profiles"), (
    ("recorded", "scenario"),
    ("recorded", "multiple"),
    ("initial", "foreign"),
    ("initial", "missing"),
    ("terminal", "venue_exact"),
    ("terminal", "scenario-tape"),
))
def test_hedge_risk_refuses_outside_single_gross_profile(route, profiles):
    financial = recorded_hedge() if route == "recorded" else hedge_case().financial
    risk = financial.risk_request
    if route == "initial":
        risk = financial.order_bundle.initial_risk
    profile, = risk.profiles

    if profiles == "multiple":
        invalid = replace(risk, profiles=(profile, replace(profile, profile_id=12)))
    elif profiles == "foreign":
        invalid = replace(risk, profiles=(replace(profile, account=1),))
    elif profiles == "missing":
        invalid = None
    elif profiles == "scenario-tape":
        invalid = replace(risk, scenarios=(RiskScenario(1, risk.frame, (1.,)),))
    else:
        invalid = replace(risk, profiles=(replace(profile, method=profiles),))

    if route == "initial":
        bundle = financial.order_bundle
        financial = replace(financial, order_bundle=replace(
            bundle, initial_risk=invalid, risk_observation_plan=bundle.risk_observation_plan if invalid else None,
        ))
    else:
        financial = replace(financial, risk_request=invalid)
    with pytest.raises(ContractError, match="single-account gross profile") as caught:
        FinancialExecutionRequestV1(financial=financial)
    assert caught.value.code == "UNSUPPORTED_FINANCIAL_HEDGE"


def test_native_rechecks_terminal_hedge_gross_before_owner(monkeypatch):
    financial = recorded_hedge()
    risk = financial.risk_request
    unsupported = replace(risk, profiles=(replace(risk.profiles[0], method="venue_exact"),))
    monkeypatch.setattr(financial_hedge, "required_capabilities",
                        lambda _: (financial_hedge.CAPABILITY, financial_hedge.READBACK_CAPABILITY))
    with pytest.raises(ValueError, match="UNSUPPORTED_FINANCIAL_HEDGE.*single-account gross profile") as caught:
        replay(replace(financial, risk_request=unsupported))
    assert not hasattr(caught.value, "quantbt_financial_partial")


def _cash_constrained_case(*, pay_credit_first, horizon=30, ambiguous=False):
    fixings = tuple(financial_hedge.funding_entitlement_by_side(
        _event(event_id, 12, "funding_entitlement", (0, 0, 97), reference="100"), side)
        for event_id, side in ((501, "long"), (502, "short")))
    bills = []
    for index, (payment, fixing) in enumerate(((503, 501), (504, 502))):
        row = _event(payment, 15, "funding_payment", (fixing,), rate="0.1", received=19, causes=(fixing,))
        bills.append(replace(
            row, source_id=1_000_503 + (index if ambiguous else 0),
            source_sequence=1-index if pay_credit_first else index,
        ))
    return hedge_case(horizon=horizon, cash=10_000, carry_events=fixings + tuple(bills), feedback=3)


@pytest.mark.parametrize("bypass_python", (False, True), ids=("typed-envelope", "native-ingress"))
def test_hedge_funding_refuses_ambiguous_same_clock_sources(bypass_python, monkeypatch):
    if bypass_python:
        monkeypatch.setattr(financial_hedge, "required_capabilities",
                            lambda _: (financial_hedge.CAPABILITY, financial_hedge.READBACK_CAPABILITY))
    with pytest.raises(ValueError, match="same-clock hedge funding bills require a single source sequence") as caught:
        run_hedge(_cash_constrained_case(pay_credit_first=False, ambiguous=True))
    assert not hasattr(caught.value, "quantbt_financial_partial")


def _assert_credit_first_book(result):
    assert _ledger(result) == ((5800, 0, 0, 0), {"long": (10, 100., 0), "short": (-6, 110., 0)})
    assert [row["count"] for row in _rows(result, "account.fees")] == [100, 100]
    funding_cash = [row for row in _rows(result, "account.cash_postings") if row["economic_at"] == 15]
    funding_events = {row["operation_id"]: row["correlation_id"] for row in _rows(result, "account.operations")
                      if row["kind"] == "SettledCashflow" and row["channel"] == "Funding"}
    assert [(funding_events[row["operation_id"]], row["before_count"], row["after_count"]) for row in funding_cash] == [
        (504, 9800, 15_800), (503, 15_800, 5800),
    ]
    amounts = _rows(result, "carry.funding_payments")
    assert {row["entitlement"]: row["amount"] for row in amounts} == {501: -10_000, 502: 6000}


def test_hedge_same_clock_funding_uses_authored_source_sequence():
    fresh = run_hedge(_cash_constrained_case(pay_credit_first=True))
    _assert_credit_first_book(fresh)

    with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
        run_hedge(_cash_constrained_case(pay_credit_first=False))
    partial = caught.value.quantbt_financial_partial
    assert caught.value.failed_operation == 503
    assert partial.status == "INCOMPLETE"
    assert partial.balance_counts.reshape(-1, 7)[0, 0] == 9800
    assert partial.position_lots.tolist() == [10, -6]
    with pytest.raises(ValueError, match="financial audit page unavailable: Poisoned"):
        partial.financial_audit_page_v1("carry.funding_payments", 0, 32, 4096)


def test_hedge_source_order_and_pending_funding_receipts_restore():
    root = _cash_constrained_case(pay_credit_first=True, horizon=17)
    schema = "test.hedge.source-ordered-funding.v1"
    with NativeFinancialStreamSessionV2(root) as owner:
        assert all(at < 19 for at in _advance(owner))
        _assert_credit_first_book(owner.result())
        packet = owner.checkpoint(caller_schema=schema, caller_state=b"two funding bills awaiting receipt")
    restored, caller = NativeFinancialStreamSessionV2.restore(
        root, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema,
    )
    with restored:
        assert caller == b"two funding bills awaiting receipt"
        restored.append(_cash_constrained_case(pay_credit_first=True), expected_generation=0)
        reports = {}
        for _ in range(2):
            view = restored.advance_orders()
            assert view.received_at == 19
            for report_id, event_id in view.received_account_report_ids.reshape(-1, 2).tolist():
                assert reports.setdefault(report_id, event_id) == event_id
            restored.submit_orders(())
        assert restored.advance_orders() is None
        assert list(reports.values()) == [504, 503]
        _assert_credit_first_book(restored.result(finalize=True))
