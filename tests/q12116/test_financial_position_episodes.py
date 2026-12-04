"""Independent native-count fixtures, not a financial engine.

Scope is numeric position-episode projection only. These tests do not establish
an automatic financial outcome source, completed action, or report witness.
"""

from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, fields, is_dataclass, replace
from fractions import Fraction
import pickle

from hypothesis import given, settings, strategies as st
import pytest

from quantbt.core.executed_outcomes import OutcomeInvalid, OutcomeUnavailable
from quantbt.core.financial_position_episodes import (
    FinancialEpisodeProjectionV1,
    FinancialPositionEpisodeV1,
    FinancialPositionFillV1,
    project_financial_position_episodes,
)


I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
U64_MAX = (1 << 64) - 1
CURRENCY = 17


def _fill(**changes):
    values = dict(
        operation_id=101,
        source_event_id=901,
        account=7,
        instrument=11,
        currency=CURRENCY,
        economic_at=10,
        available_at=10,
        before_lots=0,
        after_lots=2,
        before_realized_count=0,
        after_realized_count=0,
        fees=(),
    )
    values.update(changes)
    return FinancialPositionFillV1(**values)


def _project(fills=(), **changes):
    scope = dict(currency=CURRENCY, opening_ns=0, closing_ns=100)
    scope.update(changes)
    return project_financial_position_episodes(fills, **scope)


def _assert_counts(value, gross, fee, net):
    assert type(value.gross_count) is int
    assert type(value.fee_count) is Fraction
    assert type(value.net_count) is Fraction
    assert (value.gross_count, value.fee_count, value.net_count) == (gross, fee, net)


def _episode_facts(row):
    return (
        row.trade_id,
        row.account,
        row.instrument,
        row.currency,
        row.side,
        row.opened_at_ns,
        row.closed_at_ns,
        row.close_sequence,
        row.opening_operation_id,
        row.closing_operation_id,
        row.remaining_lots,
        row.gross_count,
        row.fee_count,
        row.net_count,
        row.close_transition,
    )


def test_literal_reversal_and_flat_close_have_exact_native_counts():
    fills = (
        _fill(fees=((17, 2, 501),)),
        _fill(
            operation_id=102,
            source_event_id=902,
            economic_at=20,
            available_at=23,
            before_lots=2,
            after_lots=-1,
            after_realized_count=2000,
            fees=((17, 3, 502),),
        ),
        _fill(
            operation_id=103,
            source_event_id=903,
            economic_at=30,
            available_at=35,
            before_lots=-1,
            after_lots=0,
            before_realized_count=2000,
            after_realized_count=2500,
            fees=((17, 1, 503),),
        ),
    )
    result = _project(fills)
    assert type(result) is FinancialEpisodeProjectionV1
    assert type(result.episodes) is tuple
    assert all(type(row) is FinancialPositionEpisodeV1 for row in result.episodes)
    assert result.currency == 17 and result.fill_count == 3
    assert [_episode_facts(row) for row in result.episodes] == [
        (
            "financial:7:11:101",
            7,
            11,
            17,
            "long",
            10,
            20,
            1,
            101,
            102,
            0,
            2000,
            Fraction(4),
            Fraction(1996),
            "REVERSAL",
        ),
        (
            "financial:7:11:102",
            7,
            11,
            17,
            "short",
            20,
            30,
            2,
            102,
            103,
            0,
            500,
            Fraction(2),
            Fraction(498),
            "FLAT",
        ),
    ]
    for row, gross, fee, net in zip(result.episodes, (2000, 500), (4, 2), (1996, 498)):
        _assert_counts(row, gross, fee, net)
    _assert_counts(result, 2500, 6, 2494)
    assert result.terminal_positions == ((7, 11, 0, 2500),)


