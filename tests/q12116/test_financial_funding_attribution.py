"""Status: NOT_RUN. Independent literal funding facts, not executed accounts.

These controls establish count attribution only, never a funded report,
before-execution source binding, current native witness or full account net.
The parent owns execution, admission receipts and integration.
"""

from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, replace
from fractions import Fraction
import pickle

import pytest

from quantbt.core.financial_funding_attribution import (
    FinancialCarryChronologyV1,
    FinancialFundingAttributionV1,
    attribute_financial_funding,
)
from quantbt.core.financial_outcome_pages import FinancialAuditPagesV1
from quantbt.core.financial_position_episodes import (
    FinancialPositionFillV1,
    project_financial_position_episodes,
)
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable

from .test_financial_outcome_projection import CASES, CARRY, HIGH, _pages, _raw


I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
HEADERS = {"carry.frontier", "carry.products", "carry.execution"}
LONG = "financial:0:0:1"
SHORT = "financial:0:0:2"


def _trace(
    event_id,
    economic_at,
    available_at,
    lots,
    amount=0,
    requested=777,
    *,
    account=0,
    currency=0,
    disposition=0,
):
    raw_id = event_id if event_id <= I64_MAX else event_id - (1 << 64)
    return (
        raw_id,
        economic_at,
        available_at,
        account,
        currency,
        lots,
        amount,
        requested,
        disposition,
    )


def _chronology(rows=(), *, visited=None, closing_ns=100):
    return FinancialCarryChronologyV1(
        flat=tuple(cell for row in rows for cell in row),
        visited=len(rows) if visited is None else visited,
        closing_ns=closing_ns,
    )


def _refresh(metadata, rows):
    operations = rows["account.operations"]
    last = operations[-1] if operations else None
    metadata.update(
        last_committed_operation=None if last is None else last["operation_id"],
        last_available_at=None if last is None else last["available_at"],
        original_nonzero_fill_count=sum(
            row["kind"] == "PositionFill" for row in operations
        ),
    )
    rows["carry.frontier"][0].update(
        last_committed_operation=metadata["last_committed_operation"],
        last_available_at=metadata["last_available_at"],
        retained_source_rows=sum(
            len(rows[name]) for name in CARRY if name not in HEADERS
        ),
    )


def _base(transitions=CASES["A02"], **kwargs):
    metadata, rows = deepcopy(_raw(transitions, **kwargs))
    rows.update({name: [] for name in CARRY})
    metadata["groups"]["carry_package"] = dict(status="COMPLETE", reason=None)
    metadata.update(
        carry_account_owner=metadata["account_owner"],
        carry_account_generation=metadata["account_generation"],
    )
    rows["carry.frontier"] = [
        dict(
            account_owner=metadata["account_owner"],
            account_generation=metadata["account_generation"],
            last_committed_operation=metadata["last_committed_operation"],
            last_available_at=metadata["last_available_at"],
            observed_at=100,
            frontier=100,
            pending_events=0,
            dispatched_events=8,
            retained_source_rows=0,
            clock_frontier_at=100,
            clock_frontier_microstep=0,
            exchange_frontier_at=100,
            exchange_frontier_microstep=0,
            native_frontier_at=100,
            native_frontier_microstep=0,
            client_frontier_at=100,
            client_frontier_microstep=0,
            dispatch_economic_at=None,
            dispatch_available_at=None,
            dispatch_received_at_metadata=None,
        )
    ]
    rows["carry.products"] = [
        dict(
            risk_present=False,
            risk_event_id=None,
            risk_event_at=None,
        )
    ]
    rows["carry.execution"] = [dict(configured=False, owner=None, generation=None)]
    _refresh(metadata, rows)
    return metadata, rows


def _root(rows, event, at, *, available_at=None, kind="SettledCashflow", **payload):
    index = len(rows["account.operations"])
    operation = dict(
        row=index,
        root_row=index,
        parent_row=None,
        operation_id=10_000 + index,
        source_event_id=10_000 + index,
        causation_id=None,
        correlation_id=event,
        economic_at=at,
        available_at=at if available_at is None else available_at,
        definition_revision=0,
        revision=0,
        reservation_use_id=None,
        kind=kind,
        **payload,
    )
    rows["account.operations"].append(operation)
    return operation


def _cash(rows, operation, bucket, before, after):
    rows["account.cash_postings"].append(
        dict(
            row=len(rows["account.cash_postings"]),
            **{
                name: operation[name]
                for name in (
                    "operation_id",
                    "source_event_id",
                    "economic_at",
                    "available_at",
                    "definition_revision",
                )
            },
            account=0,
            currency=0,
            bucket=bucket,
            before_count=before,
            after_count=after,
        )
    )


def _funding_cash(metadata, rows, source, amount, at=40, *, available_at=None):
    operation = _root(
        rows,
        source,
        at,
        available_at=available_at,
        account=0,
        currency=0,
        channel="Funding",
        count=amount,
    )
    before = rows["account.terminal_balances"][0]["available"]
    _cash(rows, operation, "Available", before, before + amount)
    rows["account.terminal_balances"][0]["available"] = before + amount
    _refresh(metadata, rows)
    return operation


def _entitlement(rows, event=101, *, instrument=0, lots=2, requested=777, paid=True):
    rows["carry.entitlements"].append(
        dict(
            entitlement_id=event,
            account=0,
            instrument=instrument,
            lots=lots,
            requested_lots=requested,
            reference="100",
            paid=paid,
        )
    )


