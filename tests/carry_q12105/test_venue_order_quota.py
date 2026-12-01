"""Native OKX-modeled potential quota, order clocks and actual accrual."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from quantbt.adapters.venue_margin_policy import BorrowQuotaOverrideV1, compile_okx_order_quota_terms
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent, ORDER_QUOTA_LAW_PREFIX
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_replay import FinancialCurrency
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionOpportunity, OrderExecutionScheduledCommand
from tests.orders_q12108.test_public_financial_orders import command, endpoint, fixture_request
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance

DAY = 86_400_000_000_000
KNOWN = 1_800_000_000_000_000_000
MANIFEST = Path(__file__).resolve().parents[2] / "docs/upgrades/oma/venue_profile_specs/okx-binance-public-2026-12-01.json"
DIGEST = "04d1d2851cc2b160be6ef39d26072037ce3f0306b218e641ce0d129f6fc201c3"
OVERRIDE = BorrowQuotaOverrideV1(
    parent_snapshot_sha256=DIGEST, account=0, currency_symbol="BTC", known_at_ns=KNOWN,
    effective_at_ns=KNOWN, reason="literal small account sensitivity fixture", capacity="0.20", daily_rate="0.10",
)


def terms(override=OVERRIDE, **changes):
    options = dict(manifest_sha256=DIGEST, currency_symbol="BTC", account=0, currency=1,
        quantum="0.01", known_at_ns=KNOWN, effective_at_ns=KNOWN, simulation_at_ns=1,
        maximum_age_ns=3 * DAY, event_id=100, source_id=1010, source_sequence=0, override=override)
    options.update(changes)
    return compile_okx_order_quota_terms(MANIFEST.read_bytes(), **options)


def at(at_ns, cid, oid, *, action="place", size=30):
    return OrderExecutionScheduledCommand(
        command=command(cid, oid, action=action, side=-1, lots=size),
        event_id=cid, source_id=100 + cid, source_sequence=0,
        economic_at=at_ns, available_at=at_ns, received_at=at_ns,
    )


def opportunity(at_ns, event_id, lots):
    return OrderExecutionOpportunity(event_id=event_id, source_id=300 + event_id, source_sequence=0,
        economic_at=at_ns, available_at=at_ns, received_at=at_ns, liquidity_id=event_id, symbol=0,
        side=-1, price_ticks=10000, lots=lots, role="maker", maximum_age_ns=0)


def request(horizon, commands, quotes=(), events=None, *, policy=OVERRIDE, owned=100):
    base = fixture_request(static=True)
    orders = replace(base.order_bundle, instruments=base.order_bundle.instruments[:1], initial_risk=None,
        profile=replace(base.order_bundle.profile, cancel_latency_ns=4, feedback_latency_ns=2),
        scheduled_commands=tuple(row for row in commands if row.available_at <= horizon),
        opportunities=tuple(row for row in quotes if row.available_at <= horizon))
    fx = tuple(replace(row, maximum_age_ns=4 * DAY) for row in base.fx)
    carry = [terms(policy)] if events is None else events
    return replace(base, order_bundle=orders, as_of=horizon, fx=fx,
        instruments=(), marks=(), currencies=(FinancialCurrency("0.01"), FinancialCurrency("0.01", principal_limit=17500)),
        carry_bundle=CarryBundle(tuple(row for row in carry if row.available_at <= horizon)),
        opening_balances=((0, 1, (owned, 0, 0, 0, 0, 0, 0)),))


def audited(req):
    plan = FinancialAuditPlanV1(opening_at=0, maximum_operations=128, maximum_cash_postings=512,
        maximum_position_postings=64, maximum_state_cells=128, maximum_auxiliary_rows=4096)
    return FinancialExecutionRequestV1(financial=FinancialAuditedReplayRequestV2.from_financial(req, audit_plan=plan))


def run(req, *, audit=False):
    return endpoint("orders").simulate(financial_request=audited(req) if audit else req)


def balances(result):
    native = result.native
    return dict(zip(map(tuple, native.balance_keys.reshape(-1, 2)),
                    map(tuple, native.balance_counts.reshape(-1, 7)), strict=True))


def reports(result, kind):
    output = result.native.order_execution
    return [(int(ids[1]), int(times[0])) for ids, times, code in zip(
        output.report_ids.reshape(-1, 6), output.report_times.reshape(-1, 3),
        output.report_codes.reshape(-1, 2), strict=True) if code[0] == kind]


def test_hold_until_effective_cancel_then_reuse_without_debt():
    commands = (at(3, 10, 10, size=120), at(6, 11, 10, action="cancel"),
                at(9, 12, 12), at(10, 13, 13, size=120))
    waiting = run(request(9, commands), audit=True)
    assert balances(waiting)[(0, 1)] == (0, 100, 0, 0, 0, 0, 0)
    assert "BORROW_CAPACITY" in waiting.native.order_execution.report_reasons
    assert waiting.financial_audit_page("carry.borrow", 0)["rows"][0]["pending_order_quota_count"] == 20
    assert reports(waiting, 1) == [(10, 3)]
    result = run(request(13, commands))
    assert reports(result, 7) == [(10, 10)]
    assert reports(result, 1) == [(10, 3), (13, 10)]
    assert balances(result)[(0, 1)] == (0, 100, 0, 0, 0, 0, 0)


def test_partial_exhausts_owned_reserve_then_draw_is_atomic_with_fill_and_interest_starts_at_draw():
    commands = (at(3, 10, 10, size=120), at(17, 11, 11, size=1))
    quotes = (opportunity(8, 30, 80), opportunity(15, 31, 30))
    accrued = CarryEvent(102, "accrue", (0, 1, 0), 15 + DAY, 15 + DAY, 1010, 1)
    before_draw = run(request(10, commands, quotes))
    assert reports(before_draw, 3) == [(10, 8)]
    assert balances(before_draw)[(0, 1)] == (0, 20, 0, 0, 0, 0, 0)
    after_draw = run(request(20, commands, quotes), audit=True)
    assert reports(after_draw, 3) == [(10, 8), (10, 15)]
    assert balances(after_draw)[(0, 1)] == (0, 0, 0, 10, 0, 0, 0)
    assert "BORROW_CAPACITY" in after_draw.native.order_execution.report_reasons
    policy_row, = after_draw.financial_audit_page("carry.borrow", 0)["rows"]
    assert policy_row["order_quota_policy_sha256"] == terms().law.removeprefix(ORDER_QUOTA_LAW_PREFIX).split(":")[0]
    assert policy_row["accrued_through"] == 15
    assert policy_row["pending_order_quota_count"] == 10
    one_day = run(request(20 + DAY, commands, quotes, [terms(), accrued]))
    assert balances(one_day)[(0, 1)] == (0, 0, 0, 10, 1, 0, 0)


def test_snapshot_pins_public_ceiling_and_override_scope_and_clocks():
    captured = terms(None)
    assert captured.payload[4] == 17500
    assert captured.rate == "0.00001392"
    assert terms().payload[4] == 20 and terms().law != captured.law
    assert terms(simulation_at_ns=2).law != terms().law
    with pytest.raises(ValueError, match="scope or parent"):
        terms(replace(OVERRIDE, account=1))
    with pytest.raises(ValueError, match="requested clocks"):
        terms(replace(OVERRIDE, known_at_ns=KNOWN + 1))
    with pytest.raises(ValueError, match="lattice"):
        terms(replace(OVERRIDE, capacity="0.201"))


def test_native_rejects_currency_quantum_mismatch():
    with pytest.raises((RuntimeError, ValueError), match="order loan quota currency quantum mismatch"):
        run(request(3, (), events=[terms(quantum="0.001")]))


def test_checkpoint_keeps_remaining_quota_and_does_not_replay_the_prior_fill():
    commands = (at(3, 10, 10, size=120), at(17, 11, 11, size=1))
    quotes = (opportunity(8, 30, 80), opportunity(15, 31, 30))
    first = audited(request(10, commands, quotes))
    whole = audited(request(20, commands, quotes))
    with NativeFinancialStreamSessionV2(first) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    restored, caller = NativeFinancialStreamSessionV2.restore(first, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA)
    with restored:
        assert caller == CALLER_BYTES
        restored.append(whole, expected_generation=0)
        _advance(restored)
        actual = restored.result(finalize=True)
        witness = endpoint("orders").simulate(financial_request=whole)
        assert balances(actual) == balances(witness)
        assert reports(actual, 3) == reports(witness, 3)
        assert restored.continuation_work()["physical_suffix"].original_nonzero_fills == 1
        assert actual.financial_audit_page("carry.borrow", 0)["rows"] == witness.financial_audit_page("carry.borrow", 0)["rows"]


@pytest.mark.parametrize("capitalize", [False, True])
def test_partial_draw_and_its_working_remainder_share_one_quota_check(capitalize):
    commands = (at(3, 10, 10, size=10), at(12, 11, 11, size=10))
    interest_at = 8 + DAY
    accrual = CarryEvent(301, "accrue", (0, 1, int(capitalize)), interest_at, interest_at, 1010, 1)
    events = [terms(), accrual]
    quotes = (opportunity(8, 30, 10), opportunity(interest_at + 2, 31, 1))

    prefix = run(request(interest_at, commands, quotes, events, owned=0), audit=True)
    # After the first fill, a second order holds the unused ten of twenty.
    # Only capitalization can turn the accrued count into quota-consuming principal.
    assert balances(prefix)[(0, 1)][3:5] == ((11, 0) if capitalize else (10, 1))
    assert prefix.financial_audit_page("carry.borrow", 0)["rows"][0]["pending_order_quota_count"] == 10

    result = run(request(interest_at + 13, commands, quotes, events, owned=0), audit=True)
    loan, = result.financial_audit_page("carry.borrow", 0)["rows"]
    ledger = result.financial_audit_page("account.operations", 0)["rows"]
    kinds = [row["kind"] for row in ledger]
    assert balances(result)[(0, 1)][3:5] == ((11, 0) if capitalize else (11, 1))
    assert loan["pending_order_quota_count"] == (0 if capitalize else 9)
    assert kinds.count("AccrueInterest") == 1
    assert kinds.count("CapitalizeInterest") == int(capitalize)
    assert kinds.count("Borrow") == (1 if capitalize else 2)
    assert ("BORROW_CAPACITY" in result.native.order_execution.report_reasons) == capitalize
    expected = [(10, 8)] if capitalize else [(10, 8), (11, interest_at + 2)]
    assert reports(result, 3) == expected
