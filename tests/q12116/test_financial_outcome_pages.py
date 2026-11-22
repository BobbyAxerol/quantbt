"""Synthetic cold page getters only; no native owner or financial execution."""

from copy import deepcopy
from dataclasses import FrozenInstanceError, fields
import json
import math
import pickle

import pytest

from quantbt.core.financial_outcome_pages import (
    FinancialAuditPagesV1,
    collect_financial_audit_pages,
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
LOW = -(1 << 63)


def encode(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")


def operation(kind="PositionFill", **values):
    return dict(
        row=0,
        root_row=0,
        parent_row=None,
        operation_id=HIGH,
        source_event_id=HIGH - 1,
        causation_id=None,
        correlation_id=HIGH - 2,
        economic_at=-10,
        available_at=20,
        definition_revision=HIGH,
        revision=0,
        reservation_use_id=None,
        kind=kind,
        **values,
    )


def fixture(*, carry=False, populated=False, page_rows=64, cells=4096):
    rows = {name: [] for name in ACCOUNT + (CARRY if carry else ())}
    if populated:
        rows.update(
            {
                "account.operations": [
                    operation(
                        account=0, instrument=0, lots=LOW, price="-9007199254740993.125"
                    )
                ],
                "account.fees": [
                    dict(
                        operation_row=0, ordinal=0, currency=0, count=-7, source_id=HIGH
                    )
                ],
                "account.resources": [
                    dict(
                        operation_row=0,
                        ordinal=0,
                        role="required_remainder",
                        currency=0,
                        count=LOW,
                    )
                ],
                "account.plan_accounts": [
                    dict(row=0, account=0, maximum_operations=HIGH)
                ],
                "account.plan_currencies": [
                    dict(
                        row=0,
                        currency=0,
                        quantum="0.0000000000000000000000000001",
                        rounding="HalfEven",
                        principal_limit=LOW,
                    )
                ],
                "account.plan_instruments": [
                    dict(
                        row=0,
                        instrument=0,
                        settlement=0,
                        quantity_quantum="0.001",
                        multiplier="9007199254740993.125",
                        product="Linear",
                        price_domain="Signed",
                    )
                ],
                "account.cash_postings": [
                    dict(
                        row=0,
                        operation_id=HIGH,
                        source_event_id=HIGH - 1,
                        economic_at=-10,
                        available_at=20,
                        definition_revision=HIGH,
                        account=0,
                        currency=0,
                        bucket="Available",
                        before_count=LOW,
                        after_count=LOW + 7,
                    )
                ],
                "account.position_postings": [
                    dict(
                        row=0,
                        operation_id=HIGH,
                        source_event_id=HIGH - 1,
                        economic_at=-10,
                        available_at=20,
                        account=0,
                        instrument=0,
                        before_lots=LOW,
                        before_average_entry=-0.0,
                        before_realized_native_count=LOW,
                        after_lots=LOW + 1,
                        after_average_entry=float.fromhex("0x1.0000000000001p-900"),
                        after_realized_native_count=LOW + 7,
                    )
                ],
                "account.capital_flows": [
                    dict(
                        row=0,
                        operation_id=HIGH,
                        economic_at=-10,
                        **{"from": None, "to": 0},
                        currency=0,
                        count=LOW,
                    )
                ],
                "account.discrepancies": [
                    dict(
                        row=0,
                        kind="UnfundedRemainder",
                        reservation_id=HIGH,
                        currency=0,
                        required=LOW,
                        funded=-1,
                    )
                ],
            }
        )
        for side in ("opening", "terminal"):
            rows.update(
                {
                    f"account.{side}_balances": [
                        dict(
                            row=0,
                            account=0,
                            currency=0,
                            available=LOW,
                            reserved=0,
                            locked=-1,
                            principal=7,
                            interest=0,
                            receivable=3,
                            payable=0,
                        )
                    ],
                    f"account.{side}_positions": [
                        dict(
                            row=0,
                            account=0,
                            instrument=0,
                            lots=LOW,
                            average_entry=-0.0,
                            realized_native_count=LOW,
                        )
                    ],
                    f"account.{side}_reservations": [
                        dict(
                            row=0,
                            reservation_key=HIGH,
                            reservation_id=HIGH,
                            account=0,
                            parent_id=HIGH,
                            package_id=HIGH,
                            remaining_count=1,
                        )
                    ],
                    f"account.{side}_reservation_resources": [
                        dict(
                            row=0,
                            reservation_key=HIGH,
                            reservation_id=HIGH,
                            ordinal=0,
                            currency=0,
                            count=LOW,
                        )
                    ],
                    f"account.{side}_transfer_claims": [
                        dict(
                            row=0,
                            claim_key=HIGH,
                            claim_id=HIGH,
                            **{"from": 0, "to": 1},
                            currency=0,
                            count=LOW,
                        )
                    ],
                }
            )
    if carry:
        rows["carry.frontier"] = [
            dict(
                account_owner=HIGH,
                account_generation=HIGH - 1,
                last_committed_operation=HIGH if populated else None,
                last_available_at=20 if populated else None,
                observed_at=100,
                frontier=20,
                pending_events=1,
                dispatched_events=2,
                retained_source_rows=0,
                clock_frontier_at=20,
                clock_frontier_microstep=1,
                exchange_frontier_at=None,
                exchange_frontier_microstep=None,
                native_frontier_at=20,
                native_frontier_microstep=0,
                client_frontier_at=None,
                client_frontier_microstep=None,
                dispatch_economic_at=-10,
                dispatch_available_at=20,
                dispatch_received_at_metadata=(1 << 63) - 1,
            )
        ]
        rows["carry.products"] = [
            dict(risk_present=populated, risk_event_id=None, risk_event_at=None)
        ]
        rows["carry.execution"] = [
            dict(
                configured=populated,
                owner=HIGH if populated else None,
                generation=HIGH - 1 if populated else None,
            )
        ]
        if populated:
            rows.update(
                {
                    "carry.borrow": [
                        dict(
                            account=0,
                            currency=0,
                            rate="-0.0100",
                            law="EffectiveApy",
                            period_ns=1,
                            free_count=0,
                            capacity=LOW,
                            grace_until=-1,
                            available_at=0,
                            maximum_age_ns=1,
                            minimum_accrual_count=0,
                            accrued_through=-10,
                            recalled=True,
                        )
                    ],
                    "carry.entitlements": [
                        dict(
                            entitlement_id=HIGH,
                            account=0,
                            instrument=0,
                            lots=LOW,
                            requested_lots=LOW + 1,
                            reference="9007199254740993.125",
                            paid=False,
                        )
                    ],
                    "carry.funding_payments": [
                        dict(payment_id=HIGH, entitlement=HIGH, amount=LOW, revision=1)
                    ],
                    "carry.claims": [
                        dict(claim_id=HIGH, account=0, currency=0, remaining=LOW)
                    ],
                    "carry.redemptions": [
                        dict(
                            request_id=HIGH,
                            account=0,
                            asset=0,
                            output=1,
                            ratio="1.000",
                            expires_at=100,
                            minimum=1,
                            requested=2,
                            locked=3,
                            pending=4,
                            paid=5,
                            capacity_remaining=LOW,
                            canceled=False,
                        )
                    ],
                    "carry.withdrawals": [dict(account=0, currency=0, enabled=True)],
                    "carry.estimates": [
                        dict(account=0, instrument=0, at=-10, rate="-0.01")
                    ],
                    "carry.share_ratios": [
                        dict(
                            asset=0, underlying=1, ratio="1.001", at=-10, revision=HIGH
                        )
                    ],
                    "carry.products.managed": [dict(instrument=0)],
                    "carry.products.profiles": [
                        dict(
                            key_instrument=0,
                            instrument=0,
                            kind="InverseFuturesPut",
                            quote=0,
                            settlement=0,
                            strike="-0.0001",
                            last_trade=-10,
                            fixing_start=0,
                            fixing_end=1,
                            expires_at=2,
                            earliest_payment=3,
                            allow_early_termination=True,
                        )
                    ],
                    "carry.products.fixings": [
                        dict(
                            fixing_id=HIGH,
                            instrument=0,
                            value="-0.0",
                            final_fixing=True,
                            economic_at=-10,
                            available_at=20,
                        )
                    ],
                    "carry.products.claims": [
                        dict(
                            claim_id=HIGH,
                            account=0,
                            instrument=0,
                            currency=0,
                            remaining=LOW,
                            amount=LOW,
                            earliest_payment=100,
                            revision=1,
                        )
                    ],
                    "carry.products.closed": [dict(account=0, instrument=0)],
                    "carry.products.halted": [dict(instrument=0)],
                    "carry.products.trade_basis": [
                        dict(account=0, instrument=0, value=-0.0)
                    ],
                    "carry.products.position_changed_at": [
                        dict(account=0, instrument=0, at=LOW)
                    ],
                    "carry.products.risk": [dict(base_nav=None)],
                    "carry.products.risk_factors": [
                        dict(
                            ordinal=0,
                            factor_id=HIGH,
                            unit=1,
                            delta=-0.0,
                            gamma=None,
                            status=1,
                        )
                    ],
                    "carry.products.risk_scenarios": [
                        dict(ordinal=0, scenario_id=HIGH, nav=0.1)
                    ],
                    "carry.execution_links": [
                        dict(
                            order_id=HIGH,
                            report_id=HIGH,
                            operation_id=None,
                            source_id=None,
                        )
                    ],
                    "package.headers": [
                        dict(
                            package_row=0,
                            package_id=HIGH,
                            profile_revision=HIGH,
                            account=0,
                            as_of=100,
                            actor_at=LOW,
                            physical_observed_at=None,
                            physical_valid_until=None,
                            stopped=True,
                            failed=True,
                            pending_atomic=True,
                            reason="LATE_RECEIPT",
                        )
                    ],
                    "package.nodes": [
                        dict(
                            package_row=0,
                            node_id=HIGH,
                            disposition="SUBMITTED",
                            reason=None,
                            last_at=None,
                            physical_disposition="APPLIED",
                            physical_at=LOW,
                        )
                    ],
                }
            )
            for section in CARRY[-4:]:
                rows[section] = [dict(package_row=0, node_id=HIGH, ordinal=0, id=HIGH)]
        rows["carry.frontier"][0]["retained_source_rows"] = sum(
            len(values)
            for name, values in rows.items()
            if name.startswith("carry.")
            and name not in ("carry.frontier", "carry.products", "carry.execution")
        )
    metadata = dict(
        schema="quantbt.financial-audit.v1",
        schema_version=1,
        capture_status="COMPLETE",
        financial_status="COMPLETE",
        scope="retained_committed_facts_only_not_action_completion",
        declared_opening_at=-100,
        requested_as_of=100,
        profile_revision=HIGH,
        page_limits=dict(page_rows=page_rows, maximum_page_cells=cells),
        groups=dict(
            account=dict(status="COMPLETE", reason=None),
            carry_package=dict(
                status="COMPLETE" if carry else "NOT_APPLICABLE", reason=None
            ),
        ),
        sections={name: len(values) for name, values in rows.items()},
        account_owner=HIGH,
        account_generation=HIGH - 1,
        last_committed_operation=HIGH if populated else None,
        last_available_at=20 if populated else None,
        original_nonzero_fill_count=1 if populated else 0,
    )
    if carry:
        metadata.update(carry_account_owner=HIGH, carry_account_generation=HIGH - 1)
    return metadata, rows


class Getter:
    def __init__(self, metadata, rows, change=None):
        self.metadata = deepcopy(metadata)
        self.data = rows
        self.change = change
        self.calls = []
        self.pages = []

    def __call__(self, section, start, limit, maximum_cells):
        self.calls.append((section, start, limit, maximum_cells))
        values = self.data[section]
        end = min(start + limit, len(values))
        page = dict(
            schema="quantbt.financial-audit-page.v1",
            schema_version=1,
            section=section,
            start=start,
            total_rows=len(values),
            next_start=end if end < len(values) else None,
            section_complete=end == len(values),
            rows=deepcopy(values[start:end]),
            account_owner=self.metadata["account_owner"],
            account_generation=self.metadata["account_generation"],
            observed_at=self.metadata["requested_as_of"],
        )
        if section.startswith("account."):
            page["root_operations"] = sum(
                row["parent_row"] is None for row in self.data["account.operations"]
            )
        else:
            page["source_rows"] = self.data["carry.frontier"][0][
                "retained_source_rows"
            ] + sum(len(v) for k, v in self.data.items() if k.startswith("package."))
        if self.change:
            self.change(page)
        self.pages.append(page)
        return page


def collect(metadata, getter, **budgets):
    return collect_financial_audit_pages(
        metadata,
        getter,
        **{
            "maximum_pages": 1000,
            "maximum_rows": 1000,
            "maximum_bytes": 1_000_000,
            **budgets,
        },
    )


@pytest.mark.parametrize("carry", [False, True])
@pytest.mark.parametrize("populated", [False, True])
def test_complete_ordered_roster_and_every_empty_section_read_once(carry, populated):
    metadata, rows = fixture(carry=carry, populated=populated)
    getter = Getter(metadata, rows)
    captured = collect(metadata, getter)
    assert tuple(s for s, _ in captured.section_rows) == ACCOUNT + (
        CARRY if carry else ()
    )
    assert [call[0] for call in getter.calls] == list(rows)
    assert captured.metadata() == metadata
    for section, expected in rows.items():
        assert captured.rows(section) == tuple(expected)
        assert sum(call[0] == section for call in getter.calls) == 1
    assert len(captured.identity) == 64
    assert captured.validate() is None


@pytest.mark.parametrize("status", ["INCOMPLETE", "UNPRICEABLE"])
def test_complete_raw_capture_is_not_financial_request_or_action_success(status):
    metadata, rows = fixture(carry=True, populated=True)
    metadata["financial_status"] = status
    captured = collect(metadata, Getter(metadata, rows))
    assert captured.metadata()["financial_status"] == status
    assert captured.to_metadata()["financial_status"] == status
    assert captured.rows("package.headers")[0]["failed"] is True
    assert set(captured.to_metadata()) == {
        "schema",
        "identity",
        "capture_status",
        "financial_status",
        "scope",
        "account_owner",
        "account_generation",
        "declared_opening_at",
        "requested_as_of",
        "profile_revision",
        "sections",
        "row_count",
        "retained_bytes",
    }


def test_lossless_large_ids_signed_counts_decimal_strings_and_float_bits():
    metadata, rows = fixture(carry=True, populated=True)
    captured = collect(metadata, Getter(metadata, rows))
    for section, expected in rows.items():
        for before, after in zip(expected, captured.rows(section), strict=True):
            assert before.keys() == after.keys()
            for name, value in before.items():
                assert type(after[name]) is type(value)
                if type(value) is float:
                    assert value.hex() == after[name].hex()
                else:
                    assert value == after[name]
    assert captured.rows("account.operations")[0]["operation_id"] == HIGH
    assert captured.rows("account.fees")[0]["count"] == -7
    assert captured.rows("account.operations")[0]["price"] == "-9007199254740993.125"
    assert (
        math.copysign(1, captured.rows("carry.products.trade_basis")[0]["value"]) == -1
    )


def test_immutable_detached_ownership_after_caller_getter_and_returned_view_mutations():
    metadata, rows = fixture(carry=True, populated=True)
    getter = Getter(metadata, rows)
    captured = collect(metadata, getter)
    original, identity = captured.metadata(), captured.identity
    expected = captured.rows("account.operations")
    metadata["sections"].clear()
    rows["account.operations"][0]["price"] = "0"
    for page in getter.pages:
        page["rows"].clear()
    captured.metadata()["groups"].clear()
    captured.rows("account.operations")[0]["operation_id"] = 0
    captured.to_metadata()["sections"].clear()
    assert captured.metadata() == original
    assert captured.rows("account.operations") == expected
    assert captured.identity == identity
    assert not hasattr(captured, "__dict__")
    assert [item.name for item in fields(captured)] == [
        "metadata_json",
        "section_rows",
        "identity",
    ]
    with pytest.raises(FrozenInstanceError):
        captured.identity = "bad"
    captured.validate()


def test_getter_mutating_original_metadata_cannot_change_detached_binding():
    metadata, rows = fixture()
    getter = Getter(
        metadata, rows, lambda page: metadata.update(account_owner=0, requested_as_of=0)
    )
    captured = collect(metadata, getter)
    assert captured.metadata()["account_owner"] == HIGH
    assert captured.metadata()["requested_as_of"] == 100


def test_deepcopy_and_every_pickle_protocol_revalidate_detached_bytes():
    metadata, rows = fixture(carry=True, populated=True)
    captured = collect(metadata, Getter(metadata, rows))
    for restored in [deepcopy(captured)] + [
        pickle.loads(pickle.dumps(captured, protocol=p))
        for p in range(pickle.HIGHEST_PROTOCOL + 1)
    ]:
        assert restored == captured
        assert restored is not captured
        restored.validate()
        restored.rows("carry.frontier")[0].clear()
        assert restored == captured


def test_handmade_storage_and_pickle_restore_do_not_trust_fields_or_identity():
    metadata, rows = fixture(populated=True)
    captured = collect(metadata, Getter(metadata, rows))
    restore, args = captured.__reduce__()
    with pytest.raises(OutcomeInvalid):
        restore(*args[:-1], "0" * 64)
    bad = list(captured.section_rows)
    bad[0] = (bad[0][0], (encode({**rows["account.operations"][0], "lots": True}),))
    with pytest.raises(OutcomeInvalid):
        FinancialAuditPagesV1(captured.metadata_json, tuple(bad))
    with pytest.raises(OutcomeInvalid):
        restore(captured.metadata_json, tuple(bad), captured.identity)
    object.__setattr__(captured, "identity", "0" * 64)
    with pytest.raises(OutcomeInvalid):
        captured.validate()
    with pytest.raises(OutcomeInvalid):
        pickle.dumps(captured)


@pytest.mark.parametrize("value", [True, False, 0, -1, 1.0, "1", None])
@pytest.mark.parametrize("budget", ["maximum_pages", "maximum_rows", "maximum_bytes"])
def test_explicit_positive_exact_integer_budgets_before_reads(budget, value):
    metadata, rows = fixture()
    getter = Getter(metadata, rows)
    with pytest.raises(OutcomeInvalid):
        collect(metadata, getter, **{budget: value})
    assert not getter.calls


def test_budgets_have_no_implicit_defaults():
    metadata, rows = fixture()
    with pytest.raises(TypeError):
        collect_financial_audit_pages(metadata, Getter(metadata, rows))


def test_page_and_row_budgets_preflight_without_read_or_truncation():
    metadata, rows = fixture(populated=True)
    getter = Getter(metadata, rows)
    with pytest.raises(OutcomeUnavailable, match="maximum_pages"):
        collect(metadata, getter, maximum_pages=19)
    with pytest.raises(OutcomeUnavailable, match="maximum_rows"):
        collect(metadata, getter, maximum_rows=19)
    assert not getter.calls
    captured = collect(metadata, getter, maximum_pages=20, maximum_rows=20)
    assert captured.to_metadata()["row_count"] == 20


def test_exact_retained_byte_budget_and_overflow_preserve_source():
    metadata, rows = fixture(populated=True)
    captured = collect(metadata, Getter(metadata, rows))
    size = len(captured.metadata_json) + sum(
        len(row) for _, values in captured.section_rows for row in values
    )
    assert captured.to_metadata()["retained_bytes"] == size
    assert collect(metadata, Getter(metadata, rows), maximum_bytes=size) == captured
    getter = Getter(metadata, rows)
    with pytest.raises(OutcomeUnavailable, match="maximum_bytes"):
        collect(metadata, getter, maximum_bytes=size - 1)
    assert rows["account.discrepancies"]
    assert getter.pages[-1]["rows"] == rows["account.discrepancies"]
    getter = Getter(metadata, rows)
    with pytest.raises(OutcomeUnavailable, match="maximum_bytes"):
        collect(metadata, getter, maximum_bytes=1)
    assert not getter.calls


def test_continuous_multipage_row_order_and_cell_derived_limit():
    metadata, rows = fixture(page_rows=64, cells=18)
    rows["account.plan_accounts"] = [
        dict(row=i, account=HIGH - i, maximum_operations=10) for i in range(5)
    ]
    metadata["sections"]["account.plan_accounts"] = 5
    getter = Getter(metadata, rows)
    captured = collect(metadata, getter, maximum_pages=22)
    assert [
        call[1:] for call in getter.calls if call[0] == "account.plan_accounts"
    ] == [
        (0, 2, 18),
        (2, 2, 18),
        (4, 2, 18),
    ]
    assert captured.rows("account.plan_accounts") == tuple(
        rows["account.plan_accounts"]
    )
    assert len(getter.calls) == 22
    getter = Getter(metadata, rows)
    with pytest.raises(OutcomeUnavailable, match="maximum_pages"):
        collect(metadata, getter, maximum_pages=21)
    assert not getter.calls


@pytest.mark.parametrize(
    "change",
    [
        lambda m: m.update(schema="future"),
        lambda m: m.update(schema_version=True),
        lambda m: m.update(schema_version=2),
        lambda m: m.update(scope="action_complete"),
        lambda m: m.update(financial_status="SUCCESS"),
        lambda m: m.update(account_owner=True),
        lambda m: m.update(account_generation=1.0),
        lambda m: m.update(profile_revision=False),
        lambda m: m.update(original_nonzero_fill_count=1.0),
        lambda m: m.update(requested_as_of=False),
        lambda m: m.update(declared_opening_at=101),
        lambda m: m.update(unrecognized=0),
        lambda m: m["groups"].update(unknown=dict(status="COMPLETE", reason=None)),
        lambda m: m["sections"].update({"account.future": 0}),
        lambda m: m["sections"].update({"account.operations": True}),
        lambda m: m["page_limits"].update(page_rows=True),
        lambda m: m["page_limits"].update(page_rows=65),
        lambda m: m["page_limits"].update(maximum_page_cells=4097),
    ],
)
def test_unknown_or_contradictory_metadata_fails_closed_before_getter(change):
    metadata, rows = fixture()
    getter = Getter(metadata, rows)
    change(metadata)
    with pytest.raises(OutcomeInvalid):
        collect(metadata, getter)
    assert not getter.calls


@pytest.mark.parametrize(
    "change",
    [
        lambda m: m.update(capture_status="PARTIAL"),
        lambda m: m["groups"]["account"].update(status="FAILED", reason="retention"),
        lambda m: m["groups"].pop("carry_package"),
        lambda m: m["sections"].pop("account.fees"),
    ],
)
def test_partial_omitted_or_missing_zero_section_is_unavailable(change):
    metadata, rows = fixture()
    getter = Getter(metadata, rows)
    change(metadata)
    with pytest.raises(OutcomeUnavailable):
        collect(metadata, getter)
    assert not getter.calls
    with pytest.raises(OutcomeUnavailable):
        collect(None, getter)


@pytest.mark.parametrize(
    "change,error",
    [
        (lambda m: m.update(carry_account_owner=1), OutcomeInvalid),
        (lambda m: m.update(carry_account_generation=1), OutcomeInvalid),
        (
            lambda m: m["sections"].pop("package.received_account_reports"),
            OutcomeUnavailable,
        ),
        (lambda m: m["sections"].update({"carry.frontier": 0}), OutcomeUnavailable),
        (
            lambda m: m["groups"]["carry_package"].update(
                status="FAILED", reason="omitted"
            ),
            OutcomeUnavailable,
        ),
        (
            lambda m: m["groups"]["carry_package"].update(status="NOT_APPLICABLE"),
            OutcomeInvalid,
        ),
    ],
)
def test_carry_is_complete_bound_group_not_optional_section_filter(change, error):
    metadata, rows = fixture(carry=True)
    getter = Getter(metadata, rows)
    change(metadata)
    with pytest.raises(error):
        collect(metadata, getter)
    assert not getter.calls


@pytest.mark.parametrize(
    "change",
    [
        lambda p: p.update(schema="quantbt.financial-audit-account.v1"),
        lambda p: p.update(schema_version=2),
        lambda p: p.update(schema_version=True),
        lambda p: p.update(account_owner=1),
        lambda p: p.update(account_owner=True),
        lambda p: p.update(account_generation=0),
        lambda p: p.update(observed_at=99),
        lambda p: p.update(observed_at=100.0),
        lambda p: p.update(section="account.fees"),
        lambda p: p.update(start=1),
        lambda p: p.update(start=False),
        lambda p: p.update(total_rows=2),
        lambda p: p.update(total_rows=True),
        lambda p: p.update(next_start=1),
        lambda p: p.update(next_start=False),
        lambda p: p.update(section_complete=False),
        lambda p: p.update(section_complete=1),
        lambda p: p.update(root_operations=True),
        lambda p: p.update(unknown=0),
        lambda p: p.update(rows=tuple(p["rows"])),
        lambda p: p["rows"].append(dict(p["rows"][0])),
    ],
)
def test_page_schema_identity_horizon_cursor_type_and_envelope_guards(change):
    metadata, rows = fixture(populated=True)
    getter = Getter(metadata, rows, change)
    with pytest.raises(OutcomeInvalid):
        collect(metadata, getter)
    assert len(getter.calls) == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("kind", "FutureFill"),
        ("operation_id", True),
        ("operation_id", -1),
        ("operation_id", HIGH + 1),
        ("lots", True),
        ("lots", LOW - 1),
        ("lots", 1.0),
        ("price", 0.1),
        ("price", "NaN"),
        ("price", "1e-3"),
        ("account", {}),
        ("price", ["1"]),
        ("row", 1),
        ("economic_at", None),
    ],
)
def test_flat_known_row_fields_and_exact_primitive_types(field, value):
    metadata, rows = fixture(populated=True)
    rows["account.operations"][0][field] = value
    with pytest.raises(OutcomeInvalid):
        collect(metadata, Getter(metadata, rows))


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r.update(extra="not dropped"),
        lambda r: r.pop("price"),
    ],
)
def test_no_unknown_or_missing_row_field_is_filtered(change):
    metadata, rows = fixture(populated=True)
    change(rows["account.operations"][0])
    with pytest.raises(OutcomeInvalid):
        collect(metadata, Getter(metadata, rows))


