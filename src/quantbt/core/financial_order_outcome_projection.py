"""Project recorded order financial facts, not order or account admission.

Only original common-currency Linear fills and discharged Reserve/Release
bookkeeping are supported. Cash/resource checks use committed journal deltas;
prices, buying power, matching, risk decisions and action completion are not
reconstructed. The caller retains the unchanged pages and their order links.
"""

from __future__ import annotations

from .financial_outcome_pages import FinancialAuditPagesV1
from .financial_outcome_projection import (
    FinancialRecordedProjectionV1,
    _balance,
    _instruments,
    _position_rows,
    _unsigned,
)
from .financial_position_episodes import (
    FinancialPositionFillV1,
    project_financial_position_episodes,
)
from .outcome_source import OutcomeInvalid, OutcomeUnavailable

__all__ = ["project_order_financial_pages"]

_ACCOUNT_SECTIONS = {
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
    "account.cash_postings",
    "account.position_postings",
    "account.discrepancies",
}
_CARRY_HEADERS = {"carry.frontier", "carry.products", "carry.execution"}
_DIAGNOSTICS = {
    "carry.products.risk",
    "carry.products.risk_factors",
    "carry.products.risk_scenarios",
}
_ALLOWED_SECTIONS = (
    _ACCOUNT_SECTIONS
    | _CARRY_HEADERS
    | _DIAGNOSTICS
    | {
        "carry.execution_links",
    }
)
_KINDS = {"PositionFill", "Reserve", "Release"}
_FUNDING_SECTIONS = {
    "carry.entitlements",
    "carry.funding_payments",
    "carry.estimates",
}


