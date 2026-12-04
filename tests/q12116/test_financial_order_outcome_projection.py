"""Status: NOT_RUN. Authored synthetic facts, never native/account execution.

Amounts are literal source facts; fixture construction neither matches prices
nor creates an execution witness. Parent owns test execution and integration.
"""

from copy import deepcopy
from fractions import Fraction

import pytest

from quantbt.core.financial_order_outcome_projection import (
    project_order_financial_pages,
)
from quantbt.core.financial_outcome_projection import (
    FinancialRecordedProjectionV1,
    project_recorded_financial_pages,
)
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable

from .test_financial_outcome_projection import CASES, CARRY, HIGH, _pages, _raw


def _order_raw(transitions=None, **kwargs):
    metadata, rows = _raw(transitions, **kwargs)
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
            retained_source_rows=len(rows["account.operations"]),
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
    rows["carry.execution"] = [
        dict(
            configured=True,
            owner=metadata["account_owner"],
            generation=37,
        )
    ]
    rows["carry.execution_links"] = [
        dict(
            order_id=9000 + index,
            report_id=HIGH - index,
            operation_id=row["operation_id"],
            source_id=row["operation_id"],
        )
        for index, row in enumerate(rows["account.operations"])
    ]
    return metadata, rows


def _project(metadata, rows, *, reporting_currency=0):
    return project_order_financial_pages(
        _pages(metadata, rows),
        reporting_currency=reporting_currency,
    )


def _bookkeeping(identity, at, kind, token=700):
    return dict(
        operation_id=identity,
        source_event_id=8000 + identity,
        economic_at=at,
        available_at=at,
        row=0,
        root_row=0,
        parent_row=None,
        causation_id=None,
        correlation_id=111,
        definition_revision=0,
        revision=0,
        reservation_use_id=None,
        kind=kind,
        reservation_id=token,
        **(dict(account=0, parent_id=123, package_id=0) if kind == "Reserve" else {}),
    )


def _cash_row(operation, bucket, before, after):
    return dict(
        row=0,
        account=0,
        currency=0,
        bucket=bucket,
        before_count=before,
        after_count=after,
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
    )


def _index(metadata, rows):
    for index, row in enumerate(rows["account.operations"]):
        row.update(row=index, root_row=index)
    for index, row in enumerate(rows["account.cash_postings"]):
        row["row"] = index
    last = rows["account.operations"][-1]
    metadata.update(
        last_committed_operation=last["operation_id"],
        last_available_at=last["available_at"],
    )
    rows["carry.frontier"][0].update(
        last_committed_operation=last["operation_id"],
        last_available_at=last["available_at"],
    )


def _reserved_raw():
    metadata, rows = _order_raw(CASES["A02"])
    first, second = rows["account.operations"]
    first["reservation_use_id"] = second["reservation_use_id"] = 700
    reserve, release = _bookkeeping(800, 1, "Reserve"), _bookkeeping(801, 30, "Release")
    rows["account.operations"] = [reserve, first, second, release]
    for row in rows["account.fees"]:
        row["operation_row"] += 1
    rows["account.resources"] = [
        dict(
            operation_row=0, ordinal=0, role="reserve_remaining", currency=0, count=10
        ),
        dict(
            operation_row=1, ordinal=0, role="required_remainder", currency=0, count=7
        ),
        dict(
            operation_row=2, ordinal=0, role="required_remainder", currency=0, count=2
        ),
    ]
    rows["account.cash_postings"] = [
        _cash_row(reserve, "Available", 100000, 99990),
        _cash_row(reserve, "Reserved", 0, 10),
        _cash_row(first, "Reserved", 10, 7),
        _cash_row(second, "Available", 99990, 101990),
        _cash_row(second, "Reserved", 7, 2),
        _cash_row(release, "Reserved", 2, 0),
        _cash_row(release, "Available", 101990, 101992),
    ]
    _index(metadata, rows)
    return metadata, rows


def _released_raw():
    metadata, rows = _order_raw(CASES["A02"])
    first, second = rows["account.operations"]
    reserve = _bookkeeping(800, 1, "Reserve")
    release, noop = _bookkeeping(801, 10, "Release"), _bookkeeping(802, 30, "Release")
    rows["account.operations"] = [reserve, release, first, second, noop]
    for row in rows["account.fees"]:
        row["operation_row"] += 2
    rows["account.resources"] = [
        dict(
            operation_row=0,
            ordinal=0,
            role="reserve_remaining",
            currency=0,
            count=10,
        )
    ]
    rows["account.cash_postings"] = [
        _cash_row(reserve, "Available", 100000, 99990),
        _cash_row(reserve, "Reserved", 0, 10),
        _cash_row(release, "Reserved", 10, 0),
        _cash_row(release, "Available", 99990, 100000),
        *rows["account.cash_postings"],
    ]
    _index(metadata, rows)
    return metadata, rows