@pytest.mark.parametrize(
    "section,field,value",
    [
        ("account.opening_positions", "average_entry", 0),
        ("account.opening_positions", "average_entry", float("nan")),
        ("account.position_postings", "after_average_entry", float("inf")),
        ("carry.withdrawals", "enabled", 1),
        ("carry.products.risk_factors", "gamma", False),
        ("account.plan_currencies", "rounding", "FutureRounding"),
        ("carry.products.profiles", "kind", "FutureProduct"),
        ("carry.borrow", "law", "FutureLaw"),
        ("account.discrepancies", "kind", "FutureDiscrepancy"),
        ("carry.frontier", "account_owner", 1),
        ("carry.frontier", "observed_at", 99),
        ("carry.execution", "configured", False),
    ],
)
def test_remaining_row_schemas_and_frontier_binding_fail_closed(section, field, value):
    metadata, rows = fixture(carry=True, populated=True)
    rows[section][0][field] = value
    with pytest.raises(OutcomeInvalid):
        collect(metadata, Getter(metadata, rows))


def test_page_row_omission_and_empty_page_omission_are_not_fabricated():
    metadata, rows = fixture(populated=True)
    with pytest.raises(OutcomeUnavailable):
        collect(metadata, Getter(metadata, rows, lambda p: p["rows"].clear()))
    metadata, rows = fixture()
    calls = []

    def omitted(*args):
        calls.append(args)
        return None

    with pytest.raises(OutcomeUnavailable):
        collect(metadata, omitted)
    assert len(calls) == 1


