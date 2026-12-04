"""Synthetic raw native-header/page doubles, NOT executed financial accounts.

All realized, fee and cash counts below are authored literals. No price-based
PnL, account replay, archived packet, ignored helper or native module is used.
"""

from copy import deepcopy
from dataclasses import dataclass
from unittest.mock import Mock

from quantbt.backends.financial_replay_adapter import adapt_native_financial_result
from quantbt.core.financial_audit import (
    FinancialAuditPlanV1,
    FinancialAuditedReplayRequestV2,
)
from quantbt.core.financial_execution_binding import prepare_financial_binding
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)


ACCOUNT_SECTIONS = (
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
BALANCE_BUCKETS = (
    "available",
    "reserved",
    "locked",
    "principal",
    "interest",
    "receivable",
    "payable",
)


@dataclass(frozen=True, slots=True)
class FillFact:
    instrument: int
    before_lots: int
    after_lots: int
    before_realized: int
    after_realized: int
    fee: int
    before_cash: int
    after_cash: int
    price: str


FACTS = {
    "A02": (
        FillFact(0, 0, 5, 0, 0, 5, 100000, 99995, "100"),
        FillFact(0, 5, 0, 0, 2000, 3, 99995, 101992, "104"),
    ),
    "A03": (
        FillFact(0, 0, 5, 0, 0, 3, 100000, 99997, "100"),
        FillFact(0, 5, 2, 0, 1200, 2, 99997, 101195, "104"),
    ),
    "A04": (
        FillFact(0, 0, 2, 0, 0, 2, 100000, 99998, "100"),
        FillFact(0, 2, -1, 0, 2000, 3, 99998, 101995, "110"),
        FillFact(0, -1, 0, 2000, 2500, 1, 101995, 102494, "105"),
    ),
    "RATIONAL_REVERSAL": (
        FillFact(0, 0, 2, 0, 0, 2, 100000, 99998, "100"),
        FillFact(0, 2, -1, 0, 2000, 1, 99998, 101997, "110"),
        FillFact(0, -1, 0, 2000, 2500, 1, 101997, 102496, "105"),
    ),
    "LOSS": (
        FillFact(0, 0, 5, 0, 0, 5, 100000, 99995, "100"),
        FillFact(0, 5, 0, 0, -2000, 3, 99995, 97992, "104"),
    ),
    "ZERO": (
        FillFact(0, 0, 1, 0, 0, 2, 100000, 99998, "100"),
        FillFact(0, 1, 0, 0, 5, 3, 99998, 100000, "200"),
    ),
    "REBATE": (
        FillFact(0, 0, 1, 0, 0, -2, 100000, 100002, "100"),
        FillFact(0, 1, 0, 0, 0, -3, 100002, 100005, "100"),
    ),
    "ADVERSE": (
        FillFact(0, 0, 5, 0, 0, 5, 100000, 99995, "100"),
        FillFact(0, 5, 0, 0, -101000, 3, 99995, -1008, "1000"),
    ),
    "NO_TRADES": (),
    "MIXED": (
        FillFact(0, 0, 1, 0, 0, 2, 100000, 99998, "100"),
        FillFact(1, 0, -1, 0, 0, 2, 99998, 99996, "200"),
        FillFact(0, 1, 0, 0, 100, 3, 99996, 100093, "1"),
        FillFact(1, -1, 0, 0, -100, 3, 100093, 99990, "1"),
        FillFact(0, 0, 1, 100, 100, 2, 99990, 99988, "100"),
        FillFact(0, 1, 0, 100, 105, 3, 99988, 99990, "999"),
        FillFact(1, 0, 1, -100, -100, -2, 99990, 99992, "200"),
        FillFact(1, 1, 0, -100, -100, -3, 99992, 99995, "200"),
    ),
}


def synthetic_rows(name="A02", *, account=7, quantum="0.01"):
    facts = FACTS[name]
    rows = {section: [] for section in ACCOUNT_SECTIONS}
    instruments = sorted({fact.instrument for fact in facts} or {0})
    rows["account.plan_accounts"] = [
        dict(row=0, account=account, maximum_operations=100)
    ]
    rows["account.plan_currencies"] = [
        dict(
            row=0,
            currency=0,
            quantum=quantum,
            rounding="HalfEven",
            principal_limit=0,
        )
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
    for side, cash in (
        ("opening", 100000),
        ("terminal", facts[-1].after_cash if facts else 100000),
    ):
        rows[f"account.{side}_balances"] = [
            dict(
                row=0,
                account=account,
                currency=0,
                **dict(zip(BALANCE_BUCKETS, (cash, 0, 0, 0, 0, 0, 0), strict=True)),
            )
        ]
        for index, instrument in enumerate(instruments):
            last = next(
                (fact for fact in reversed(facts) if fact.instrument == instrument),
                None,
            )
            rows[f"account.{side}_positions"].append(
                dict(
                    row=index,
                    account=account,
                    instrument=instrument,
                    lots=last.after_lots if side == "terminal" and last else 0,
                    average_entry=100.0
                    if side == "terminal" and last and last.after_lots
                    else 0.0,
                    realized_native_count=last.after_realized
                    if side == "terminal" and last
                    else 0,
                )
            )
    for index, fact in enumerate(facts):
        identity = dict(
            operation_id=101 + index,
            source_event_id=901 + index,
            economic_at=10 * (index + 1),
            available_at=10 * (index + 1),
        )
        rows["account.operations"].append(
            dict(
                row=index,
                root_row=index,
                parent_row=None,
                **identity,
                causation_id=None,
                correlation_id=777,
                definition_revision=7,
                revision=0,
                reservation_use_id=None,
                kind="PositionFill",
                account=account,
                instrument=fact.instrument,
                lots=fact.after_lots - fact.before_lots,
                price=fact.price,
            )
        )
        rows["account.fees"].append(
            dict(
                operation_row=index,
                ordinal=0,
                currency=0,
                count=fact.fee,
                source_id=501 + index,
            )
        )
        if fact.before_cash != fact.after_cash:
            rows["account.cash_postings"].append(
                dict(
                    row=len(rows["account.cash_postings"]),
                    **identity,
                    definition_revision=7,
                    account=account,
                    currency=0,
                    bucket="Available",
                    before_count=fact.before_cash,
                    after_count=fact.after_cash,
                )
            )
        rows["account.position_postings"].append(
            dict(
                row=index,
                **identity,
                account=account,
                instrument=fact.instrument,
                before_lots=fact.before_lots,
                after_lots=fact.after_lots,
                before_average_entry=100.0 if fact.before_lots else 0.0,
                after_average_entry=100.0 if fact.after_lots else 0.0,
                before_realized_native_count=fact.before_realized,
                after_realized_native_count=fact.after_realized,
            )
        )
    if name == "ADVERSE":
        rows["account.discrepancies"] = [
            dict(
                row=0,
                kind="CurrencyShortfall",
                account=account,
                currency=0,
            )
        ]
    return rows


def synthetic_request(rows, *, quantum="0.01"):
    account = rows["account.plan_accounts"][0]["account"]
    operations = tuple(
        FinancialOperation(
            operation_id=row["operation_id"],
            source_event_id=row["source_event_id"],
            kind="position_fill",
            payload=(account, row["instrument"], row["lots"]),
            economic_at=row["economic_at"],
            available_at=row["available_at"],
            price=row["price"],
            fees=tuple(
                (fee["currency"], fee["count"], fee["source_id"])
                for fee in rows["account.fees"]
                if fee["operation_row"] == row["row"]
            ),
            correlation_id=777,
            definition_revision=7,
        )
        for row in rows["account.operations"]
    )
    legacy = FinancialReplayRequest(
        accounts=(account,),
        currencies=(FinancialCurrency(quantum),),
        operations=operations,
        as_of=100,
        reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0),),
        instruments=tuple(
            FinancialInstrument(0, "1") for _ in rows["account.plan_instruments"]
        ),
        opening_balances=((account, 0, (100000, 0, 0, 0, 0, 0, 0)),),
        opening_positions=tuple(
            (account, row["instrument"], 0, 0.0, 0)
            for row in rows["account.opening_positions"]
        ),
        marks=tuple(
            FinancialPrice(112.0, 100, 100) for _ in rows["account.plan_instruments"]
        ),
        profile_revision=7,
        retention="audit",
        maximum_operations=100,
    )
    return FinancialAuditedReplayRequestV2.from_financial(
        legacy,
        audit_plan=FinancialAuditPlanV1(
            opening_at=0,
            maximum_operations=100,
            maximum_cash_postings=200,
            maximum_position_postings=100,
            maximum_state_cells=1000,
            maximum_auxiliary_rows=1000,
        ),
    )