@pytest.mark.parametrize(
    "transitions,gross,fee,net,closed",
    [
        (CASES["A02"], 2000, 8, 1992, 1),
        (CASES["A03"], 1200, 5, 1195, 0),
        (CASES["A04"], 2500, 6, 2494, 2),
        (((0, 0, 1, 0, 0, (2,)), (0, 1, 0, 0, -20, (3,))), -20, 5, -25, 1),
        (((0, 0, 1, 0, 0, (-2,)), (0, 1, 0, 0, 0, (-3,))), 0, -5, 5, 1),
    ],
)
def test_literal_outcomes_reuse_exact_episode_projection(
    transitions, gross, fee, net, closed
):
    result = _project(*_order_raw(transitions))
    assert type(result) is FinancialRecordedProjectionV1
    assert result.projection.gross_count == gross
    assert result.projection.fee_count == fee
    assert result.projection.net_count == net
    assert (
        sum(row.closed_at_ns is not None for row in result.projection.episodes)
        == closed
    )
    assert result.terminal_available_count - result.opening_available_count == net


def test_partial_reduction_and_reversal_keep_episode_semantics():
    partial = _project(*_order_raw(CASES["A03"])).projection.episodes[0]
    assert partial.remaining_lots == 2 and partial.closed_at_ns is None
    reversed_result = _project(
        *_order_raw(
            (
                (0, 0, 2, 0, 0, ()),
                (0, 2, -1, 0, 11, (1,)),
            )
        )
    )
    closed, opened = reversed_result.projection.episodes
    assert closed.close_transition == "REVERSAL"
    assert (closed.fee_count, opened.fee_count) == (Fraction(2, 3), Fraction(1, 3))
    assert opened.remaining_lots == -1 and opened.closed_at_ns is None