@pytest.mark.parametrize(
    "change",
    [
        lambda p: p.update(next_start=0),
        lambda p: p.update(next_start=2),
        lambda p: p.update(next_start=None),
        lambda p: p.update(section_complete=True),
    ],
)
def test_multipage_gaps_repeats_and_early_completion_are_invalid(change):
    metadata, rows = fixture(populated=True, page_rows=1)
    rows["account.operations"].append(
        operation(account=0, instrument=0, lots=1, price="1")
    )
    rows["account.operations"][1].update(row=1, root_row=1, operation_id=2)
    metadata["sections"]["account.operations"] = 2
    getter = Getter(metadata, rows, change)
    with pytest.raises(OutcomeInvalid):
        collect(metadata, getter)
    assert len(getter.calls) == 1


def test_page_cell_contract_checks_actual_row_width_including_identity():
    metadata, rows = fixture(populated=True, cells=28)
    with pytest.raises(OutcomeInvalid, match="cell contract"):
        collect(metadata, Getter(metadata, rows))
    metadata, rows = fixture(cells=11)
    getter = Getter(metadata, rows)
    with pytest.raises(OutcomeUnavailable, match="cell budget"):
        collect(metadata, getter)
    assert not getter.calls


def test_page_aggregate_counters_cannot_change_or_misstate_source_counts():
    metadata, rows = fixture(populated=True)
    with pytest.raises(OutcomeInvalid, match="aggregate counter"):
        collect(
            metadata,
            Getter(
                metadata,
                rows,
                lambda p: p.update(root_operations=2)
                if p["section"] == "account.fees"
                else None,
            ),
        )
    with pytest.raises(OutcomeInvalid, match="root operation"):
        collect(metadata, Getter(metadata, rows, lambda p: p.update(root_operations=2)))
    metadata, rows = fixture(carry=True)
    with pytest.raises(OutcomeInvalid, match="source row count"):
        collect(
            metadata,
            Getter(
                metadata,
                rows,
                lambda p: p.update(source_rows=1)
                if not p["section"].startswith("account.")
                else None,
            ),
        )