def _payment(rows, event=201, entitlement=101, amount=17, revision=0):
    rows["carry.funding_payments"].append(
        dict(
            payment_id=event,
            entitlement=entitlement,
            amount=amount,
            revision=revision,
        )
    )


def _case(
    amount=17,
    *,
    transitions=CASES["A02"],
    boundary=15,
    entitlement_available=None,
    lots=2,
    requested=777,
    entitlement_id=101,
    payment_id=201,
    payment_at=40,
):
    metadata, rows = _base(transitions)
    entitlement_available = (
        boundary if entitlement_available is None else entitlement_available
    )
    _entitlement(rows, entitlement_id, lots=lots, requested=requested)
    _payment(rows, payment_id, entitlement_id, amount)
    if amount:
        _funding_cash(metadata, rows, payment_id, amount, payment_at)
    _refresh(metadata, rows)
    trace = (
        _trace(
            entitlement_id, boundary, entitlement_available, lots, requested=requested
        ),
        _trace(payment_id, payment_at, payment_at, lots, amount, requested),
    )
    return metadata, rows, trace


def _inputs(case):
    metadata, rows, trace = case
    operations = tuple(
        row for row in rows["account.operations"] if row["kind"] == "PositionFill"
    )
    fills = tuple(
        FinancialPositionFillV1(
            **{
                name: operation[name]
                for name in (
                    "operation_id",
                    "source_event_id",
                    "account",
                    "instrument",
                    "economic_at",
                    "available_at",
                )
            },
            currency=0,
            before_lots=posting["before_lots"],
            after_lots=posting["after_lots"],
            before_realized_count=posting["before_realized_native_count"],
            after_realized_count=posting["after_realized_native_count"],
            fees=tuple(
                (fee["currency"], fee["count"], fee["source_id"])
                for fee in rows["account.fees"]
                if fee["operation_row"] == operation["row"]
            ),
        )
        for operation, posting in zip(
            operations, rows["account.position_postings"], strict=True
        )
    )
    projection = project_financial_position_episodes(
        fills,
        currency=0,
        opening_ns=metadata["declared_opening_at"],
        closing_ns=metadata["requested_as_of"],
    )
    return fills, projection, _chronology(trace)


def _attribute(case, inputs=None):
    fills, projection, chronology = _inputs(case) if inputs is None else inputs
    return attribute_financial_funding(
        _pages(case[0], case[1]), fills, projection, chronology
    )


def _retime(metadata, rows, ordinal, economic_at, available_at):
    operation = rows["account.operations"][ordinal]
    operation.update(economic_at=economic_at, available_at=available_at)
    for section in ("account.position_postings", "account.cash_postings"):
        for row in rows[section]:
            if row["operation_id"] == operation["operation_id"]:
                row.update(economic_at=economic_at, available_at=available_at)
    _refresh(metadata, rows)


def test_chronology_decodes_all_nine_columns_without_unsigned_amount_coercion():
    chronology = _chronology(
        (
            _trace(HIGH, -10, -5, -3, -17, -999),
            _trace(1 << 63, -9, 0, 0, account=-1, currency=-1, disposition=1),
            _trace(0, 0, 0, I64_MIN, I64_MAX, I64_MIN, disposition=4),
        )
    )
    assert chronology.rows() == (
        dict(
            event_id=HIGH,
            economic_at=-10,
            available_at=-5,
            account=0,
            currency=0,
            eligible_lots=-3,
            amount_count=-17,
            requested_lots=-999,
            disposition=0,
        ),
        dict(
            event_id=1 << 63,
            economic_at=-9,
            available_at=0,
            account=None,
            currency=None,
            eligible_lots=0,
            amount_count=0,
            requested_lots=777,
            disposition=1,
        ),
        dict(
            event_id=0,
            economic_at=0,
            available_at=0,
            account=0,
            currency=0,
            eligible_lots=I64_MIN,
            amount_count=I64_MAX,
            requested_lots=I64_MIN,
            disposition=4,
        ),
    )
    assert type(chronology.rows()) is tuple
    assert all(type(row) is dict for row in chronology.rows())
    chronology.validate()


@pytest.mark.parametrize("disposition", [0, 1, 2, 3, 4])
def test_chronology_preserves_disposition_tags(disposition):
    assert (
        _chronology((_trace(1, 1, 1, 0, disposition=disposition),)).rows()[0][
            "disposition"
        ]
        == disposition
    )


@pytest.mark.parametrize("flat,visited", [((), 1), ((1,) * 8, 1), ((1,) * 9, 2)])
def test_incomplete_trace_is_unavailable_not_a_zero_population(flat, visited):
    with pytest.raises(OutcomeUnavailable):
        FinancialCarryChronologyV1(flat=flat, visited=visited, closing_ns=100)


@pytest.mark.parametrize(
    "field,value",
    [
        ("flat", []),
        ("visited", True),
        ("visited", 1.0),
        ("visited", -1),
        ("closing_ns", False),
        ("closing_ns", 100.0),
        ("closing_ns", I64_MAX + 1),
    ],
)
def test_chronology_requires_exact_immutable_integer_inputs(field, value):
    values = dict(flat=(), visited=0, closing_ns=100)
    values[field] = value
    with pytest.raises(OutcomeInvalid):
        FinancialCarryChronologyV1(**values)