def test_interleaved_instruments_use_posting_identity_not_roster_index():
    result = _project(
        *_order_raw(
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
    assert result.projection.terminal_positions == ((42, 7, -1, -10), (42, 13, 0, 40))
    assert result.projection.net_count == 25


@pytest.mark.parametrize("factory", [_reserved_raw, _released_raw])
def test_reserve_release_and_resource_postings_are_not_costs(factory):
    result = _project(*factory())
    assert result.projection.fill_count == 2
    assert result.projection.gross_count == 2000
    assert result.projection.fee_count == 8
    assert result.projection.net_count == 1992


@pytest.mark.parametrize("generation", [1, 2, 3, 5])
def test_account_and_execution_generations_are_not_derived_from_operation_count(
    generation,
):
    metadata, rows = _released_raw()
    metadata["account_generation"] = metadata["carry_account_generation"] = generation
    rows["carry.frontier"][0]["account_generation"] = generation
    assert rows["carry.execution"][0]["generation"] == 37
    assert _project(metadata, rows).projection.net_count == 1992


@pytest.mark.parametrize("generation", [0, 6, HIGH])
def test_batch_generation_must_still_fit_complete_native_history(generation):
    metadata, rows = _released_raw()
    metadata["account_generation"] = metadata["carry_account_generation"] = generation
    rows["carry.frontier"][0]["account_generation"] = generation
    with pytest.raises(OutcomeInvalid, match="batch generation"):
        _project(metadata, rows)


def test_zero_posting_unknown_release_does_not_invent_resource_obligation():
    metadata, rows = _released_raw()
    rows["account.operations"][-1]["reservation_id"] = HIGH
    assert _project(metadata, rows).projection.net_count == 1992


def test_zero_posting_release_before_later_reserve_is_not_admission_replay():
    metadata, rows = _released_raw()
    rows["account.operations"].insert(0, _bookkeeping(799, 0, "Release"))
    rows["account.resources"][0]["operation_row"] += 1
    for row in rows["account.fees"]:
        row["operation_row"] += 1
    _index(metadata, rows)
    assert _project(metadata, rows).projection.net_count == 1992


@pytest.mark.parametrize("count", [None, 0, 1, 3])
def test_original_fill_count_not_bookkeeping_population(count):
    metadata, rows = _reserved_raw()
    metadata["original_nonzero_fill_count"] = count
    with pytest.raises(OutcomeUnavailable if count is None else OutcomeInvalid):
        _project(metadata, rows)


def test_nonfinancial_null_links_and_raw_u64_roots_remain_unchanged():
    metadata, rows = _released_raw()
    rows["carry.execution_links"].append(
        dict(
            order_id=HIGH,
            report_id=HIGH,
            operation_id=None,
            source_id=None,
        )
    )
    rows["carry.frontier"][0]["retained_source_rows"] += 1
    pages = _pages(metadata, rows)
    before = pages.metadata_json, pages.section_rows, pages.identity
    result = project_order_financial_pages(pages, reporting_currency=0)
    assert result.projection.fill_count == 2
    assert (pages.metadata_json, pages.section_rows, pages.identity) == before
    assert pages.rows("carry.execution_links") == tuple(rows["carry.execution_links"])
    assert (
        rows["carry.execution_links"][0]["source_id"]
        != rows["account.operations"][2]["source_event_id"]
    )


@pytest.mark.parametrize(
    "change,error",
    [
        (lambda links: links[0].update(source_id=HIGH), OutcomeInvalid),
        (lambda links: links[0].update(operation_id=999), OutcomeInvalid),
        (lambda links: links[0].update(source_id=None), OutcomeUnavailable),
        (
            lambda links: links[0].update(operation_id=None, source_id=None),
            OutcomeUnavailable,
        ),
        (lambda links: links.append(deepcopy(links[0])), OutcomeInvalid),
        (lambda links: links[1].update(operation_id=1, source_id=1), OutcomeInvalid),
    ],
)
def test_link_roots_nullable_values_and_unique_membership(change, error):
    metadata, rows = _order_raw()
    change(rows["carry.execution_links"])
    rows["carry.frontier"][0]["retained_source_rows"] = len(
        rows["carry.execution_links"]
    )
    with pytest.raises(error):
        _project(metadata, rows)


def test_bookkeeping_operation_is_not_a_financial_fill_link():
    metadata, rows = _reserved_raw()
    rows["carry.execution_links"][0].update(operation_id=800, source_id=800)
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "change",
    [
        lambda rows: rows["account.position_postings"].pop(),
        lambda rows: rows["account.position_postings"][1].update(operation_id=1),
        lambda rows: rows["account.position_postings"][0].update(source_event_id=1),
        lambda rows: rows["account.position_postings"][0].update(available_at=11),
        lambda rows: rows["account.position_postings"][0].update(after_lots=5),
        lambda rows: rows["account.position_postings"].reverse(),
        lambda rows: rows["account.fees"][0].update(operation_row=0),
        lambda rows: rows["account.fees"][0].update(ordinal=1),
    ],
)
def test_operation_position_and_fee_join_contradictions(change):
    metadata, rows = _reserved_raw()
    change(rows)
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "change",
    [
        lambda rows: rows["account.cash_postings"][2].update(before_count=9),
        lambda rows: rows["account.cash_postings"][2].update(after_count=8),
        lambda rows: rows["account.cash_postings"][0].update(source_event_id=1),
        lambda rows: rows["account.cash_postings"][0].update(account=1),
        lambda rows: rows["account.cash_postings"][0].update(currency=1),
        lambda rows: rows["account.cash_postings"][0].update(definition_revision=1),
        lambda rows: rows["account.cash_postings"].reverse(),
        lambda rows: rows["account.terminal_balances"][0].update(available=101993),
    ],
)
def test_cash_bucket_journal_contradictions(change):
    metadata, rows = _reserved_raw()
    change(rows)
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


def test_per_operation_conservation_cannot_be_replaced_by_global_net():
    metadata, rows = _order_raw()
    # Total and continuity remain unchanged, but one unit moves to another fill.
    rows["account.cash_postings"][0]["after_count"] += 1
    rows["account.cash_postings"][1]["before_count"] += 1
    with pytest.raises(OutcomeInvalid, match="per-operation"):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "change",
    [
        lambda rows: rows["account.resources"][0].update(operation_row=99),
        lambda rows: rows["account.resources"][0].update(ordinal=1),
        lambda rows: rows["account.resources"][0].update(role="required_remainder"),
        lambda rows: rows["account.resources"][0].update(count=11),
        lambda rows: rows["account.resources"][0].update(count=0),
        lambda rows: rows["account.resources"].insert(
            1,
            dict(
                operation_row=0,
                ordinal=1,
                role="reserve_remaining",
                currency=0,
                count=1,
            ),
        ),
    ],
)
def test_resource_join_contradictions_are_invalid(change):
    metadata, rows = _reserved_raw()
    change(rows)
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "change",
    [
        lambda rows: rows["account.operations"][1].update(reservation_use_id=999),
        lambda rows: rows["account.resources"][1].update(count=6),
    ],
)
def test_unqualified_reservation_consumption_is_unavailable(change):
    metadata, rows = _reserved_raw()
    change(rows)
    with pytest.raises(OutcomeUnavailable, match="reservation"):
        _project(metadata, rows)