def test_original_getter_failure_propagates_once_without_retry_or_fake_ledger():
    metadata, _ = fixture()
    failure = RuntimeError("retained native owner remains with caller")
    calls = []

    def failing(*args):
        calls.append(args)
        raise failure

    with pytest.raises(RuntimeError) as caught:
        collect(metadata, failing)
    assert caught.value is failure
    assert len(calls) == 1


def test_identity_covers_empty_sections_types_status_and_raw_financial_fields():
    metadata, rows = fixture(populated=True)
    original = collect(metadata, Getter(metadata, rows))
    rows["account.fees"][0]["count"] -= 1
    changed = collect(metadata, Getter(metadata, rows))
    assert original.identity != changed.identity
    metadata["financial_status"] = "INCOMPLETE"
    assert changed.identity != collect(metadata, Getter(metadata, rows)).identity
    with pytest.raises(OutcomeInvalid):
        original.rows("account.future")
    with pytest.raises(OutcomeUnavailable):
        original.rows("carry.frontier")


@pytest.mark.parametrize(
    "alter",
    [
        lambda c: (bytearray(c.metadata_json), c.section_rows),
        lambda c: (c.metadata_json, list(c.section_rows)),
        lambda c: (c.metadata_json, tuple(reversed(c.section_rows))),
        lambda c: (c.metadata_json, c.section_rows + (c.section_rows[0],)),
        lambda c: (b'{"schema":1,"schema":1}', c.section_rows),
        lambda c: (c.metadata_json + b" ", c.section_rows),
    ],
)
def test_constructor_rejects_mutable_noncanonical_or_reordered_handmade_storage(alter):
    metadata, rows = fixture()
    captured = collect(metadata, Getter(metadata, rows))
    with pytest.raises(OutcomeInvalid):
        FinancialAuditPagesV1(*alter(captured))