class SyntheticNativeDouble:
    """Getter and summary attributes only, not an account or execution engine."""

    def __init__(self, header, rows, events):
        self.header, self.rows, self.events = deepcopy(header), deepcopy(rows), events
        self.header_calls = 0
        self.page_calls = []
        self.change_page = None
        self.page_error = None
        self.status = self.header["financial_status"]
        self.nav = 1234.5
        self.collateral_adjusted_value = 1234.5
        self.lifecycle_status = "NOT_CONFIGURED"
        self.carry_visited = self.carry_shortfalls = self.carry_rejected = 0
        self.carry_outstanding = ()

    def financial_audit_metadata_v1(self):
        self.header_calls += 1
        self.events.append("header")
        return deepcopy(self.header)

    def financial_audit_page_v1(self, section, start, limit, maximum_cells):
        self.page_calls.append((section, start, limit, maximum_cells))
        if self.page_error is not None:
            raise self.page_error
        values = self.rows[section]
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
            account_owner=self.header["account_owner"],
            account_generation=self.header["account_generation"],
            observed_at=self.header["requested_as_of"],
            root_operations=sum(
                row["parent_row"] is None for row in self.rows["account.operations"]
            ),
        )
        if self.change_page is not None:
            self.change_page(page)
        return page


@dataclass(frozen=True, slots=True)
class SyntheticCase:
    request: FinancialAuditedReplayRequestV2
    result: object
    native: SyntheticNativeDouble
    delegate: Mock
    events: list