def _context(pages, metadata, *, funding=False, execution=True):
    if type(funding) is not bool or type(execution) is not bool:
        raise OutcomeInvalid("exact funding/execution context flags required")
    allowed = _ALLOWED_SECTIONS | _FUNDING_SECTIONS if funding else _ALLOWED_SECTIONS
    if any(
        count for name, count in metadata["sections"].items() if name not in allowed
    ):
        raise OutcomeUnavailable(
            "monetary carry/products/flows/packages are unsupported"
        )
    if metadata["groups"]["carry_package"]["status"] != "COMPLETE":
        raise OutcomeUnavailable("complete native order context required")
    frontier = pages.rows("carry.frontier")[0]
    horizon = metadata["requested_as_of"]
    for prefix in ("clock", "exchange", "native", "client"):
        at, step = (
            frontier[prefix + "_frontier_" + name] for name in ("at", "microstep")
        )
        if (at is None) != (step is None) or at is not None and at > horizon:
            raise OutcomeInvalid("native order clock frontier contradicts horizon")
        if step is not None:
            _unsigned(step, "frontier microstep", 32)
    if frontier["frontier"] is not None and frontier["frontier"] > horizon:
        raise OutcomeInvalid("native order frontier exceeds horizon")
    times = tuple(
        frontier[name]
        for name in (
            "dispatch_economic_at",
            "dispatch_available_at",
            "dispatch_received_at_metadata",
        )
    )
    if any(value is not None for value in times):
        if (
            any(value is None for value in times)
            or not times[0] <= times[1] <= times[2]
        ):
            raise OutcomeInvalid("incoherent native dispatch clocks")
        if times[1] > horizon:
            raise OutcomeInvalid("native dispatch availability exceeds horizon")
    clock = (
        None
        if frontier["clock_frontier_at"] is None
        else (frontier["clock_frontier_at"], frontier["clock_frontier_microstep"])
    )
    actors = tuple(
        (frontier[name + "_frontier_at"], frontier[name + "_frontier_microstep"])
        for name in ("exchange", "native", "client")
        if frontier[name + "_frontier_at"] is not None
    )
    if actors and (clock is None or max(actors) != clock):
        raise OutcomeInvalid("native actor/global clock frontiers disagree")
    if clock is not None and not actors:
        raise OutcomeInvalid("global clock lacks its last dispatched actor frontier")
    if clock is not None and (
        frontier["frontier"] is None or clock[0] > frontier["frontier"]
    ):
        raise OutcomeInvalid("global clock exceeds carry frontier")
    known = tuple(
        value
        for value in (metadata["last_available_at"], times[1])
        if value is not None
    )
    if known:
        if clock is None:
            raise OutcomeUnavailable(
                "native order global clock coverage is unavailable"
            )
        if frontier["frontier"] is None or min(frontier["frontier"], clock[0]) < max(
            known
        ):
            raise OutcomeInvalid("native frontiers do not cover committed availability")
    expected_rows = sum(
        metadata["sections"][name]
        for name in (
            _DIAGNOSTICS
            | {"carry.execution_links"}
            | (_FUNDING_SECTIONS if funding else set())
        )
    )
    if frontier["retained_source_rows"] != expected_rows:
        raise OutcomeInvalid("native order dependency row count mismatch")
    execution_header = pages.rows("carry.execution")[0]
    if execution:
        if not execution_header["configured"]:
            raise OutcomeUnavailable(
                "configured native order execution authority required"
            )
        if execution_header["owner"] != metadata["account_owner"]:
            raise OutcomeInvalid("native order/account owner mismatch")
        # Execution generation is independent of the account batch counter.
        _unsigned(execution_header["generation"], "order execution generation", 64)
    elif (
        execution_header["configured"] or metadata["sections"]["carry.execution_links"]
    ):
        raise OutcomeUnavailable(
            "static native carry requires unconfigured execution and no order links"
        )
    if metadata["sections"]["account.operations"] and frontier["frontier"] is None:
        raise OutcomeUnavailable("known native order frontier required")
    products = pages.rows("carry.products")[0]
    event_id, event_at = products["risk_event_id"], products["risk_event_at"]
    if (
        (event_id is None) != (event_at is None)
        or event_at is not None
        and event_at > horizon
    ):
        raise OutcomeInvalid("incoherent native risk diagnostic clock")
    for section, key in (
        ("carry.products.risk_factors", "factor_id"),
        ("carry.products.risk_scenarios", "scenario_id"),
    ):
        seen = set()
        for ordinal, row in enumerate(pages.rows(section)):
            if row["ordinal"] != ordinal or row[key] in seen:
                raise OutcomeInvalid("native risk diagnostic identity/ordinal mismatch")
            seen.add(row[key])


def _discharged(pages, account, currency):
    for side in ("opening", "terminal"):
        headers = pages.rows(f"account.{side}_reservations")
        resources = pages.rows(f"account.{side}_reservation_resources")
        known, ordinals, currencies = {}, {}, {}
        for row in headers:
            key = row["reservation_key"]
            if (
                key != row["reservation_id"]
                or key in known
                or row["account"] != account
            ):
                raise OutcomeInvalid("native reservation endpoint identity mismatch")
            known[key] = row
        for row in resources:
            key = row["reservation_key"]
            header = known.get(key)
            if (
                header is None
                or row["reservation_id"] != header["reservation_id"]
                or row["ordinal"] != ordinals.get(key, 0)
                or row["currency"] in currencies.setdefault(key, set())
                or row["count"] < 0
            ):
                raise OutcomeInvalid(
                    "native reservation endpoint resource join mismatch"
                )
            ordinals[key] = row["ordinal"] + 1
            currencies[key].add(row["currency"])
            if row["currency"] != currency:
                raise OutcomeUnavailable(
                    "foreign reservation resource requires currency authority"
                )
        if any(
            row["remaining_count"] != ordinals.get(key, 0) for key, row in known.items()
        ):
            raise OutcomeInvalid("native reservation endpoint resource count mismatch")
        if side == "opening" and headers:
            raise OutcomeUnavailable(
                "opening reservation requires complete prior authority"
            )
        if any(row["count"] for row in resources):
            raise OutcomeUnavailable(
                "terminal reservation resources must be discharged"
            )