@pytest.mark.parametrize(
    "column,value",
    [
        (0, True),
        (0, HIGH),
        (1, 1.0),
        (2, False),
        (3, -2),
        (3, 1 << 32),
        (4, -2),
        (4, 1 << 16),
        (5, I64_MIN - 1),
        (6, I64_MAX + 1),
        (7, 777.0),
        (8, -1),
        (8, 5),
    ],
)
def test_chronology_rejects_bad_raw_cells(column, value):
    row = list(_trace(1, 1, 2, 2))
    row[column] = value
    with pytest.raises(OutcomeInvalid):
        _chronology((tuple(row),))


@pytest.mark.parametrize(
    "trace",
    [
        (_trace(1, 3, 2, 2),),
        (_trace(1, 1, 101, 2),),
        (_trace(1, 1, 10, 2), _trace(2, 2, 9, 2)),
        (_trace(HIGH, 1, 1, 2), _trace(HIGH, 2, 2, 2)),
    ],
)
def test_chronology_rejects_duplicate_ids_and_censored_or_regressive_clocks(trace):
    with pytest.raises(OutcomeInvalid):
        _chronology(trace)


def test_chronology_orders_availability_not_economic_timestamps():
    rows = (_trace(1, 10, 10, 2), _trace(2, 5, 20, 2))
    assert tuple(row["economic_at"] for row in _chronology(rows).rows()) == (10, 5)


@pytest.mark.parametrize("amount", [17, -19, 0])
def test_literal_credit_debit_and_zero_use_signed_native_payment_counts(amount):
    case = _case(amount)
    fills, projection, chronology = _inputs(case)
    result = _attribute(case, (fills, projection, chronology))
    assert type(result) is FinancialFundingAttributionV1
    assert result.episode_amounts == ((LONG, amount),)
    assert result.payments == ((201, 101, LONG, amount, 0),)
    assert type(result.funding_count) is int and result.funding_count == amount
    assert projection.gross_count == 2000
    assert projection.fee_count == Fraction(8)
    assert projection.net_count == Fraction(1992)
    assert result.pages_identity == _pages(case[0], case[1]).identity
    assert result.chronology_identity == chronology.identity
    result.validate()


def test_partial_exit_retains_the_open_episode_and_uses_actual_not_requested_lots():
    case = _case(-23, transitions=CASES["A03"], boundary=21, lots=2, requested=9000)
    result = _attribute(case)
    assert result.episode_amounts == ((LONG, -23),)
    assert result.payments == ((201, 101, LONG, -23, 0),)
    assert _inputs(case)[1].episodes[0].remaining_lots == 2


def test_reversal_assigns_each_boundary_to_its_original_long_or_short_episode():
    metadata, rows = _base(CASES["A04"])
    _entitlement(rows, 101, lots=2)
    _entitlement(rows, 102, lots=-1, requested=-999)
    _payment(rows, 201, 101, 17)
    _payment(rows, 202, 102, -9)
    _funding_cash(metadata, rows, 201, 17, 40)
    _funding_cash(metadata, rows, 202, -9, 41)
    trace = (
        _trace(101, 15, 15, 2),
        _trace(102, 21, 21, -1, requested=-999),
        _trace(201, 40, 40, 2, 17),
        _trace(202, 41, 41, -1, -9, -999),
    )
    result = _attribute((metadata, rows, trace))
    assert result.episode_amounts == ((LONG, 17), (SHORT, -9))
    assert result.payments == ((201, 101, LONG, 17, 0), (202, 102, SHORT, -9, 0))
    assert result.funding_count == 8


def test_delayed_payment_after_close_and_reopen_stays_with_the_closed_episode():
    transitions = (*CASES["A02"], (0, 0, -3, 2000, 2000, ()))
    result = _attribute(_case(31, transitions=transitions, payment_at=80))
    assert result.episode_amounts == ((LONG, 31), ("financial:0:0:3", 0))
    assert result.payments == ((201, 101, LONG, 31, 0),)


def test_delayed_entitlement_uses_its_boundary_not_its_availability_position():
    case = _case(
        -31,
        transitions=CASES["A04"],
        boundary=15,
        entitlement_available=30,
        payment_at=40,
    )
    assert _attribute(case).episode_amounts == ((LONG, -31), (SHORT, 0))


@pytest.mark.parametrize(
    "boundary,lots,amount,owner,expected",
    [
        (10, 0, 0, None, ((LONG, 0), (SHORT, 0))),
        (20, 2, 17, LONG, ((LONG, 17), (SHORT, 0))),
        (25, -1, -13, SHORT, ((LONG, 0), (SHORT, -13))),
    ],
)
def test_equal_timestamp_funding_precedes_entry_reversal_and_exit(
    boundary,
    lots,
    amount,
    owner,
    expected,
):
    result = _attribute(
        _case(
            amount,
            transitions=CASES["A04"],
            boundary=boundary,
            lots=lots,
        )
    )
    assert result.episode_amounts == expected
    assert result.payments == ((201, 101, owner, amount, 0),)


def test_fill_available_at_entitlement_cutoff_is_included_exactly():
    case = _case(17, boundary=15, entitlement_available=18)
    _retime(case[0], case[1], 0, 10, 18)
    assert _attribute(case).payments == ((201, 101, LONG, 17, 0),)


