"""Synthetic canonical pages only, never native execution or a request replay."""

from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, fields, replace
from fractions import Fraction
import json
import pickle
import sys

import pytest

from quantbt.core.financial_outcome_pages import FinancialAuditPagesV1
from quantbt.core.financial_outcome_projection import (
    FinancialRecordedProjectionV1,
    project_recorded_financial_pages,
)
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable


ACCOUNT = (
    "account.operations",
    "account.fees",
    "account.resources",
    "account.plan_accounts",
    "account.plan_currencies",
    "account.plan_instruments",
    "account.opening_balances",
    "account.terminal_balances",
    "account.opening_positions",
    "account.terminal_positions",
    "account.opening_reservations",
    "account.terminal_reservations",
    "account.opening_reservation_resources",
    "account.terminal_reservation_resources",
    "account.opening_transfer_claims",
    "account.terminal_transfer_claims",
    "account.cash_postings",
    "account.position_postings",
    "account.capital_flows",
    "account.discrepancies",
)
CARRY = (
    "carry.frontier",
    "carry.borrow",
    "carry.entitlements",
    "carry.funding_payments",
    "carry.claims",
    "carry.redemptions",
    "carry.withdrawals",
    "carry.estimates",
    "carry.share_ratios",
    "carry.products",
    "carry.products.managed",
    "carry.products.profiles",
    "carry.products.fixings",
    "carry.products.claims",
    "carry.products.closed",
    "carry.products.halted",
    "carry.products.trade_basis",
    "carry.products.position_changed_at",
    "carry.products.risk",
    "carry.products.risk_factors",
    "carry.products.risk_scenarios",
    "carry.execution",
    "carry.execution_links",
    "package.headers",
    "package.nodes",
    "package.orders",
    "package.events",
    "package.received_reports",
    "package.received_account_reports",
)
HIGH = (1 << 64) - 1
CASES = {
    "A02": ((0, 0, 2, 0, 0, (3,)), (0, 2, 0, 0, 2000, (5,))),
    "A03": ((0, 0, 3, 0, 0, (3,)), (0, 3, 2, 0, 1200, (2,))),
    "A04": (
        (0, 0, 2, 0, 0, (2,)),
        (0, 2, -1, 0, 2000, (3,)),
        (0, -1, 0, 2000, 2500, (1,)),
    ),
}


