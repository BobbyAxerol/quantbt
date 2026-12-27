"""Conserved order receipts and per-settlement funding attribution."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass, replace
from fractions import Fraction

from ..core.financial_funding_dispatch import FundingDispatch
from ..core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from .netted_risk_attribution import NettedFundingAllocationV1, _audit, _payments
from ._owned_funding_visits import funding_visits
from ._reduction_rights import COMBINED_CANCELLATIONS, OwnerPortion, forced_lots, portions, validate_received_rights
from .order_feedback import ReceivedOrderReport


@dataclass(frozen=True, slots=True)
class OwnedReceipt:
    owner: str | None
    root_order_id: int
    order_id: int
    instrument: int
    position_side: str
    settlement: int
    forced: bool
    report: ReceivedOrderReport
    reason: str | None
    physical_realized_count: int = 0
    portions: tuple[OwnerPortion, ...] = ()

    @property
    def signed_lots(self):
        return self.report.side * self.report.fill_delta if self.report.fill_delta else 0


@dataclass(frozen=True, slots=True)
class OwnedFunding:
    account: int
    instrument: int
    position_side: str
    settlement: int
    payment: NettedFundingAllocationV1


@dataclass(frozen=True, slots=True)
class SharedOrderResultV1:
    physical: object
    plan_identity: str
    execution_identity: str
    audit_identity: str
    clock_identity: str
    receipts: tuple[OwnedReceipt, ...]
    funding: tuple[OwnedFunding, ...]
    opening_at: int
    # account, instrument, position side, owner, signed lots
    opening: tuple[tuple[int, int, str, str, int], ...]

    def received_lots(self, at_ns: int):
        """Client projection. Never substitute terminal risk or working quantities here."""
        if type(at_ns) is not int or at_ns < self.opening_at:
            raise ValueError("expected integer receipt cutoff at or after opening")
        held = {row[:4]: row[4] for row in self.opening}
        for row in self.receipts:
            if row.report.received_at <= at_ns:
                for part in row.portions:
                    held[row.report.account, row.instrument, row.position_side, part.owner] += part.signed_lots
        return held


def _reports(output, roots, component):
    kinds = dict(dict(output.enum_schema)["report_kind"])
    starts = sorted(roots)
    result = {}
    for (
        ids,
        id_mask,
        codes,
        times,
        keys,
        valid,
        side,
        side_valid,
        quantities,
        mask,
        delta,
        price,
        price_valid,
        reason,
    ) in zip(
        output.report_ids.reshape(-1, 6),
        output.report_ids_valid.reshape(-1, 6),
        output.report_codes.reshape(-1, 2),
        output.report_times.reshape(-1, 3),
        output.report_keys.reshape(-1, 2),
        output.report_keys_valid.reshape(-1, 2),
        output.report_sides,
        output.report_sides_valid,
        output.report_quantities.reshape(-1, 5),
        output.report_quantities_valid.reshape(-1, 5),
        output.report_fill_delta_lots,
        output.report_fill_price_ticks,
        output.report_fill_price_valid,
        output.report_reasons,
        strict=True,
    ):
        rid, order, task, command, revision, _ = map(int, ids)
        index = bisect_right(starts, order) - 1
        if not all(id_mask[:2]) or rid in result or index < 0 or order > roots[starts[index]].last:
            raise OutcomeInvalid("duplicate report or unowned order")
        root = roots[starts[index]]
        account, instrument, position_side = root.key
        economic, available, received = map(int, times)
        if (
            id_mask[2]
            and task != root.task
            or valid[0]
            and int(keys[0]) != root.symbol
            or valid[1]
            and int(keys[1]) != account
            or not economic <= available <= received
        ):
            raise OutcomeInvalid("report differs from owner, instrument or clock")
        if not id_mask[3] or not id_mask[4]:
            raise OutcomeInvalid("missing command or revision authority in order report")
        kind = kinds[int(codes[0])]
        if (
            kind == "Corrected"
            or (kind == "Filled") != bool(delta)
            or delta
            and (delta < 0 or not price_valid or not side_valid or side not in (-1, 1))
        ):
            raise OutcomeUnavailable("original, priced native order fills required")
        if kind == "Filled" and reason in COMBINED_CANCELLATIONS and (
            not all(mask[:4]) or quantities[2] != 0 or quantities[3] <= 0
            or int(quantities[0]) != int(quantities[1]) + int(quantities[3])
        ):
            raise OutcomeInvalid("inconsistent terminal fill remainder")
        report = ReceivedOrderReport(
            rid,
            command,
            revision,
            kind,
            economic,
            available,
            received,
            account,
            root.symbol,
            int(side) if side_valid else None,
            int(quantities[1]) if mask[1] else None,
            int(quantities[2]) if mask[2] else None,
            int(delta),
            int(price) if price_valid else None,
        )
        result[rid] = OwnedReceipt(
            root.owner,
            root.first,
            order,
            instrument,
            position_side,
            component.instruments[instrument].settlement,
            root.forced,
            report,
            reason,
        )
    return result


def _wallets(component, pages):
    # Verify the physical journal including idle wallets, reserve transfers and rebates.
    buckets = ("available", "reserved", "locked", "principal", "interest", "receivable", "payable")
    counts = {
        (account, currency, name): amount
        for account, currency, values in component.opening_balances
        for name, amount in zip(buckets, values, strict=True)
    }
    for row in pages.rows("account.cash_postings"):
        key = row["account"], row["currency"], row["bucket"].lower()
        if key[2] not in buckets or row["before_count"] != counts.get(key, 0):
            raise OutcomeInvalid("native wallet posting does not extend the previous balance")
        counts[key] = row["after_count"]
    seen = set()
    for row in pages.rows("account.terminal_balances"):
        wallet = row["account"], row["currency"]
        if wallet in seen:
            raise OutcomeInvalid("duplicate terminal wallet")
        seen.add(wallet)
        for name in buckets:
            if row[name] != counts.pop((row["account"], row["currency"], name), 0):
                raise OutcomeInvalid("native closing wallet differs from its cash postings")
    if any(counts.values()):
        raise OutcomeInvalid("nonzero wallet missing from terminal balances")


def _check_fill_origin(row, post):
    if any(row[field] != post[field] for field in ("source_event_id", "economic_at", "available_at")):
        raise OutcomeInvalid("fill posting provenance differs across physical journal rows")


def _match_posts(component, pages, dispatch, reports, held, limits, reductions):
    fees = defaultdict(list)
    for row in pages.rows("account.fees"):
        fees[row["operation_row"]].append((row["currency"], row["count"]))
    prices = {item.instrument: Fraction(item.price_quantum) for item in component.order_bundle.instruments}
    links = {}
    for row in pages.rows("carry.execution_links"):
        op = row["operation_id"]
        if op is not None:
            if op in links:
                raise OutcomeInvalid("duplicate execution link")
            links[op] = row["order_id"], row["report_id"]
    postings = {}
    for row in pages.rows("account.position_postings"):
        op = row["operation_id"]
        if op in postings:
            raise OutcomeInvalid("duplicate position posting for owned fill")
        postings[op] = row
    cash = defaultdict(lambda: defaultdict(int))
    for row in pages.rows("account.cash_postings"):
        if row["operation_id"] in postings:
            _check_fill_origin(row, postings[row["operation_id"]])
            if row["bucket"] != "Available" or row["account"] != postings[row["operation_id"]]["account"]:
                raise OutcomeUnavailable("owned fill requires available wallet settlement")
            cash[row["operation_id"]][row["currency"]] += row["after_count"] - row["before_count"]
    moves = defaultdict(list)
    used = set()
    tree_lots = defaultdict(int)
    for row in pages.rows("account.operations"):
        if row["kind"] not in ("PositionFill", "PositionFillBySide"):
            continue
        op = row["operation_id"]
        order, rid = links.get(op, (None, None))
        receipt = reports.get(rid)
        post = postings.pop(op, None)
        if not receipt or rid in used or post is None or row["parent_row"] is not None:
            raise OutcomeInvalid("expected one linked posting per owned fill")
        _check_fill_origin(row, post)
        report = receipt.report
        key = (report.account, receipt.instrument, receipt.position_side)
        lots = receipt.signed_lots
        if (
            receipt.order_id != order
            or not lots
            or lots != row["lots"]
            or key != (row["account"], row["instrument"], row.get("position_side", "net"))
            or key != (post["account"], post["instrument"], post.get("position_side", "net"))
            or Fraction(row["price"]) != report.fill_price_ticks * prices[receipt.instrument]
            or (row["economic_at"], row["available_at"]) != (report.economic_at, report.available_at)
            or post["before_lots"] != sum(held[key].values())
            or post["after_lots"] != post["before_lots"] + lots
        ):
            raise OutcomeInvalid("order, side, price, clock or lots disagree with the physical posting")
        if receipt.owner is None:
            assigned = forced_lots(lots, held[key])
        else:
            assigned = ((receipt.owner, lots),)
            before = held[key][receipt.owner]
            if (
                receipt.forced or receipt.order_id in reductions or receipt.order_id != receipt.root_order_id
            ) and (before * lots >= 0 or abs(lots) > abs(before)):
                raise OutcomeInvalid("protective fill would consume another owner's lots")
            if receipt.order_id in reductions and key in limits:
                limits[key][receipt.owner] -= abs(lots)
                if limits[key][receipt.owner] < 0:
                    raise OutcomeInvalid("fill exceeds manual reduction authority")
        parent = tree_lots[receipt.root_order_id]
        if receipt.order_id != receipt.root_order_id and (parent * lots >= 0 or abs(lots) > abs(parent)):
            raise OutcomeInvalid("protective fill exceeds its own parent remainder")
        tree_lots[receipt.root_order_id] += lots
        for owner, delta in assigned:
            held[key][owner] += delta
        moves[key].append((report.economic_at, report.available_at, dispatch.ordinals[op], assigned))
        realized = post["after_realized_native_count"] - post["before_realized_native_count"]
        wallet = cash[op]
        wallet[receipt.settlement] -= realized
        for currency, count in fees[row["row"]]:
            wallet[currency] += count
        if any(wallet.values()):
            raise OutcomeInvalid("realized cash and signed fees disagree with the native wallet")
        reports[rid] = replace(
            receipt,
            report=replace(report, fees=tuple(fees[row["row"]])),
            physical_realized_count=realized,
            portions=portions(lots, assigned, realized, fees[row["row"]]),
        )
        used.add(rid)
    if postings or used != {rid for rid, item in reports.items() if item.signed_lots}:
        raise OutcomeInvalid("incomplete owner fill coverage")
    return moves, fees


def allocate(plan, result, roots, owners, initial, limits, reductions, budgets):
    component = plan.financial_request.financial
    identity, pages, clock = _audit(result, plan.financial_request)
    _wallets(component, pages)
    dispatch = FundingDispatch(clock)
    reports = _reports(result.native.order_execution, roots, component)
    if plan.reduction_policy != "opening_only":
        validate_received_rights(
            component.order_bundle.scheduled_commands, roots, initial, reports, reductions, budgets,
            release_terminal=plan.reduction_policy in ("received_release_v1", "received_release_v2"),
            release_completed=plan.reduction_policy == "received_release_v2",
        )
    opening = {key: dict.fromkeys(sorted(roster), 0) for key, roster in owners.items()}
    for key, book in initial.items():
        opening[key].update(book)
    held = {key: book.copy() for key, book in opening.items()}
    moves, fees = _match_posts(component, pages, dispatch, reports, held, limits, reductions)
    terminal = {}
    for row in pages.rows("account.terminal_positions"):
        key = row["account"], row["instrument"], row.get("position_side", "net")
        if key in terminal:
            raise OutcomeInvalid("duplicate terminal position")
        terminal[key] = row["lots"]
    if any(sum(held.get(key, {}).values()) != terminal.get(key, 0) for key in held.keys() | terminal.keys()):
        raise OutcomeInvalid("owner positions do not reconcile to the native terminal book")
    source = () if component.carry_bundle is None else component.carry_bundle.events
    visits = funding_visits(plan.financial_request, result.native, dispatch, pages)
    funding = []
    for key, book in sorted(opening.items()):
        account, instrument, side = key
        currency = component.instruments[instrument].settlement
        for bill in _payments(
            pages,
            dispatch,
            moves[key],
            fees,
            source,
            account=account,
            instrument=instrument,
            position_side=side,
            settlement=currency,
            opening=book,
            visits=visits,
        ):
            funding.append(OwnedFunding(*key, currency, bill))
    if len(funding) != len(pages.rows("carry.funding_payments")):
        raise OutcomeInvalid("incomplete funding ownership")
    return SharedOrderResultV1(
        result,
        plan.identity,
        identity,
        pages.identity,
        clock.identity,
        tuple(sorted(reports.values(), key=lambda row: (row.report.received_at, row.report.report_id))),
        tuple(sorted(funding, key=lambda row: (row.payment.received_at, row.payment.payment_id))),
        component.order_bundle.initial_risk.frame.as_of,
        tuple((*key, owner, lots) for key, book in sorted(opening.items()) for owner, lots in book.items()),
    )