def test_economically_prior_but_not_yet_available_entry_is_not_exposure():
    case = _case(0, boundary=15, entitlement_available=18, lots=0)
    _retime(case[0], case[1], 0, 10, 19)
    assert _attribute(case).payments == ((201, 101, None, 0, 0),)


def test_multiple_instruments_and_payments_keep_projection_episode_order():
    metadata, rows = _base(
        (
            (13, 0, 2, 0, 0, ()),
            (7, 0, -3, 0, 0, ()),
            (13, 2, 0, 0, 40, ()),
            (7, -3, 0, 0, -10, ()),
        ),
        instruments=(13, 7),
    )
    _entitlement(rows, 101, instrument=13, lots=2)
    _entitlement(rows, 102, instrument=7, lots=-3)
    _entitlement(rows, 103, instrument=13, lots=2)
    _payment(rows, 201, 101, 17)
    _payment(rows, 202, 102, -9)
    _payment(rows, 203, 103, -4)
    for event, amount, at in ((201, 17, 40), (202, -9, 41), (203, -4, 42)):
        _funding_cash(metadata, rows, event, amount, at)
    trace = (
        _trace(101, 21, 21, 2),
        _trace(102, 21, 21, -3),
        _trace(103, 22, 22, 2),
        _trace(201, 40, 40, 2, 17),
        _trace(202, 41, 41, -3, -9),
        _trace(203, 42, 42, 2, -4),
    )
    result = _attribute((metadata, rows, trace))
    assert result.episode_amounts == (
        ("financial:0:13:1", 13),
        ("financial:0:7:2", -9),
    )
    assert result.payments == (
        (201, 101, "financial:0:13:1", 17, 0),
        (202, 102, "financial:0:7:2", -9, 0),
        (203, 103, "financial:0:13:1", -4, 0),
    )
    assert result.funding_count == 4


def test_payment_and_entitlement_ids_preserve_raw_twos_complement_bits():
    result = _attribute(
        _case(
            -17,
            entitlement_id=1 << 63,
            payment_id=HIGH,
        )
    )
    assert result.payments == ((HIGH, 1 << 63, LONG, -17, 0),)


def test_native_cash_link_is_explicit_carry_correlation_not_financial_source_id():
    case = _case()
    root = case[1]["account.operations"][-1]
    assert root["operation_id"] == root["source_event_id"] == 10002
    assert root["correlation_id"] == 201
    assert root["source_event_id"] not in (101, 201)
    assert _attribute(case).payments == ((201, 101, LONG, 17, 0),)


@pytest.mark.parametrize(
    "correlation,error",
    [
        (999, OutcomeUnavailable),
        (None, OutcomeInvalid),
        (101, OutcomeInvalid),
    ],
)
def test_wrong_native_cash_correlation_is_not_guessed_from_other_ids(
    correlation, error
):
    case = _case()
    inputs = _inputs(case)
    case[1]["account.operations"][-1]["correlation_id"] = correlation
    with pytest.raises(error):
        _attribute(case, inputs)


def test_payment_id_in_financial_source_field_cannot_replace_missing_correlation():
    case = _case()
    inputs = _inputs(case)
    case[1]["account.operations"][-1].update(source_event_id=201, correlation_id=0)
    case[1]["account.cash_postings"][-1]["source_event_id"] = 201
    with pytest.raises(OutcomeUnavailable):
        _attribute(case, inputs)


def test_empty_complete_populations_and_unfunded_episodes_remain_explicit():
    metadata, rows = _base(())
    empty = _attribute((metadata, rows, ()))
    assert empty.episode_amounts == () and empty.payments == ()
    assert empty.funding_count == 0
    metadata, rows = _base(CASES["A04"])
    empty_funding = _attribute((metadata, rows, ()))
    assert empty_funding.episode_amounts == ((LONG, 0), (SHORT, 0))
    assert empty_funding.payments == () and empty_funding.funding_count == 0


def test_zero_entitlement_without_any_fill_has_only_a_zero_none_membership():
    result = _attribute(_case(0, transitions=(), lots=0))
    assert result.episode_amounts == ()
    assert result.payments == ((201, 101, None, 0, 0),)


def test_final_correction_vintage_uses_final_payment_not_original_cash_amount():
    metadata, rows, trace = _case(17)
    _funding_cash(metadata, rows, 301, -22, 60)
    rows["carry.funding_payments"][0].update(amount=-5, revision=1)
    result = _attribute((metadata, rows, (*trace, _trace(301, 60, 60, 2, -22))))
    assert result.episode_amounts == ((LONG, -5),)
    assert result.payments == ((201, 101, LONG, -5, 1),)
    assert result.funding_count == -5
    assert result.to_metadata()["correction_membership"] == (
        "FINAL_NATIVE_PAYMENT_VINTAGE_NOT_PER_CORRECTION_EVENT_TARGET"
    )


