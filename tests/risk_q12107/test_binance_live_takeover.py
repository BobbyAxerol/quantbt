from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.binance_closeout import (
    BinanceAdlPositionV1, BinanceInsuranceCapacityV1, BinancePostIocPositionV1,
    allocate_binance_post_ioc, binance_takeover_mandate, binance_takeover_scope,
)
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.risk import BINANCE_TAKEOVER_CAPABILITY
from tests.q12116.test_modeled_immediate_match_frontier import _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_durable_receipts import _advance

from .test_binance_account_margin import loan_event, portfolio


def live(horizon, *, stale_mark=False, wrong_equity=False, replay_mandate=False, competing=False,
         cash=0, candidate_claims=None, competing_entry=120., coverage_per_lot=7):
    root = portfolio(cash=cash, positions=((0, 5), (1, 5)), horizon=horizon).financial
    scope = binance_takeover_scope(event_id=500, source_id=1500, at_ns=1, account=0, fund=10,
        settlement=1, maximum_coverage_count=14, source_sha256="1" * 64)
    events = [scope]
    quotes = []
    for instrument, clock, counterparty, max_adl, uplift, equity in (
        (0, 10, 21, 1, 40, 100), (1, 20, 22, 3, 100, 300),
    ):
        if horizon < clock:
            continue
        order = 51 + instrument
        quote = replace(_quote(order, clock - 2, -1, 1, 100), symbol=instrument, maximum_age_ns=5)
        check = maintenance_check(event_id=900 + order, source_id=1200, source_sequence=instrument,
            at=clock, account=0, symbol=instrument, order_id=order, task_id=order, command_id=order,
            maximum_lots=5, limit_ticks=100, causes=(quote.event_id,))
        quotes.append(quote)
        events.append(check)
        if horizon < clock + 4:
            continue
        mark = root.marks[instrument]
        position = BinancePostIocPositionV1(account=0, instrument=instrument, settlement=1, remaining_lots=4,
            cutoff_ns=clock + 4, ioc_terminal_at_ns=clock, ioc_received_at_ns=clock + 3, mark=mark,
            bankruptcy_price="100", ioc_receipt_sha256="1" * 64, policy_sha256="2" * 64)
        if stale_mark and instrument == 1:
            events.append(replace(loan_event(701, clock + 1, "mark", (instrument, mark.maximum_age_ns)),
                                  reference="100", revision=2))
        fund = BinanceInsuranceCapacityV1(account=10, instrument=instrument, settlement=1, maximum_lots=4,
            available_count=14, coverage_per_lot_count=coverage_per_lot, mark_revision=mark.revision,
            available_at_ns=clock + 1, source_sha256="3" * 64)
        candidate = BinanceAdlPositionV1(account=counterparty, instrument=instrument, settlement=1,
            signed_lots=-4 if instrument == 0 else -5, maximum_reducible_lots=max_adl,
            unrealized_pnl_count=uplift, account_equity_count=equity + int(wrong_equity and instrument == 1),
            mark_revision=mark.revision, available_at_ns=clock + 1, source_sha256="4" * 64)
        candidates = (candidate,)
        if competing and instrument == 1:
            candidates += (replace(candidate, account=23, signed_lots=-3, maximum_reducible_lots=2,
                unrealized_pnl_count=60, account_equity_count=100, source_sha256="5" * 64),)
        if candidate_claims:
            candidates = tuple(replace(row, **candidate_claims.get(row.account, {})) for row in candidates)
        plan = allocate_binance_post_ioc(position=position, fund=fund, candidates=candidates)
        mandate = binance_takeover_mandate(event_id=2000 + instrument, source_id=1600,
            sequence=instrument, maintenance_event_id=check.event_id, plan=plan)
        events.append(mandate)
        if replay_mandate and instrument == 0:
            events.append(replace(mandate, event_id=2100, source_id=1700))
    book = replace(root.order_bundle, opportunities=tuple(quotes))
    balances = (*root.opening_balances, (10, 1, (14, 0, 0, 0, 0, 0, 0)),
        (21, 1, (60, 0, 0, 0, 0, 0, 0)), (22, 1, (200, 0, 0, 0, 0, 0, 0)))
    positions = (*root.opening_positions, (21, 0, -4, 110., 0), (22, 1, -5, 120., 0))
    accounts = (0, 10, 21, 22)
    if competing:
        accounts += (23,)
        balances += ((23, 1, (40, 0, 0, 0, 0, 0, 0)),)
        positions += ((23, 1, -3, competing_entry, 0),)
    return FinancialExecutionRequestV1(financial=replace(root, accounts=accounts,
        order_bundle=book, carry_bundle=CarryBundle(tuple(events)), opening_balances=balances,
        opening_positions=positions))