def make_case(
    name="A02",
    *,
    account=7,
    quantum="0.01",
    page_rows=64,
    change_rows=None,
    bound=True,
    financial_status="COMPLETE",
):
    rows = synthetic_rows(name, account=account, quantum=quantum)
    request = synthetic_request(rows, quantum=quantum)
    if change_rows is not None:
        change_rows(rows)
    operations = rows["account.operations"]
    header = dict(
        schema="quantbt.financial-audit.v1",
        schema_version=1,
        capture_status="COMPLETE",
        financial_status=financial_status,
        scope="retained_committed_facts_only_not_action_completion",
        declared_opening_at=0,
        requested_as_of=100,
        profile_revision=7,
        page_limits=dict(page_rows=page_rows, maximum_page_cells=4096),
        groups=dict(
            account=dict(status="COMPLETE", reason=None),
            carry_package=dict(status="NOT_APPLICABLE", reason=None),
        ),
        sections={name: len(values) for name, values in rows.items()},
        account_owner=(1 << 64) - 1,
        account_generation=len(operations),
        last_committed_operation=operations[-1]["operation_id"] if operations else None,
        last_available_at=operations[-1]["available_at"] if operations else None,
        original_nonzero_fill_count=len(operations),
    )
    events = []
    before = prepare_financial_binding(request) if bound else None
    events.append("before" if bound else "free_adaptation")

    def mocked_delegate(actual_request):
        assert actual_request is request
        events.append("mocked_delegate")
        return SyntheticNativeDouble(header, rows, events)

    delegate = Mock(side_effect=mocked_delegate)
    native = delegate(request)
    result = adapt_native_financial_result(request, native, execution_binding=before)
    return SyntheticCase(request, result, native, delegate, events)
