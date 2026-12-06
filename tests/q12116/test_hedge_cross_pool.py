"""Settlement-pool margin composition over the physical hedge ledger."""

from dataclasses import fields, replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core import financial_hedge
from quantbt.core.financial_hedge import CROSS_POOL_CAPABILITY
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.risk import CrossMarginRiskProfileV1, RiskProfile
from tests.algorithms_q12110.test_q12110_public import fills

from .test_hedge_financial_ledger import replay, request as recorded_hedge
from .test_hedge_funding_liquidation import _funded_case, _maintenance_case
from .test_hedge_order_lifecycle import hedge_case, hedge_positions, run_hedge
from .test_oma_joint_funding_risk import _rows
from .test_physical_action_durable_receipts import _advance


POOL = 77
SCHEMA = "test.cross-pool-hedge.v1"


def _profiles(request):
    root, = request.profiles
    row = {field.name: getattr(root, field.name) for field in fields(RiskProfile) if field.name != "method"}
    return tuple(CrossMarginRiskProfileV1(**{**row, "account": owner}, pool_id=POOL) for owner in (0, 7))


def pooled(financial, *, donor):
    orders = financial.order_bundle
    risk = replace(financial.risk_request, profiles=_profiles(financial.risk_request))
    if orders is not None:
        orders = replace(orders, initial_risk=replace(orders.initial_risk, profiles=_profiles(orders.initial_risk)))
    return replace(financial, accounts=(0, 7), order_bundle=orders, risk_request=risk,
                   opening_balances=(*financial.opening_balances, (7, 0, (donor, 0, 0, 0, 0, 0, 0))))


def _pool(result):
    risk = result.native.risk_summary()["actual"]
    pool, = risk["margin_pools"]
    assert pool["pool_id"] == POOL and pool["physical_accounts"] == [0, 7]
    return pool


def _wallets(result):
    return {row["account"]: row["available"] for row in _rows(result, "account.terminal_balances")}


def test_pool_admits_gross_both_sides_without_moving_donor_cash():
    root = hedge_case(cash=2500).financial
    envelope = FinancialExecutionRequestV1(financial=pooled(root, donor=10_000))
    assert CROSS_POOL_CAPABILITY in envelope.handshake.required_capabilities
    result = run_hedge(envelope)
    assert _wallets(result) == {0: 2300, 7: 10_000}
    assert hedge_positions(result) == {"long": (10, 100., 0), "short": (-6, 110., 0)}
    pool = _pool(result)
    assert [pool[name] for name in ("nav", "gross_exposure", "initial_margin", "maintenance_margin")] == pytest.approx(
        (203, 1680, 84, 16.8))
    assert [row["count"] for row in _rows(result, "account.fees")] == [100, 100]
    assert len(fills(result)) == 2
    sample = result.portfolio_risk_snapshot(account=0, required_profile="gross")
    assert sample.actual.margin_pool_id == POOL
    assert [(row.position_side, row.lots) for row in sample.actual.position_side_lots] == [
        ("long", 10), ("short", -6),
    ]


def test_recorded_sides_and_cash_keep_the_same_physical_keys_in_pool():
    financial = pooled(recorded_hedge(), donor=4000)
    result = replay(financial)
    assert _wallets(result) == {0: 99_800, 7: 4000}
    assert hedge_positions(result) == {"long": (10, 100., 0), "short": (-6, 110., 0)}
    assert _pool(result)["nav"] == 1118.


def test_pool_donor_cannot_supply_traders_missing_fee_cash():
    root = hedge_case(cash=0).financial
    result = run_hedge(FinancialExecutionRequestV1(financial=pooled(root, donor=10_000)))
    assert _wallets(result).get(0, 0) == 0
    assert _wallets(result)[7] == 10_000
    assert fills(result) == []
    assert _rows(result, "account.fees") == []


@pytest.mark.parametrize("donor,remaining,available,shortfall", [
    (500, 8, 2700, 0.0),
    (1500, 10, 9800, 0.0),
])
def test_pooled_maintenance_checks_pool_and_closes_only_long(donor, remaining, available, shortfall):
    root = _maintenance_case("long", -1, 65, 60).financial
    result = run_hedge(FinancialExecutionRequestV1(financial=pooled(root, donor=donor)))
    assert _wallets(result) == {0: available, 7: donor}
    sides = hedge_positions(result)
    assert sides["long"][0] == remaining and sides["short"] == (-6, 110., 0)
    assert _pool(result)["maintenance_shortfall"] == pytest.approx(shortfall)
    assert [row["order_id"] for row in fills(result)] == ([101, 102, 301] if remaining == 8 else [101, 102])


def test_pool_funding_and_side_checkpoint_keep_donor_cash_segregated():
    def envelope(horizon):
        return FinancialExecutionRequestV1(financial=pooled(_funded_case(horizon).financial, donor=4000))

    root = envelope(17)
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        assert _wallets(owner.result()) == {0: 99_400, 7: 4000}
        packet = owner.checkpoint(caller_schema=SCHEMA, caller_state=b"pending side funding")
        owner.append(envelope(40), expected_generation=0)
        _advance(owner)
        warm = owner.result(finalize=True)
    restored, caller = NativeFinancialStreamSessionV2.restore(
        root, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=SCHEMA)
    assert caller == b"pending side funding"
    with restored:
        restored.append(envelope(40), expected_generation=0)
        _advance(restored)
        cold = restored.result(finalize=True)
    for result in (warm, cold, run_hedge(envelope(40))):
        assert _wallets(result) == {0: 101_600, 7: 4000}
        assert hedge_positions(result) == {"long": (6, 100., 1600), "short": (-4, 110., 800)}
        assert _pool(result)["nav"] == 1106
        assert [(row["entitlement"], row["amount"]) for row in _rows(result, "carry.funding_payments")] == [
            (501, -1000), (502, 600),
        ]


def test_pool_roster_and_terminal_pool_identity_are_authoritative():
    root = pooled(hedge_case().financial, donor=4000)
    risk = root.risk_request
    left, right = risk.profiles
    for profiles in ((left,), (left, replace(right, pool_id=78)), (left, replace(right, account=8))):
        with pytest.raises(ContractError, match="cross-pool hedge"):
            FinancialExecutionRequestV1(financial=replace(root, risk_request=replace(risk, profiles=profiles)))
    foreign = tuple(replace(profile, pool_id=78) for profile in risk.profiles)
    with pytest.raises(ContractError, match="retain the settlement pool identity"):
        FinancialExecutionRequestV1(financial=replace(root, risk_request=replace(risk, profiles=foreign)))


def test_native_checks_pool_identity_even_if_python_capability_discovery_is_bypassed(monkeypatch):
    root = pooled(hedge_case().financial, donor=4000)
    envelope = FinancialExecutionRequestV1(financial=root)
    left, right = root.risk_request.profiles
    wrong = replace(root.risk_request, profiles=(left, replace(right, pool_id=POOL + 1)))
    caps = financial_hedge.required_capabilities(root)
    monkeypatch.setattr(financial_hedge, "required_capabilities", lambda _: caps)
    with pytest.raises(ValueError, match="cross-pool hedge requires matching shared gross profiles") as caught:
        run_hedge(replace(envelope, financial=replace(root, risk_request=wrong)))
    assert not hasattr(caught.value, "quantbt_financial_partial")