def _positions(result):
    return {(row["account"], row["instrument"]): row["lots"]
            for row in _rows(result, "account.terminal_positions") if row["lots"]}


def _fund(result):
    row, = [row for row in _rows(result, "account.terminal_balances") if row["account"] == 10]
    return row["available"], row["locked"]


def _lock_ids(result):
    return tuple(row["source_event_id"] for row in _rows(result, "account.operations") if row["kind"] == "Lock")


def test_shared_fund_depletion_and_adl_resume_from_one_native_ledger():
    first, final = live(15), live(25)
    assert BINANCE_TAKEOVER_CAPABILITY in first.handshake.required_capabilities
    with NativeFinancialStreamSessionV2(first) as session:
        _advance(session)
        initial = session.result()
        packet = session.checkpoint(caller_schema="test.binance.takeover", caller_state=b"after-fund")
    assert _fund(initial) == (0, 14)
    assert _positions(initial) == {(0, 0): 1, (0, 1): 5, (10, 0): 2, (21, 0): -3, (22, 1): -5}
    cold, state = NativeFinancialStreamSessionV2.restore(first, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema="test.binance.takeover")
    with cold:
        assert state == b"after-fund"
        cold.append(final, expected_generation=0)
        _advance(cold)
        restored = cold.result(finalize=True)
    baseline = _simulate(final)
    assert _positions(restored) == _positions(baseline) == {
        (0, 0): 1, (0, 1): 1, (10, 0): 2, (21, 0): -3, (22, 1): -2,
    }
    assert _fund(restored) == _fund(baseline) == (0, 14)
    assert _lock_ids(initial) == _lock_ids(restored) == _lock_ids(baseline)
    winners = {row["account"]: row["available"] for row in _rows(restored, "account.terminal_balances")
               if row["account"] in (21, 22)}
    assert winners == {21: 70, 22: 260}
    postings = [(row["account"], row["causation_id"]) for row in _rows(restored, "account.operations")
                if row["kind"] == "PositionFill" and row["correlation_id"] in (2000, 2001)]
    assert postings == [(0, 2000), (10, 2000), (0, 2000), (21, 2000), (0, 2001), (22, 2001)]


def test_native_adl_ranks_two_counterparties_after_fund_capacity_is_exhausted():
    result = _simulate(live(25, competing=True))
    # Account 23 ranks ahead of 22 by 60/100 versus 100/300, despite input order.
    fills = [(row["account"], row["lots"], row["economic_at"], row["available_at"])
             for row in _rows(result, "account.operations")
             if row["kind"] == "PositionFill" and row["correlation_id"] == 2001]
    assert fills == [(0, -2, 24, 24), (23, 2, 24, 24), (0, -2, 24, 24), (22, 2, 24, 24)]
    assert _positions(result) == {(0, 0): 1, (10, 0): 2, (21, 0): -3, (22, 1): -3, (23, 1): -1}
    assert _fund(result) == (0, 14) and len(_lock_ids(result)) == 1
    cash = {row["account"]: row["available"] for row in _rows(result, "account.terminal_balances")
            if row["account"] in (22, 23)}
    assert cash == {22: 240, 23: 80}


