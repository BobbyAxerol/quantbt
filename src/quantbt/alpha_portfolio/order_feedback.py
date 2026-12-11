"""Received-only order quantities and actual fills for portfolio intents."""
from dataclasses import dataclass

from ..contracts._shared import ContractError


@dataclass(frozen=True, slots=True)
class ReceivedOrderReport:
    report_id: int
    command_id: int
    revision_id: int
    kind: str
    economic_at: int
    available_at: int
    received_at: int
    account: int | None
    symbol: int | None
    side: int | None
    filled: int | None
    working: int | None
    fill_delta: int
    fill_price_ticks: int | None
    fees: tuple[tuple[int, int], ...] = ()

    @property
    def terminal(self):
        if self.filled is None or self.working is None:
            return False
        return self.working == 0 and self.kind in {"Filled", "Canceled", "Expired", "Amended"}


def received_order_reports(view, order_ids, *, include_fees=False):
    """Read one native decision snapshot, preserving unavailable absolute lots."""
    reports = {order_id: [] for order_id in order_ids}
    if not reports:
        return reports
    fees = {}
    if include_fees:
        for key, currency, count in zip(view.received_report_fee_report_ids,
                                        view.received_report_fee_currencies,
                                        view.received_report_fee_counts, strict=True):
            fees.setdefault(int(key), []).append((int(currency), int(count)))
    kinds = dict(dict(view.enum_schema)["report_kind"])
    for ids, codes, times, keys, keys_valid, side, side_valid, lots, valid, delta, price, price_valid in zip(
        view.received_report_ids.reshape(-1, 6),
        view.received_report_codes.reshape(-1, 2),
        view.received_report_times.reshape(-1, 3),
        view.received_report_keys.reshape(-1, 2),
        view.received_report_keys_valid.reshape(-1, 2),
        view.received_report_sides,
        view.received_report_sides_valid,
        view.received_report_quantities.reshape(-1, 5),
        view.received_report_quantities_valid.reshape(-1, 5),
        view.received_report_fill_delta_lots,
        view.received_report_fill_price_ticks,
        view.received_report_fill_price_valid,
        strict=True,
    ):
        report_id, order_id, _, command_id, revision_id, _ = map(int, ids)
        if order_id not in reports:
            continue
        economic_at, available_at, received_at = map(int, times)
        if not economic_at <= available_at <= received_at <= view.received_at:
            raise ContractError("INVALID_NATIVE_RECEIPT", "frontier", "order report clock exceeds receipt cutoff")
        reports[order_id].append(ReceivedOrderReport(
            report_id, command_id, revision_id, kinds[int(codes[0])], economic_at, available_at, received_at,
            int(keys[1]) if keys_valid[1] else None, int(keys[0]) if keys_valid[0] else None,
            int(side) if side_valid else None,
            int(lots[1]) if valid[1] else None, int(lots[2]) if valid[2] else None,
            int(delta), int(price) if price_valid else None, tuple(fees.get(report_id, ())),
        ))
    return reports


def actual_entry_basis(reports):
    """Return native incremental fill lots and tick-lots for a new intent."""
    lots = tick_lots = 0
    effective = delivered = None
    for report in reports:
        if report.kind == "Corrected":
            raise ContractError("UNSUPPORTED_ORDER_CORRECTION", "receipt", "reconcile the corrected basis first")
        if report.kind != "Filled" or not report.fill_delta:
            continue
        if report.fill_delta < 0 or report.fill_price_ticks is None:
            raise ContractError("INVALID_NATIVE_FILL", "receipt", "entry fill requires positive lots and price")
        lots += report.fill_delta
        tick_lots += report.fill_delta * report.fill_price_ticks
        effective = report.economic_at if effective is None else max(effective, report.economic_at)
        delivered = report.received_at if delivered is None else max(delivered, report.received_at)
    return lots, tick_lots, effective, delivered