def test_revision_cash_reconciles_globally_without_fabricated_correction_targets():
    metadata, rows = _base(CASES["A04"])
    _entitlement(rows, 101, lots=2)
    _entitlement(rows, 102, lots=-1)
    _payment(rows, 201, 101, 10, revision=1)
    _payment(rows, 202, 102, -2, revision=1)
    for event, amount, at in (
        (201, 17, 40),
        (202, -9, 41),
        (301, -1, 60),
        (302, 1, 61),
    ):
        _funding_cash(metadata, rows, event, amount, at)
    trace = (
        _trace(101, 15, 15, 2),
        _trace(102, 21, 21, -1),
        _trace(201, 40, 40, 2, 17),
        _trace(202, 41, 41, -1, -9),
        _trace(301, 60, 60, 2, -1),
        _trace(302, 61, 61, -1, 1),
    )
    result = _attribute((metadata, rows, trace))
    assert result.episode_amounts == ((LONG, 10), (SHORT, -2))
    assert result.payments == ((201, 101, LONG, 10, 1), (202, 102, SHORT, -2, 1))
    assert result.funding_count == 8


def test_corrected_zero_is_valid_only_when_original_cash_is_actually_reversed():
    metadata, rows, trace = _case(17)
    _funding_cash(metadata, rows, 301, -17, 60)
    rows["carry.funding_payments"][0].update(amount=0, revision=1)
    result = _attribute((metadata, rows, (*trace, _trace(301, 60, 60, 2, -17))))
    assert result.payments == ((201, 101, LONG, 0, 1),)
    assert result.episode_amounts == ((LONG, 0),)


def test_reserve_release_and_fill_fees_are_not_funding_or_full_account_net():
    metadata, rows, trace = _case(17)
    before = 102009
    reserve = _root(
        rows,
        801,
        50,
        kind="Reserve",
        reservation_id=88,
        account=0,
        parent_id=900,
        package_id=0,
    )
    rows["account.resources"].append(
        dict(
            operation_row=reserve["row"],
            ordinal=0,
            role="reserve_remaining",
            currency=0,
            count=9,
        )
    )
    _cash(rows, reserve, "Available", before, 102000)
    _cash(rows, reserve, "Reserved", 0, 9)
    release = _root(rows, 802, 51, kind="Release", reservation_id=88)
    _cash(rows, release, "Reserved", 9, 0)
    _cash(rows, release, "Available", 102000, before)
    _refresh(metadata, rows)
    result = _attribute((metadata, rows, trace))
    assert result.episode_amounts == ((LONG, 17),)
    assert result.funding_count == 17
    assert rows["account.terminal_balances"][0]["available"] - 100000 == 2009


def test_reference_and_fill_prices_do_not_recalculate_funding_or_realized_pnl():
    case = _case(-17)
    inputs = _inputs(case)
    baseline = _attribute(case, inputs)
    case[1]["carry.entitlements"][0]["reference"] = "987654321.125"
    for row in case[1]["account.operations"]:
        if row["kind"] == "PositionFill":
            row["price"] = "0.001"
    changed = _attribute(case, inputs)
    assert changed.episode_amounts == baseline.episode_amounts == ((LONG, -17),)
    assert changed.payments == baseline.payments
    assert changed.identity != baseline.identity


@pytest.mark.parametrize("section", ["carry.entitlements", "carry.funding_payments"])
def test_duplicate_complete_population_rows_are_invalid(section):
    case = _case()
    inputs = _inputs(case)
    case[1][section].append(deepcopy(case[1][section][0]))
    _refresh(case[0], case[1])
    with pytest.raises(OutcomeInvalid):
        _attribute(case, inputs)


@pytest.mark.parametrize(
    "section,field,value",
    [
        ("carry.entitlements", "account", 9),
        ("carry.entitlements", "instrument", 99),
        ("carry.entitlements", "lots", 3),
        ("carry.entitlements", "requested_lots", 778),
        ("carry.funding_payments", "entitlement", 999),
        ("carry.funding_payments", "payment_id", 101),
        ("carry.funding_payments", "amount", 0),
    ],
)
def test_known_membership_exposure_and_nonzero_to_zero_mismatches_are_invalid(
    section,
    field,
    value,
):
    case = _case()
    inputs = _inputs(case)
    case[1][section][0][field] = value
    with pytest.raises(OutcomeInvalid):
        _attribute(case, inputs)


@pytest.mark.parametrize(
    "column,value",
    [
        (3, 9),
        (4, 1),
        (5, 3),
        (6, 0),
        (7, 778),
        (8, 1),
        (8, 2),
        (8, 3),
        (8, 4),
    ],
)
def test_payment_trace_requires_exact_owner_currency_exposure_amount_and_applied(
    column,
    value,
):
    metadata, rows, trace = _case()
    row = list(trace[1])
    row[column] = value
    with pytest.raises(OutcomeInvalid):
        _attribute((metadata, rows, (trace[0], tuple(row))))


def test_entitlement_trace_cannot_carry_a_payment_amount():
    metadata, rows, trace = _case()
    changed = list(trace[0])
    changed[6] = 17
    with pytest.raises(OutcomeInvalid):
        _attribute((metadata, rows, (tuple(changed), trace[1])))


def test_nonzero_payment_with_zero_eligible_inventory_is_invalid():
    with pytest.raises(OutcomeInvalid):
        _attribute(_case(17, boundary=10, lots=0))


def test_native_entitlement_cannot_claim_a_fill_unavailable_at_its_cutoff():
    case = _case(17, boundary=15, entitlement_available=18)
    _retime(case[0], case[1], 0, 10, 19)
    with pytest.raises(OutcomeInvalid):
        _attribute(case)


