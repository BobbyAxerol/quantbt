"""Literal native-count journals; no matching, price PnL or account execution."""

from copy import copy, deepcopy
from fractions import Fraction
import pickle

import pytest

from quantbt.core.financial_correction_attribution import (
    project_corrected_financial_pages,
)
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from .test_financial_outcome_projection import _raw, _pages


def _correct(metadata, rows, *, target=1, gross=-400, fee=7, revision=1, price="102"):
    operations = rows["account.operations"]
    original = next(
        row
        for row in operations
        if row["operation_id"] == target and row["parent_row"] is None
    )
    previous = next(
        (
            row
            for row in reversed(operations)
            if row["operation_id"] == target and row["kind"] == "PositionFill"
        ),
        original,
    )
    index = len(operations)
    operation_id = max(row["operation_id"] for row in operations) + 1
    available = metadata["last_available_at"] + 5
    root = dict(
        row=index,
        root_row=index,
        parent_row=None,
        operation_id=operation_id,
        source_event_id=original["source_event_id"],
        causation_id=None,
        correlation_id=0,
        economic_at=available,
        available_at=available,
        definition_revision=0,
        revision=revision,
        reservation_use_id=None,
        kind="Correction",
        target=target,
        replacement_row=index + 1,
    )
    replacement = dict(
        original,
        row=index + 1,
        root_row=index,
        parent_row=index,
        available_at=available,
        revision=revision,
        price=price,
    )
    operations.extend((root, replacement))
    old_fee = sum(
        row["count"]
        for row in rows["account.fees"]
        if row["operation_row"] == previous["row"]
    )
    rows["account.fees"].append(
        dict(
            operation_row=index + 1,
            ordinal=0,
            currency=0,
            count=fee,
            source_id=902 + revision,
        )
    )
    terminal = next(
        row
        for row in rows["account.terminal_positions"]
        if row["instrument"] == original["instrument"]
    )
    if gross:
        rows["account.position_postings"].append(
            dict(
                row=len(rows["account.position_postings"]),
                operation_id=operation_id,
                source_event_id=root["source_event_id"],
                economic_at=available,
                available_at=available,
                account=original["account"],
                instrument=original["instrument"],
                before_lots=terminal["lots"],
                after_lots=terminal["lots"],
                before_average_entry=terminal["average_entry"],
                after_average_entry=terminal["average_entry"],
                before_realized_native_count=terminal["realized_native_count"],
                after_realized_native_count=terminal["realized_native_count"] + gross,
            )
        )
    terminal["realized_native_count"] += gross
    delta = gross - (fee - old_fee)
    if delta:
        balance = rows["account.terminal_balances"][0]
        rows["account.cash_postings"].append(
            dict(
                row=len(rows["account.cash_postings"]),
                operation_id=operation_id,
                source_event_id=root["source_event_id"],
                economic_at=available,
                available_at=available,
                definition_revision=0,
                account=original["account"],
                currency=0,
                bucket="Available",
                before_count=balance["available"],
                after_count=balance["available"] + delta,
            )
        )
        balance["available"] += delta
    metadata.update(
        account_generation=metadata["account_generation"] + 1,
        last_committed_operation=operation_id,
        last_available_at=available,
    )
    return root, replacement


def _fixture(**kwargs):
    metadata, rows = _raw()
    _correct(metadata, rows, **kwargs)
    return metadata, rows


def _project(metadata, rows):
    return project_corrected_financial_pages(
        _pages(metadata, rows), reporting_currency=0
    )


def test_a05_literal_native_realized_fee_delta_not_new_fill():
    metadata, rows = _fixture()
    original = deepcopy((metadata, rows))
    result, audit = _project(metadata, rows)
    assert (metadata, rows) == original
    assert (
        result.projection.gross_count,
        result.projection.fee_count,
        result.projection.net_count,
    ) == (1600, Fraction(12), Fraction(1588))
    assert result.terminal_available_count == 101588
    assert result.projection.fill_count == 2
    assert len(result.projection.episodes) == 1
    episode = result.projection.episodes[0]
    assert episode.opening_operation_id == 1 and episode.closing_operation_id == 2
    assert episode.closed_at_ns == 20
    assert audit["corrections"] == [
        dict(
            correction_operation_id=3,
            target_operation_id=1,
            replacement_row=3,
            replacement_revision=1,
            available_at=25,
            episode_id=episode.trade_id,
            native_realized_delta_count=-400,
            fee_delta_count=4,
        )
    ]
    assert audit["known_as_of"] == 100