@pytest.mark.parametrize("lots,side", [(2, "long"), (-2, "short")])
@pytest.mark.parametrize("gross", [17, -17, 0])
def test_literal_positive_negative_and_breakeven_native_gross(lots, side, gross):
    result = _project(
        (
            _fill(after_lots=lots, fees=((17, 3, 501),)),
            _fill(
                operation_id=102,
                economic_at=20,
                available_at=20,
                before_lots=lots,
                after_lots=0,
                after_realized_count=gross,
                fees=((17, 2, 502),),
            ),
        )
    )
    assert len(result.episodes) == 1
    row = result.episodes[0]
    assert row.side == side and row.close_transition == "FLAT"
    _assert_counts(row, gross, 5, gross - 5)
    _assert_counts(result, gross, 5, gross - 5)


@pytest.mark.parametrize("gross,fee", [(0, 0), (3, 3), (-3, -3)])
def test_literal_net_breakeven_is_exact_with_cost_or_rebate(gross, fee):
    result = _project(
        (
            _fill(fees=((17, fee, 501),)),
            _fill(
                operation_id=102,
                economic_at=20,
                available_at=20,
                before_lots=2,
                after_lots=0,
                after_realized_count=gross,
            ),
        )
    )
    _assert_counts(result.episodes[0], gross, fee, 0)
    _assert_counts(result, gross, fee, 0)


def test_scale_in_partial_realization_and_open_residual_are_one_episode():
    fills = (
        _fill(fees=((17, 2, 501),)),
        _fill(
            operation_id=102,
            economic_at=20,
            available_at=20,
            before_lots=2,
            after_lots=5,
            fees=((17, 3, 502),),
        ),
        _fill(
            operation_id=103,
            economic_at=30,
            available_at=30,
            before_lots=5,
            after_lots=3,
            after_realized_count=90,
            fees=((17, 2, 503),),
        ),
    )
    residual = _project(fills)
    assert residual.fill_count == 3 and len(residual.episodes) == 1
    row = residual.episodes[0]
    assert row.trade_id == "financial:7:11:101"
    assert row.closed_at_ns is None and row.closing_operation_id is None
    assert row.close_transition is None and row.remaining_lots == 3
    _assert_counts(row, 90, 7, 83)
    assert residual.terminal_positions == ((7, 11, 3, 90),)

    closed = _project(
        (
            *fills,
            _fill(
                operation_id=104,
                economic_at=40,
                available_at=40,
                before_lots=3,
                after_lots=0,
                before_realized_count=90,
                after_realized_count=50,
                fees=((17, 3, 504),),
            ),
        )
    )
    assert len(closed.episodes) == 1
    assert closed.episodes[0].closed_at_ns == 40
    assert closed.episodes[0].close_sequence == 3
    _assert_counts(closed.episodes[0], 50, 10, 40)


def test_scale_in_after_partial_close_does_not_reset_accumulated_gross():
    result = _project(
        (
            _fill(),
            _fill(
                operation_id=102,
                economic_at=20,
                available_at=20,
                before_lots=2,
                after_lots=1,
                after_realized_count=-19,
            ),
            _fill(
                operation_id=103,
                economic_at=30,
                available_at=30,
                before_lots=1,
                after_lots=3,
                before_realized_count=-19,
                after_realized_count=-19,
            ),
        )
    )
    assert len(result.episodes) == 1 and result.episodes[0].remaining_lots == 3
    _assert_counts(result.episodes[0], -19, 0, -19)


def test_one_count_reversal_fee_is_two_thirds_and_one_third_not_rounded():
    result = _project(
        (
            _fill(),
            _fill(
                operation_id=102,
                economic_at=20,
                available_at=20,
                before_lots=2,
                after_lots=-1,
                after_realized_count=7,
                fees=((17, 1, U64_MAX),),
            ),
        )
    )
    old, new = result.episodes
    _assert_counts(old, 7, Fraction(2, 3), Fraction(19, 3))
    _assert_counts(new, 0, Fraction(1, 3), Fraction(-1, 3))
    assert old.close_transition == "REVERSAL" and new.closed_at_ns is None
    assert new.remaining_lots == -1
    assert old.fee_count + new.fee_count == 1
    _assert_counts(result, 7, 1, 6)