def _endpoint(token=700, count=0):
    return dict(
        row=0,
        reservation_key=token,
        reservation_id=token,
        account=0,
        parent_id=123,
        package_id=0,
        remaining_count=count,
    )


def test_empty_terminal_reservation_entry_is_not_an_invented_cost():
    metadata, rows = _reserved_raw()
    rows["account.terminal_reservations"] = [_endpoint()]
    assert _project(metadata, rows).projection.net_count == 1992


def test_zero_terminal_resource_is_discharged_and_joined():
    metadata, rows = _reserved_raw()
    rows["account.terminal_reservations"] = [_endpoint(count=1)]
    rows["account.terminal_reservation_resources"] = [
        dict(
            row=0,
            reservation_key=700,
            reservation_id=700,
            ordinal=0,
            currency=0,
            count=0,
        )
    ]
    assert _project(metadata, rows).projection.net_count == 1992


@pytest.mark.parametrize(
    "change",
    [
        lambda rows: rows["account.terminal_reservations"][0].update(remaining_count=1),
        lambda rows: rows["account.terminal_reservations"][0].update(account=1),
        lambda rows: rows["account.terminal_reservations"][0].update(
            reservation_id=999
        ),
    ],
)
def test_terminal_reservation_identity_and_resource_coverage_are_exact(change):
    metadata, rows = _reserved_raw()
    rows["account.terminal_reservations"] = [_endpoint()]
    change(rows)
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize("side", ["opening", "terminal"])
def test_orphan_endpoint_resources_are_invalid(side):
    metadata, rows = _reserved_raw()
    rows[f"account.{side}_reservation_resources"] = [
        dict(
            row=0,
            reservation_key=700,
            reservation_id=700,
            ordinal=0,
            currency=0,
            count=0,
        )
    ]
    with pytest.raises(OutcomeInvalid, match="endpoint resource"):
        _project(metadata, rows)


@pytest.mark.parametrize("side", ["opening", "terminal"])
def test_remaining_endpoint_obligations_are_unavailable(side):
    metadata, rows = _reserved_raw()
    rows[f"account.{side}_reservations"] = [_endpoint(count=1)]
    rows[f"account.{side}_reservation_resources"] = [
        dict(
            row=0,
            reservation_key=700,
            reservation_id=700,
            ordinal=0,
            currency=0,
            count=1,
        )
    ]
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


def test_carry_in_is_unavailable_not_a_new_opening_episode():
    metadata, rows = _order_raw(opening_positions=((0, 2, 10),))
    with pytest.raises(OutcomeUnavailable, match="carry-in"):
        _project(metadata, rows)


def test_initial_risk_diagnostics_are_retained_without_charging_costs():
    metadata, rows = _order_raw()
    rows["carry.products"][0].update(risk_present=True)
    rows["carry.products.risk"] = [dict(base_nav=1000.0)]
    rows["carry.products.risk_factors"] = [
        dict(
            ordinal=0,
            factor_id=HIGH,
            unit=0,
            delta=2.0,
            gamma=None,
            status=0,
        )
    ]
    rows["carry.products.risk_scenarios"] = [
        dict(ordinal=0, scenario_id=HIGH, nav=700.0)
    ]
    rows["carry.frontier"][0]["retained_source_rows"] += 3
    pages = _pages(metadata, rows)
    before = pages.section_rows, pages.identity
    assert (
        project_order_financial_pages(pages, reporting_currency=0).projection.net_count
        == 1992
    )
    assert (pages.section_rows, pages.identity) == before