def _encode(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")


def _pages(metadata, rows):
    metadata = deepcopy(metadata)
    metadata["sections"] = {name: len(value) for name, value in rows.items()}
    return FinancialAuditPagesV1(
        metadata_json=_encode(metadata),
        section_rows=tuple(
            (name, tuple(_encode(row) for row in value)) for name, value in rows.items()
        ),
    )


def _raw(
    transitions=None,
    *,
    account=0,
    instruments=(0,),
    opening=100_000,
    opening_positions=(),
    identities=None,
):
    if transitions is None:
        transitions = CASES["A02"]
    rows = {name: [] for name in ACCOUNT}
    rows["account.plan_accounts"] = [
        dict(row=0, account=account, maximum_operations=32)
    ]
    rows["account.plan_currencies"] = [
        dict(row=0, currency=0, quantum="0.01", rounding="HalfEven", principal_limit=0)
    ]
    rows["account.plan_instruments"] = [
        dict(
            row=index,
            instrument=instrument,
            settlement=0,
            quantity_quantum="1",
            multiplier="1",
            product="Linear",
            price_domain="Positive",
        )
        for index, instrument in enumerate(instruments)
    ]
    states = {}
    for index, (instrument, lots, realized) in enumerate(opening_positions):
        rows["account.opening_positions"].append(
            dict(
                row=index,
                account=account,
                instrument=instrument,
                lots=lots,
                average_entry=0.0,
                realized_native_count=realized,
            )
        )
        states[instrument] = lots, realized
    cash = opening
    for index, (
        instrument,
        before,
        after,
        realized_before,
        realized_after,
        fees,
    ) in enumerate(transitions):
        identity = index + 1 if identities is None else identities[index]
        clock = (10, 20, 25)[index] if index < 3 else 25 + index
        origin = dict(
            operation_id=identity,
            source_event_id=HIGH - index,
            economic_at=clock,
            available_at=clock,
            account=account,
        )
        rows["account.operations"].append(
            dict(
                row=index,
                root_row=index,
                parent_row=None,
                **origin,
                causation_id=None,
                correlation_id=0,
                definition_revision=0,
                revision=0,
                reservation_use_id=None,
                kind="PositionFill",
                instrument=instrument,
                lots=after - before,
                price="100",
            )
        )
        rows["account.position_postings"].append(
            dict(
                row=index,
                **origin,
                instrument=instrument,
                before_lots=before,
                after_lots=after,
                before_realized_native_count=realized_before,
                after_realized_native_count=realized_after,
                before_average_entry=100.0 if before else 0.0,
                after_average_entry=100.0 if after else 0.0,
            )
        )
        for ordinal, fee in enumerate(fees):
            rows["account.fees"].append(
                dict(
                    operation_row=index,
                    ordinal=ordinal,
                    currency=0,
                    count=fee,
                    source_id=HIGH - ordinal,
                )
            )
        # Separate actual realized and fee journal entries, as in A02/A03/A04.
        for delta in (realized_after - realized_before, *(-fee for fee in fees)):
            if delta:
                rows["account.cash_postings"].append(
                    dict(
                        row=len(rows["account.cash_postings"]),
                        **origin,
                        definition_revision=0,
                        currency=0,
                        bucket="Available",
                        before_count=cash,
                        after_count=cash + delta,
                    )
                )
                cash += delta
        states[instrument] = after, realized_after
    for index, (instrument, (lots, realized)) in enumerate(sorted(states.items())):
        rows["account.terminal_positions"].append(
            dict(
                row=index,
                account=account,
                instrument=instrument,
                lots=lots,
                average_entry=100.0 if lots else 0.0,
                realized_native_count=realized,
            )
        )
    for side, available in (("opening", opening), ("terminal", cash)):
        rows[f"account.{side}_balances"] = [
            dict(
                row=0,
                account=account,
                currency=0,
                available=available,
                reserved=0,
                locked=0,
                principal=0,
                interest=0,
                receivable=0,
                payable=0,
            )
        ]
    operations = rows["account.operations"]
    metadata = dict(
        schema="quantbt.financial-audit.v1",
        schema_version=1,
        capture_status="COMPLETE",
        financial_status="COMPLETE",
        scope="retained_committed_facts_only_not_action_completion",
        declared_opening_at=0,
        requested_as_of=100,
        profile_revision=7,
        page_limits=dict(page_rows=64, maximum_page_cells=4096),
        groups=dict(
            account=dict(status="COMPLETE", reason=None),
            carry_package=dict(status="NOT_APPLICABLE", reason=None),
        ),
        sections={},
        account_owner=HIGH,
        account_generation=len(operations),
        last_committed_operation=operations[-1]["operation_id"] if operations else None,
        last_available_at=operations[-1]["available_at"] if operations else None,
        original_nonzero_fill_count=len(operations),
    )
    return metadata, rows


def _project(metadata, rows, *, reporting_currency=0):
    return project_recorded_financial_pages(
        _pages(metadata, rows), reporting_currency=reporting_currency
    )


@pytest.mark.parametrize(
    "case,gross,fee,net,lots,closed",
    [
        ("A02", 2000, 8, 1992, 0, 1),
        ("A03", 1200, 5, 1195, 2, 0),
        ("A04", 2500, 6, 2494, 0, 2),
    ],
)
def test_literal_actual_count_controls(case, gross, fee, net, lots, closed):
    metadata, rows = _raw(CASES[case])
    metadata["requested_as_of"] = 30
    result = _project(metadata, rows)
    projection = result.projection
    assert projection.gross_count == gross
    assert projection.fee_count == Fraction(fee)
    assert projection.net_count == Fraction(net)
    assert projection.fill_count == len(CASES[case])
    assert projection.terminal_positions == ((0, 0, lots, gross),)
    assert sum(row.closed_at_ns is not None for row in projection.episodes) == closed
    assert result.opening_available_count == 100_000
    assert result.terminal_available_count == 100_000 + net
    if case == "A04":
        assert tuple(row.fee_count for row in projection.episodes) == (
            Fraction(4),
            Fraction(2),
        )
        assert tuple(row.gross_count for row in projection.episodes) == (2000, 500)


@pytest.mark.parametrize("instruments", [(), (0,), (7, 81)])
def test_zero_actual_population_is_valid_without_inventing_trades(instruments):
    result = _project(*_raw((), instruments=instruments))
    assert result.projection.fill_count == 0
    assert result.projection.episodes == ()
    assert result.projection.terminal_positions == ()
    assert result.projection.net_count == 0
    assert result.terminal_available_count == result.opening_available_count
    assert tuple(row[0] for row in result.instruments) == instruments


def test_untouched_flat_historical_position_remains_actual_even_without_fills():
    baseline = (1 << 63) - 1
    result = _project(*_raw((), opening_positions=((0, 0, baseline),)))
    assert result.projection.terminal_positions == ((0, 0, 0, baseline),)
    assert result.projection.gross_count == 0
    assert result.projection.episodes == ()


def test_nonzero_historical_realized_baseline_is_not_new_gross():
    baseline = (1 << 53) + 5
    result = _project(
        *_raw(
            (
                (0, 0, 2, baseline, baseline, (3,)),
                (0, 2, 0, baseline, baseline + 2000, (5,)),
            ),
            opening_positions=((0, 0, baseline),),
        )
    )
    assert result.projection.gross_count == 2000
    assert result.projection.net_count == 1992
    assert result.projection.terminal_positions == ((0, 0, 0, baseline + 2000),)


def test_actual_account_instrument_and_large_operation_ids_are_not_roster_indices():
    account, instrument = (1 << 32) - 1, (1 << 32) - 2
    result = _project(
        *_raw(
            ((instrument, 0, 1, 0, 0, ()), (instrument, 1, 0, 0, 7, ())),
            account=account,
            instruments=(instrument,),
            identities=(HIGH, HIGH - 1),
        )
    )
    assert result.account == account
    assert result.instruments[0][0] == instrument
    assert (
        result.projection.episodes[0].trade_id
        == f"financial:{account}:{instrument}:{HIGH}"
    )
    assert result.projection.episodes[0].closing_operation_id == HIGH - 1


def test_multiple_interleaved_instruments_preserve_actual_episode_identity():
    result = _project(
        *_raw(
            (
                (13, 0, 2, 0, 0, (2,)),
                (7, 0, -3, 0, 0, (-1,)),
                (13, 2, 0, 0, 40, (3,)),
                (7, -3, -1, 0, -10, (1,)),
            ),
            account=42,
            instruments=(13, 7),
        )
    )
    assert tuple(row[0] for row in result.instruments) == (13, 7)
    assert result.projection.terminal_positions == ((42, 7, -1, -10), (42, 13, 0, 40))
    assert result.projection.gross_count == 30
    assert result.projection.fee_count == 5
    assert result.projection.net_count == 25
    assert len(result.projection.episodes) == 2
    assert sum(row.closed_at_ns is None for row in result.projection.episodes) == 1


@pytest.mark.parametrize("fees,expected", [((0,), 0), ((3, -3), 0), ((-3, -2), 5)])
def test_breakeven_zero_fees_and_multiple_signed_rebates(fees, expected):
    result = _project(*_raw(((0, 0, 1, 0, 0, fees), (0, 1, 0, 0, 0, ()))))
    assert result.projection.gross_count == 0
    assert result.projection.net_count == expected
    assert result.projection.episodes[0].closed_at_ns == 20


@pytest.mark.parametrize("fee", [-7, 1, 7])
def test_reversal_allocates_signed_fee_rationally_once(fee):
    result = _project(*_raw(((0, 0, 2, 0, 0, ()), (0, 2, -1, 0, 11, (fee,)))))
    closed, opened = result.projection.episodes
    assert closed.fee_count == Fraction(2 * fee, 3)
    assert opened.fee_count == Fraction(fee, 3)
    assert closed.close_transition == "REVERSAL"
    assert opened.closed_at_ns is None
    assert opened.remaining_lots == -1
    assert result.projection.net_count == 11 - fee


def test_adverse_diagnostics_and_negative_terminal_cash_are_not_discarded():
    metadata, rows = _raw(((0, 0, 2, 0, 0, ()), (0, 2, 0, 0, -2500, (3,))), opening=100)
    rows["account.discrepancies"] = [
        dict(row=0, kind="CurrencyShortfall", account=0, currency=0),
        dict(row=1, kind="BorrowLimit", account=0, currency=0),
        dict(row=2, kind="ReservationOverrun", reservation_id=HIGH),
        dict(
            row=3,
            kind="UnfundedRemainder",
            reservation_id=HIGH,
            currency=0,
            required=7,
            funded=0,
        ),
    ]
    pages = _pages(metadata, rows)
    identity, retained = pages.identity, pages.section_rows
    result = project_recorded_financial_pages(pages, reporting_currency=0)
    assert result.terminal_available_count == -2403
    assert result.projection.net_count == -2503
    assert result.projection.episodes[0].gross_count == -2500
    assert pages.rows("account.discrepancies") == tuple(rows["account.discrepancies"])
    assert (pages.identity, pages.section_rows) == (identity, retained)


def test_prices_and_average_entries_do_not_define_recorded_gross():
    metadata, rows = _raw(CASES["A04"])
    expected = _project(metadata, rows)
    for operation in rows["account.operations"]:
        operation["price"] = "9007199254740993.0000000000000001"
    for posting in rows["account.position_postings"]:
        posting["before_average_entry"] = -17.25
        posting["after_average_entry"] = 314159.25
    for side in ("opening", "terminal"):
        for position in rows[f"account.{side}_positions"]:
            position["average_entry"] = -999.25
    assert _project(metadata, rows) == expected


def test_native_unit_strings_and_capitalized_tags_are_preserved_exactly():
    metadata, rows = _raw()
    quantum = "0.0000000000000000000000000000000000000000000001"
    quantity, multiplier = "0.0100", "9007199254740993.1250"
    rows["account.plan_currencies"][0].update(quantum=quantum, rounding="TowardZero")
    rows["account.plan_instruments"][0].update(
        quantity_quantum=quantity, multiplier=multiplier, price_domain="Signed"
    )
    result = _project(metadata, rows)
    assert result.quantum == quantum
    assert result.rounding == "TowardZero"
    assert result.instruments == ((0, 0, quantity, multiplier, "Linear", "Signed"),)
    assert result.projection.gross_count == 2000


@pytest.mark.parametrize(
    "rounding", ["Exact", "Floor", "Ceiling", "TowardZero", "HalfEven"]
)
def test_all_actual_native_rounding_tags_remain_units_not_recomputed_policy(rounding):
    metadata, rows = _raw()
    rows["account.plan_currencies"][0]["rounding"] = rounding
    assert _project(metadata, rows).rounding == rounding


@pytest.mark.parametrize("value", [None, {}, (), object()])
def test_only_exact_typed_pages_are_admitted(value):
    with pytest.raises(OutcomeInvalid):
        project_recorded_financial_pages(value, reporting_currency=0)


def test_pages_validate_runs_before_reporting_currency_or_profile_checks(monkeypatch):
    pages = _pages(*_raw())

    def reject(self):
        raise OutcomeInvalid("raw validation first")

    monkeypatch.setattr(FinancialAuditPagesV1, "validate", reject)
    with pytest.raises(OutcomeInvalid, match="raw validation first"):
        project_recorded_financial_pages(pages, reporting_currency=None)


def test_low_level_page_tampering_is_not_accepted_as_matching_authority():
    pages = _pages(*_raw())
    object.__setattr__(pages, "identity", "0" * 64)
    with pytest.raises(OutcomeInvalid):
        project_recorded_financial_pages(pages, reporting_currency=0)


@pytest.mark.parametrize("status", ["INCOMPLETE", "UNPRICEABLE"])
def test_financial_noncomplete_status_is_unavailable_not_a_successful_ledger(status):
    metadata, rows = _raw()
    metadata["financial_status"] = status
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


def test_partial_raw_capture_is_unavailable_before_normalization():
    metadata, rows = _raw()
    metadata["capture_status"] = "PARTIAL"
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "field,value",
    [
        ("original_nonzero_fill_count", 1),
        ("account_generation", 1),
        ("last_committed_operation", 1),
        ("last_committed_operation", None),
        ("last_available_at", 19),
        ("last_available_at", None),
    ],
)
def test_actual_header_counters_and_last_committed_identity_must_match(field, value):
    metadata, rows = _raw()
    metadata[field] = value
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