def test_missing_handmade_section_or_rows_is_unavailable_not_successful_empty_capture():
    metadata, rows = fixture(populated=True)
    captured = collect(metadata, Getter(metadata, rows))
    with pytest.raises(OutcomeUnavailable):
        FinancialAuditPagesV1(captured.metadata_json, captured.section_rows[:-1])
    bad = (("account.operations", ()),) + captured.section_rows[1:]
    with pytest.raises(OutcomeUnavailable):
        FinancialAuditPagesV1(captured.metadata_json, bad)


@pytest.mark.parametrize(
    "kind,extra",
    [
        *[
            (kind, dict(account=0, currency=0, count=LOW))
            for kind in (
                "Borrow",
                "Repay",
                "AccrueInterest",
                "CapitalizeInterest",
                "PayInterest",
                "AccrueReceivable",
                "SettleReceivable",
                "AccruePayable",
                "SettlePayable",
                "Lock",
                "Unlock",
            )
        ],
        (
            "InventoryTransform",
            dict(account=0, currency=0, available_delta=LOW, locked_delta=7),
        ),
        (
            "AssetConversion",
            dict(
                account=0,
                input_currency=0,
                input_count=LOW,
                output_currency=1,
                output_count=7,
                from_locked=True,
                to_receivable=False,
            ),
        ),
        ("Capital", {"from": None, "to": 0, "currency": 0, "count": LOW}),
        (
            "TransferPending",
            {"claim_id": HIGH, "from": 0, "to": 1, "currency": 0, "count": LOW},
        ),
        ("SettleTransfer", dict(claim_id=HIGH, count=LOW)),
        ("ReturnTransfer", dict(claim_id=HIGH, count=LOW)),
        (
            "SpotFill",
            dict(account=0, base=0, quote=1, base_count=LOW, price="-0.000001"),
        ),
        ("PositionFill", dict(account=0, instrument=0, lots=LOW, price="-0.000001")),
        (
            "PositionSettlement",
            dict(
                account=0,
                instrument=0,
                price="-0.1",
                close=False,
                pending=True,
                payout_currency=0,
                payout_count=LOW,
            ),
        ),
        ("Fee", dict(account=0)),
        ("SettledCashflow", dict(account=0, channel="Funding", currency=0, count=LOW)),
        (
            "Reserve",
            dict(
                reservation_id=HIGH, account=0, parent_id=HIGH - 1, package_id=HIGH - 2
            ),
        ),
        ("Release", dict(reservation_id=HIGH)),
    ],
)
def test_all_noncorrection_operation_variants_are_raw_lossless_facts(kind, extra):
    metadata, rows = fixture()
    rows["account.operations"] = [operation(kind, **extra)]
    metadata["sections"]["account.operations"] = 1
    assert collect(metadata, Getter(metadata, rows)).rows(
        "account.operations"
    ) == tuple(rows["account.operations"])