@pytest.mark.parametrize("price", ["102", "999999999999999999999999", "0.00000001"])
def test_price_is_not_a_pnl_operand(price):
    result, _ = _project(*_fixture(price=price))
    assert result.projection.net_count == 1588


@pytest.mark.parametrize(
    "gross,fee,expected", [(0, 7, 1988), (0, 3, 1992), (300, -2, 2297)]
)
def test_zero_realized_delta_noop_fee_and_rebate(gross, fee, expected):
    result, audit = _project(*_fixture(gross=gross, fee=fee))
    assert result.projection.net_count == expected
    assert audit["correction_count"] == 1


def test_multiple_revisions_use_fee_difference_once():
    metadata, rows = _fixture()
    _correct(metadata, rows, gross=100, fee=2, revision=2, price="101.5")
    result, audit = _project(metadata, rows)
    assert (
        result.projection.gross_count,
        result.projection.fee_count,
        result.projection.net_count,
    ) == (1700, Fraction(7), Fraction(1693))
    assert [row["fee_delta_count"] for row in audit["corrections"]] == [4, -5]
    assert result.projection.fill_count == 2


def test_correction_targets_old_closed_episode_not_latest():
    metadata, rows = _raw(
        (
            (0, 0, 2, 0, 0, (3,)),
            (0, 2, 0, 0, 2000, (5,)),
            (0, 0, -1, 2000, 2000, (2,)),
            (0, -1, 0, 2000, 2300, (1,)),
        )
    )
    _correct(metadata, rows)
    result, audit = _project(metadata, rows)
    assert [row.net_count for row in result.projection.episodes] == [1588, 297]
    assert audit["corrections"][0]["episode_id"] == "financial:0:0:1"


def test_correction_to_partial_exit_stays_in_open_episode():
    metadata, rows = _raw(((0, 0, 3, 0, 0, (3,)), (0, 3, 2, 0, 1200, (2,))))
    _correct(metadata, rows, target=2, gross=-100, fee=4)
    result, _ = _project(metadata, rows)
    assert result.projection.net_count == 1093
    assert result.projection.episodes[0].closed_at_ns is None
    assert result.projection.terminal_positions == ((0, 0, 2, 1100),)


def test_other_instrument_does_not_receive_adjustment():
    metadata, rows = _raw(
        ((0, 0, 2, 0, 0, (3,)), (0, 2, 0, 0, 2000, (5,)), (1, 0, 1, 0, 0, (2,))),
        instruments=(0, 1),
    )
    _correct(metadata, rows)
    result, _ = _project(metadata, rows)
    assert [(row.instrument, row.net_count) for row in result.projection.episodes] == [
        (0, 1588),
        (1, -2),
    ]


@pytest.mark.parametrize("lots", [0, 1, 3, -2])
def test_quantity_changes_need_separate_restated_boundaries(lots):
    metadata, rows = _fixture()
    rows["account.operations"][-1]["lots"] = lots
    with pytest.raises(OutcomeUnavailable, match="quantity-changing/void"):
        _project(metadata, rows)


def test_corrected_reversal_is_not_guessed():
    metadata, rows = _raw(
        ((0, 0, 2, 0, 0, (2,)), (0, 2, -1, 0, 2000, (3,)), (0, -1, 0, 2000, 2500, (1,)))
    )
    _correct(metadata, rows, target=2)
    with pytest.raises(OutcomeUnavailable, match="split-effect authority"):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "field,value",
    [
        ("operation_id", 99),
        ("source_event_id", 88),
        ("economic_at", 9),
        ("available_at", 24),
        ("definition_revision", 2),
        ("revision", 3),
        ("account", 9),
        ("instrument", 9),
        ("parent_row", 0),
        ("root_row", 0),
    ],
)
def test_replacement_identity_revision_knowledge_tamper(field, value):
    metadata, rows = _fixture()
    rows["account.operations"][-1][field] = value
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "section,field,value",
    [
        ("account.cash_postings", "after_count", 123),
        ("account.cash_postings", "source_event_id", 123),
        ("account.cash_postings", "available_at", 24),
        ("account.position_postings", "after_lots", 1),
        ("account.position_postings", "before_realized_native_count", 3),
        ("account.position_postings", "instrument", 9),
        ("account.terminal_positions", "realized_native_count", 3),
        ("account.terminal_balances", "available", 123),
        ("account.fees", "count", 999),
    ],
)
def test_native_journal_join_and_conservation_tamper(section, field, value):
    metadata, rows = _fixture()
    rows[section][-1][field] = value
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "section", ["account.cash_postings", "account.position_postings", "account.fees"]
)
def test_missing_effect_or_fee_is_not_zero(section):
    metadata, rows = _fixture()
    rows[section].pop()
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "field,value",
    [
        ("original_nonzero_fill_count", 3),
        ("account_generation", 2),
        ("last_committed_operation", 1),
        ("last_available_at", 20),
        ("requested_as_of", 24),
    ],
)
def test_header_counter_horizon_tamper(field, value):
    metadata, rows = _fixture()
    metadata[field] = value
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