def test_unknown_original_fill_counter_is_unavailable_even_for_zero_population():
    metadata, rows = _raw((), instruments=())
    metadata["original_nonzero_fill_count"] = None
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "section,index,changes",
    [
        ("account.operations", 0, dict(root_row=1)),
        ("account.operations", 0, dict(lots=3)),
        ("account.operations", 0, dict(lots=0)),
        ("account.operations", 0, dict(account=1)),
        ("account.operations", 0, dict(instrument=7)),
        ("account.operations", 1, dict(operation_id=1)),
        ("account.operations", 1, dict(source_event_id=HIGH)),
        ("account.position_postings", 0, dict(operation_id=17)),
        ("account.position_postings", 0, dict(source_event_id=17)),
        ("account.position_postings", 0, dict(account=1)),
        ("account.position_postings", 0, dict(instrument=1)),
        ("account.position_postings", 0, dict(economic_at=9)),
        ("account.position_postings", 0, dict(available_at=11)),
        ("account.position_postings", 0, dict(before_lots=1)),
        ("account.position_postings", 1, dict(before_realized_native_count=1)),
        ("account.position_postings", 1, dict(after_realized_native_count=2001)),
        ("account.terminal_positions", 0, dict(lots=1)),
        ("account.terminal_positions", 0, dict(realized_native_count=1999)),
        ("account.terminal_positions", 0, dict(account=1)),
        ("account.terminal_positions", 0, dict(instrument=1)),
        ("account.cash_postings", 0, dict(operation_id=17)),
        ("account.cash_postings", 0, dict(source_event_id=17)),
        ("account.cash_postings", 0, dict(economic_at=9)),
        ("account.cash_postings", 0, dict(available_at=11)),
        ("account.cash_postings", 0, dict(definition_revision=1)),
        ("account.cash_postings", 0, dict(account=1)),
        ("account.cash_postings", 0, dict(currency=1)),
        ("account.cash_postings", 0, dict(before_count=100001)),
        ("account.cash_postings", 0, dict(after_count=100000)),
        ("account.terminal_balances", 0, dict(available=101991)),
        ("account.opening_balances", 0, dict(currency=1)),
        ("account.plan_accounts", 0, dict(maximum_operations=1)),
        ("account.plan_currencies", 0, dict(currency=1)),
    ],
)
def test_actual_join_and_state_contradictions_are_invalid(section, index, changes):
    metadata, rows = _raw()
    rows[section][index].update(changes)
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "section",
    [
        "account.position_postings",
        "account.terminal_positions",
        "account.opening_balances",
        "account.terminal_balances",
        "account.cash_postings",
    ],
)
def test_missing_actual_population_is_not_silently_dropped(section):
    metadata, rows = _raw()
    rows[section] = []
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


