"""Finite public synthetic E121-01/02 controls, pending main runtime admission.

No SDK import or request construction occurs at module import. Integer IDs bind
the existing native owner; these fixtures do not implement a financial engine.
"""
from dataclasses import fields, is_dataclass, replace
from collections.abc import Mapping
from enum import Enum
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import traceback


S = 1_000_000_000
CASES = ("metadata-transition", "literal-domains", "inverse-zero")


def metadata_request():
    from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
    from quantbt.core.order_execution import (
        OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
        OrderExecutionOpportunity, OrderExecutionProfile, OrderExecutionScheduledCommand,
    )
    from quantbt.core.order_execution_rules import OrderExecutionDefinition

    binding = OrderExecutionInstrument(symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
        price_quantum="0.01", quantity_quantum="0.01", minimum_lots=2, maximum_lots=100,
        minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=10000)
    update = OrderExecutionDefinition(event_id=50, source_id=500, source_sequence=0,
        economic_at=15*S, available_at=20*S, received_at=22*S,
        binding=replace(binding, definition_revision=2, minimum_lots=5),
        display_alias="RENAMED-SYNTHETIC", price_tick_multiple=5)
    commands = []
    for oid, at, ticks, lots in ((10, 0, 9999, 3), (20, 18, 9999, 3),
                                (30, 21, 9999, 5), (31, 22, 10000, 3), (40, 23, 10000, 5)):
        command = OrderExecutionCommand(command_id=oid, action="place", order_id=oid,
            task_id=oid, revision_id=1, account=0, symbol=0, side=1, style="limit",
            price_ticks=ticks, tif="gtc", demand_unit="lots", demand_count=lots,
            reduce_only=False, post_only=False)
        commands.append(OrderExecutionScheduledCommand(command=command, event_id=100+oid,
            source_id=600+oid, source_sequence=0, economic_at=at*S,
            available_at=at*S, received_at=at*S))
    opportunities = tuple(OrderExecutionOpportunity(event_id=event, source_id=700+event,
        source_sequence=0, economic_at=at*S, available_at=at*S, received_at=at*S,
        liquidity_id=event, symbol=0, side=1, price_ticks=ticks, lots=lots,
        role="taker", maximum_age_ns=0)
        for event, at, ticks, lots in ((1, 10, 9999, 3), (2, 24, 10000, 5)))
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=8,
        maximum_reports_per_order=16, maximum_commands_per_callback=1,
        submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=2*S),
        instruments=(binding,), scheduled_commands=tuple(commands), opportunities=opportunities,
        definition_events=(update,), maximum_events=128)
    return FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("0.01"), FinancialCurrency("0.01")), operations=(),
        as_of=30*S, reporting_currency=0,
        fx=(FinancialPrice(1., 0, 0, maximum_age_ns=100*S),
            FinancialPrice(100., 0, 0, maximum_age_ns=100*S)),
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)),),
        admission="model_proposal", retention="audit", order_bundle=bundle)


