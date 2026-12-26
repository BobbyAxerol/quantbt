"""Static limits for overlapping NET reductions and allocation of actual mandates."""

from collections import defaultdict
from dataclasses import dataclass

from ..core.outcome_source import OutcomeInvalid
from .netted_risk_attribution import split_counts


# fills.rs and depth_fills.rs encode a canceled remainder in the last fill.
# Credit cancellation instead emits its own terminal report.
COMBINED_CANCELLATIONS = frozenset({
    "IMMEDIATE_REMAINDER_CANCELED", "REDUCE_ONLY_REMAINDER_CANCELED",
    "NO_TRADABLE_REMAINDER", "STP_CANCEL_TAKER", "STP_CANCEL_BOTH",
})


def opening_books(rows):
    books = defaultdict(dict)
    if type(rows) is not tuple:
        raise ValueError("opening splits must be immutable")
    for row in rows:
        if type(row) is not tuple or len(row) != 4:
            raise ValueError("expected account, instrument, alpha and signed opening lots")
        account, instrument, alpha, lots = row
        if (
            type(account) is not int
            or type(instrument) is not int
            or type(alpha) is not str
            or not alpha
            or alpha != alpha.strip()
            or type(lots) is not int
            or not lots
            or alpha in books[account, instrument]
        ):
            raise ValueError("invalid or duplicate opening split")
        books[account, instrument][alpha] = lots
    return books


def reduction_limits(roots, owners, initial, commands, maxima, *, dynamic=False):
    """Reserve the highest requested TOTAL once per order, never add amend leaves."""
    limits = defaultdict(lambda: defaultdict(int))
    for order, cmd in commands.items():
        root = roots[order]
        if dynamic:
            limits[root.key][root.owner] += maxima[order]
            continue
        if len(owners[root.key]) < 2:
            continue
        owned = initial.get(root.key, {}).get(root.owner, 0)
        if cmd.demand_unit != "lots" or maxima.get(order) is None or owned * cmd.side >= 0:
            raise ValueError("shared reductions cannot consume unconfirmed or foreign opening lots")
        limits[root.key][root.owner] += maxima[order]
        if limits[root.key][root.owner] > abs(owned):
            raise ValueError("shared reductions exceed the owner's uncommitted opening lots")
    return limits


@dataclass(frozen=True, slots=True)
class OwnerPortion:
    owner: str
    signed_lots: int
    physical_realized_count: int
    fees: tuple[tuple[int, int], ...]


def forced_lots(lots, held):
    """Only actual pre-fill exposure can affect allocation, never future amendments."""
    weights = tuple((alpha, abs(value)) for alpha, value in sorted(held.items()))
    total = sum(weight for _, weight in weights)
    if any(value * lots > 0 for value in held.values()) or abs(lots) > total:
        raise OutcomeInvalid("maintenance exceeds authorized physical exposure")
    return tuple((alpha, n) for alpha, n in split_counts(lots, weights, total) if n)


def portions(lots, assigned, realized, fees):
    weights = tuple((alpha, abs(size)) for alpha, size in assigned)
    values = dict(split_counts(realized, weights, abs(lots)))
    charges = defaultdict(list)
    for currency, count in fees:
        for alpha, amount in split_counts(count, weights, abs(lots)):
            charges[alpha].append((currency, amount))
    return tuple(OwnerPortion(alpha, size, values[alpha], tuple(charges[alpha])) for alpha, size in assigned)


def _release_receipt(order, terminals, cancels):
    """A pending cancellation may acknowledge the same completion or final fill."""
    if len(terminals) == 1:
        return terminals[0]
    # The matching engine may cancel an unfilled FOK at the same
    # instant as a client cancel is sent. Only the latter names a cancel
    # command. Both reports must independently pass the authority check.
    completions = [r for r in terminals if (order, r.command_id) not in cancels]
    if len(completions) != 1:
        raise OutcomeInvalid(f"duplicate terminal receipt for order {order}")
    completion, = completions
    seen = {completion.command_id}
    for ack in terminals:
        if ack is completion:
            continue
        sent = cancels.get((order, ack.command_id))
        if (
            ack.kind != "Canceled"
            or ack.command_id in seen
            or sent is None
            or not sent <= completion.economic_at <= ack.economic_at
            or ack.revision_id != completion.revision_id
            or ack.filled != completion.filled
        ):
            raise OutcomeInvalid(f"duplicate terminal receipt for order {order}")
        seen.add(ack.command_id)
    return min(terminals, key=lambda r: r.received_at)


def _validate_terminal_authority(order, history, commands):
    """Native report IDs sequence acceptance, even if receipt delivery is delayed."""
    active = None
    for receipt in sorted(history, key=lambda row: row.report.report_id):
        report = receipt.report
        command = commands.get((order, report.command_id))
        if command is None or command.economic_at > report.economic_at:
            raise OutcomeInvalid(f"unrelated terminal authority for order {order}")
        cmd = command.command
        if report.kind in ("Accepted", "Amended"):
            action = "place" if report.kind == "Accepted" else "amend"
            if cmd.action != action or cmd.revision_id != report.revision_id:
                raise OutcomeInvalid(f"invalid accepted revision authority for order {order}")
            active = cmd
            continue
        # Explicit cancel ACKs cite the cancel request. Expiry and automatic
        # cancellation cite the command that established the effective terms.
        explicit = report.kind == "Canceled" and receipt.reason is None
        if (active is None or report.revision_id != active.revision_id
                or (cmd.action != "cancel" if explicit else cmd.command_id != active.command_id)):
            raise OutcomeInvalid(f"invalid terminal authority for order {order}")