def _operations(pages, metadata, account, capacity, *, funding=False):
    if type(funding) is not bool:
        raise OutcomeInvalid("exact funding operation flag required")
    operations = pages.rows("account.operations")
    known, sources, last = {}, set(), None
    for index, row in enumerate(operations):
        if (
            row["kind"] not in _KINDS
            and not (funding and row["kind"] == "SettledCashflow")
        ) or row["parent_row"] is not None:
            raise OutcomeUnavailable(
                "only original PositionFill/Reserve/Release roots supported"
            )
        if row["kind"] == "SettledCashflow" and row["channel"] != "Funding":
            raise OutcomeUnavailable("other cash channels are not funding")
        if (
            row["row"] != index
            or row["root_row"] != index
            or row["operation_id"] in known
            or row["source_event_id"] in sources
        ):
            raise OutcomeInvalid(
                "unique original financial operation/source roots required"
            )
        if row["kind"] != "Release" and row["account"] != account:
            raise OutcomeInvalid("native operation belongs to another account")
        if (
            not metadata["declared_opening_at"]
            <= row["economic_at"]
            <= row["available_at"]
            <= metadata["requested_as_of"]
        ):
            raise OutcomeInvalid("native operation outside declared clocks/horizon")
        if last is not None and row["available_at"] < last:
            raise OutcomeInvalid("native committed availability order mismatch")
        if row["kind"] != "PositionFill" and row["reservation_use_id"] is not None:
            raise OutcomeInvalid(
                "bookkeeping operation retains reservation consumption"
            )
        known[row["operation_id"]] = row
        sources.add(row["source_event_id"])
        last = row["available_at"]
    if len(operations) > capacity:
        raise OutcomeInvalid("actual operations exceed declared account capacity")
    generation = metadata["account_generation"]
    if not (1 <= generation <= len(operations) if operations else generation == 0):
        raise OutcomeInvalid(
            "native batch generation contradicts complete original history"
        )
    if metadata["last_available_at"] != last or metadata[
        "last_committed_operation"
    ] != (operations[-1]["operation_id"] if operations else None):
        raise OutcomeInvalid("native committed batch/header mismatch")
    return operations, known


def _members(pages, operations, currency, *, funding=False):
    if type(funding) is not bool:
        raise OutcomeInvalid("exact funding membership flag required")
    fees, resources, previous = {}, {}, -1
    for row in pages.rows("account.fees"):
        index = row["operation_row"]
        if (
            funding
            and index < len(operations)
            and operations[index]["kind"] == "SettledCashflow"
        ):
            raise OutcomeUnavailable(
                "funding-event fees require separate cost membership"
            )
        if index >= len(operations) or operations[index]["kind"] != "PositionFill":
            raise OutcomeInvalid("native fee is not joined to an admitted fill")
        if row["currency"] != currency:
            raise OutcomeUnavailable(
                "foreign fee requires recorded conversion authority"
            )
        fees.setdefault(index, []).append(
            (row["currency"], row["count"], row["source_id"])
        )
    for row in pages.rows("account.resources"):
        index = row["operation_row"]
        if index >= len(operations) or index < previous:
            raise OutcomeInvalid("native resource operation/order join mismatch")
        operation = operations[index]
        expected = (
            "reserve_remaining"
            if operation["kind"] == "Reserve"
            else "required_remainder"
            if operation["kind"] == "PositionFill"
            and operation["reservation_use_id"] is not None
            else None
        )
        members = resources.setdefault(index, [])
        if (
            row["role"] != expected
            or row["ordinal"] != len(members)
            or any(value["currency"] == row["currency"] for value in members)
            or row["count"] <= 0
        ):
            raise OutcomeInvalid("native resource role/ordinal/currency/count mismatch")
        if row["currency"] != currency:
            raise OutcomeUnavailable(
                "foreign reservation resource requires currency authority"
            )
        members.append(row)
        previous = index
    return fees, resources