@pytest.mark.parametrize("missing", ["entitlement_trace", "payment_trace", "all_trace"])
def test_missing_clock_population_is_unavailable_not_silent_zero(missing):
    metadata, rows, trace = _case()
    retained = {
        "entitlement_trace": trace[1:],
        "payment_trace": trace[:1],
        "all_trace": (),
    }[missing]
    with pytest.raises(OutcomeUnavailable):
        _attribute((metadata, rows, retained))


def test_pending_unpaid_entitlement_is_unavailable_even_with_no_payments():
    metadata, rows = _base()
    _entitlement(rows, paid=False)
    _refresh(metadata, rows)
    with pytest.raises(OutcomeUnavailable):
        _attribute((metadata, rows, (_trace(101, 15, 15, 2),)))


def test_paid_entitlement_without_its_payment_is_a_known_invalid_population():
    case = _case(0)
    case[1]["carry.funding_payments"].clear()
    _refresh(case[0], case[1])
    with pytest.raises(OutcomeInvalid):
        _attribute(case)


def test_missing_carry_group_is_unavailable_even_for_zero_funding():
    metadata, rows = _raw(())
    fills, projection, chronology = _inputs((*_base(()), ()))
    with pytest.raises(OutcomeUnavailable):
        attribute_financial_funding(
            _pages(metadata, rows), fills, projection, chronology
        )


@pytest.mark.parametrize("status", ["INCOMPLETE", "UNPRICEABLE"])
def test_noncomplete_financial_status_is_unavailable(status):
    case = _case()
    case[0]["financial_status"] = status
    with pytest.raises(OutcomeUnavailable):
        _attribute(case)


def test_missing_original_fill_population_measurement_is_unavailable():
    case = _case()
    case[0]["original_nonzero_fill_count"] = None
    with pytest.raises(OutcomeUnavailable):
        _attribute(case)


@pytest.mark.parametrize(
    "section,field,value",
    [
        ("account.operations", "source_event_id", 123),
        ("account.operations", "lots", 3),
        ("account.position_postings", "source_event_id", 123),
        ("account.position_postings", "account", 9),
        ("account.position_postings", "after_lots", 3),
        ("account.position_postings", "after_realized_native_count", 1),
        ("account.fees", "count", 4),
        ("account.fees", "source_id", 123),
    ],
)
def test_every_original_fill_posting_and_fee_must_join_exactly(section, field, value):
    case = _case()
    inputs = _inputs(case)
    case[1][section][0][field] = value
    with pytest.raises(OutcomeInvalid):
        _attribute(case, inputs)


def test_omitted_fill_is_invalid_even_with_a_self_consistent_smaller_projection():
    case = _case()
    fills, _, chronology = _inputs(case)
    smaller = fills[:1]
    projection = project_financial_position_episodes(
        smaller,
        currency=0,
        opening_ns=0,
        closing_ns=100,
    )
    with pytest.raises(OutcomeInvalid):
        _attribute(case, (smaller, projection, chronology))


def test_foreign_fill_currency_is_invalid_against_the_native_scope():
    case = _case()
    fills, projection, chronology = _inputs(case)
    changed = tuple(replace(fill, currency=1, fees=()) for fill in fills)
    foreign_projection = project_financial_position_episodes(
        changed,
        currency=1,
        opening_ns=0,
        closing_ns=100,
    )
    with pytest.raises(OutcomeInvalid):
        _attribute(case, (changed, foreign_projection, chronology))
    assert projection.currency == 0


def test_valid_but_forged_projection_is_rejected_against_original_fills():
    case = _case()
    fills, projection, chronology = _inputs(case)
    episode = replace(projection.episodes[0], gross_count=2001)
    forged = replace(projection, episodes=(episode,))
    forged.validate()
    with pytest.raises(OutcomeInvalid):
        _attribute(case, (fills, forged, chronology))


@pytest.mark.parametrize(
    "field,value",
    [
        ("account", 9),
        ("currency", 1),
        ("source_event_id", 999),
        ("economic_at", 39),
        ("available_at", 41),
        ("count", 18),
    ],
)
def test_funding_cash_root_requires_exact_trace_identity_and_counts(field, value):
    case = _case()
    inputs = _inputs(case)
    case[1]["account.operations"][-1][field] = value
    with pytest.raises(OutcomeInvalid):
        _attribute(case, inputs)


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_event_id", 999),
        ("account", 9),
        ("currency", 1),
        ("economic_at", 39),
        ("available_at", 41),
        ("bucket", "Reserved"),
        ("after_count", 102010),
    ],
)
def test_funding_available_cash_journal_must_match_whole_root(field, value):
    case = _case()
    inputs = _inputs(case)
    case[1]["account.cash_postings"][-1][field] = value
    with pytest.raises(OutcomeInvalid):
        _attribute(case, inputs)


def test_nonzero_payment_without_funding_cash_is_invalid_not_zero():
    case = _case()
    inputs = _inputs(case)
    case[1]["account.operations"].pop()
    case[1]["account.cash_postings"].pop()
    _refresh(case[0], case[1])
    with pytest.raises(OutcomeInvalid):
        _attribute(case, inputs)


def test_nonzero_cash_root_without_its_cash_posting_is_invalid():
    case = _case()
    inputs = _inputs(case)
    case[1]["account.cash_postings"].pop()
    with pytest.raises(OutcomeInvalid):
        _attribute(case, inputs)