@pytest.mark.parametrize("claim", (
    pytest.param({"unrealized_pnl_count": 59}, id="incorrect-positive-pnl"),
    pytest.param({"unrealized_pnl_count": 0}, id="incorrect-zero-pnl"),
    pytest.param({"signed_lots": 3}, id="incorrect-side"),
    pytest.param({"account_equity_count": 0}, id="incorrect-zero-equity"),
))
def test_native_adl_rejects_inconsistent_claims_before_filtering(claim):
    prefix = live(23, competing=True)
    suffix = live(25, competing=True, candidate_claims={23: claim})
    schema = "test.binance.adl-claims"
    with NativeFinancialStreamSessionV2(prefix) as session:
        _advance(session)
        before = session.result()
        packet = session.checkpoint(caller_schema=schema, caller_state=b"received IOC")
    cold, state = NativeFinancialStreamSessionV2.restore(prefix, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema=schema)
    with cold:
        assert state == b"received IOC"
        cold.append(suffix, expected_generation=0)
        _advance(cold)
        resumed = cold.result(finalize=True)
    for result in (_simulate(suffix), resumed):
        assert _positions(result) == _positions(before) == {
            (0, 0): 1, (0, 1): 4, (10, 0): 2, (21, 0): -3, (22, 1): -5, (23, 1): -3,
        }
        assert _fund(result) == _fund(before) == (0, 14)
        assert _lock_ids(result) == _lock_ids(before)
        assert all(row["correlation_id"] != 2001 for row in _rows(result, "account.operations"))


def test_native_adl_excludes_consistent_zero_pnl_after_ledger_validation():
    claim = {23: {"unrealized_pnl_count": 0, "account_equity_count": 40}}
    result = _simulate(live(25, competing=True, candidate_claims=claim, competing_entry=100.))
    assert _positions(result) == {
        (0, 0): 1, (0, 1): 1, (10, 0): 2, (21, 0): -3, (22, 1): -2, (23, 1): -3,
    }
    fills = [(row["account"], row["lots"]) for row in _rows(result, "account.operations")
             if row["kind"] == "PositionFill" and row["correlation_id"] == 2001]
    assert fills == [(0, -3), (22, 3)]


@pytest.mark.parametrize("coverage_per_lot", (7, 3), ids=("partial-fund", "full-fund"))
def test_invalid_adl_claim_rejects_the_whole_takeover_including_insurance(coverage_per_lot):
    result = _simulate(live(15, candidate_claims={21: {"unrealized_pnl_count": 0}},
                            coverage_per_lot=coverage_per_lot))
    assert _fund(result) == (14, 0) and _lock_ids(result) == ()
    assert _positions(result) == {(0, 0): 4, (0, 1): 5, (21, 0): -4, (22, 1): -5}
    assert all(row["correlation_id"] != 2000 for row in _rows(result, "account.operations"))


def test_checkpoint_preserves_queued_takeover_after_ioc_receipt_before_effective_clock():
    first = live(15)
    with NativeFinancialStreamSessionV2(first) as session:
        for _ in range(32):
            view = session.advance_orders()
            assert view is not None
            session.submit_orders(())
            if view.received_at == 13:
                assert view.known_balance_count(10, 1, 0) == 14
                assert view.known_balance_count(10, 1, 2) == 0
                break
        else:
            pytest.fail("maintenance IOC receipt was not delivered")
        pending = session.checkpoint(caller_schema="test.binance.takeover", caller_state=b"queued")
    cold, state = NativeFinancialStreamSessionV2.restore(first, pending,
        expected_sha256=sha256(pending).hexdigest(), caller_schema="test.binance.takeover")
    with cold:
        assert state == b"queued"
        _advance(cold)
        result = cold.result(finalize=True)
    assert _fund(result) == (0, 14)
    assert _positions(result)[(0, 0)] == 1
    assert len(_lock_ids(result)) == 1


@pytest.mark.parametrize("defect", ("stale_mark", "wrong_equity"))
def test_takeover_cannot_use_stale_mark_or_fabricated_rank(defect):
    result = _simulate(live(25, **{defect: True}))
    assert _fund(result) == (0, 14)
    assert _positions(result) == {
        (0, 0): 1, (0, 1): 4, (10, 0): 2, (21, 0): -3, (22, 1): -5,
    }
    assert len(_lock_ids(result)) == 1


def test_native_adl_refuses_second_mandate_for_same_terminal_ioc():
    with pytest.raises((RuntimeError, ValueError), match="Binance takeover mandate"):
        _simulate(live(15, replay_mandate=True))


def test_takeover_leaves_recovered_account_and_fund_unchanged_without_terminal_ioc():
    result = _simulate(live(25, cash=100))
    assert _fund(result) == (14, 0)
    assert _positions(result) == {(0, 0): 5, (0, 1): 5, (21, 0): -4, (22, 1): -5}
    assert _lock_ids(result) == ()