def _fills(pages, metadata, known, fees, account, currency, instruments):
    fills, seen, previous = [], set(), -1
    for row in pages.rows("account.position_postings"):
        operation = known.get(row["operation_id"])
        if (
            operation is None
            or operation["kind"] != "PositionFill"
            or operation["row"] <= previous
            or row["operation_id"] in seen
        ):
            raise OutcomeInvalid(
                "native position posting needs a unique ordered fill join"
            )
        if any(
            row[name] != operation[name]
            for name in (
                "operation_id",
                "source_event_id",
                "economic_at",
                "available_at",
                "account",
                "instrument",
            )
        ):
            raise OutcomeInvalid("native operation/position posting identity mismatch")
        if (
            operation["instrument"] not in instruments
            or operation["lots"] == 0
            or row["after_lots"] - row["before_lots"] != operation["lots"]
        ):
            raise OutcomeInvalid("native instrument/fill lot delta mismatch")
        fills.append(
            FinancialPositionFillV1(
                operation_id=row["operation_id"],
                source_event_id=row["source_event_id"],
                account=account,
                instrument=row["instrument"],
                currency=currency,
                economic_at=row["economic_at"],
                available_at=row["available_at"],
                before_lots=row["before_lots"],
                after_lots=row["after_lots"],
                before_realized_count=row["before_realized_native_count"],
                after_realized_count=row["after_realized_native_count"],
                fees=tuple(fees.get(operation["row"], ())),
            )
        )
        seen.add(row["operation_id"])
        previous = operation["row"]
    if seen != {
        identity for identity, row in known.items() if row["kind"] == "PositionFill"
    }:
        raise OutcomeInvalid(
            "every financial fill requires exactly one position posting"
        )
    count = metadata["original_nonzero_fill_count"]
    if count is None:
        raise OutcomeUnavailable("original nonzero fill counter is unknown")
    if count != len(fills):
        raise OutcomeInvalid("original native fill population counter mismatch")
    return tuple(fills)


def _links(pages, fills, known):
    joined, keys = set(), set()
    for row in pages.rows("carry.execution_links"):
        key = row["order_id"], row["report_id"]
        if key in keys:
            raise OutcomeInvalid("duplicate native order/report link")
        keys.add(key)
        identity, source = row["operation_id"], row["source_id"]
        if identity is None and source is None:
            continue
        if identity is None or source is None:
            raise OutcomeUnavailable("nullable financial order link cannot be inferred")
        operation = known.get(identity)
        if (
            operation is None
            or operation["kind"] != "PositionFill"
            or source != identity
            or identity in joined
        ):
            raise OutcomeInvalid(
                "native order link contradicts original financial fill"
            )
        joined.add(identity)
    if joined != {fill.operation_id for fill in fills}:
        raise OutcomeUnavailable(
            "complete explicit order-to-financial fill links required"
        )