@pytest.mark.parametrize(
    "change",
    [
        lambda rows: rows["carry.products"][0].update(risk_event_id=1),
        lambda rows: rows["carry.products"][0].update(
            risk_event_id=1, risk_event_at=101
        ),
        lambda rows: rows["carry.products.risk_scenarios"][0].update(ordinal=1),
    ],
)
def test_risk_diagnostic_contradictions_are_not_silent_cost_filtering(change):
    metadata, rows = _order_raw()
    rows["carry.products"][0]["risk_present"] = True
    rows["carry.products.risk"] = [dict(base_nav=None)]
    rows["carry.products.risk_scenarios"] = [dict(ordinal=0, scenario_id=1, nav=None)]
    rows["carry.frontier"][0]["retained_source_rows"] += 2
    change(rows)
    with pytest.raises(OutcomeInvalid):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "section,row",
    [
        (
            "carry.borrow",
            dict(
                account=0,
                currency=0,
                rate="0",
                law="PerPeriod",
                period_ns=1,
                free_count=0,
                capacity=0,
                grace_until=0,
                available_at=0,
                maximum_age_ns=100,
                minimum_accrual_count=0,
                accrued_through=0,
                recalled=False,
            ),
        ),
        (
            "carry.entitlements",
            dict(
                entitlement_id=1,
                account=0,
                instrument=0,
                lots=0,
                requested_lots=0,
                reference="100",
                paid=True,
            ),
        ),
        (
            "carry.funding_payments",
            dict(payment_id=1, entitlement=1, amount=0, revision=0),
        ),
        ("carry.claims", dict(claim_id=1, account=0, currency=0, remaining=0)),
        ("carry.products.managed", dict(instrument=0)),
        (
            "carry.products.fixings",
            dict(
                fixing_id=1,
                instrument=0,
                value="100",
                final_fixing=True,
                economic_at=1,
                available_at=1,
            ),
        ),
        (
            "account.capital_flows",
            dict(
                row=0,
                operation_id=1,
                economic_at=1,
                **{"from": None, "to": 0},
                currency=0,
                count=1,
            ),
        ),
    ],
)
def test_monetary_carry_product_and_flow_profiles_stay_unavailable(section, row):
    metadata, rows = _order_raw()
    rows[section] = [row]
    with pytest.raises(OutcomeUnavailable):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "kind,payload",
    [
        ("Fee", dict(account=0)),
        ("SettledCashflow", dict(account=0, channel="Funding", currency=0, count=1)),
        ("Borrow", dict(account=0, currency=0, count=1)),
        ("Correction", dict(target=2, replacement_row=0)),
    ],
)
def test_other_operation_roots_remain_explicitly_unavailable(kind, payload):
    metadata, rows = _order_raw()
    original = rows["account.operations"][0]
    for name in ("account", "instrument", "lots", "price"):
        original.pop(name)
    original.update(kind=kind, **payload)
    with pytest.raises(OutcomeUnavailable, match="original"):
        _project(metadata, rows)


def test_package_membership_is_not_action_completion_or_an_admitted_profile():
    metadata, rows = _order_raw()
    rows["package.orders"] = [dict(package_row=0, node_id=1, ordinal=0, id=9000)]
    with pytest.raises(OutcomeUnavailable, match="packages"):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "section", ["account.plan_accounts", "account.plan_currencies"]
)
def test_multiple_accounts_or_currencies_require_broader_authority(section):
    metadata, rows = _order_raw()
    extra = deepcopy(rows[section][0])
    extra["row"] = 1
    extra["account" if section.endswith("accounts") else "currency"] = 1
    rows[section].append(extra)
    with pytest.raises(OutcomeUnavailable, match="one physical account"):
        _project(metadata, rows)


def test_foreign_reporting_currency_requires_conversion_authority():
    with pytest.raises(OutcomeUnavailable, match="reporting currency"):
        _project(*_order_raw(), reporting_currency=1)