def test_recursive_correction_rows_are_preserved_without_recounting_financial_fills():
    metadata, rows = fixture()
    rows["account.operations"] = [
        operation("Correction", target=42, replacement_row=1),
        operation("Correction", target=43, replacement_row=2),
        operation("PositionFill", account=0, instrument=0, lots=LOW, price="-1.25"),
    ]
    rows["account.operations"][1].update(
        row=1, root_row=0, parent_row=0, operation_id=HIGH - 1
    )
    rows["account.operations"][2].update(
        row=2, root_row=0, parent_row=1, operation_id=HIGH - 2
    )
    metadata["sections"]["account.operations"] = 3
    metadata["original_nonzero_fill_count"] = 37
    captured = collect(metadata, Getter(metadata, rows))
    assert captured.rows("account.operations") == tuple(rows["account.operations"])
    assert captured.metadata()["original_nonzero_fill_count"] == 37


@pytest.mark.parametrize(
    "kind,extra",
    [
        ("CurrencyShortfall", dict(account=0, currency=0)),
        ("BorrowLimit", dict(account=0, currency=0)),
        ("ReservationOverrun", dict(reservation_id=HIGH)),
        (
            "UnfundedRemainder",
            dict(reservation_id=HIGH, currency=0, required=LOW, funded=-1),
        ),
    ],
)
def test_all_discrepancy_variants_survive_raw_capture(kind, extra):
    metadata, rows = fixture()
    rows["account.discrepancies"] = [dict(row=0, kind=kind, **extra)]
    metadata["sections"]["account.discrepancies"] = 1
    captured = collect(metadata, Getter(metadata, rows))
    assert captured.rows("account.discrepancies") == tuple(
        rows["account.discrepancies"]
    )