def test_multiple_actual_fee_rows_and_signed_rebates_are_not_absolute_costs():
    opening = _fill(fees=((17, 5, 501), (17, -7, 502)))
    reversal = _fill(
        operation_id=102,
        economic_at=20,
        available_at=20,
        before_lots=2,
        after_lots=-1,
        after_realized_count=12,
        fees=((17, -1, 503),),
    )
    closing = _fill(
        operation_id=103,
        economic_at=30,
        available_at=30,
        before_lots=-1,
        after_lots=0,
        before_realized_count=12,
        after_realized_count=12,
        fees=((17, 2, 504), (17, -4, 505)),
    )
    assert type(opening.fee_count) is int and opening.fee_count == -2
    result = _project((opening, reversal, closing))
    _assert_counts(result.episodes[0], 12, Fraction(-8, 3), Fraction(44, 3))
    _assert_counts(result.episodes[1], 0, Fraction(-7, 3), Fraction(7, 3))
    _assert_counts(result, 12, -5, 17)


def test_explicit_flat_historical_realized_baseline_is_subtracted_not_reported():
    result = _project(
        (
            _fill(
                before_realized_count=37, after_realized_count=37, fees=((17, 1, 501),)
            ),
            _fill(
                operation_id=102,
                economic_at=20,
                available_at=20,
                before_lots=2,
                after_lots=0,
                before_realized_count=37,
                after_realized_count=50,
                fees=((17, 1, 502),),
            ),
        ),
        opening_positions=((7, 11, 0, 37),),
    )
    _assert_counts(result, 13, 2, 11)
    _assert_counts(result.episodes[0], 13, 2, 11)
    assert result.terminal_positions == ((7, 11, 0, 50),)


def test_empty_population_is_complete_exact_zero_without_inventing_a_trade():
    result = _project()
    assert result.episodes == () and result.fill_count == 0
    assert result.terminal_positions == () and result.currency == 17
    _assert_counts(result, 0, 0, 0)
    historical = _project(opening_positions=((7, 11, 0, 37),))
    assert historical.episodes == () and historical.fill_count == 0
    assert historical.terminal_positions == ((7, 11, 0, 37),)
    _assert_counts(historical, 0, 0, 0)


def test_large_native_ids_realized_baselines_and_fee_counts_never_use_float():
    operation = (1 << 53) + 1
    baseline = (1 << 53) + 37
    gain = (1 << 53) + 5
    fee = (1 << 53) + 9
    common = dict(
        account=(1 << 32) - 1,
        instrument=(1 << 32) - 2,
        currency=(1 << 16) - 1,
        source_event_id=U64_MAX,
    )
    result = _project(
        (
            _fill(
                **common,
                operation_id=operation,
                before_realized_count=baseline,
                after_realized_count=baseline,
                fees=(((1 << 16) - 1, fee, U64_MAX),),
            ),
            _fill(
                **common,
                operation_id=U64_MAX,
                economic_at=20,
                available_at=20,
                before_lots=2,
                after_lots=0,
                before_realized_count=baseline,
                after_realized_count=baseline + gain,
            ),
        ),
        currency=(1 << 16) - 1,
        opening_positions=(((1 << 32) - 1, (1 << 32) - 2, 0, baseline),),
    )
    row = result.episodes[0]
    assert row.trade_id == "financial:4294967295:4294967294:9007199254740993"
    assert row.opening_operation_id == operation and row.closing_operation_id == U64_MAX
    _assert_counts(row, gain, fee, -4)
    _assert_counts(result, gain, fee, -4)