def test_unconfigured_order_execution_is_unavailable():
    metadata, rows = _order_raw()
    rows["carry.execution"][0].update(configured=False, owner=None, generation=None)
    with pytest.raises(OutcomeUnavailable, match="configured"):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "change,error",
    [
        (lambda m, r: r["carry.execution"][0].update(owner=1), OutcomeInvalid),
        (
            lambda m, r: r["carry.frontier"][0].update(account_generation=999),
            OutcomeInvalid,
        ),
        (lambda m, r: r["carry.frontier"][0].update(frontier=101), OutcomeInvalid),
        (lambda m, r: r["carry.frontier"][0].update(frontier=None), OutcomeInvalid),
        (
            lambda m, r: r["carry.frontier"][0].update(native_frontier_microstep=None),
            OutcomeInvalid,
        ),
        (
            lambda m, r: r["carry.frontier"][0].update(retained_source_rows=999),
            OutcomeInvalid,
        ),
        (lambda m, r: m.update(last_available_at=21), OutcomeInvalid),
        (lambda m, r: m.update(financial_status="INCOMPLETE"), OutcomeUnavailable),
        (
            lambda m, r: r["account.plan_accounts"][0].update(maximum_operations=1),
            OutcomeInvalid,
        ),
        (
            lambda m, r: r["account.plan_instruments"][0].update(product="Inverse"),
            OutcomeUnavailable,
        ),
        (lambda m, r: r["account.fees"][0].update(currency=1), OutcomeUnavailable),
        (
            lambda m, r: r["account.terminal_balances"][0].update(reserved=1),
            OutcomeUnavailable,
        ),
    ],
)
def test_profile_and_context_constraints(change, error):
    metadata, rows = _order_raw()
    change(metadata, rows)
    with pytest.raises(error):
        _project(metadata, rows)


@pytest.mark.parametrize("received", [20, 999])
def test_valid_or_future_receipt_metadata_is_not_current_client_knowledge(received):
    metadata, rows = _order_raw()
    rows["carry.frontier"][0].update(
        dispatch_economic_at=20,
        dispatch_available_at=20,
        dispatch_received_at_metadata=received,
    )
    pages = _pages(metadata, rows)
    frontier = pages.rows("carry.frontier")[0]
    assert (
        project_order_financial_pages(pages, reporting_currency=0).projection.net_count
        == 1992
    )
    assert pages.rows("carry.frontier")[0] == frontier
    assert frontier["client_frontier_at"] == 100


def test_receipt_before_availability_contradicts_native_admission():
    metadata, rows = _order_raw()
    rows["carry.frontier"][0].update(
        dispatch_economic_at=20,
        dispatch_available_at=20,
        dispatch_received_at_metadata=5,
    )
    with pytest.raises(OutcomeInvalid, match="dispatch clocks"):
        _project(metadata, rows)


def test_stale_all_frontiers_cannot_certify_committed_financial_fills():
    metadata, rows = _order_raw()
    frontier = rows["carry.frontier"][0]
    frontier["frontier"] = 0
    for name in ("clock", "exchange", "native", "client"):
        frontier[name + "_frontier_at"] = 0
    with pytest.raises(OutcomeInvalid, match="committed availability"):
        _project(metadata, rows)


@pytest.mark.parametrize(
    "change",
    [
        dict(frontier=19),
        dict(clock_frontier_at=19),
        dict(client_frontier_microstep=1),
        dict(clock_frontier_microstep=1),
        dict(clock_frontier_at=None, clock_frontier_microstep=None),
    ],
)
def test_cross_frontier_time_and_microstep_contradictions_are_invalid(change):
    metadata, rows = _order_raw()
    rows["carry.frontier"][0].update(change)
    with pytest.raises(OutcomeInvalid, match="frontier"):
        _project(metadata, rows)


def test_client_may_lag_committed_fill_and_future_receipt_metadata():
    metadata, rows = _order_raw()
    rows["carry.frontier"][0].update(
        client_frontier_at=0,
        dispatch_economic_at=20,
        dispatch_available_at=20,
        dispatch_received_at_metadata=999,
    )
    assert _project(metadata, rows).projection.net_count == 1992


def test_no_fills_do_not_invent_outcomes_or_action_completion():
    result = _project(*_order_raw(()))
    assert result.projection.episodes == () and result.projection.fill_count == 0


def test_prices_and_basis_are_not_projection_inputs():
    metadata, rows = _reserved_raw()
    expected = _project(metadata, rows)
    for row in rows["account.operations"]:
        if row["kind"] == "PositionFill":
            row["price"] = "9999999999999.125"
    for row in rows["account.position_postings"]:
        row.update(before_average_entry=-4.0, after_average_entry=321.0)
    assert _project(metadata, rows) == expected


def test_static_projection_remains_unchanged_and_uses_same_episode_results():
    metadata, rows = _raw(CASES["A04"])
    static = project_recorded_financial_pages(
        _pages(metadata, rows), reporting_currency=0
    )
    order = _project(*_order_raw(CASES["A04"]))
    assert static == order
    with pytest.raises(OutcomeUnavailable):
        project_recorded_financial_pages(_pages(*_order_raw()), reporting_currency=0)