def test_unknown_original_count_is_unavailable():
    metadata, rows = _fixture()
    metadata["original_nonzero_fill_count"] = None
    with pytest.raises(OutcomeUnavailable, match="unknown"):
        _project(metadata, rows)


def test_recorded_projection_immutable_copy_pickle():
    result, _ = _project(*_fixture())
    for value in (copy(result), deepcopy(result), pickle.loads(pickle.dumps(result))):
        value.validate()
        assert value == result


def test_correction_before_close_keeps_actual_late_basis_effect():
    metadata, rows = _fixture(gross=0)
    entry, exit_, correction, replacement = rows["account.operations"]
    correction.update(
        row=1, root_row=1, replacement_row=2, economic_at=15, available_at=15
    )
    replacement.update(row=2, root_row=1, parent_row=1, available_at=15)
    exit_.update(row=3, root_row=3)
    rows["account.operations"] = [entry, correction, replacement, exit_]
    for fee in rows["account.fees"]:
        fee["operation_row"] = {0: 0, 1: 3, 3: 2}[fee["operation_row"]]
    rows["account.fees"].sort(key=lambda row: (row["operation_row"], row["ordinal"]))
    close = rows["account.position_postings"][1]
    close["after_realized_native_count"] = 1600
    rows["account.terminal_positions"][0]["realized_native_count"] = 1600
    cash = rows["account.cash_postings"]
    opening_fee, realized, exit_fee, correction_fee = cash
    correction_fee.update(
        row=1, economic_at=15, available_at=15, before_count=99997, after_count=99993
    )
    realized.update(row=2, before_count=99993, after_count=101593)
    exit_fee.update(row=3, before_count=101593, after_count=101588)
    rows["account.cash_postings"] = [opening_fee, correction_fee, realized, exit_fee]
    rows["account.terminal_balances"][0]["available"] = 101588
    metadata.update(last_committed_operation=2, last_available_at=20)
    result, audit = _project(metadata, rows)
    assert result.projection.net_count == 1588
    assert audit["corrections"][0]["native_realized_delta_count"] == 0


def test_valid_native_counts_with_oversized_derived_offset_are_unavailable_not_invalid():
    maximum = (1 << 63) - 4096
    metadata, rows = _raw(((0, 0, 2, 0, 0, ()), (0, 2, 0, 0, maximum, ())), opening=1)
    _correct(metadata, rows, gross=4096 - maximum, fee=0)
    extra_metadata, extra = _raw(
        ((0, 0, 1, 4096, 4096, ()), (0, 1, 0, 4096, 12288, ())),
        opening=4097,
        identities=(4, 5),
    )
    for section in (
        "account.operations",
        "account.position_postings",
        "account.cash_postings",
    ):
        for row in extra[section]:
            sequence = row["operation_id"] - 4
            row.update(
                source_event_id=100 + sequence,
                economic_at=30 + sequence * 10,
                available_at=30 + sequence * 10,
                row=len(rows[section]),
            )
            if section == "account.operations":
                row.update(root_row=row["row"])
            rows[section].append(row)
    rows["account.terminal_positions"] = extra["account.terminal_positions"]
    rows["account.terminal_balances"] = extra["account.terminal_balances"]
    metadata.update(
        account_generation=5,
        original_nonzero_fill_count=4,
        last_committed_operation=5,
        last_available_at=40,
    )
    with pytest.raises(OutcomeUnavailable, match="derived count-offset"):
        _project(metadata, rows)


def test_new_known_revision_does_not_mutate_original_snapshot():
    from quantbt.core.financial_outcome_projection import (
        project_recorded_financial_pages,
    )

    metadata, rows = _raw()
    old = _pages(metadata, rows)
    identity = old.identity
    _correct(metadata, rows)
    current, _ = _project(metadata, rows)
    assert (
        project_recorded_financial_pages(old, reporting_currency=0).projection.net_count
        == 1992
    )
    assert current.projection.net_count == 1588
    assert old.identity == identity