def _cash(
    pages,
    operations,
    known,
    fills,
    resources,
    account,
    currency,
    opening,
    terminal,
    *,
    funding=None,
):
    funding_fee_rows, funding_postings = set(), {}
    if funding is not None:
        from .financial_funding_attribution import FinancialFundingAttributionV1

        if type(funding) is not FinancialFundingAttributionV1:
            raise OutcomeInvalid("exact financial funding attribution required")
        funding.validate()
        if funding.pages_identity != pages.identity or (
            funding.account,
            funding.currency,
        ) != (account, currency):
            raise OutcomeInvalid("funding cash pages/owner/currency identity mismatch")
        funding_fee_rows = {row["operation_row"] for row in pages.rows("account.fees")}
    balances, deltas, previous = {"Available": opening, "Reserved": 0}, {}, -1
    for row in pages.rows("account.cash_postings"):
        operation = known.get(row["operation_id"])
        if (
            operation is None
            or row["account"] != account
            or row["currency"] != currency
            or any(
                row[name] != operation[name]
                for name in (
                    "source_event_id",
                    "economic_at",
                    "available_at",
                    "definition_revision",
                )
            )
        ):
            raise OutcomeInvalid("native cash operation/owner/currency/clock mismatch")
        bucket = row["bucket"]
        if bucket not in balances:
            raise OutcomeUnavailable("only Available/Reserved cash journals supported")
        is_funding = funding is not None and operation["kind"] == "SettledCashflow"
        if is_funding:
            identity = operation["operation_id"]
            funding_postings[identity] = funding_postings.get(identity, 0) + 1
            if bucket != "Available" or funding_postings[identity] > 1:
                raise OutcomeInvalid(
                    "funding cash root needs its unique Available posting"
                )
        explicit_zero_funding = (
            is_funding
            and operation["channel"] == "Funding"
            and operation["count"] == 0
            and operation["row"] not in funding_fee_rows
        )
        if (
            operation["row"] < previous
            or row["before_count"] != balances[bucket]
            or row["before_count"] == row["after_count"]
            and not explicit_zero_funding
        ):
            raise OutcomeInvalid("native cash bucket journal order/continuity mismatch")
        if bucket == "Reserved" and min(row["before_count"], row["after_count"]) < 0:
            raise OutcomeInvalid("negative recorded Reserved cash")
        change = row["after_count"] - row["before_count"]
        deltas.setdefault(row["operation_id"], {"Available": 0, "Reserved": 0})[
            bucket
        ] += change
        balances[bucket] = row["after_count"]
        previous = operation["row"]
    by_fill = {fill.operation_id: fill for fill in fills}
    reservation_deltas, funding_total = {}, 0
    # Roll forward only source-assigned Reserved postings, never spending decisions.
    for operation in operations:
        identity, kind = operation["operation_id"], operation["kind"]
        changes = deltas.get(identity, {"Available": 0, "Reserved": 0})
        reserved = changes["Reserved"]
        fill = by_fill.get(identity)
        expected = (
            0
            if fill is None
            else (
                fill.after_realized_count - fill.before_realized_count - fill.fee_count
            )
        )
        if funding is not None and kind == "SettledCashflow":
            if operation["channel"] != "Funding":
                raise OutcomeUnavailable("other cash channels are not funding")
            if (operation["account"], operation["currency"]) != (account, currency):
                raise OutcomeInvalid("native funding operation owner/currency mismatch")
            if operation["row"] in funding_fee_rows:
                raise OutcomeUnavailable(
                    "funding-event fees require separate cost membership"
                )
            # Cash roots retain signed correction deltas, not final payment amounts.
            expected = operation["count"]
            funding_total += expected
        if sum(changes.values()) != expected:
            raise OutcomeInvalid(
                "per-operation Available+Reserved realized/fee mismatch"
            )
        members = resources.get(operation["row"], ())
        if kind == "Reserve":
            token = operation["reservation_id"]
            amount = sum(row["count"] for row in members)
            if token in reservation_deltas or not members or reserved != amount:
                raise OutcomeInvalid("native Reserve resource/journal mismatch")
            reservation_deltas[token] = reserved
        elif kind == "Release":
            token = operation["reservation_id"]
            if reserved > 0 or reservation_deltas.get(token, 0) + reserved != 0:
                raise OutcomeInvalid("native Release resource/journal mismatch")
            if token in reservation_deltas:
                reservation_deltas[token] = 0
        elif operation["reservation_use_id"] is None:
            if reserved:
                raise OutcomeInvalid("unreserved fill changes Reserved cash")
        else:
            token = operation["reservation_use_id"]
            if token not in reservation_deltas:
                raise OutcomeUnavailable(
                    "reservation use needs complete native resource origin"
                )
            remaining = reservation_deltas[token] + reserved
            required = sum(row["count"] for row in members)
            if reserved > 0 or remaining < 0 or remaining != required:
                raise OutcomeUnavailable(
                    "reservation consumption/remainder semantics are unsupported"
                )
            reservation_deltas[token] = remaining
    if funding is not None and funding_total != funding.funding_count:
        raise OutcomeInvalid(
            "native Funding-channel cash and attribution do not reconcile"
        )
    if balances != {"Available": terminal, "Reserved": 0} or any(
        reservation_deltas.values()
    ):
        raise OutcomeInvalid("native terminal cash/resources do not reconcile journals")
    return sum(sum(value.values()) for value in deltas.values())


