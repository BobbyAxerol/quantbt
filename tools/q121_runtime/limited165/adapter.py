"""Lower source rows and fixed probe slots, never match hypothetical orders."""
from itertools import groupby
from decimal import Decimal

from .units import MS, ns, sized
from .view import ReferenceView
from .capacity import bound
from .fx_lowering import SCHEMA as FX_SCHEMA, SOURCE_INVALIDATION_V1, SourceFxLowering


def event(index, at, kind, levels=()):
    return dict(event_id=10_000 + index, source_id=71, source_sequence=index,
                economic_at=at, available_at=at, received_at=at, microstep=0,
                kind=kind, symbol=0, epoch=1, sequence=index,
                previous_sequence=None if index == 0 else index - 1,
                levels=levels, reset=False)


def lower(window, rows, case, *, bootstrap=(), fx_lowering=None):
    """Keep v1 historical lowering unless source invalidation is explicitly selected."""
    if fx_lowering is not None and fx_lowering != SOURCE_INVALIDATION_V1:
        raise ValueError("UNSUPPORTED_FX_LOWERING_OPTION")
    start, end = ns(window["start_ms"]), ns(window["end_exclusive_ms"])
    view = ReferenceView(bootstrap=bootstrap)
    executable = ReferenceView()
    prefix = window["lineage_descriptor"]
    view.cursor = executable.cursor = prefix.get("prefix_rows", 0)
    view.last = ns(prefix["tail_ms"]) if prefix.get("tail_ms") is not None else start
    executable.last = start
    book = [event(0, start, "snapshot")]
    fx, slots, lineage = [], [], []
    source_fx = SourceFxLowering(fx) if fx_lowering is not None else None
    band = None
    band_at = None
    valuation_holds = []
    gap = start + 500 * MS if case["scenario"] == "GAP" else None
    groups = iter(groupby(rows, key=lambda row: row.at))
    pending = next(groups, None)
    index = 0
    quarantined = False

    def invalidate(at, reason):
        if source_fx is not None:
            if reason == "LABELED_GAP_QUARANTINE":
                source_fx.gap(at, book[-1], reason)
            return
        if fx and 0 <= at - fx[-1]["economic_at"] <= 250 * MS:
            valuation_holds.append(dict(at=at, reason=reason))

    def advance(cutoff):
        nonlocal pending, index, band, band_at, quarantined
        while pending is not None and pending[0] <= cutoff:
            at, grouped = pending
            batch = tuple(grouped)
            if len(batch) > 128:
                raise ValueError("SOURCE_TIMESTAMP_DENSITY_CAP")
            group_start = len(lineage)
            if source_fx is not None and source_fx.group is not None and at <= source_fx.group["at"]:
                raise ValueError("SOURCE_TIMESTAMP_ORDER")
            if gap is not None and at >= gap and not quarantined:
                if source_fx is not None:
                    source_fx.advance(gap - 1)
                index += 1
                book.append(event(index, gap, "gap"))
                quarantined = True
                view.blocked = "LABELED_GAP_QUARANTINE"
                invalidate(gap, view.blocked)
            if source_fx is not None:
                # A tied group closes before deciding whether its old FX expired.
                source_fx.advance(at - 1)
            for row in batch:
                if not start <= row.at < end:
                    raise ValueError("SOURCE_OUTSIDE_HALF_OPEN_WINDOW")
                if not quarantined:
                    view.apply(row)
                    executable.apply(row)
                    if executable.blocked and not view.blocked:
                        view.blocked = "NATIVE_" + executable.blocked
                    if view.blocked:
                        index += 1
                        book.append(event(index, at, "gap"))
                        quarantined = True
                        invalidate(at, view.blocked)
                    else:
                        index += 1
                        book.append(event(index, at, row.kind, row.levels))
                lineage.append(dict(source_row=row.row, source_member=row.member, source_ts_ns=row.at,
                    exchange_sequence=None, source_received_at=None,
                    native_event_id=None if quarantined else book[-1]["event_id"],
                    disposition="QUARANTINED" if quarantined else "MODELED_LOCAL_ROW_ORDER"))
            # FX is a modeled value derived only once the WHOLE group is closed.
            try:
                mid, oldest = view.mid(at)
            except ValueError as error:
                invalidate(at, str(error))
                if source_fx is not None:
                    source_fx.close_group(at, lineage[group_start:], book[-1], view,
                                          reason=str(error))
            else:
                if band is None:
                    ticks = mid * 100
                    band = (3 * ticks.numerator // (4 * ticks.denominator),
                            -(-5 * ticks.numerator // (4 * ticks.denominator)))
                    band_at = at
                if source_fx is not None:
                    source_fx.close_group(at, lineage[group_start:], book[-1], view,
                                          mid=mid, oldest=oldest)
                else:
                    fx.append(dict(event_id=100_000 + len(fx), kind="fx", payload=(1, 250 * MS),
                        economic_at=oldest, available_at=at, received_at=at, source_id=72,
                        source_sequence=len(fx), reference=str(Decimal(mid.numerator) / Decimal(mid.denominator)),
                        revision=len(fx), causes=(book[-1]["event_id"],)))
            pending = next(groups, None)
        if gap is not None and cutoff >= gap and not quarantined:
            if source_fx is not None:
                source_fx.advance(gap - 1)
            index += 1
            book.append(event(index, gap, "gap"))
            quarantined = True
            view.blocked = "LABELED_GAP_QUARANTINE"
            invalidate(gap, view.blocked)
        if source_fx is not None:
            source_fx.advance(cutoff)

    for offset, grouping in groupby(case["probe_slots"], key=lambda slot: slot["decision_offset_ms"]):
        at = start + offset * MS
        advance(at)
        # A pair shares one immutable pre-pair reference; no depletion is modeled here.
        for slot in grouping:
            record = dict(slot, decision_at=at, arrival_at=at + MS,
                          disposition="BLOCKED", reason=None, price_ticks=None, lots=None)
            try:
                price, visible, touched = view.quote(at, -1, slot["reference_level"])
                view.mid(at)
                if band is None or not band[0] <= price <= band[1]:
                    raise ValueError("PRICE_OUTSIDE_FROZEN_PREFIX_BAND")
                quantity = sized(price, slot["quote_fee_inclusive_cap_usdt"],
                                 visible=visible if case["scenario"] == "COMPETE" else None)
                if not 100 <= quantity <= 10_000_000:
                    raise ValueError("MODELED_LOT_BOUNDS")
                record.update(disposition="COMMAND_PREPARED_NOT_RUN", price_ticks=price,
                              lots=quantity, reference_last_touch=touched)
            except ValueError as error:
                record["reason"] = str(error)
            slots.append(record)
    advance(end - 1)
    if source_fx is not None:
        source_fx.advance(end)
    capacities = bound(rows, book, fx, slots)
    if len(book) > 12_000:
        raise ValueError("COMBINED_NATIVE_EVENT_CAP")
    try:
        terminal_mid, terminal_oldest = view.mid(end)
        terminal = dict(valid=True, mid=str(Decimal(terminal_mid.numerator) / Decimal(terminal_mid.denominator)),
                        oldest_source_at=terminal_oldest)
    except ValueError as error:
        terminal = dict(valid=False, mid=None, reason=str(error))
        if source_fx is None and fx and end - fx[-1]["economic_at"] <= 250 * MS:
            valuation_holds.append(dict(at=end, reason=str(error)))
    descriptor = dict(schema="quantbt.q121165.lowered_request.v1", case_id=case["case_id"],
                window_id=window["window_id"], start=start, end=end, band=band, band_available_at=band_at,
                liquidity=book, fx=fx, slots=slots, lineage=lineage,
                bootstrap=window["lineage_descriptor"], raw_prefix_bytes_sha256=None,
                initialization_model="in_window_reconfirmation_v1", native_fidelity="synthetic",
                final_source_status=view.blocked or "PREFIX_VALID_WITH_MODELED_CLOCKS",
                **capacities,
                terminal_valuation=terminal, valuation_invalidation_holds=valuation_holds,
                execution_readiness="HELD_MISSING_BAND" if band is None else (
                    "HELD_FX_INVALIDATION_UNREPRESENTABLE" if valuation_holds else (
                        "HELD_EVENT_CAPACITY" if capacities["capacity_status"] != "PASS_INPUT_BOUND"
                        else "AWAITING_NATIVE_ADMISSION")),
                native_execution="NOT_RUN", public_trades="DISPLAY_ONLY_NOT_LOWERED")
    if source_fx is not None:
        if source_fx.invalid is not None:
            descriptor["terminal_valuation"] = dict(
                valid=False, mid=None, reason="SOURCE_FX_INVALIDATED",
                invalidation_event_id=fx[-1]["event_id"])
        descriptor.update(
            schema="quantbt.q121165.lowered_request.v2", fx_lowering_schema=FX_SCHEMA,
            fx_lowering=SOURCE_INVALIDATION_V1, fx_invalidation_evidence=source_fx.evidence,
            required_capabilities=("financial_fx_invalidation_v1",),
            capacity_evidence="HISTORICAL_HEURISTIC_NOT_REQUALIFIED_FOR_SOURCE_FX_V1",
            execution_readiness="HELD_MISSING_BAND" if band is None else "HELD_ACTUAL_FX_OUTPUT_BOUND")
    return descriptor