def domains_request():
    from quantbt.core.carry import CarryBundle, CarryEvent
    from quantbt.core.financial_replay import (
        FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest,
    )
    from quantbt.core.product_lifecycle import (
        ProductBundle, ProductEvent, ProductProfile, ProductRiskRequest, ProductRiskScenario,
    )

    fx = (FinancialPrice(1., 0, 0, maximum_age_ns=100),)
    zero = FinancialPrice(0., 0, 0, maximum_age_ns=100)
    scenarios = (ProductRiskScenario(501, 2, fx, (None, zero)),
                 ProductRiskScenario(502, 2, fx, (zero, zero)))
    option = ProductProfile(1, "premium_call", 0, 0, 19, 20, 20, 20, 25, strike="100")
    products = (ProductEvent(2000, "definition", (), 0, 0, 2, 0, profile=option),
        ProductEvent(2001, "risk", (), 2, 2, 2, 1, risk=ProductRiskRequest(scenarios=scenarios)),
        ProductEvent(2002, "fixing", (1, 20, 20, 1), 20, 21, 2, 2, value="80"),
        ProductEvent(2003, "expiry", (0, 1, 2002, 1), 20, 21, 2, 3))
    operations = (FinancialOperation(10, 110, "position_fill", (0, 0, 1), 1, 1, price="-2"),
        FinancialOperation(11, 111, "position_fill", (0, 1, 1), 1, 1, price="6"),
        FinancialOperation(12, 112, "position_fill", (0, 0, -1), 5, 5, price="1"))
    carry = (CarryEvent(1000, "funding_entitlement", (0, 0, 1), 3, 3, 1, 0, reference="100"),
             CarryEvent(1001, "funding_payment", (1000,), 4, 4, 1, 1, rate="-0.01"))
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("0.01"),),
        operations=operations, as_of=21, reporting_currency=0, fx=fx,
        instruments=(FinancialInstrument(0, "1", product="linear", price_domain="signed"),
                     FinancialInstrument(0, "1", product="premium", price_domain="nonnegative")),
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)),),
        marks=(FinancialPrice(1., 0, 0, maximum_age_ns=100), zero),
        carry_bundle=CarryBundle(carry), product_bundle=ProductBundle(products), retention="audit")


def inverse_request():
    from quantbt.core.financial_replay import (
        FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest,
    )
    from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile

    profile = ProductProfile(0, "inverse_future", 0, 1, 19, 20, 20, 20, 25)
    events = (ProductEvent(3000, "definition", (), 0, 0, 3, 0, profile=profile),
              ProductEvent(3001, "fixing", (0, 10, 10, 0), 10, 10, 3, 1, value="0"))
    return FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("0.01"), FinancialCurrency("0.000000000001")),
        operations=(), as_of=10, reporting_currency=0,
        fx=(FinancialPrice(1., 0, 0, maximum_age_ns=100),
            FinancialPrice(100., 0, 0, maximum_age_ns=100)),
        instruments=(FinancialInstrument(1, "1", multiplier="100", product="inverse"),),
        opening_balances=((0, 1, (10**12, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 1, 100., 0),),
        marks=(FinancialPrice(100., 0, 0, maximum_age_ns=100),),
        product_bundle=ProductBundle(events), retention="audit")


def plan(case):
    builders = dict(zip(CASES, (metadata_request, domains_request, inverse_request), strict=True))
    factory = "event_driven" if case == CASES[0] else "fill_replay"
    kwargs = dict(accounting_backend="native_currency_v1")
    kwargs.update(dict(input_mode="orders", profile="audit", backend="rust")
                  if factory == "event_driven" else dict(report_level="audit"))
    return dict(name=case, factory=factory, kwargs=kwargs, request=builders[case]())


def plans():
    """Three immutable requests, zero native preparations/accounts/executions."""
    return tuple(plan(case) for case in CASES)


