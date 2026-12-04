"""Cold typed construction through the existing financial transport boundary."""
from .units import MS


def typed(descriptor, *, control=False, authorization=None):
    if descriptor.get("execution_readiness", "").startswith("HELD_"):
        if authorization is None:
            raise ValueError(descriptor["execution_readiness"])
        from .actual_admission import ActualAdmission
        if type(authorization) is not ActualAdmission or control:
            raise ValueError("ACTUAL_ADMISSION_TYPE_OR_DOMAIN")
        authorization.verify_descriptor(descriptor)
    elif authorization is not None:
        raise ValueError("ACTUAL_ADMISSION_REQUIRES_ORIGINAL_HELD_DESCRIPTOR")
    from dataclasses import replace
    from quantbt.core.carry import CarryBundle, CarryEvent
    from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from quantbt.core.liquidity_execution import (
        LiquidityExecutionBundle, LiquidityExecutionEvent, LiquidityExecutionLevel,
        LiquidityExecutionProfile,
    )
    from quantbt.core.order_execution import (
        OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee,
        OrderExecutionInstrument, OrderExecutionProfile, OrderExecutionScheduledCommand,
    )
    from quantbt.core.order_execution_rules import OrderExecutionDefinition
    start, end = descriptor["start"], descriptor["end"]
    liquidity = []
    for raw in descriptor["liquidity"]:
        value = dict(raw)
        value["levels"] = tuple(LiquidityExecutionLevel(side=s, price_ticks=p, lots=q)
                                for s, p, q in value["levels"])
        liquidity.append(LiquidityExecutionEvent(**value))
    commands = []
    for slot in descriptor["slots"]:
        if slot["disposition"] != "COMMAND_PREPARED_NOT_RUN":
            continue
        command = OrderExecutionCommand(command_id=slot["command_id"], order_id=slot["order_id"],
            task_id=slot["probe_id"], revision_id=1, action="place", account=0, symbol=0,
            side=1, style="limit", price_ticks=slot["price_ticks"], tif="ioc",
            demand_unit="lots", demand_count=slot["lots"], post_only=False, reduce_only=False)
        commands.append(OrderExecutionScheduledCommand(command=command, event_id=200_000 + slot["slot"],
            source_id=73, source_sequence=slot["slot"], economic_at=slot["decision_at"],
            available_at=slot["decision_at"], received_at=slot["decision_at"]))
    quantum, lot, tick = ("1", "1", "1") if control else ("0.000000000001", "0.000001", "0.01")
    band = descriptor["band"]
    if band is None:
        raise ValueError("MISSING_PREFIX_BAND_REQUEST_HELD")
    # No future base FX in opening state. Missing valuation stays explicit.
    quote = FinancialPrice(1.0, start, start, maximum_age_ns=end - start)
    base = FinancialPrice(100.0, start, start, maximum_age_ns=end - start) if control else None
    binding = OrderExecutionInstrument(symbol=0, definition_revision=165, kind="spot", base=1,
        quote=0, price_quantum=tick, quantity_quantum=lot, minimum_lots=1 if control else 100,
        maximum_lots=1000 if control else 10_000_000, minimum_quote_notional_count=0,
        lower_price_ticks=band[0] if control else None, upper_price_ticks=band[1] if control else None,
        taker_fees=() if control else (OrderExecutionFee(currency=0, basis="quote_notional",
                                                      rate="0.0004", minimum_count=0),))
    definitions = () if control else (OrderExecutionDefinition(event_id=300_000, source_id=74,
        source_sequence=0, economic_at=descriptor["band_available_at"],
        available_at=descriptor["band_available_at"], received_at=descriptor["band_available_at"],
        binding=replace(binding, definition_revision=166, lower_price_ticks=band[0], upper_price_ticks=band[1]),
        display_alias="ETH-USDT-modeled", price_tick_multiple=1),)
    orders = OrderExecutionBundle(started_at=start, maximum_events=100_000,
        max_events_per_timestamp=1024, max_microstep=64,
        profile=OrderExecutionProfile(revision=165, maximum_orders=8,
            maximum_reports_per_order=512, maximum_commands_per_callback=8,
            submit_latency_ns=MS, cancel_latency_ns=MS, amend_latency_ns=MS, feedback_latency_ns=MS),
        instruments=(binding,), definition_events=definitions,
        scheduled_commands=tuple(commands),
        liquidity_bundle=LiquidityExecutionBundle(profile=LiquidityExecutionProfile(
            revision=165, model_id=165, fidelity="synthetic", maximum_levels=400,
            maximum_age_ns=250 * MS), events=tuple(liquidity)))
    financial = FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency(quantum), FinancialCurrency(lot)),
        operations=(), as_of=end, reporting_currency=0, fx=(quote, base),
        opening_balances=((0, 0, (1000 if control else 20_000_000_000_000_000, 0, 0, 0, 0, 0, 0)),),
        admission="model_proposal", retention="audit", order_bundle=orders,
        carry_bundle=CarryBundle(events=tuple(CarryEvent(**row) for row in descriptor["fx"])))
    envelope = FinancialExecutionRequestV1(financial=financial)
    envelope.validate_components()
    return envelope


def controls(manifest):
    from .adapter import event
    descriptors = []
    for case in manifest["synthetic_controls"]:
        book = []
        for index, row in enumerate(case["book_events"]):
            levels = tuple((side, int(row[name + "_price"]), row[name + "_lots"])
                           for name, side in (("bid", 1), ("ask", -1)) if name + "_lots" in row)
            kind = "snapshot" if "snapshot" in row["kind"] else "absolute"
            book.append(event(index, row["ms"] * MS, kind, levels))
        slots = [dict(slot=i, command_id=i, order_id=i, probe_id=i, price_ticks=100,
                      lots=row["lots"], decision_at=row["decision_ms"] * MS,
                      arrival_at=row["arrival_ms"] * MS, disposition="COMMAND_PREPARED_NOT_RUN")
                 for i, row in enumerate(case["ioc_orders"], 1)]
        descriptors.append(dict(case_id=case["case_id"], schema="quantbt.q121165.lowered_request.v1",
            start=0, end=case["horizon_ms"] * MS, band=(1, 200), liquidity=book, fx=[], slots=slots,
            native_execution="NOT_RUN", expected=case["expected"], fixture_provenance="SYNTHETIC_CONTROL"))
    return descriptors
