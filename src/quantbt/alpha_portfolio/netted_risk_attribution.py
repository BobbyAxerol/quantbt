"""Attribute existing native payments and maintenance fills to virtual sleeves."""

from collections import defaultdict
from dataclasses import dataclass, replace
from fractions import Fraction

from ..core.financial_actual_clock import collect_actual_clock
from ..core.financial_execution_binding import executed_financial_binding, prepare_financial_binding
from ..core.financial_funding_dispatch import FundingDispatch
from ..core.financial_outcome_pages import collect_financial_audit_pages
from ..core.financial_transport import financial_component
from ..core.outcome_source import OutcomeInvalid, OutcomeUnavailable


def split_counts(count, weights, total):
    """Prefix rounding preserves the source total, also for signed offsets."""
    if sum(weight for _, weight in weights) != total or (not total and count):
        raise OutcomeInvalid("allocation weights do not match the native source count")
    cumulative, last = 0, 0
    output = []
    for owner, weight in weights:
        cumulative += weight
        allocated = int(Fraction(count * cumulative, total)) if total else 0
        output.append((owner, allocated - last))
        last = allocated
    return tuple(output)


@dataclass(frozen=True, slots=True)
class NettedFillAllocationV1:
    report_id: int
    order_id: int
    economic_at: int
    available_at: int
    received_at: int
    price_ticks: int
    portions: tuple[tuple[str, int, int], ...]
    forced: bool
    realized_quote_counts: tuple[tuple[str, int], ...] = ()


@dataclass(frozen=True, slots=True)
class NettedFundingAllocationV1:
    payment_id: int
    entitlement_id: int
    fixing_at: int
    economic_at: int
    received_at: int
    revision: int
    entitled_lots: tuple[tuple[str, int], ...]
    amount_counts: tuple[tuple[str, int], ...]
    fee_counts: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class NettedRiskAttributionV1:
    execution_identity: str
    audit_identity: str
    clock_identity: str
    funding: tuple[NettedFundingAllocationV1, ...]
    liquidation_fills: tuple[NettedFillAllocationV1, ...]


def _audit(result, request):
    binding = executed_financial_binding(result.metadata)
    planned = prepare_financial_binding(request)
    if binding is None or planned is None:
        raise OutcomeUnavailable("netted attribution requires a completed native audit")
    binding.validate_native(result.native)
    if (binding.request.request_identity, binding.request.transport_identity) != (
        planned.request_identity, planned.transport_identity,
    ):
        raise OutcomeInvalid("native audit does not bind the netted request")
    header = result.financial_audit_metadata()
    if header["financial_status"] != "COMPLETE" or header["groups"]["carry_package"]["status"] != "COMPLETE":
        raise OutcomeUnavailable("netted attribution needs complete native financial and carry pages")
    pages = collect_financial_audit_pages(header, result.financial_audit_page,
        maximum_pages=1024, maximum_rows=200_000, maximum_bytes=4 * 1024**2)
    clock = collect_actual_clock(result.native, binding)
    if clock is None:
        raise OutcomeUnavailable("netted attribution requires the native dispatch sidecar")
    clock.bind_pages(pages)
    return binding.result_identity, pages, clock


def _callback_sources(events):
    """Recover the legacy order wake pairs from the bound native clock.

    wake_for_order_receipt schedules one Decision per Feedback in dispatch
    order. schedule_order_actions allocates increasing ids, copies all three
    times and advances the microstep. A scheduled user slot has microstep 0.
    """
    parents, children = defaultdict(list), defaultdict(list)
    for row in events.values():
        if row["actor"] != "Client" or row["role"] != "order":
            continue
        times = (row["at_ns"], row["economic_at"], row["available_at"], row["received_at"])
        if row["phase"] == "Feedback":
            parents[times, row["microstep"] + 1].append((row["dispatch_ordinal"], row["event_id"]))
        elif row["phase"] == "Decision" and row["microstep"] > 0:
            children[times, row["microstep"]].append(row["event_id"])
    sources = {}
    for key, ids in children.items():
        receipts = parents.get(key, ())
        # Legacy parents do not themselves run the callback.
        for _, parent in receipts:
            sources[parent] = None
        if len(receipts) != len(ids):
            continue
        for child, (ordinal, parent) in zip(sorted(ids), sorted(receipts)):
            if ordinal < events[child]["dispatch_ordinal"]:
                sources[child] = parent
    return sources