def test_duplicate_funding_cash_root_is_invalid_even_if_reindexed():
    case = _case()
    inputs = _inputs(case)
    root = deepcopy(case[1]["account.operations"][-1])
    root.update(row=3, root_row=3)
    case[1]["account.operations"].append(root)
    _refresh(case[0], case[1])
    with pytest.raises(OutcomeInvalid):
        _attribute(case, inputs)


def test_corrected_payment_cannot_hide_unreconciled_original_funding_cash():
    case = _case()
    case[1]["carry.funding_payments"][0].update(amount=0, revision=1)
    with pytest.raises(OutcomeInvalid):
        _attribute(case)


def test_funding_event_fees_require_separate_unavailable_cost_authority():
    case = _case()
    case[1]["account.fees"].append(
        dict(
            operation_row=2,
            ordinal=0,
            currency=0,
            count=1,
            source_id=888,
        )
    )
    with pytest.raises(OutcomeUnavailable):
        _attribute(case)


@pytest.mark.parametrize("channel", ["Income", "Settlement"])
def test_other_cash_channels_are_unavailable_never_converted_to_funding(channel):
    case = _case()
    case[1]["account.operations"][-1]["channel"] = channel
    with pytest.raises(OutcomeUnavailable):
        _attribute(case)


def test_account_correction_root_is_not_native_funding_payment_revision_authority():
    case = _case()
    operation = _root(case[1], 301, 60, kind="Correction", target=1, replacement_row=0)
    assert operation["kind"] == "Correction"
    _refresh(case[0], case[1])
    with pytest.raises(OutcomeUnavailable):
        _attribute(case)


def test_nonflat_opening_history_is_unavailable_not_a_new_lifetime():
    case = _case()
    case[1]["account.opening_positions"] = [
        dict(
            row=0,
            account=0,
            instrument=0,
            lots=2,
            average_entry=100.0,
            realized_native_count=0,
        )
    ]
    with pytest.raises(OutcomeUnavailable):
        _attribute(case)


def test_historical_retrograde_fill_membership_is_not_guessed():
    case = _case(transitions=CASES["A04"])
    fills, projection, chronology = _inputs(case)
    changed = (fills[0], replace(fills[1], economic_at=9), fills[2])
    with pytest.raises(OutcomeUnavailable):
        _attribute(case, (changed, projection, chronology))


def test_chronology_horizon_must_equal_page_observation_horizon():
    case = _case()
    fills, projection, chronology = _inputs(case)
    changed = replace(chronology, closing_ns=101)
    with pytest.raises(OutcomeInvalid):
        _attribute(case, (fills, projection, changed))


def test_payment_cannot_precede_its_entitlement_boundary():
    metadata, rows, trace = _case()
    earlier = _trace(201, 14, 16, 2, 17)
    with pytest.raises(OutcomeInvalid):
        _attribute((metadata, rows, (trace[0], earlier)))


def test_entitlement_before_declared_opening_is_invalid():
    with pytest.raises(OutcomeInvalid):
        _attribute(_case(0, boundary=-1, lots=0))


@pytest.mark.parametrize(
    "slot,value",
    [
        (0, None),
        (0, {}),
        (1, []),
        (2, None),
        (2, {}),
        (3, None),
        (3, ()),
    ],
)
def test_public_attribution_requires_exact_typed_inputs(slot, value):
    case = _case()
    values = [_pages(case[0], case[1]), *_inputs(case)]
    values[slot] = value
    with pytest.raises(OutcomeInvalid):
        attribute_financial_funding(*values)


def test_all_retained_trace_rows_bind_identity_not_only_selected_funding_rows():
    case = _case()
    baseline = _attribute(case)
    observation = _trace(
        301, 50, 50, 0, requested=0, account=-1, currency=-1, disposition=1
    )
    expanded = (*case[:2], (*case[2], observation))
    result = _attribute(expanded)
    assert result.payments == baseline.payments
    assert result.episode_amounts == baseline.episode_amounts
    assert result.chronology_identity != baseline.chronology_identity
    assert result.identity != baseline.identity


@pytest.mark.parametrize(
    "transport", [copy, deepcopy, lambda value: pickle.loads(pickle.dumps(value))]
)
def test_frozen_facts_survive_copy_deepcopy_and_pickle(transport):
    case = _case()
    for value in (_inputs(case)[2], _attribute(case)):
        restored = transport(value)
        assert type(restored) is type(value)
        assert restored == value and restored.identity == value.identity
        assert restored.to_metadata() == value.to_metadata()
        restored.validate()
        with pytest.raises((FrozenInstanceError, AttributeError)):
            restored.identity = "changed"


def test_rows_and_metadata_are_detached_from_immutable_facts():
    case = _case()
    chronology = _inputs(case)[2]
    original = chronology.to_metadata()
    chronology.rows()[0]["eligible_lots"] = 9000
    metadata = chronology.to_metadata()
    metadata["identity"] = "changed"
    assert chronology.rows()[0]["eligible_lots"] == 2
    assert chronology.to_metadata() == original
    result = _attribute(case)
    original = result.to_metadata()
    metadata = result.to_metadata()
    metadata["payments"] = ()
    metadata["episode_amounts"] = ()
    assert result.to_metadata() == original
    assert result.episode_amounts == ((LONG, 17),)
    assert type(result.episode_amounts) is tuple and type(result.payments) is tuple
    assert all(
        type(row) is tuple for row in (*result.episode_amounts, *result.payments)
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("identity", "0" * 64),
        ("flat", _trace(101, 15, 15, 2)),
        ("visited", True),
        ("closing_ns", 99),
    ],
)
def test_chronology_tamper_is_rejected_at_validation_and_transport(field, value):
    chronology = _inputs(_case())[2]
    object.__setattr__(chronology, field, value)
    error = OutcomeUnavailable if field == "flat" else OutcomeInvalid
    with pytest.raises(error):
        chronology.validate()
    with pytest.raises(error):
        chronology.rows()
    with pytest.raises(error):
        pickle.dumps(chronology)


