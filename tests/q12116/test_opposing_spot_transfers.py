"""Three makers share a print while the first two exchange inventory."""

from dataclasses import replace
from itertools import permutations

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills

from .test_fee_inventory_rights import sale
from .test_native_maintenance_price_grid import _simulate
from .test_physical_action_durable_receipts import _advance
from .test_spot_liability_frontier import replay, view
from .test_working_spot_transfers import account, transfer

# Every maker starts behind one displayed external lot. Only A and B
# participate in transfers. C must keep its place even on a joint release.
SEND = (
    transfer(71, 1, "request", (0, 1, 1, 4), cost=1),
    transfer(72, 2, "request", (1, 0, 1, 3), cost=2),
)
PARTS = (("credit", 71, 3), ("return", 71, 1), ("credit", 72, 1), ("return", 72, 2))


def book(events, *, prints=((9, 6), (11, 30)), route="depth", demand=20):
    raw = account(route, peer=8, demand=demand, prints=prints, events=events)
    b = raw.order_bundle
    commands = list(b.scheduled_commands)
    for owner in (1, 2):
        cmd = sale(12 + owner, owner + 3, demand)
        commands.append(replace(cmd, command=replace(cmd.command, account=owner)))
    return replace(
        raw,
        accounts=(0, 1, 2),
        opening_balances=(*raw.opening_balances, (2, 1, (3, 0, 0, 0, 0, 0, 0))),
        order_bundle=replace(b, scheduled_commands=tuple(commands)),
    )


def ledger(result, events, expected):
    """Reconstruct inventory in base units and cash in quote, without native deltas."""
    units, cash = [8, 8, 3], [20000, 500, 0]
    pending = {}
    flows = []
    for row in events:
        if row.kind == "transfer_request":
            sender, recipient, currency, n = row.payload
            assert currency == 1 and row.event_id not in pending
            units[sender] -= n
            pending[row.event_id] = (sender, recipient, n)
        else:
            claim, n = row.payload
            sender, recipient, left = pending.pop(claim)
            assert 0 < n <= left
            if n < left:
                pending[claim] = (sender, recipient, left - n)
            if row.kind == "transfer_credit":
                units[recipient] += n
                flows.append([row.economic_at, sender, recipient, 1, n])
            else:
                assert row.kind == "transfer_return"
                units[sender] += n
        for currency, count, _ in row.fees:
            assert currency == 0
            cash[sender] -= count
    assert fills(result) == [(12 + owner, 101, n) for owner, n in expected]
    for owner, n in expected:
        units[owner] -= n
        cash[owner] += 101 * n
    claims = [[i, a, b, 1, n] for i, (a, b, n) in sorted(pending.items())]
    assert result.native.transfer_claims.reshape(-1, 5).tolist() == claims
    actual = result.native.capital_flows.reshape(-1, 6).tolist()
    assert [r[1:] for r in actual] == flows
    assert len({r[0] for r in actual}) == len(flows)
    money = balances(result)
    for i in range(3):
        assert money.get((i, 0), (0,) * 7) == (cash[i], 0, 0, 0, 0, 0, 0)
        free, held, *rest = money[i, 1]
        assert min(free, held) >= 0 and free + held == units[i]
        receivable = sum(n for a, _, n in pending.values() if a == i)
        assert rest == [0, 0, 0, receivable, 0]
    total = sum(units) + sum(n for _, _, n in pending.values())
    assert result.nav == sum(cash) + 100 * total
    assert all(r["received_at"] == r["available_at"] + 4 for r in reports(result))


def resolutions(parts, times):
    return tuple(
        transfer(80 + i, at, action, (claim, n), cost=1)
        for i, ((action, claim, n), at) in enumerate(zip(parts, times, strict=True))
    )