def _native_movements(pages, clock, fills, transfers, *, account, instrument, price_quantum):
    known = {row.report_id: row for row in fills}
    links = {row["operation_id"]: (row["order_id"], row["report_id"])
             for row in pages.rows("carry.execution_links") if row["operation_id"] is not None}
    fees = defaultdict(list)
    for row in pages.rows("account.fees"):
        fees[row["operation_row"]].append((row["currency"], row["count"]))
    dispatch = FundingDispatch(clock)
    positions = {row["operation_id"]: row for row in pages.rows("account.position_postings")
                 if (row["account"], row["instrument"]) == (account, instrument)}
    used = set()
    movements = []
    closeouts = []
    for row in pages.rows("account.operations"):
        if row.get("account") != account or row.get("instrument") != instrument:
            continue
        if row["kind"] != "PositionFill" or row["parent_row"] is not None:
            raise OutcomeUnavailable("netted attribution needs original fills on the bound NET instrument")
        order, report_id = links.get(row["operation_id"], (None, None))
        allocation = known.get(report_id)
        actual_fees = fees[row["row"]]
        if (allocation is None or allocation.order_id != order or report_id in used
                or sum(lots for _, lots, _ in allocation.portions) != row["lots"]
                or any(currency != 0 for currency, _ in actual_fees)
                or sum(count for _, _, count in allocation.portions) != sum(count for _, count in actual_fees)
                or Fraction(row["price"]) != allocation.price_ticks * price_quantum
                or (allocation.economic_at, allocation.available_at) != (row["economic_at"], row["available_at"])):
            raise OutcomeInvalid("virtual fills differ from the native operation, clock or fee")
        movements.append((row["economic_at"], row["available_at"], dispatch.ordinals[row["operation_id"]],
                          tuple((owner, lots) for owner, lots, _ in allocation.portions)))
        if allocation.forced:
            posting = positions.get(row["operation_id"])
            if posting is None or posting["after_lots"] - posting["before_lots"] != row["lots"]:
                raise OutcomeInvalid("native closeout has no matching realized posting")
            realized = posting["after_realized_native_count"] - posting["before_realized_native_count"]
            weights = tuple((owner, abs(lots)) for owner, lots, _ in allocation.portions)
            closeouts.append(replace(allocation, realized_quote_counts=split_counts(realized, weights, abs(row["lots"]))))
        used.add(report_id)
    if used != known.keys():
        raise OutcomeInvalid("the native result is missing an allocated fill")
    generated = None
    for transfer in transfers:
        # Sequential feedback can wake the actor before a scheduled decision
        # at the same nanosecond. Only that exact callback owns the transfer.
        event_id, callback_id = transfer.decision_event_id, transfer.callback_id
        decision = dispatch.events.get(event_id) if type(event_id) is int else None
        expected = event_id
        if decision is not None and (decision["phase"] == "Feedback" or decision["microstep"] > 0):
            if generated is None:
                generated = _callback_sources(dispatch.events)
            expected = generated.get(event_id, event_id if decision["phase"] == "Feedback" else None)
        if (decision is None or expected is None or decision["actor"] != "Client" or decision["role"] != "order"
                or type(transfer.decision_at) is not int or decision["at_ns"] != transfer.decision_at
                or decision["received_at"] != transfer.decision_at
                or decision["phase"] not in ("Decision", "Feedback")
                or (callback_id is None and decision["phase"] != "Decision")
                or (callback_id is not None and (type(callback_id) is not int or callback_id != expected))):
            raise OutcomeInvalid("internal transfer lacks its native decision clock")
        movements.append((transfer.decision_at, transfer.decision_at, decision["dispatch_ordinal"],
                          ((transfer.seller, -transfer.lots), (transfer.buyer, transfer.lots))))
    return dispatch, movements, fees, closeouts


def _funding_roots(pages, fees, bill_by_event, account, settlement):
    posts = defaultdict(list)
    for row in pages.rows("account.cash_postings"):
        if row["account"] == account and row["currency"] == settlement and row["bucket"] == "Available":
            posts[row["operation_id"]].append(row["after_count"] - row["before_count"])
    amount_by_bill, fees_by_bill = defaultdict(int), defaultdict(int)
    for row in pages.rows("account.operations"):
        bill_id = bill_by_event.get(row["correlation_id"])
        if bill_id is None or row.get("account") != account:
            continue
        posting = posts[row["operation_id"]]
        if row["kind"] == "SettledCashflow" and row["channel"] == "Funding":
            if row["currency"] != settlement or posting != [row["count"]]:
                raise OutcomeInvalid("native funding cash does not reconcile to its posting")
            amount_by_bill[bill_id] += row["count"]
        elif row["kind"] == "Fee":
            costs = fees[row["row"]]
            count = sum(value for _, value in costs)
            if any(currency != settlement for currency, _ in costs) or sum(posting) != -count:
                raise OutcomeInvalid("native funding fee does not reconcile to its posting")
            fees_by_bill[bill_id] += count
    return amount_by_bill, fees_by_bill