@pytest.mark.parametrize(
    "field,value",
    [
        ("identity", "0" * 64),
        ("episode_amounts", ((LONG, 18),)),
        ("payments", ((201, 101, LONG, 18, 0),)),
        ("pages_identity", "f" * 64),
    ],
)
def test_attribution_tamper_is_rejected_at_validation_metadata_and_transport(
    field, value
):
    result = _attribute(_case())
    object.__setattr__(result, field, value)
    for operation in (
        result.validate,
        result.to_metadata,
        lambda: pickle.dumps(result),
    ):
        with pytest.raises(OutcomeInvalid):
            operation()


def test_transport_restore_cannot_reseal_a_forged_identity():
    case = _case()
    for value in (_inputs(case)[2], _attribute(case)):
        restore, arguments = value.__reduce__()
        changed = (*arguments[:-1], "0" * 64)
        with pytest.raises(OutcomeInvalid):
            restore(*changed)


def test_tampered_inputs_cannot_be_rebound_as_a_fresh_attribution():
    case = _case()
    pages = _pages(case[0], case[1])
    fills, projection, chronology = _inputs(case)
    object.__setattr__(pages, "identity", "0" * 64)
    with pytest.raises(OutcomeInvalid):
        attribute_financial_funding(pages, fills, projection, chronology)
    pages = _pages(case[0], case[1])
    object.__setattr__(chronology, "identity", "0" * 64)
    with pytest.raises(OutcomeInvalid):
        attribute_financial_funding(pages, fills, projection, chronology)


def test_aggregate_funding_counts_are_unbounded_exact_ints_not_float_or_i64_sums():
    result = _attribute(_case())
    large = replace(
        result,
        episode_amounts=((LONG, 2 * I64_MAX),),
        payments=((201, 101, LONG, I64_MAX, 0), (202, 102, LONG, I64_MAX, 0)),
    )
    assert large.funding_count == 18446744073709551614
    assert large.episode_amounts == ((LONG, 18446744073709551614),)
    assert type(large.funding_count) is int
    large.validate()


@pytest.mark.parametrize(
    "payments,amounts",
    [
        (((201, 101, None, 17, 0),), ((LONG, 0),)),
        (((201, 101, LONG, 17, True),), ((LONG, 17),)),
        (((201, 101, LONG, True, 0),), ((LONG, 1),)),
        (((201, 101, LONG, I64_MAX + 1, 0),), ((LONG, I64_MAX + 1),)),
        (((201, 101, LONG, 17, 0), (201, 102, LONG, 17, 0)), ((LONG, 34),)),
        (((201, 101, LONG, 17, 0), (202, 101, LONG, 17, 0)), ((LONG, 34),)),
        (((201, 101, "foreign", 17, 0),), ((LONG, 17),)),
        (((201, 101, LONG, 17, 0),), ((LONG, 17.0),)),
    ],
)
def test_result_rejects_invalid_membership_scalar_types_and_aggregate_mismatches(
    payments,
    amounts,
):
    with pytest.raises(OutcomeInvalid):
        replace(_attribute(_case()), payments=payments, episode_amounts=amounts)


@pytest.mark.parametrize(
    "owner,method",
    [
        (FinancialAuditPagesV1, "validate"),
        (FinancialAuditPagesV1, "rows"),
        (FinancialCarryChronologyV1, "rows"),
    ],
)
def test_unknown_source_errors_propagate_without_zero_or_partial_success(
    monkeypatch, owner, method
):
    case = _case()
    inputs = _inputs(case)
    pages = _pages(case[0], case[1])
    failure = RuntimeError("independent source read failure")

    def fail(*args, **kwargs):
        raise failure

    with monkeypatch.context() as scoped:
        scoped.setattr(owner, method, fail)
        with pytest.raises(RuntimeError) as caught:
            attribute_financial_funding(pages, *inputs)
    assert caught.value is failure


def test_cash_cannot_be_newer_than_its_final_native_payment_vintage():
    case = _case()
    case[1]["account.operations"][-1]["revision"] = 1
    with pytest.raises(OutcomeInvalid, match="vintage disagree"):
        _attribute(case)


def test_later_cash_cannot_replace_an_omitted_original_nonzero_payment():
    metadata, rows, trace = _case()
    rows["account.operations"][-1]["correlation_id"] = 301
    with pytest.raises(OutcomeInvalid, match="original funding payment lacks"):
        _attribute((metadata, rows, (*trace, _trace(301, 40, 40, 2, 17))))


def test_two_funding_cash_roots_cannot_claim_the_same_carry_event():
    metadata, rows, trace = _case()
    _funding_cash(metadata, rows, 201, 1, 40)
    with pytest.raises(OutcomeInvalid, match="cash event is duplicated"):
        _attribute((metadata, rows, trace))