def test_extra_position_without_declared_instrument_is_invalid_even_with_no_fills():
    metadata, rows = _raw((), instruments=(), opening_positions=((0, 0, 0),))
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "section",
    [
        "account.opening_positions",
        "account.terminal_positions",
        "account.plan_instruments",
        "account.opening_balances",
        "account.terminal_balances",
    ],
)
def test_duplicate_actual_state_rows_are_invalid(section):
    metadata, rows = _raw(opening_positions=((0, 0, 0),))
    rows[section].append({**rows[section][0], "row": 1})
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "mutation",
    ["missing", "duplicate", "ordinal_gap", "unknown_op", "source_duplicate"],
)
def test_fees_must_join_once_without_missing_double_or_unknown_rows(mutation):
    metadata, rows = _raw()
    fees = rows["account.fees"]
    if mutation == "missing":
        fees.pop()
    elif mutation == "duplicate":
        fees.append(deepcopy(fees[-1]))
    elif mutation == "ordinal_gap":
        fees[0]["ordinal"] = 1
    elif mutation == "unknown_op":
        fees[-1]["operation_row"] = 2
    else:
        fees.insert(1, {**fees[0], "ordinal": 1})
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize("fee", [0, 5, -5])
def test_foreign_fee_is_explicitly_unavailable_never_filtered_even_if_zero(fee):
    metadata, rows = _raw()
    rows["account.fees"][0].update(currency=1, count=fee)
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


