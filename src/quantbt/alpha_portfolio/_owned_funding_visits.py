"""Use the native BAR agenda as the ordering witness for shared fixing lots."""

from collections import defaultdict

from ..core.carry import BAR1M_INTRAMINUTE_FUNDING_CAPABILITY
from ..core.outcome_source import OutcomeInvalid, OutcomeUnavailable


def _check_visit(dispatch, visit):
    raw = dispatch.events.get(visit["source_event_id"])
    execution = dispatch.events.get(visit["visit_event_id"])
    if (
        not raw
        or not execution
        or any(
            raw[k] != visit["source_" + k]
            for k in ("economic_at", "available_at", "received_at")
        )
        or any(raw[k] != visit[k] for k in ("source_id", "source_sequence"))
        or execution["actor"] != "Exchange"
        or execution["role"] != "order"
        or execution["dispatch_ordinal"] != visit["visit_dispatch"]
        or execution["economic_at"] != visit["booked_at"]
        or execution["available_at"] != visit["booked_at"]
        or execution["received_at"] != visit["received_at"]
        or visit["received_at"] < max(visit["booked_at"], raw["received_at"])
    ):
        raise OutcomeInvalid("BAR funding visit differs from its native dispatch")


def funding_visits(request, native, dispatch, pages):
    """Bind every original and revision before using any allocation."""
    if (
        BAR1M_INTRAMINUTE_FUNDING_CAPABILITY
        not in request.handshake.required_capabilities
    ):
        return None
    reader = getattr(native, "modeled_bar_funding_episodes_v1", None)
    page = reader() if callable(reader) else None
    if not page:
        raise OutcomeUnavailable("BAR funding needs the received native fixing visits")
    if (
        page.get("schema") != "quantbt.modeled_bar_funding_episodes.v1"
        or page.get("evidence_class") != "modeled_path"
    ):
        raise OutcomeInvalid("unexpected BAR funding evidence")
    bills = {row["payment_id"]: row for row in pages.rows("carry.funding_payments")}
    totals = defaultdict(int)
    latest = {}
    for row in page["rows"]:
        payment = row["payment_event_id"]
        previous = latest.get(payment)
        fixing, settlement = row["fixing"], row["settlement"]
        _check_visit(dispatch, fixing)
        _check_visit(dispatch, settlement)
        if (
            payment not in bills
            or fixing["source_event_id"] != bills[payment]["entitlement"]
            or fixing["visit_dispatch"] >= settlement["visit_dispatch"]
            or (
                previous is None
                and (row["revision"] != 0 or settlement["source_event_id"] != payment)
            )
            or (
                previous is not None
                and (
                    row["revision"] != previous["revision"] + 1
                    or previous["fixing"] != fixing
                    or previous["settlement"]["visit_dispatch"]
                    >= settlement["visit_dispatch"]
                )
            )
        ):
            raise OutcomeInvalid(
                "BAR funding has inconsistent fixing or revision order"
            )
        totals[payment] += row["amount_count"]
        latest[payment] = row
    if latest.keys() != bills.keys() or any(
        totals[k] != bill["amount"] or latest[k]["revision"] != bill["revision"]
        for k, bill in bills.items()
    ):
        raise OutcomeInvalid("BAR funding visits differ from settled bills")
    return latest