def test_interleaved_instruments_use_per_key_economic_order_and_global_sequence():
    result = _project(
        (
            _fill(instrument=12, economic_at=30, available_at=40, fees=((17, 1, 501),)),
            _fill(
                operation_id=102,
                instrument=11,
                economic_at=10,
                available_at=50,
                after_lots=-3,
                fees=((17, 2, 502),),
            ),
            _fill(
                operation_id=103,
                instrument=11,
                economic_at=20,
                available_at=60,
                before_lots=-3,
                after_lots=0,
                after_realized_count=-7,
            ),
            _fill(
                operation_id=104,
                instrument=12,
                economic_at=35,
                available_at=70,
                before_lots=2,
                after_lots=1,
                after_realized_count=19,
                fees=((17, 3, 504),),
            ),
        )
    )
    closed, residual = result.episodes
    assert closed.trade_id == "financial:7:11:102"
    assert closed.close_sequence == 2 and closed.closed_at_ns == 20
    assert residual.trade_id == "financial:7:12:101"
    assert residual.closed_at_ns is None and residual.remaining_lots == 1
    _assert_counts(closed, -7, 2, -9)
    _assert_counts(residual, 19, 4, 15)
    _assert_counts(result, 12, 6, 6)
    assert result.fill_count == 4
    assert result.terminal_positions == ((7, 11, 0, -7), (7, 12, 1, 19))


def test_reopening_flat_inventory_gets_a_new_actual_operation_identity():
    result = _project(
        (
            _fill(),
            _fill(
                operation_id=102,
                economic_at=20,
                available_at=20,
                before_lots=2,
                after_lots=0,
                after_realized_count=13,
            ),
            _fill(
                operation_id=103,
                economic_at=30,
                available_at=30,
                after_lots=-1,
                before_realized_count=13,
                after_realized_count=13,
            ),
        )
    )
    assert [row.trade_id for row in result.episodes] == [
        "financial:7:11:101",
        "financial:7:11:103",
    ]
    assert result.episodes[1].closed_at_ns is None
    _assert_counts(result, 13, 0, 13)


@settings(max_examples=32, deadline=None, derandomize=True, database=None)
@given(
    before=st.integers(1, 1_000_000),
    after=st.integers(1, 1_000_000),
    direction=st.sampled_from((-1, 1)),
    entry_fee=st.integers(I64_MIN, I64_MAX),
    reversal_fee=st.integers(I64_MIN, I64_MAX),
    exit_fee=st.integers(I64_MIN, I64_MAX),
)
def test_property_reversal_conserves_every_signed_fee_without_rounding(
    before,
    after,
    direction,
    entry_fee,
    reversal_fee,
    exit_fee,
):
    result = _project(
        (
            _fill(after_lots=direction * before, fees=((17, entry_fee, 501),)),
            _fill(
                operation_id=102,
                economic_at=20,
                available_at=20,
                before_lots=direction * before,
                after_lots=-direction * after,
                after_realized_count=19,
                fees=((17, reversal_fee, 502),),
            ),
            _fill(
                operation_id=103,
                economic_at=30,
                available_at=30,
                before_lots=-direction * after,
                after_lots=0,
                before_realized_count=19,
                after_realized_count=12,
                fees=((17, exit_fee, 503),),
            ),
        )
    )
    old, new = result.episodes
    closed_share = Fraction(reversal_fee * before, before + after)
    open_share = Fraction(reversal_fee * after, before + after)
    _assert_counts(old, 19, entry_fee + closed_share, 19 - entry_fee - closed_share)
    _assert_counts(new, -7, open_share + exit_fee, -7 - open_share - exit_fee)
    total_fee = entry_fee + reversal_fee + exit_fee
    _assert_counts(result, 12, total_fee, 12 - total_fee)
    assert sum((row.fee_count for row in result.episodes), Fraction()) == total_fee
    assert (
        sum((row.net_count for row in result.episodes), Fraction()) == result.net_count
    )


@settings(max_examples=32, deadline=None, derandomize=True, database=None)
@given(
    baseline=st.integers(-(10**12), 10**12),
    first=st.integers(-(10**12), 10**12),
    second=st.integers(-(10**12), 10**12),
)
def test_property_realized_baseline_translation_and_partial_deltas(
    baseline, first, second
):
    def facts(offset):
        return (
            _fill(
                after_lots=3, before_realized_count=offset, after_realized_count=offset
            ),
            _fill(
                operation_id=102,
                economic_at=20,
                available_at=20,
                before_lots=3,
                after_lots=1,
                before_realized_count=offset,
                after_realized_count=offset + first,
            ),
            _fill(
                operation_id=103,
                economic_at=30,
                available_at=30,
                before_lots=1,
                after_lots=0,
                before_realized_count=offset + first,
                after_realized_count=offset + first + second,
            ),
        )

    original = _project(facts(0))
    translated = _project(facts(baseline), opening_positions=((7, 11, 0, baseline),))
    assert original.episodes == translated.episodes
    _assert_counts(translated, first + second, 0, first + second)
    assert translated.terminal_positions == ((7, 11, 0, baseline + first + second),)