def test_global_net_cash_cannot_hide_wrong_per_operation_fee_assignment():
    metadata, rows = _raw()
    rows["account.fees"][0]["count"] = 4
    rows["account.fees"][1]["count"] = 4
    with pytest.raises(OutcomeInvalid, match="per-operation"):
        _project(metadata, rows)


def test_cash_rows_cannot_revisit_an_earlier_operation_with_equal_clocks():
    metadata, rows = _raw()
    for section in (
        "account.operations",
        "account.position_postings",
        "account.cash_postings",
    ):
        for row in rows[section]:
            row.update(economic_at=10, available_at=10)
    metadata["last_available_at"] = 10
    cash = rows["account.cash_postings"]
    cash[0], cash[1] = cash[1], cash[0]
    last = 100_000
    for index, row in enumerate(cash):
        delta = row["after_count"] - row["before_count"]
        row.update(row=index, before_count=last, after_count=last + delta)
        last += delta
    with pytest.raises(OutcomeInvalid, match="order/continuity"):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "opening,closing,economic,available",
    [
        (11, 100, 10, 10),
        (0, 19, 20, 20),
        (0, 100, 21, 20),
    ],
)
def test_actual_clocks_must_be_inside_the_recorded_horizon(
    opening, closing, economic, available
):
    metadata, rows = _raw()
    metadata.update(declared_opening_at=opening, requested_as_of=closing)
    index = 0 if opening == 11 else 1
    identity = rows["account.operations"][index]["operation_id"]
    for section in (
        "account.operations",
        "account.position_postings",
        "account.cash_postings",
    ):
        for row in rows[section]:
            if row["operation_id"] == identity:
                row.update(economic_at=economic, available_at=available)
    if index == 1:
        metadata["last_available_at"] = available
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