def _payments(pages, dispatch, moves, fees, source, *, account, instrument, opening,
              position_side="net", settlement=0, visits=None):
    entitlements = {row["entitlement_id"]:row for row in pages.rows("carry.entitlements")
                    if (row["account"], row["instrument"]) == (account, instrument)
                    and row.get("position_side", "net") == position_side}
    payments = tuple(row for row in pages.rows("carry.funding_payments") if row["entitlement"] in entitlements)
    payment_ids = {row["payment_id"] for row in payments}
    original_bills = {event.event_id for event in source if event.kind == "funding_payment"
                      and event.event_id in payment_ids}
    corrections = {(event.payload[0], event.revision): event.event_id for event in source
                   if event.kind == "funding_correction" and event.payload[0] in payment_ids}
    bill_by_event = {**{item: item for item in original_bills},
                     **{correction: bill for (bill, _), correction in corrections.items()}}
    amounts, fee_counts = _funding_roots(pages, fees, bill_by_event, account, settlement)
    allocations = []
    for bill in payments:
        event_id, fixing_id = bill["payment_id"], bill["entitlement"]
        event, boundary = dispatch.events.get(event_id), dispatch.events.get(fixing_id)
        entitlement = entitlements[fixing_id]
        if event_id not in original_bills or event is None or boundary is None or not entitlement["paid"]:
            raise OutcomeUnavailable("native funding bill and fixing need their complete source clocks")
        same_tick = any(economic == boundary["economic_at"] for economic, _, _, _ in moves)
        fix = dispatch.fixing(boundary, same_tick=same_tick)
        episode = None if visits is None else visits[event_id]
        if episode is not None and (
            episode["account"], episode["instrument"], episode["position_side"],
            episode["settlement_currency"], episode["eligible_lots"]
        ) != (account, instrument, position_side, settlement, entitlement["lots"]):
            raise OutcomeInvalid("BAR funding belongs to another physical book")
        held = dict(opening)
        for economic, available, ordinal, lots in moves:
            # Modeled postings share the close timestamp. Only the staged
            # exchange visit orders fills, fixing and maintenance inside it.
            if episode is not None:
                eligible = ordinal < episode["fixing"]["visit_dispatch"]
            else:
                eligible = (economic < fix.economic_at or (
                    economic == fix.economic_at and fix.includes_economic_tick
                )) and available <= fix.available_at and fix.observed(available, ordinal)
            if eligible:
                for owner, delta in lots:
                    held[owner] += delta
        native_lots = entitlement["lots"]
        if sum(held.values()) != native_lots or amounts[event_id] != bill["amount"]:
            raise OutcomeInvalid("virtual fixing exposure or payment differs from the native ledger")
        # The effective funding vintage retains its own report clock.
        latest = (event if bill["revision"] == 0 else
                  dispatch.events.get(corrections.get((event_id, bill["revision"]))))
        if latest is None:
            raise OutcomeUnavailable("latest booked funding revision has no native dispatch")
        booked, received = latest["economic_at"], latest["received_at"]
        if episode is not None:
            payment = episode["settlement"]
            if payment["source_event_id"] != latest["event_id"]:
                raise OutcomeInvalid("BAR funding settlement differs from its revision")
            booked, received = payment["booked_at"], payment["received_at"]
        weights = tuple(sorted(held.items()))
        allocations.append(NettedFundingAllocationV1(event_id, fixing_id, fix.economic_at, booked,
            received, bill["revision"], weights, split_counts(amounts[event_id], weights, native_lots),
            split_counts(fee_counts[event_id], weights, native_lots)))
    return tuple(allocations)


def validate_books(opening, opening_mark, closing, fills, transfers):
    """Rebuild owner quantities and cost flows independently of mutable balances."""
    held = dict(opening)
    traded = {owner: -opening_mark * lots for owner, lots in opening.items()}
    charged = dict.fromkeys(opening, 0)
    for transfer in transfers:
        held[transfer.seller] -= transfer.lots
        held[transfer.buyer] += transfer.lots
        value = transfer.lots * transfer.price_ticks
        traded[transfer.seller] += value
        traded[transfer.buyer] -= value
    for fill in fills:
        for owner, lots, fee in fill.portions:
            held[owner] += lots
            traded[owner] -= fill.price_ticks * lots
            charged[owner] += fee
    if any((book.trade_value_tick_lots, book.quote_fee_counts) != (traded[owner], charged[owner])
           for owner, book in closing.items()):
        raise OutcomeInvalid("virtual trade value or signed fees differ from the allocation history")
    if held != {owner: row.lots for owner, row in closing.items()}:
        raise OutcomeInvalid("virtual positions differ from the allocation history")
    return held


def funding_and_closeout_attribution(request, result, *, account, instrument, opening, closing, fills, transfers,
                                     opening_mark, audit=None):
    """Read the ledger once. All resulting amounts are virtual attribution."""
    identity, pages, clock = _audit(result, request) if audit is None else audit
    component = financial_component(request)
    source = () if component.carry_bundle is None else component.carry_bundle.events
    binding = next(row for row in component.order_bundle.instruments if row.instrument == instrument)
    dispatch, moves, fees, closeouts = _native_movements(pages, clock, fills, transfers, account=account,
        instrument=instrument, price_quantum=Fraction(binding.price_quantum))
    held = validate_books(opening, opening_mark, closing, fills, transfers)
    native_close = sum(row["lots"] for row in pages.rows("account.terminal_positions")
                       if (row["account"], row["instrument"]) == (account, instrument))
    if sum(held.values()) != native_close:
        raise OutcomeInvalid("attributed terminal lots do not reconcile to the physical position")
    funding = _payments(pages, dispatch, moves, fees, source, account=account, instrument=instrument, opening=opening)
    return NettedRiskAttributionV1(identity, pages.identity, clock.identity, funding, tuple(closeouts))