@pytest.mark.parametrize("name", ["operation_id", "source_event_id"])
@pytest.mark.parametrize("value", [True, False, 1.0, Fraction(1), -1, 1 << 64])
def test_fill_requires_exact_uint64_identifiers(name, value):
    with pytest.raises(OutcomeInvalid):
        _fill(**{name: value})


@pytest.mark.parametrize("name", ["account", "instrument"])
@pytest.mark.parametrize("value", [True, 1.0, -1, 1 << 32])
def test_fill_requires_exact_uint32_owner_and_instrument(name, value):
    with pytest.raises(OutcomeInvalid):
        _fill(**{name: value})


@pytest.mark.parametrize("value", [True, 17.0, -1, 1 << 16])
def test_fill_requires_exact_uint16_currency(value):
    with pytest.raises(OutcomeInvalid):
        _fill(currency=value)


@pytest.mark.parametrize(
    "name",
    [
        "economic_at",
        "available_at",
        "before_lots",
        "after_lots",
        "before_realized_count",
        "after_realized_count",
    ],
)
@pytest.mark.parametrize(
    "value", [True, False, 1.0, Fraction(1), I64_MIN - 1, I64_MAX + 1]
)
def test_fill_requires_exact_signed_native_clocks_lots_and_counts(name, value):
    with pytest.raises(OutcomeInvalid):
        _fill(**{name: value})


@pytest.mark.parametrize(
    "fees",
    [
        [],
        [(17, 1, 501)],
        ([17, 1, 501],),
        ((),),
        ((17, 1),),
        ((17, 1, 501, 0),),
        ((True, 1, 501),),
        ((17.0, 1, 501),),
        ((-1, 1, 501),),
        ((1 << 16, 1, 501),),
        ((17, True, 501),),
        ((17, 1.0, 501),),
        ((17, Fraction(1), 501),),
        ((17, I64_MIN - 1, 501),),
        ((17, I64_MAX + 1, 501),),
        ((17, 1, True),),
        ((17, 1, 501.0),),
        ((17, 1, -1),),
        ((17, 1, 1 << 64),),
    ],
)
def test_fee_facts_require_immutable_exact_currency_signed_count_and_source(fees):
    with pytest.raises(OutcomeInvalid):
        _fill(fees=fees)


@pytest.mark.parametrize("fee", [-3, 0, 3])
def test_mixed_actual_fee_currency_is_unavailable_even_for_zero_or_rebate(fee):
    with pytest.raises(OutcomeUnavailable):
        _project((_fill(fees=((18, fee, 501),)),))


def test_mixed_fill_currency_is_unavailable_not_silently_dropped():
    with pytest.raises(OutcomeUnavailable):
        _project((_fill(), _fill(operation_id=102, instrument=12, currency=18)))


@pytest.mark.parametrize("lots", [0, 2, -2])
def test_zero_quantity_projection_is_invalid(lots):
    with pytest.raises(OutcomeInvalid):
        _fill(before_lots=lots, after_lots=lots)


@pytest.mark.parametrize("lots", [1, -1, I64_MIN, I64_MAX])
def test_explicit_nonflat_opening_inventory_is_unavailable(lots):
    with pytest.raises(OutcomeUnavailable):
        _project(opening_positions=((7, 11, lots, 0),))


@pytest.mark.parametrize(
    "changes",
    [
        dict(before_lots=1),
        dict(before_lots=-2),
        dict(before_realized_count=37, after_realized_count=37),
    ],
)
def test_absent_opening_key_is_implicit_native_zero_not_unknown_carry(changes):
    with pytest.raises(OutcomeInvalid):
        _project((_fill(**changes),))