def test_retrograde_economic_history_remains_unavailable_without_restatement():
    metadata, rows = _raw()
    for section in (
        "account.operations",
        "account.position_postings",
        "account.cash_postings",
    ):
        for row in rows[section]:
            if row["operation_id"] == 2:
                row["economic_at"] = 9
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "section,key,value",
    [
        ("account.operations", "lots", True),
        ("account.operations", "operation_id", 1.0),
        ("account.operations", "price", 100.0),
        ("account.position_postings", "before_realized_native_count", 0.0),
        ("account.position_postings", "before_average_entry", 0),
        ("account.cash_postings", "before_count", "100000"),
        ("account.fees", "count", False),
        ("account.fees", "source_id", 1.0),
        ("account.plan_currencies", "rounding", "half_even"),
        ("account.plan_instruments", "product", "linear"),
    ],
)
def test_lossy_or_wrong_actual_cell_types_are_invalid(section, key, value):
    metadata, rows = _raw()
    rows[section][0][key] = value
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize("value", [None, False, 0.0, "0", -1, 1 << 16])
def test_reporting_currency_requires_exact_native_index(value):
    with pytest.raises(OutcomeInvalid):
        _project(*_raw(), reporting_currency=value)


def test_different_reporting_currency_cannot_infer_conversion():
    with pytest.raises(OutcomeUnavailable):
        _project(*_raw(), reporting_currency=1)


@pytest.mark.parametrize(
    "section", ["account.plan_accounts", "account.plan_currencies"]
)
def test_multiple_declared_accounts_or_currencies_are_unavailable(section):
    metadata, rows = _raw()
    key = "account" if section.endswith("accounts") else "currency"
    rows[section].append({**rows[section][0], "row": 1, key: 1})
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


@pytest.mark.parametrize("product", ["Premium", "Inverse"])
def test_other_actual_products_are_unavailable_not_repriced(product):
    metadata, rows = _raw()
    rows["account.plan_instruments"][0]["product"] = product
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


def test_other_actual_settlement_currency_is_unavailable():
    metadata, rows = _raw()
    rows["account.plan_instruments"][0]["settlement"] = 1
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