@pytest.mark.parametrize("parts", list(permutations(PARTS)))
@pytest.mark.parametrize("cut", [5, 7, 9])
def test_opposite_partial_credits_and_refunds_preserve_the_bystander(parts, cut):
    events = SEND + resolutions(parts, [6, 6, 7, 7])
    raw = book(events)
    # Rejoin only the credited wallet, in source order. The last wallet
    # to grow waits behind the other two. C sells all three first.
    action, claim, _ = parts[-1]
    last = (claim - 71) ^ int(action == "credit")
    first = 1 - last
    lots = (6, 10)
    expected = [(2, 3), (first, 3), (first, lots[first] - 3), (last, lots[last])]
    ledger(replay(raw, cut), events, expected)


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("cut", [2, 5, 6, 7, 9, 12])
def test_same_currency_claims_cannot_finance_each_other(route, cut):
    # Two pending A -> B transfers, one B -> A. Equal aggregate totals
    # can mask assigning a refund to the wrong claim.
    events = (
        *SEND,
        transfer(73, 2, "request", (0, 1, 1, 2), cost=2),
        transfer(81, 6, "return", (71, 1), cost=1),
        transfer(82, 7, "credit", (73, 1), cost=2),
        transfer(83, 8, "credit", (72, 2), cost=3),
    )
    raw = book(events, prints=((9, 30),), route=route)
    expected = (
        [(2, 3), (1, 6), (0, 5)] if route == "depth" else [(0, 5), (1, 6), (2, 3)]
    )
    ledger(
        _simulate(view(raw, cut)),
        [e for e in events if e.available_at <= cut],
        [] if cut < 9 else expected,
    )
    ledger(replay(raw, cut), events, expected)


@pytest.mark.parametrize("order", [(71, 72), (72, 71)])
@pytest.mark.parametrize("timing", ["early", "same", "late"])
@pytest.mark.parametrize("cut", [5, 7, 8, 12])
def test_print_qualification_precedes_same_tick_transfer(order, timing, cut):
    at = 6 if timing == "early" else 7
    events = SEND + resolutions([("credit", i, 2) for i in order], [at, at])
    raw = book(events, prints=((7, 6), (11, 30)))
    if timing == "late":
        bundle = raw.order_bundle
        book_data = bundle.liquidity_bundle
        start, print1, print2 = book_data.events
        delayed = replace(print1, economic_at=6, available_at=8, received_at=8)
        raw = replace(
            raw,
            order_bundle=replace(
                bundle,
                liquidity_bundle=replace(book_data, events=(start, delayed, print2)),
            ),
        )
    # C has priority over the two rejoined slots. Observation precedes
    # scheduled credits and a late trade also predates both new priorities.
    first = int(order[0] == 71)
    lots = (6, 7)
    expected = [(2, 3)]
    used = 3 if timing == "early" else 0
    if used:
        expected.append((first, used))
    expected.extend([(first, lots[first] - used), (1 - first, lots[1 - first])])
    ledger(replay(raw, cut), events, expected)


@pytest.mark.parametrize("cut", [5, 6, 7, 8, 10, 14])
@pytest.mark.parametrize("which", range(6))
def test_retry_is_inert_even_if_the_original_claim_has_closed(cut, which):
    events = SEND + resolutions(PARTS, [6, 7, 8, 8])
    # Retry the same identity, fee and payload after other transfers.
    raw = book((*events, events[which]), prints=((9, 30),))
    out = replay(raw, cut)
    ledger(out, events, [(2, 3), (0, 6), (1, 10)])
    # Batch counts duplicate operations. The stream counts new retries
    # on the append receipt, independently of earlier admissions.
    batch = _simulate(view(raw, 20))
    assert batch.native.duplicate_operations == 1
    with NativeFinancialStreamSessionV2(view(raw, cut)) as session:
        _advance(session)
        receipt = session.append(view(raw, 20), expected_generation=0)
        assert receipt["duplicate_inputs"] == int(events[which].available_at > cut)
    control = _simulate(view(book(events, prints=((9, 30),)), 20))
    assert control.native.duplicate_operations == 0
    for result in (batch, out):
        assert result.native.accepted_operations == control.native.accepted_operations
        assert result.native.posting_count == control.native.posting_count
        assert reports(result) == reports(control)


@pytest.mark.parametrize("kind", ["credit", "return"])
@pytest.mark.parametrize("claim", [71, 72])
def test_exhausted_claim_cannot_borrow_the_other_or_reassign_its_fee(kind, claim):
    done = 4 if claim == 71 else 3
    events = SEND + (transfer(80, 6, "credit", (claim, done), cost=2),)
    before = _simulate(view(book(events), 6)).native
    invalid = transfer(81, 7, kind, (claim, 1), cost=1)
    with pytest.raises(ValueError, match="unknown pending transfer") as failure:
        _simulate(view(book((*events, invalid)), 20))
    after = failure.value.quantbt_financial_partial
    for name in ("balance_counts", "transfer_claims", "capital_flows"):
        assert getattr(before, name).tolist() == getattr(after, name).tolist()