@pytest.mark.parametrize(
    "changes", [dict(before_lots=3), dict(before_realized_count=1)]
)
def test_later_position_or_realized_before_state_contradiction_is_invalid(changes):
    values = dict(
        operation_id=102, economic_at=20, available_at=20, before_lots=2, after_lots=0
    )
    values.update(changes)
    with pytest.raises(OutcomeInvalid):
        _project((_fill(), _fill(**values)))


def test_explicit_historical_baseline_cannot_be_silently_reset_to_zero():
    with pytest.raises(OutcomeInvalid):
        _project((_fill(),), opening_positions=((7, 11, 0, 37),))


@pytest.mark.parametrize("lots", [2, -2])
@pytest.mark.parametrize("gross", [-1, 1])
def test_opening_cannot_realize_native_gross(lots, gross):
    with pytest.raises(OutcomeInvalid):
        _project((_fill(after_lots=lots, after_realized_count=gross),))


@pytest.mark.parametrize("lots", [2, -2])
@pytest.mark.parametrize("gross", [-1, 1])
def test_same_side_increase_cannot_realize_native_gross(lots, gross):
    with pytest.raises(OutcomeInvalid):
        _project(
            (
                _fill(after_lots=lots),
                _fill(
                    operation_id=102,
                    economic_at=20,
                    available_at=20,
                    before_lots=lots,
                    after_lots=2 * lots,
                    after_realized_count=gross,
                ),
            )
        )


@pytest.mark.parametrize("fills", [[], {}, None, (object(),), ((7, 11, 2),)])
def test_only_immutable_tuple_of_typed_actual_fills_is_accepted(fills):
    with pytest.raises(OutcomeInvalid):
        _project(fills)


@pytest.mark.parametrize(
    "positions",
    [
        [],
        ([7, 11, 0, 0],),
        ((7, 11, 0),),
        ((7, 11, 0, 0, 0),),
        ((True, 11, 0, 0),),
        ((1 << 32, 11, 0, 0),),
        ((7, -1, 0, 0),),
        ((7, 11, False, 0),),
        ((7, 11, 0.0, 0),),
        ((7, 11, 0, True),),
        ((7, 11, 0, 37.0),),
        ((7, 11, 0, I64_MAX + 1),),
        ((7, 11, 0, 0), (7, 11, 0, 0)),
    ],
)
def test_opening_state_shape_types_ranges_and_duplicate_keys_are_invalid(positions):
    with pytest.raises(OutcomeInvalid):
        _project(opening_positions=positions)


@pytest.mark.parametrize(
    "changes",
    [
        dict(currency=True),
        dict(currency=17.0),
        dict(currency=-1),
        dict(currency=1 << 16),
        dict(opening_ns=True),
        dict(opening_ns=0.0),
        dict(opening_ns=I64_MIN - 1),
        dict(closing_ns=False),
        dict(closing_ns=100.0),
        dict(closing_ns=I64_MAX + 1),
        dict(opening_ns=101, closing_ns=100),
    ],
)
def test_scope_requires_exact_native_types_and_ordered_horizon(changes):
    with pytest.raises(OutcomeInvalid):
        _project(**changes)


@pytest.mark.parametrize(
    "changes",
    [
        dict(economic_at=-1),
        dict(economic_at=101, available_at=101),
        dict(economic_at=-2, available_at=-1),
        dict(available_at=101),
        dict(economic_at=11, available_at=10),
    ],
)
def test_future_availability_or_economic_facts_outside_scope_are_invalid(changes):
    with pytest.raises(OutcomeInvalid):
        _project((_fill(**changes),))


def test_global_availability_cannot_regress_across_instruments():
    with pytest.raises(OutcomeInvalid):
        _project(
            (
                _fill(economic_at=10, available_at=30),
                _fill(operation_id=102, instrument=12, economic_at=20, available_at=20),
            )
        )


def test_per_key_retrograde_economic_fact_is_unsupported_not_invalid_or_sorted():
    with pytest.raises(OutcomeUnavailable):
        _project(
            (
                _fill(economic_at=30, available_at=40),
                _fill(
                    operation_id=102,
                    economic_at=20,
                    available_at=50,
                    before_lots=2,
                    after_lots=0,
                ),
            )
        )