def project_order_financial_pages(
    pages, *, reporting_currency
) -> FinancialRecordedProjectionV1:
    """Normalize unchanged complete native order pages into existing exact episodes."""
    if type(pages) is not FinancialAuditPagesV1:
        raise OutcomeInvalid("exact FinancialAuditPagesV1 required")
    pages.validate()
    metadata = pages.metadata()
    if (
        metadata["capture_status"] != "COMPLETE"
        or metadata["financial_status"] != "COMPLETE"
    ):
        raise OutcomeUnavailable(
            "complete capture and COMPLETE financial status required"
        )
    _unsigned(reporting_currency, "reporting currency", 16)
    _context(pages, metadata)
    accounts, currencies = (
        pages.rows("account.plan_accounts"),
        pages.rows("account.plan_currencies"),
    )
    if len(accounts) != 1 or len(currencies) != 1:
        raise OutcomeUnavailable(
            "one physical account and declared native currency required"
        )
    account, currency = accounts[0]["account"], currencies[0]["currency"]
    _unsigned(account, "account", 32)
    if currency != 0:
        raise OutcomeInvalid("singleton declared native currency must be index zero")
    if reporting_currency != currency:
        raise OutcomeUnavailable(
            "reporting currency requires recorded conversion authority"
        )
    units = tuple(
        tuple(
            row[name]
            for name in (
                "instrument",
                "settlement",
                "quantity_quantum",
                "multiplier",
                "product",
                "price_domain",
            )
        )
        for row in pages.rows("account.plan_instruments")
    )
    instruments = _instruments(units, currency)
    opening_positions = _position_rows(
        pages.rows("account.opening_positions"), account, instruments, opening=True
    )
    terminal_positions = _position_rows(
        pages.rows("account.terminal_positions"), account, instruments
    )
    _discharged(pages, account, currency)
    opening = _balance(pages.rows("account.opening_balances"), account, currency)
    terminal = _balance(pages.rows("account.terminal_balances"), account, currency)
    for row in pages.rows("account.discrepancies"):
        if (
            row.get("account", account) != account
            or row.get("currency", currency) != currency
        ):
            raise OutcomeInvalid("native diagnostic account/currency mismatch")
    operations, known = _operations(
        pages, metadata, account, accounts[0]["maximum_operations"]
    )
    fees, resources = _members(pages, operations, currency)
    fills = _fills(pages, metadata, known, fees, account, currency, instruments)
    _links(pages, fills, known)
    projection = project_financial_position_episodes(
        fills,
        currency=currency,
        opening_ns=metadata["declared_opening_at"],
        closing_ns=metadata["requested_as_of"],
        opening_positions=opening_positions,
    )
    if (
        projection.terminal_positions != terminal_positions
        or projection.gross_count
        != (
            sum(row[3] for row in terminal_positions)
            - sum(row[3] for row in opening_positions)
        )
    ):
        raise OutcomeInvalid("actual terminal inventory/realized count mismatch")
    cash_delta = _cash(
        pages, operations, known, fills, resources, account, currency, opening, terminal
    )
    if cash_delta != terminal - opening or cash_delta != projection.net_count:
        raise OutcomeInvalid("global Available+Reserved exact conservation failed")
    return FinancialRecordedProjectionV1(
        account=account,
        currency=currency,
        quantum=currencies[0]["quantum"],
        rounding=currencies[0]["rounding"],
        instruments=units,
        opening_available_count=opening,
        terminal_available_count=terminal,
        projection=projection,
    )