@pytest.mark.parametrize("kind", ["credit", "return"])
def test_conflicting_retry_cannot_redirect_another_claim(kind):
    first = transfer(80, 6, kind, (71, 2))
    conflict = transfer(80, 6, kind, (72, 2))
    with pytest.raises(ValueError, match="DuplicateConflict|duplicate|conflict"):
        _simulate(view(book((*SEND, first, conflict)), 20))


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("cut", [5, 7, 8, 11, 14])
def test_late_credit_does_not_reopen_a_terminal_reduction(route, cut):
    events = SEND + resolutions([("credit", 71, 2), ("credit", 72, 2)], [8, 8])
    raw = book(events, route=route, prints=((7, 6), (11, 30)))
    out = replay(raw, cut)
    # A exhausted four units and had its remainder canceled at 7. Two
    # more arrived before the client learned of the cancellation at 11.
    second = [(2, 3), (1, 5)] if route == "depth" else [(1, 5), (2, 3)]
    ledger(out, events, [(0, 4), (1, 2), *second])
    assert balances(out)[0, 1][:2] == (2, 0)
    assert [
        (r["economic_at"], r["received_at"])
        for r in reports(out)
        if r["order_id"] == 12 and r["reason"] == "REDUCE_ONLY_REMAINDER_CANCELED"
    ] == [(7, 11)]


@pytest.mark.parametrize("cut", [3, 5, 6, 7, 9, 12])
@pytest.mark.parametrize("reverse", [True, False])
def test_source_order_survives_permuted_input_and_swapped_receipt_clocks(cut, reverse):
    # Opposite credits of identical amounts leave the aggregate unchanged.
    # Pin economic order by source, independently of event ID and receipt.
    first, last = resolutions([("credit", 71, 2), ("credit", 72, 2)], [7, 7])
    first = replace(first, event_id=83, received_at=15)
    last = replace(last, received_at=8)
    events = (*SEND, first, last)
    raw = book((*SEND, last, first) if reverse else events, prints=((9, 30),))
    out = replay(raw, cut)
    ledger(out, events, [(2, 3), (1, 7), (0, 6)])
    times = out.native.order_execution.account_report_times.reshape(-1, 3).tolist()
    assert sorted(t for t in times if t[0] == 7) == [[7, 7, 8], [7, 7, 15]]


@pytest.mark.parametrize("cut", [5, 6, 7, 8, 10, 14])
@pytest.mark.parametrize("drain", [1, 2])
def test_only_released_units_can_be_sent_back_before_the_next_print(cut, drain):
    # Credit B by two and then send one or both units back. Decreasing
    # the grant cannot give B its old priority ahead of C.
    events = (
        *SEND,
        transfer(80, 6, "credit", (71, 2)),
        transfer(81, 7, "request", (1, 0, 1, drain)),
    )
    raw = book(events, prints=((9, 6), (11, 30)))
    out = replay(raw, cut)
    ledger(out, events, [(0, 4), (2, 2), (2, 1), (1, 7 - drain)])


@pytest.mark.parametrize("cut", [5, 7, 8, 11, 14])
@pytest.mark.parametrize("before", [True, False])
@pytest.mark.parametrize("caused", [True, False])
def test_same_tick_relay_may_only_spend_the_credit_after_it_posts(cut, before, caused):
    # All five B units are reserved. Its second request needs two new
    # units. A declared causal edge outranks the numeric source tie-break.
    credit = transfer(82 if before else 80, 7, "credit", (71, 2), cost=2)
    relay = transfer(81, 7, "request", (1, 0, 1, 2))
    if caused:
        relay = replace(relay, causes=(credit.event_id,))
    accepted = caused or not before
    events = (*SEND, credit, relay) if accepted else (*SEND, credit)
    raw = book((*SEND, relay, credit), prints=((9, 30),))
    out = replay(raw, cut)
    ledger(out, events, [(0, 4), (2, 3), (1, 5 if accepted else 7)])
    assert out.native.carry_rejected == int(not accepted)


@pytest.mark.parametrize("cut", [5, 7, 9, 10])
@pytest.mark.parametrize("demand", [3, 4, 5])
def test_larger_wallet_without_larger_order_keeps_priority(cut, demand):
    events = SEND + resolutions([("credit", 72, 2), ("credit", 71, 2)], [7, 7])
    raw = book(events, demand=demand, prints=((9, 30),))
    # Only A's original four-unit backing can bind at these demand sizes.
    expected = [(0, demand), (1, demand), (2, 3)]
    if demand > 4:
        expected = expected[1:] + expected[:1]
    ledger(replay(raw, cut), events, expected)