def validate_received_rights(
    commands, roots, initial, reports, reductions, budgets, *, release_terminal=False, release_completed=False,
):
    """Validate a sealed replay before exposing its result to any consumer.

    Reserve each order's highest requested total. Both release policies
    refund confirmed cancellations and expiries. V2 also releases the unused
    high-water reservation when the accepted total has fully executed. A terminal
    ACK includes cumulative filled lots, even if a fill report arrives late.
    An amend can acquire extra rights only from fills already received
    strictly before that command. New receipts cannot repair past deficits.
    """
    inventory = defaultdict(int)
    for key, book in initial.items():
        for alpha, lots in book.items():
            inventory[key, alpha] = abs(lots)
    # Commands sort before receipts at equal timestamps. Thus an ACK at t
    # cannot fund a new request at t, regardless of tape or report ordering.
    demand, credit, refund = range(3)
    events = []
    actual = defaultdict(int)
    terminals = defaultdict(list)
    cancels = {}
    history = defaultdict(list)
    by_command = {}
    for receipt in reports.values():
        root = roots[receipt.root_order_id]
        if release_terminal and receipt.order_id in reductions:
            actual[receipt.order_id] += abs(receipt.signed_lots)
            report = receipt.report
            combined = report.kind == "Filled" and receipt.reason in COMBINED_CANCELLATIONS
            completed = release_completed and report.terminal and report.kind in ("Filled", "Amended")
            if combined and (not report.terminal or report.fill_delta <= 0):
                raise OutcomeInvalid("invalid combined terminal fill")
            if combined or completed:
                history[receipt.order_id].append(receipt)
                terminals[receipt.order_id].append(report)
            elif report.kind in ("Accepted", "Amended", "Canceled", "Expired"):
                history[receipt.order_id].append(receipt)
            if report.kind in ("Canceled", "Expired"):
                if report.working or report.fill_delta:
                    raise OutcomeInvalid(f"inconsistent terminal quantities for order {receipt.order_id}")
                if report.terminal:
                    terminals[receipt.order_id].append(report)
        # Protected parents and their exits stay in their own tree. Neither
        # a mandatory close nor a manual close grants new ordinary rights.
        if (receipt.signed_lots and root.first == root.last
                and not root.forced and receipt.order_id not in reductions):
            events.append((receipt.report.received_at, credit, receipt.order_id, abs(receipt.signed_lots)))
    for row in commands:
        cmd = row.command
        if release_terminal and cmd.order_id in reductions:
            by_command[cmd.order_id, cmd.command_id] = row
        if cmd.action == "cancel":
            cancels[cmd.order_id, cmd.command_id] = row.economic_at
        if cmd.order_id in reductions and cmd.action in ("place", "amend"):
            events.append((row.economic_at, demand, cmd.order_id, cmd.demand_count))
    for order, rows in terminals.items():
        report = _release_receipt(order, rows, cancels)
        _validate_terminal_authority(order, history[order], by_command)
        if report.kind in ("Filled", "Amended"):
            terms = by_command[order, report.command_id].command
            if report.filled > terms.demand_count:
                raise OutcomeInvalid("terminal quantity exceeds accepted total")
            if report.filled < terms.demand_count and not any(
                row.report is report and row.reason in COMBINED_CANCELLATIONS for row in history[order]
            ):
                raise OutcomeInvalid("terminal completion differs from accepted total")
        events.append((report.received_at, refund, order, report.filled))
    maximum = defaultdict(int)
    closed = {}
    for at, event, order, amount in sorted(events):
        root = roots[order]
        key = root.key, root.owner
        if event == credit:
            inventory[key] += amount
        elif order in closed:
            raise OutcomeInvalid(f"duplicate terminal receipt or amendment after terminal for order {order}")
        elif event == refund:
            if order not in maximum or not 0 <= amount <= maximum[order]:
                raise OutcomeInvalid(f"invalid terminal reduction count for order {order}")
            inventory[key] += maximum[order] - amount
            closed[order] = amount
        elif amount > maximum[order]:
            inventory[key] -= amount - maximum[order]
            maximum[order] = amount
            # Keep headroom for all committed mandates on this physical
            # side, even when their future depth or final allocation is zero.
            if inventory[key] < budgets.get(root.key, 0):
                raise OutcomeInvalid(f"insufficient received owner lots for order {order} at {at}")
    # Audit conservation only after the chronological sweep. Later reports
    # can invalidate a history, never supply rights to an earlier decision.
    for order, filled in closed.items():
        if actual[order] != filled:
            raise OutcomeInvalid(f"terminal reduction and actual fills disagree for order {order}")