def test_package_membership_duplicates_and_native_order_are_not_deduplicated_or_sorted():
    metadata, rows = fixture(carry=True, populated=True, page_rows=1)
    rows["package.orders"] = [
        dict(package_row=0, node_id=HIGH, ordinal=i, id=value)
        for i, value in enumerate((HIGH, 0, HIGH, 1))
    ]
    metadata["sections"]["package.orders"] = 4
    captured = collect(metadata, Getter(metadata, rows))
    assert tuple(row["id"] for row in captured.rows("package.orders")) == (
        HIGH,
        0,
        HIGH,
        1,
    )


def test_large_decimal_row_byte_overflow_is_unavailable_without_dropping_raw_text():
    metadata, rows = fixture(populated=True)
    rows["account.operations"][0]["price"] = "-" + "9" * 10000 + ".125"
    getter = Getter(metadata, rows)
    with pytest.raises(OutcomeUnavailable, match="maximum_bytes"):
        collect(metadata, getter, maximum_bytes=5000)
    assert getter.pages[0]["rows"][0]["price"] == rows["account.operations"][0]["price"]


def test_exact_types_reject_int_and_str_subclasses_not_only_bool():
    class Integer(int):
        pass

    class String(str):
        pass

    metadata, rows = fixture(populated=True)
    getter = Getter(metadata, rows)
    with pytest.raises(OutcomeInvalid):
        collect(metadata, getter, maximum_rows=Integer(1000))
    assert not getter.calls
    metadata["schema"] = String(metadata["schema"])
    with pytest.raises(OutcomeInvalid):
        collect(metadata, getter)
    metadata["schema"] = str(metadata["schema"])
    rows["account.operations"][0]["lots"] = Integer(1)
    with pytest.raises(OutcomeInvalid):
        collect(metadata, getter)


