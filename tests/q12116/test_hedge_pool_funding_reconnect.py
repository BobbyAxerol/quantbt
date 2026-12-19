"""Funding order versus GTC reserve and pooled maintenance, in minor units."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_hedge import funding_entitlement_by_side
from quantbt.core.outcome_source import OutcomeUnavailable
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_ag107_pool_depth import pool_request
from tests.q12116.test_hedge_order_lifecycle import hedge_positions, run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _event
from tests.q12116.test_oma_joint_funding_risk import _rows


def _case(at, rate, wallet=10900, cut=40, depth=5, reverse=False):
    req = pool_request(
        depth, (200, 300), trader=wallet, mark=55, horizon=cut, feedback=3
    )
    f = req.financial
    fixings = [
        funding_entitlement_by_side(
            _event(i, 11, "funding_entitlement", (0, 0, 99), reference="100"), side
        )
        for i, side in ((601, "long"), (602, "short"))
    ]
    bills = [
        replace(
            _event(
                i + 2, at, "funding_payment", (i,), rate=rate, received=20, causes=(i,)
            ),
            source_id=1000603,
            source_sequence=602 - i if reverse else i - 601,
        )
        for i in (601, 602)
    ]
    events = f.carry_bundle.events + tuple(
        e for e in fixings + bills if e.available_at <= cut
    )
    return replace(
        req, financial=replace(f, carry_bundle=replace(f.carry_bundle, events=events))
    )


def _check_book(result, wallet, at, sign, reverse, depth):
    # Fixing at 11 precedes the GTC and IOC. Each side pays on its original lots.
    bills = {603: -1000 * sign, 604: 600 * sign}
    order = [604, 603] if reverse else [603, 604]
    assert [
        (r["payment_id"], r["amount"]) for r in _rows(result, "carry.funding_payments")
    ] == sorted(bills.items())
    ops = {
        r["operation_id"]: r["correlation_id"]
        for r in _rows(result, "account.operations")
        if r["kind"] == "SettledCashflow" and r["channel"] == "Funding"
    }
    posts = [
        (ops[r["operation_id"]], r["economic_at"], r["after_count"] - r["before_count"])
        for r in _rows(result, "account.cash_postings")
        if r["operation_id"] in ops
    ]
    assert posts == [(i, at, bills[i]) for i in order]

    # Two entry fees plus the GTC's realized loss and minimum fee.
    # Funding at the quote clock settles before the maintenance check.
    spendable = wallet - 3800 + (sum(bills.values()) if at <= 14 else 0)
    pool_equity = spendable + 500 - 9 * 4500 + 6 * 5500
    mm = (9 + 6) * 55
    lots = min(depth - 1, 4, (spendable - 100) // 3500) if pool_equity < mm else 0
    expected = [(401, 1, 65)] + ([(301, lots, 65)] if lots else [])
    assert [
        (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in fills(result)
        if r["economic_at"] == 14
    ] == expected
    fees = [100] * (3 + bool(lots))
    assert [r["count"] for r in _rows(result, "account.fees")] == fees
    cash = wallet + sum(bills.values()) - 3500 * (lots + 1) - sum(fees)
    balances = _rows(result, "account.terminal_balances")
    assert {r["account"]: (r["available"], r["reserved"]) for r in balances} == {
        0: (cash, 0),
        7: (200, 0),
        8: (300, 0),
    }
    assert hedge_positions(result) == {
        "long": (9 - lots, 100.0, -3500 * (1 + lots)),
        "short": (-6, 110.0, 0),
    }
    nav = cash + 500 - (9 - lots) * 4500 + 6 * 5500
    (pool,) = result.native.risk_summary()["actual"]["margin_pools"]
    assert pool["nav"] == pytest.approx(nav / 100)
    assert pool["maintenance_shortfall"] == pytest.approx(
        max(0, (15 - lots) * 55 - nav) / 100
    )


@pytest.mark.parametrize("at", [13, 14, 15])
@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "wallet,depth",
    [(10899, 5), (10900, 5), (11299, 2), (11299, 5), (11300, 5), (11301, 5)],
)
def test_payment_vs_maintenance_at_last_spendable_minor(
    at, sign, reverse, wallet, depth
):
    case = _case(
        at, "0.01" if sign == 1 else "-0.01", wallet, reverse=reverse, depth=depth
    )
    # Late debit cannot borrow donor cash or pre-net the following credit.
    if at == 15 and depth == 5 and wallet >= 10900:
        left = wallet - 10900
        first_debit = 600 if sign < 0 else 1000
        debit_first = reverse == (sign < 0)
        if (debit_first and left < first_debit) or (sign > 0 and left < 400):
            with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
                run_hedge(case)
            assert caught.value.failed_operation == (603 if sign > 0 else 604)
            partial = caught.value.quantbt_financial_partial
            assert partial.status == "INCOMPLETE"
            assert partial.position_lots.tolist() == [7, -6]
            assert partial.balance_counts.reshape(-1, 7).tolist() == [
                [left + (0 if debit_first else 600)] + [0] * 6,
                [200] + [0] * 6,
                [300] + [0] * 6,
            ]
            return
    _check_book(run_hedge(case), wallet, at, sign, reverse, depth)


def _drain(session):
    trace = []
    while (view := session.advance_orders()) is not None:
        trace.append(
            (view.received_at, tuple(view.received_account_report_ids.tolist()))
        )
        session.submit_orders(())
    return trace


@pytest.mark.parametrize("cut", [13, 14, 15, 16, 17, 19, 20])
def test_reconnect_preserves_reservation_execution_and_pending_bills(cut):
    schema = "quantbt.hedge.funded.ioc.v1"
    state = str(cut).encode()
    full = _case(15, "0.01", 11300, reverse=True)
    prefix = _case(15, "0.01", 11300, cut, reverse=True)
    with NativeFinancialStreamSessionV2(full) as uninterrupted:
        reference = _drain(uninterrupted)
        direct = uninterrupted.result(finalize=True)
    assert [(at, ids[1::2]) for at, ids in reference if ids] == [(20, (604, 603))] * 2
    assert any(at == 17 for at, _ in reference)

    def resume(session):
        session.append(full, expected_generation=0)
        assert before + _drain(session) == reference
        return session.result(finalize=True)

    with NativeFinancialStreamSessionV2(prefix) as session:
        before = _drain(session)
        assert before == [v for v in reference if v[0] <= cut]
        row = _rows(session.result(), "account.terminal_balances")[0]
        assert row["account"] == 0
        assert (row["available"], row["reserved"]) == {
            13: (7500, 3600),
            14: (400, 0),
        }.get(cut, (0, 0))
        packet = session.checkpoint(caller_schema=schema, caller_state=state)
        warm = resume(session)
    restored, caller = NativeFinancialStreamSessionV2.restore(
        prefix, packet, caller_schema=schema, expected_sha256=sha256(packet).hexdigest()
    )
    with restored:
        assert caller == state
        cold = resume(restored)
    assert reports(warm) == reports(cold) == reports(direct)
    for result in (direct, warm, cold):
        _check_book(result, 11300, 15, 1, True, 5)


@pytest.mark.parametrize("delta", [-1, 0, 1])
@pytest.mark.parametrize("sign", [1, -1])
def test_bills_move_pool_across_exact_maintenance_boundary(delta, sign):
    # After the GTC at 65, pooled NAV equals MM (825) for
    # 11625 of effective starting cash, including the net funding change.
    wallet = 11625 + 400 * sign + delta
    result = run_hedge(_case(14, "0.01" if sign == 1 else "-0.01", wallet))
    assert any(r["order_id"] == 301 for r in fills(result)) == (delta < 0)
    _check_book(result, wallet, 14, sign, False, 5)


@pytest.mark.parametrize("reverse,available", [(False, 399), (True, 999)])
def test_unfunded_bill_after_reconnect_preserves_only_committed_postings(
    reverse, available
):
    schema = "quantbt.hedge.failed.ioc.v1"
    prefix = _case(15, "0.01", 11299, 14, reverse=reverse)
    full = _case(15, "0.01", 11299, reverse=reverse)

    def reject(session):
        session.append(full, expected_generation=0)
        with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
            _drain(session)
        partial = caught.value.quantbt_financial_partial
        assert partial.status == "INCOMPLETE"
        assert partial.position_lots.tolist() == [7, -6]
        assert partial.balance_counts.reshape(-1, 7).tolist() == [
            [available] + [0] * 6,
            [200] + [0] * 6,
            [300] + [0] * 6,
        ]
        with pytest.raises(OutcomeUnavailable, match="no complete admitted chunk"):
            session.result()

    with NativeFinancialStreamSessionV2(prefix) as session:
        _drain(session)
        packet = session.checkpoint(caller_schema=schema, caller_state=b"pre-bills")
        reject(session)
    restored, caller = NativeFinancialStreamSessionV2.restore(
        prefix, packet, caller_schema=schema, expected_sha256=sha256(packet).hexdigest()
    )
    with restored:
        assert caller == b"pre-bills"
        reject(restored)