def test_equal_clocks_are_allowed_and_input_ordinal_still_identifies_close():
    result = _project((_fill(), _fill(operation_id=102, before_lots=2, after_lots=0)))
    row = result.episodes[0]
    assert row.opened_at_ns == row.closed_at_ns == 10
    assert row.close_sequence == 1 and row.closing_operation_id == 102


@pytest.mark.parametrize(
    "opening,closing", [(0, 100), (I64_MIN, I64_MIN + 100), (I64_MAX - 100, I64_MAX)]
)
def test_scope_boundaries_and_signed_clock_extremes_are_inclusive(opening, closing):
    result = _project(
        (
            _fill(economic_at=opening, available_at=opening),
            _fill(
                operation_id=102,
                economic_at=closing,
                available_at=closing,
                before_lots=2,
                after_lots=0,
            ),
        ),
        opening_ns=opening,
        closing_ns=closing,
    )
    assert result.episodes[0].opened_at_ns == opening
    assert result.episodes[0].closed_at_ns == closing


def test_actual_operation_identity_is_globally_unique_not_per_instrument():
    with pytest.raises(OutcomeInvalid):
        _project((_fill(), _fill(instrument=12)))
    with pytest.raises(OutcomeInvalid):
        _project(
            (
                _fill(),
                _fill(operation_id=102, before_lots=2, after_lots=0),
                _fill(economic_at=20, available_at=20),
            )
        )


def test_unsigned_zero_identifiers_and_currency_are_valid_not_missing_values():
    result = _project(
        (
            _fill(
                operation_id=0,
                source_event_id=0,
                account=0,
                instrument=0,
                currency=0,
                fees=((0, -1, 0),),
            ),
        ),
        currency=0,
    )
    assert result.episodes[0].trade_id == "financial:0:0:0"
    assert result.terminal_positions == ((0, 0, 2, 0),)
    _assert_counts(result, 0, -1, 1)


def test_projection_does_not_infer_bars_prices_unrealized_pnl_or_action_completion():
    result = _project((_fill(economic_at=1, available_at=99),))
    row = result.episodes[0]
    assert row.opened_at_ns == 1 and row.closed_at_ns is None
    for name in (
        "holding_bars",
        "price",
        "gross_pnl",
        "net_pnl",
        "open_unrealized_pnl",
        "action_id",
    ):
        assert getattr(row, name, None) is None
    _assert_counts(row, 0, 0, 0)


@pytest.mark.parametrize(
    "cls",
    [FinancialPositionFillV1, FinancialPositionEpisodeV1, FinancialEpisodeProjectionV1],
)
def test_public_numeric_types_are_frozen_keyword_only_dataclasses(cls):
    assert is_dataclass(cls) and cls.__dataclass_params__.frozen
    assert all(item.kw_only for item in fields(cls) if item.init)
    with pytest.raises(TypeError):
        cls(17)


@pytest.mark.parametrize("value", [True, False, 1.0, Fraction(1), -1])
def test_projection_fill_counter_must_be_an_exact_nonnegative_integer(value):
    with pytest.raises(OutcomeInvalid):
        replace(_project(), fill_count=value)


@pytest.mark.parametrize(
    "changes",
    [
        dict(gross_count=True),
        dict(gross_count=0.0),
        dict(gross_count=Fraction(0)),
        dict(fee_count=0),
        dict(fee_count=0.0),
        dict(fee_count=False),
        dict(trade_id="financial:7:11:101.0"),
    ],
)
def test_episode_counts_and_identity_cannot_be_replaced_with_lossy_values(changes):
    row = _project((_fill(),)).episodes[0]
    with pytest.raises(OutcomeInvalid):
        replace(row, **changes)