def test_handmade_retained_cells_and_presence_are_rechecked_on_construction():
    metadata, rows = fixture(carry=True, populated=True)
    captured = collect(metadata, Getter(metadata, rows))
    smaller = captured.metadata()
    smaller["page_limits"]["maximum_page_cells"] = 28
    with pytest.raises(OutcomeInvalid, match="cell contract"):
        FinancialAuditPagesV1(encode(smaller), captured.section_rows)
    contradictory = captured.metadata()
    contradictory["sections"]["carry.products.risk"] = 0
    changed = tuple(
        (section, () if section == "carry.products.risk" else values)
        for section, values in captured.section_rows
    )
    with pytest.raises(OutcomeInvalid, match="presence/header"):
        FinancialAuditPagesV1(encode(contradictory), changed)


def test_page_coverage_and_empty_groups_are_bound_in_identity():
    metadata, rows = fixture()
    without_carry = collect(metadata, Getter(metadata, rows))
    metadata, rows = fixture(carry=True)
    with_carry = collect(metadata, Getter(metadata, rows))
    assert without_carry.identity != with_carry.identity
    assert all(
        with_carry.rows(name) == ()
        for name in CARRY
        if name not in ("carry.frontier", "carry.products", "carry.execution")
    )


def test_native_unknown_original_fill_count_is_preserved_not_rederived_from_rows():
    metadata, rows = fixture(populated=True)
    metadata["original_nonzero_fill_count"] = None
    captured = collect(metadata, Getter(metadata, rows))
    assert captured.metadata()["original_nonzero_fill_count"] is None
    assert captured.rows("account.operations")
    assert (
        pickle.loads(pickle.dumps(captured)).metadata()["original_nonzero_fill_count"]
        is None
    )
    captured.validate()


@pytest.mark.parametrize(
    "alter",
    [
        lambda row: row.update(ordinal=0),
        lambda row: row.update(ordinal=2),
        lambda row: row.update(operation_row=1),
        lambda row: row.update(source_id=HIGH),
    ],
)
def test_correct_page_cursor_cannot_hide_repeated_or_unjoined_fee_payload(alter):
    metadata, rows = fixture(populated=True, page_rows=1)
    second = dict(rows["account.fees"][0], ordinal=1, count=11, source_id=HIGH - 1)
    rows["account.fees"].append(second)
    metadata["sections"]["account.fees"] = 2
    complete = collect(metadata, Getter(metadata, rows))
    assert complete.rows("account.fees")[1]["count"] == 11
    alter(second)
    with pytest.raises(OutcomeInvalid, match="fee"):
        collect(metadata, Getter(metadata, rows))
    damaged = tuple(
        (section, tuple(encode(row) for row in rows[section]))
        for section, _ in complete.section_rows
    )
    with pytest.raises(OutcomeInvalid, match="fee"):
        FinancialAuditPagesV1(complete.metadata_json, damaged)