@pytest.mark.parametrize("side", ["opening", "terminal"])
@pytest.mark.parametrize(
    "bucket", ["reserved", "locked", "principal", "interest", "receivable", "payable"]
)
def test_all_other_actual_balance_buckets_need_broader_authority(side, bucket):
    metadata, rows = _raw()
    rows[f"account.{side}_balances"][0][bucket] = 1
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "bucket", ["Reserved", "Locked", "Principal", "Interest", "Receivable", "Payable"]
)
def test_nonavailable_journal_rows_are_not_treated_as_available_cash(bucket):
    metadata, rows = _raw()
    rows["account.cash_postings"][0]["bucket"] = bucket
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


def test_nonflat_carry_in_is_unavailable_not_synthetic_opening_trade():
    with pytest.raises(OutcomeUnavailable):
        _project(*_raw((), opening_positions=((0, 2, 77),)))


@pytest.mark.parametrize(
    "kind,payload",
    [
        ("Fee", dict(account=0)),
        ("Borrow", dict(account=0, currency=0, count=1)),
        ("SettledCashflow", dict(account=0, channel="Funding", currency=0, count=1)),
        ("Capital", {"from": None, "to": 0, "currency": 0, "count": 1}),
        ("Correction", dict(target=1, replacement_row=1)),
        (
            "PositionSettlement",
            dict(
                account=0,
                instrument=0,
                price="100",
                close=True,
                pending=False,
                payout_currency=0,
                payout_count=1,
            ),
        ),
    ],
)
def test_other_committed_operation_profiles_are_explicitly_unavailable(kind, payload):
    metadata, rows = _raw()
    operation = rows["account.operations"][0]
    for name in ("account", "instrument", "price", "lots"):
        operation.pop(name)
    operation.update(kind=kind, **payload)
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


@pytest.mark.parametrize("changes", [dict(parent_row=0), dict(reservation_use_id=1)])
def test_correction_children_or_reserved_fills_need_broader_authority(changes):
    metadata, rows = _raw()
    rows["account.operations"][0].update(changes)
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "section,row",
    [
        (
            "account.resources",
            dict(
                operation_row=0,
                ordinal=0,
                role="required_remainder",
                currency=0,
                count=1,
            ),
        ),
        (
            "account.capital_flows",
            {
                "row": 0,
                "operation_id": 1,
                "economic_at": 10,
                "from": None,
                "to": 0,
                "currency": 0,
                "count": 1,
            },
        ),
        (
            "account.opening_reservations",
            dict(
                row=0,
                reservation_key=1,
                reservation_id=1,
                account=0,
                parent_id=0,
                package_id=0,
                remaining_count=0,
            ),
        ),
        (
            "account.terminal_reservations",
            dict(
                row=0,
                reservation_key=1,
                reservation_id=1,
                account=0,
                parent_id=0,
                package_id=0,
                remaining_count=0,
            ),
        ),
        (
            "account.opening_reservation_resources",
            dict(
                row=0,
                reservation_key=1,
                reservation_id=1,
                ordinal=0,
                currency=0,
                count=1,
            ),
        ),
        (
            "account.terminal_reservation_resources",
            dict(
                row=0,
                reservation_key=1,
                reservation_id=1,
                ordinal=0,
                currency=0,
                count=1,
            ),
        ),
        (
            "account.opening_transfer_claims",
            {
                "row": 0,
                "claim_key": 1,
                "claim_id": 1,
                "from": 0,
                "to": 1,
                "currency": 0,
                "count": 1,
            },
        ),
        (
            "account.terminal_transfer_claims",
            {
                "row": 0,
                "claim_key": 1,
                "claim_id": 1,
                "from": 0,
                "to": 1,
                "currency": 0,
                "count": 1,
            },
        ),
    ],
)
def test_other_cost_or_obligation_sections_are_not_silently_filtered(section, row):
    metadata, rows = _raw()
    rows[section] = [row]
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