def test_int_subclasses_are_not_exact_native_counts_or_identifiers():
    class IntSubclass(int):
        pass

    for name in (
        "operation_id",
        "source_event_id",
        "account",
        "instrument",
        "currency",
        "economic_at",
        "available_at",
        "before_lots",
        "after_lots",
        "before_realized_count",
        "after_realized_count",
    ):
        with pytest.raises(OutcomeInvalid):
            _fill(**{name: IntSubclass(1)})


@pytest.mark.parametrize(
    "changes",
    [dict(before_realized_count=True), dict(operation_id=1 << 64), dict(fees=[])],
)
def test_projection_revalidates_frozen_fill_after_low_level_tampering(changes):
    fill = _fill()
    for name, value in changes.items():
        object.__setattr__(fill, name, value)
    with pytest.raises(OutcomeInvalid):
        _project((fill,))


@pytest.mark.parametrize(
    "clone", [copy, deepcopy, lambda value: pickle.loads(pickle.dumps(value))]
)
def test_copied_and_pickled_facts_and_projection_keep_immutable_exact_ownership(clone):
    fill = _fill(fees=((17, -1, U64_MAX),))
    projection = _project((fill,))
    cloned_fill, cloned_projection = clone((fill, projection))
    assert cloned_fill == fill and cloned_projection == projection
    assert type(cloned_fill.fees) is tuple and type(cloned_fill.fees[0]) is tuple
    assert type(cloned_projection.terminal_positions) is tuple
    _assert_counts(cloned_projection.episodes[0], 0, -1, 1)
    for value, name in (
        (cloned_fill, "after_lots"),
        (cloned_projection, "fill_count"),
        (cloned_projection.episodes[0], "gross_count"),
    ):
        with pytest.raises(FrozenInstanceError):
            setattr(value, name, 999)
    with pytest.raises(TypeError):
        cloned_fill.fees[0][1] = 0
    with pytest.raises(TypeError):
        cloned_projection.terminal_positions[0][2] = 0
    assert _project((cloned_fill,)) == projection


@pytest.mark.parametrize(
    "clone", [copy, deepcopy, lambda value: pickle.loads(pickle.dumps(value))]
)
def test_copy_and_pickle_preserve_nonintegral_reversal_fee_shares(clone):
    original = _project(
        (
            _fill(),
            _fill(
                operation_id=102,
                economic_at=20,
                available_at=20,
                before_lots=2,
                after_lots=-1,
                fees=((17, 1, U64_MAX),),
            ),
        )
    )
    restored = clone(original)
    assert restored == original
    assert tuple(row.fee_count for row in restored.episodes) == (
        Fraction(2, 3),
        Fraction(1, 3),
    )
    for row in restored.episodes:
        assert type(row.fee_count) is Fraction and type(row.net_count) is Fraction
        with pytest.raises(FrozenInstanceError):
            row.fee_count = Fraction()


@pytest.mark.parametrize("count", [-3, 0, 3])
def test_duplicate_fee_source_within_fill_cannot_be_charged_twice(count):
    with pytest.raises(OutcomeInvalid, match="duplicate recorded fee source"):
        _fill(fees=((17, count, 501), (17, count, 501)))


def test_same_fee_source_in_different_operations_is_not_a_global_dedup_key():
    opening = _fill(fees=((17, 2, 501),))
    closing = _fill(
        operation_id=102,
        economic_at=20,
        available_at=20,
        before_lots=2,
        after_lots=0,
        after_realized_count=17,
        fees=((17, 3, 501),),
    )
    _assert_counts(_project((opening, closing)), 17, 5, 12)


def test_duplicate_open_position_episodes_are_invalid_in_constructor_and_transport():
    result = _project((_fill(fees=((17, 2, 501),)),))
    first = result.episodes[0]
    second = replace(first, trade_id="financial:7:11:102", opening_operation_id=102)
    with pytest.raises(OutcomeInvalid, match="multiple open episodes"):
        replace(result, episodes=(first, second))
    object.__setattr__(result, "episodes", (first, second))
    for operation in (
        result.validate,
        result.to_metadata,
        lambda: pickle.dumps(result),
        lambda: deepcopy(result),
    ):
        with pytest.raises(OutcomeInvalid, match="multiple open episodes"):
            operation()