def _full(value):
    """Lossless native buffers, including validity masks and nonfinite sentinels."""
    import numpy as np

    if isinstance(value, Enum):
        return dict(enum=type(value).__qualname__, value=_full(value.value))
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else dict(nonfinite=str(value))
    if isinstance(value, np.generic):
        return _full(value.item())
    if isinstance(value, np.ndarray):
        if value.dtype.hasobject:
            raise TypeError("object arrays need an explicitly reviewed complete codec")
        raw = value.tobytes(order="C")
        return dict(dtype=value.dtype.str, shape=list(value.shape), order="C",
            bytes_base64=base64.b64encode(raw).decode("ascii"), sha256=hashlib.sha256(raw).hexdigest())
    if isinstance(value, Mapping):
        if not all(isinstance(key, str) for key in value):
            return dict(mapping_items=[[_full(key), _full(item)] for key, item in value.items()])
        return {key: _full(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_full(item) for item in value]
    if is_dataclass(value):
        return {field.name: _full(getattr(value, field.name)) for field in fields(value)}
    if type(value).__module__.split(".")[0] == "_quantbt_native":
        captured, errors = {}, {}
        for name in sorted(name for name in dir(value) if not name.startswith("_")):
            try:
                item = getattr(value, name)
                if callable(item):
                    if name != "risk_summary":
                        continue
                    item = item()
                captured[name] = _full(item)
            except Exception:
                errors[name] = traceback.format_exc()
        return dict(native_type=type(value).__qualname__, native_fields=captured, native_capture_errors=errors)
    raise TypeError("unregistered complete-output type: " + type(value).__qualname__)


def _incomplete(value):
    if isinstance(value, dict):
        return bool(value.get("native_capture_errors")) or any(_incomplete(item) for item in value.values())
    return isinstance(value, list) and any(_incomplete(item) for item in value)


def _save(root, name, value, cap):
    tree = _full(value)
    raw = json.dumps(tree, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("ascii")
    root.mkdir(parents=True, exist_ok=True)
    with (root / name).open("xb") as stream:
        stream.write(raw)
    if len(raw) > cap or _incomplete(tree):
        raise RuntimeError("complete capture retained but over cap or incomplete: " + name)


def execute(row, capture_dir):
    """One public attempt; save complete outputs/errors before any oracle."""
    from quantbt import QuantBTEndpoint

    root = Path(capture_dir)
    prefix = "metadata_" + row["name"]
    _save(root, prefix + "_request.json", row, 2*1024**2)
    endpoint = getattr(QuantBTEndpoint, row["factory"])(**row["kwargs"])
    try:
        result = endpoint.simulate(financial_request=row["request"])
    except BaseException as error:
        _save(root, prefix + "_error.json", dict(error_type=type(error).__qualname__,
            message=str(error), traceback=traceback.format_exc(), attributes={
                name: getattr(error, name) for name in vars(error)
                if name.startswith("quantbt_") or name in ("uncertain_operation", "failed_operation")}), 256*1024)
        raise
    _save(root, prefix + "_native.json", result.native, 256*1024)
    _save(root, prefix + "_public.json", dict(metadata=result.metadata,
        summary=result.summary(), full_report=endpoint.full_report()), 2*1024**2)
    return result


def _root(tmp_path):
    return Path(os.environ.get("Q12116_METADATA_CAPTURE_DIR", str(tmp_path)))


def _balances(native):
    return {tuple(map(int, key)): tuple(map(int, value)) for key, value in zip(
        native.balance_keys.reshape(-1, 2), native.balance_counts.reshape(-1, 7), strict=True)}


def test_historical_fill_tick_lot_alias_transition(tmp_path):
    row = plan(CASES[0])
    result = execute(row, _root(tmp_path))
    output = result.native.order_execution
    assert output.original_fill_count == 2 and output.rejected_count == 2
    assert output.definition_keys.tolist() == [0, 0]
    assert output.definition_ids.tolist() == [1, 2]
    assert output.definition_times.tolist() == [0, 0, 15*S, 20*S]
    assert output.definition_tick_multiples.tolist() == [1, 5]
    assert output.definition_aliases == ["symbol:0", "RENAMED-SYNTHETIC"]
    definitions = dict(map(tuple, output.report_definitions.reshape(-1, 2)))
    reports = list(zip(output.report_ids.reshape(-1, 6), output.report_times.reshape(-1, 3),
        output.report_codes.reshape(-1, 2), output.report_fill_price_ticks,
        output.report_fill_delta_lots, output.report_reasons, strict=True))
    fills = [(int(ids[1]), tuple(map(int, times)), int(ticks), int(lots), int(definitions[ids[0]]))
        for ids, times, codes, ticks, lots, _ in reports if codes[0] == 3]
    assert fills == [(10, (10*S, 10*S, 12*S), 9999, 3, 1),
                     (40, (24*S, 24*S, 26*S), 10000, 5, 2)]
    accepted = [(int(ids[1]), int(times[0]), int(definitions[ids[0]]))
        for ids, times, codes, *_ in reports if codes[0] == 1]
    assert accepted == [(10, 0, 1), (20, 18*S, 1), (40, 23*S, 2)]
    canceled = [(int(ids[1]), tuple(map(int, times)), reason)
        for ids, times, codes, _, _, reason in reports if codes[0] == 7]
    assert canceled == [(20, (20*S, 20*S, 22*S), "DEFINITION_CHANGED_CANCEL_ALL")]
    rejected = [(int(ids[1]), reason, int(definitions[ids[0]]))
        for ids, _, codes, _, _, reason in reports if codes[0] == 2]
    assert rejected == [(30, "PRICE_TICK_GRID", 2), (31, "QUANTITY_MINIMUM", 2)]
    assert _balances(result.native) == {(0, 0): (99200, 0, 0, 0, 0, 0, 0),
                                        (0, 1): (8, 0, 0, 0, 0, 0, 0)}
    base_postings = [tuple(map(int, counts)) for key, counts in zip(
        result.native.posting_metadata.reshape(-1, 7), result.native.posting_counts.reshape(-1, 2),
        strict=True) if key[4] == 0 and key[5] == 1]
    assert base_postings == [(0, 3), (3, 8)]
    assert result.native.position_lots.size == 0 and result.native.reservation_resources.size == 0
    assert result.nav == 1000.
    assert result.metadata["callback_invocations"] == 0
    assert result.metadata["matching_certified"] is False


def test_signed_spread_zero_option_negative_funding_and_missing(tmp_path):
    result = execute(plan(CASES[1]), _root(tmp_path))
    native, summary = result.native, result.summary()
    assert native.position_keys.reshape(-1, 2).tolist() == [[0, 0], [0, 1]]
    assert native.position_lots.tolist() == [0, 0]
    assert native.position_realized_counts.tolist() == [300, -600]
    assert _balances(native) == {(0, 0): (99800, 0, 0, 0, 0, 0, 0)}
    postings = list(zip(native.position_posting_keys.reshape(-1, 6),
        native.position_posting_lots.reshape(-1, 2), native.position_posting_basis.reshape(-1, 2), strict=True))
    assert [(int(key[0]), tuple(map(int, lots)), tuple(map(float, basis)))
        for key, lots, basis in postings if key[5] == 0] == [(10, (0, 1), (0., -2.)), (12, (1, 0), (-2., 0.))]
    trace = native.carry_trace.reshape(-1, 9)
    assert trace[trace[:, 0] == 1001][:, 5:7].tolist() == [[1, 100]]
    claims = native.product_pending_claims.reshape(-1, 8)
    assert claims.shape[0] == 1 and claims[0, 4:6].tolist() == [0, 0]
    assert native.product_scenario_ids.tolist() == [501, 502]
    assert native.product_scenario_valid.tolist() == [False, True]
    assert math.isnan(native.product_scenario_values[0])
    assert native.product_scenario_values[1] == 996.
    assert summary["product_scenario_nav"] == [None, 996.]
    assert summary["product_risk_base_nav"] == 997.
    assert result.nav == 998. and native.status == "COMPLETE"
    assert result.metadata["matching_certified"] is False


def test_inverse_underlying_zero_rejected(tmp_path):
    import pytest

    with pytest.raises(ValueError, match="official fixing role/window/domain") as failure:
        execute(plan(CASES[2]), _root(tmp_path))
    partial = failure.value.quantbt_financial_partial
    assert partial.status == "INCOMPLETE"
    assert partial.accepted_operations == 0
    assert partial.position_lots.tolist() == [1] and partial.position_basis.tolist() == [100.]
    assert _balances(partial) == {(0, 1): (10**12, 0, 0, 0, 0, 0, 0)}
    assert partial.posting_counts.size == 0 and partial.position_posting_lots.size == 0