def test_actual_carry_lifecycle_presence_is_unavailable_even_without_payments():
    metadata, rows = _raw()
    rows.update({name: [] for name in CARRY})
    metadata["groups"]["carry_package"] = dict(status="COMPLETE", reason=None)
    metadata.update(
        carry_account_owner=metadata["account_owner"],
        carry_account_generation=metadata["account_generation"],
    )
    rows["carry.frontier"] = [
        dict(
            account_owner=metadata["account_owner"],
            account_generation=2,
            last_committed_operation=2,
            last_available_at=20,
            observed_at=100,
            frontier=None,
            pending_events=0,
            dispatched_events=0,
            retained_source_rows=0,
            clock_frontier_at=None,
            clock_frontier_microstep=None,
            exchange_frontier_at=None,
            exchange_frontier_microstep=None,
            native_frontier_at=None,
            native_frontier_microstep=None,
            client_frontier_at=None,
            client_frontier_microstep=None,
            dispatch_economic_at=None,
            dispatch_available_at=None,
            dispatch_received_at_metadata=None,
        )
    ]
    rows["carry.products"] = [
        dict(risk_present=False, risk_event_id=None, risk_event_at=None)
    ]
    rows["carry.execution"] = [dict(configured=False, owner=None, generation=None)]
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "section,key",
    [
        ("account.plan_currencies", "quantum"),
        ("account.plan_instruments", "quantity_quantum"),
        ("account.plan_instruments", "multiplier"),
    ],
)
@pytest.mark.parametrize("value", ["0", "-1", "0.000", "-0.00"])
def test_actual_native_unit_scalars_must_be_positive_exact_decimals(
    section, key, value
):
    metadata, rows = _raw()
    rows[section][0][key] = value
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


def test_decimal_parser_limits_are_typed_invalid_not_generic_valueerror():
    limit = sys.get_int_max_str_digits()
    if not limit:
        pytest.skip("interpreter decimal conversion limit is disabled")
    metadata, rows = _raw()
    rows["account.plan_currencies"][0]["quantum"] = "1" * (limit + 1)
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


def test_recorded_projection_is_exact_frozen_keyword_only_and_slotted():
    result = _project(*_raw())
    assert tuple(item.name for item in fields(result)) == (
        "account",
        "currency",
        "quantum",
        "rounding",
        "instruments",
        "opening_available_count",
        "terminal_available_count",
        "projection",
    )
    assert all(item.kw_only for item in fields(result))
    assert not hasattr(result, "__dict__")
    with pytest.raises(FrozenInstanceError):
        result.account = 7
    with pytest.raises(TypeError):
        FinancialRecordedProjectionV1(
            *[getattr(result, item.name) for item in fields(result)]
        )


@pytest.mark.parametrize(
    "clone", [copy, deepcopy, lambda value: pickle.loads(pickle.dumps(value))]
)
def test_copy_and_pickle_preserve_exact_immutable_projection(clone):
    original = _project(*_raw(CASES["A04"]))
    result = clone(original)
    assert result == original
    result.validate()
    assert type(result.projection.fee_count) is Fraction
    assert type(result.instruments) is tuple


@pytest.mark.parametrize(
    "changes",
    [
        dict(account=True),
        dict(account=1 << 32),
        dict(currency=0.0),
        dict(currency=1),
        dict(quantum=0.01),
        dict(quantum="1/100"),
        dict(quantum="1e-2"),
        dict(rounding="half_even"),
        dict(instruments=[]),
        dict(instruments=((0, 0, "1", "1", "linear", "Positive"),)),
        dict(instruments=((0, 0, "1", "1", "Linear", "positive"),)),
        dict(instruments=((1, 0, "1", "1", "Linear", "Positive"),)),
        dict(opening_available_count=100000.0),
        dict(terminal_available_count=101991),
        dict(projection=None),
    ],
)
def test_recorded_dataclass_rejects_invalid_replacements(changes):
    with pytest.raises(OutcomeInvalid):
        replace(_project(*_raw()), **changes)


@pytest.mark.parametrize("path", ["recorded", "episode", "projection"])
def test_validation_and_pickle_revalidate_low_level_tampering(path):
    result = _project(*_raw())
    if path == "recorded":
        object.__setattr__(result, "opening_available_count", True)
    elif path == "episode":
        object.__setattr__(result.projection.episodes[0], "gross_count", 2000.0)
    else:
        object.__setattr__(result.projection, "fill_count", True)
    with pytest.raises(OutcomeInvalid):
        result.validate()
    with pytest.raises(OutcomeInvalid):
        pickle.dumps(result)


def test_pickle_restore_runs_constructor_validation():
    result = _project(*_raw())
    restore, arguments = result.__reduce__()
    values = dict(arguments[0], terminal_available_count=1)
    with pytest.raises(OutcomeInvalid):
        restore(values)
