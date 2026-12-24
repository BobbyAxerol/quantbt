"""A predecessor fact delivered again to a later owner is refused before it posts.

Account 0 buys 3 lots at 100, then sells 1 at 111 and pays 2: 109 cents and 2 lots.
One more sale at 107 with fee 1 leaves 115 cents and 1 lot. Sources are the operation
number plus 1000, so the two number spaces are measured apart.
"""
from dataclasses import replace
from functools import lru_cache

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from .test_imported_direct_corrections import successor
from .test_imported_product_claim_settlement import config
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_receipts import _inputs
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _balances, _rows

END = 35
CUTS = {'one owner': (), 'two owners': (8,), 'three owners': (6, 8), 'four owners': (5, 6, 8)}
LATE = {'new numbers': (40, 1040), 'spent source': (40, 1032), 'spent operation': (32, 1040),
        'old operation as source': (40, 32), 'old source as operation': (1032, 1040)}


def fact(operation, source, at, lots, price, fee=0, account=0):
    return FinancialOperation(operation, source, 'position_fill', (account, 0, lots), at, at, price=str(price),
                              definition_revision=1, fees=((0, fee, 7000 + operation),) if fee else ())


SALE = fact(32, 1032, 4, -1, 111, 2)
BOOK = (fact(30, 1030, 1, 3, 100), fact(31, 1031, 2, 1, 100, account=1), SALE)


def corrected(operation, at, revision, price, fee, target=32, source=1032):
    replacement = replace(SALE, operation_id=target, source_event_id=source, revision=revision, available_at=at,
                          price=str(price), fees=((0, fee, 7000 + operation),))
    return FinancialOperation(operation, source, 'correction', (target,), at, at, revision=revision,
                              definition_revision=1, replacement=replacement)


def tape(facts, end):
    request, plan = _inputs(end, with_fees=True)
    data = request.financial
    known = facts
    far = tuple(row for row in data.order_bundle.scheduled_commands
                if row.command.order_id == 20 and row.available_at <= end)
    needs = {'order_raw_correction_authority_v1'} if any(row.kind == 'correction' for row in known) else set()
    handshake = replace(request.handshake, required_capabilities=tuple(sorted({
        *request.handshake.required_capabilities, *needs})))
    return replace(request, handshake=handshake, financial=replace(data, operations=known, order_bundle=replace(
        data.order_bundle, scheduled_commands=far, recorded_reports=()))), plan


def segment(facts, cuts, end):
    facts = tuple(row for row in facts if row.available_at <= end)
    request, plan = tape(facts, end)
    if not cuts:
        return request, dict(execution_source='recorded_reports', outcome_plan=plan)
    prior = owned(tuple(row for row in facts if row.available_at <= cuts[-1]), cuts[:-1], cuts[-1])
    return successor(prior, request, cuts[-1]), config(prior, plan)


@lru_cache(maxsize=None)
def owned(facts, cuts, end):
    """A finished owner is read only, so one run serves every cell that starts from it."""
    request, options = segment(facts, cuts, end)
    with NativeFinancialStreamSessionV2(request, **options) as owner:
        _advance(owner)
        return owner.result(finalize=True).with_action_fx_basis((request,))


def cash(result):
    """Free, reserved and locked cents of each account."""
    return {account: sum(row[:3]) for (account, _), row in _balances(result).items()}


def lots(result):
    return {row['account']: row['lots'] for row in _rows(result, 'account.terminal_positions')}


def written(result):
    return [(row['operation_id'], row['source_event_id'], row['revision'])
            for row in _rows(result, 'account.operations') if row['parent_row'] is None]


@pytest.mark.parametrize('cuts', CUTS.values(), ids=CUTS)
@pytest.mark.parametrize('late', LATE.values(), ids=LATE)
def test_an_owner_cut_never_makes_a_spent_fact_new(late, cuts):
    facts = (*BOOK, fact(*late, 12, -1, 107, 1))
    if late[0] == 32 or late[1] == 1032:
        with pytest.raises(ValueError, match='DuplicateConflict|conflicting event/operation ID|financial identity/clock'):
            owned(facts, cuts, END)
        return
    result = owned(facts, cuts, END)
    assert cash(result) == {0: 115, 1: 100}
    assert lots(result)[0] == 1
    assert written(result).count((*late, 0)) == 1


@pytest.mark.parametrize('price', (94, 100, 111))
@pytest.mark.parametrize('account', (0, 1))
def test_the_source_is_spent_whatever_the_second_fill_says(price, account):
    with pytest.raises(ValueError, match='DuplicateConflict'):
        owned((*BOOK, fact(40, 1032, 12, -1, price, account=account)), (8,), END)


@pytest.mark.parametrize('late', ((40, 1032), (32, 1040)), ids=('spent source', 'spent operation'))
@pytest.mark.parametrize('restored', (False, True), ids=('live', 'restored'))
def test_refusal_posts_nothing_and_the_same_cut_still_takes_a_new_source(late, restored):
    def run(second):
        facts = (*BOOK, fact(*second, 12, -1, 107, 1))
        root, options = segment(facts, (8,), 8)
        tail, _ = segment(facts, (8,), END)
        owner = NativeFinancialStreamSessionV2(root, **options)
        _advance(owner)
        if restored:
            packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            owner.close()
            owner = _restore(root, packet, options)
        try:
            clocks = (FinancialInputClockV2(operation_id=second[0], source_id=second[0], source_sequence=0),)
            try:
                owner.append(tail, expected_generation=0, financial_clocks=clocks)
                _advance(owner)
            except ValueError as error:
                assert 'DuplicateConflict' in str(error)
                # The successor's own journal is still empty: nothing was booked before the refusal.
                assert error.quantbt_financial_partial.posting_count == 0
                return None
            return owner.result(finalize=True)
        finally:
            owner.close()

    assert run(late) is None
    assert cash(run((40, 1040))) == {0: 115, 1: 100}


@pytest.mark.parametrize('cuts', ((), (8,), (6, 8)), ids=('one owner', 'two owners', 'three owners'))
def test_a_linked_correction_keeps_the_original_source_across_owners(cuts):
    """The sale becomes 94 with fee 3: 100 - 6 - 3 = 91. Its second vintage, 107 with fee 1: 100 + 7 - 1 = 106."""
    first = corrected(33, 9, 1, 94, 3)
    result = owned((*BOOK, first), cuts, END)
    assert cash(result)[0] == 91 and lots(result)[0] == 2
    assert (33, 1032, 1) in written(result)
    again = owned((*BOOK, first, corrected(34, 12, 2, 107, 1)), (*cuts, 10), END)
    assert cash(again)[0] == 106 and lots(again)[0] == 2
    assert written(again) == [(34, 1032, 2)]


@pytest.mark.parametrize('second', (corrected(34, 12, 1, 107, 1), corrected(33, 12, 2, 107, 1)),
                         ids=('same revision', 'spent operation'))
def test_a_spent_correction_vintage_is_not_applied_twice(second):
    with pytest.raises(ValueError):
        owned((*BOOK, corrected(33, 9, 1, 94, 3), second), (8, 10), END)
