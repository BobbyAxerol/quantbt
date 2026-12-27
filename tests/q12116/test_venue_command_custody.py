"""The same venue decision must retain its economics at actual execution."""

from dataclasses import replace

import pandas as pd
import pytest

from quantbt import ExecutionConfig, OrderAction, OrderCommand, QuantBTEndpoint, prepare_market_tape
from tests.q12116.test_venue_execution_clock import _mapped
from tests.q12116.venue_profile_fixtures import execution_config, execution_index


def market():
    return pd.DataFrame(dict(open=100., high=101., low=99., close=[100., 100., 101.],
                             volume=100.), index=execution_index())


def lowered(venue, backend):
    mapped = _mapped(venue)
    config = replace(execution_config(mapped.context), native_backend=backend,
                     execution=ExecutionConfig(slippage_bps=0.), fee_rate=0., use_funding=False,
                     report_level="audit")
    index = execution_index()
    command = mapped.to_order_command(index[1], execution_config=config, execution_index=index,
                                      allow_modeled_execution=True)
    return config, command


class Callback:
    def __init__(self, commands, bar):
        self.commands = commands
        self.bar = bar

    def on_bar_close(self, context):
        return self.commands if context.bar_index == self.bar else ()


def run(config, commands, route, *, frame=None, callback_bar=0):
    frame = market() if frame is None else frame
    if route == "callback":
        endpoint = QuantBTEndpoint(replace(config, mode="native_event_strategy", reactive_kernel_mode="single_pass", audit_mode="native_trace"))
        return endpoint.simulate(data=frame, strategy=Callback(commands, callback_bar))
    endpoint = QuantBTEndpoint(config)
    if route == "prepared":
        handle = endpoint.prepare_market({"ETH": frame})
        registry = endpoint.prepare_instruments(specs=config.instruments, symbols=["ETH"])
        try:
            return endpoint.simulate(prepared_market=handle, prepared_instruments=registry,
                                     order_commands=commands)
        finally:
            handle.close()
    return endpoint.simulate(data=frame, order_commands=commands)


@pytest.mark.parametrize("label", ["mark_px", "MARK_PX"])
@pytest.mark.parametrize("route", ["tape", "prepared", "mapping"])
def test_market_preparation_cannot_erase_independent_mark(label, route):
    frame = market().assign(**{label: [100., 1., 1.]})
    with pytest.raises(NotImplementedError, match="mark_px"):
        if route == "tape":
            prepare_market_tape(data=frame, symbols=["ETH"], use_funding=False)
        else:
            QuantBTEndpoint.prepare_market(frame if route == "prepared" else {"ETH": frame},
                                           symbols=["ETH"]).close()


@pytest.mark.parametrize("venue", ["okx_swap", "binance_usdm"])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("route", ["direct", "prepared", "callback"])
def test_valid_mapping_executes_exactly_once_and_preserves_multiplier(venue, backend, route):
    config, cmd = lowered(venue, backend)
    result = run(config, [cmd], route)
    qty, pnl = (10., 1.) if venue == "okx_swap" else (.01, .01)
    assert [(f.price, f.qty) for f in result.fills] == [(100., qty)]
    assert result.equity.tolist() == pytest.approx([1000., 1000., 1000. + pnl])


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("route", ["direct", "prepared", "callback"])
@pytest.mark.parametrize("change", [
    "multiplier", "tick", "lot", "currency", "min_qty", "notional", "calendar",
    "opening", "policy", "timestamp", "qty", "price", "reduce_only", "metadata", "missing",
])
def test_reuse_refuses_changed_contract_before_any_fill(backend, route, change):
    config, cmd = lowered("okx_swap", backend)
    frame = market()
    spec = config.instruments["ETH"]
    if change in ("multiplier", "tick", "lot", "min_qty", "notional"):
        correction = {"multiplier": dict(contract_size=1.), "tick": dict(tick_size=.5),
                      "lot": dict(lot_size=2.), "min_qty": dict(min_qty=2.),
                      "notional": dict(min_notional=1.)}[change]
        spec = replace(spec, **correction)
        config = replace(config, instruments={"ETH": spec}, contract_size=spec.contract_size)
    elif change == "currency":
        config = replace(config, account=replace(config.account, base_currency="USD"))
    elif change == "calendar":
        frame.index = frame.index[:2].append(frame.index[2:] + pd.Timedelta(1, "ns"))
    elif change in ("opening", "policy"):
        profile = config.execution_contract
        openings = list(profile.opening_ns)
        openings[1] += 1
        update = dict(opening_ns=tuple(openings)) if change == "opening" else dict(path="OHLC")
        config = replace(config, execution_contract=replace(profile, **update))
    elif change == "metadata":
        cmd.metadata["venue_execution_mapping_v1"]["payload"]["sz"] = "200"
    elif change == "missing":
        del cmd.metadata["venue_modeled_execution_binding_v2"]
    else:
        cmd = replace(cmd, **{change: dict(timestamp=frame.index[2], qty=2., price=99., reduce_only=True)[change]})
    with pytest.raises(ValueError, match="venue"):
        run(config, [cmd], route, frame=frame, callback_bar=int(change == "timestamp"))


@pytest.mark.parametrize("venue", ["okx_swap", "binance_usdm"])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("route", ["direct", "prepared", "callback"])
def test_order_receipt_is_not_a_live_alias_to_adapter_payload(venue, backend, route):
    config, cmd = lowered(venue, backend)
    data = cmd.metadata["venue_execution_mapping_v1"]
    result = run(config, [cmd], route)
    fill, = result.fills
    data["payload"].clear()
    assert fill.metadata["venue_execution_mapping_v1"]["payload"]
    assert fill.metadata["venue_modeled_execution_binding_v2"]["bar_index"] == 1


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("venue", ["okx_swap", "binance_usdm"])
def test_mapped_placement_survives_cold_tape_and_refuses_changed_account(backend, venue):
    config, cmd = lowered(venue, backend)
    frame = market()
    idx = frame.index
    tape = config.execution_contract.prepare_order_tape(
        frame, symbols=("ETH",), schedule=((idx[1], idx[0]),), lookback_bars=1,
        producer=lambda _: (cmd,), producer_sha256="4" * 64,
    )
    restored = type(tape).from_json(tape.payload, expected_sha256=tape.identity)
    result = run(config, restored, "direct")
    assert result.equity.iloc[-1] == pytest.approx(1001. if venue == "okx_swap" else 1000.01)
    assert result.metadata["chronological_static_tape_provenance_v1"]["tape_sha256"] == tape.identity
    wrong = replace(config, account=replace(config.account, base_currency="USD"))
    with pytest.raises(ValueError, match="venue"):
        run(wrong, restored, "direct")


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("venue", ["okx_swap", "binance_usdm"])
def test_callback_cannot_retime_valid_mapped_placement(backend, venue):
    config, cmd = lowered(venue, backend)
    with pytest.raises(ValueError, match="venue"):
        run(config, (cmd,), "callback", callback_bar=1)


@pytest.mark.parametrize("action", [OrderAction.AMEND, OrderAction.REPLACE])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("route", ["direct", "prepared", "callback"])
def test_revision_cannot_recycle_placement_proof(action, backend, route):
    config, cmd = lowered("okx_swap", backend)
    if action == OrderAction.AMEND:
        revision = OrderCommand(timestamp=cmd.timestamp, action=action, target_order_id="prior",
                                qty=1., price=99., metadata=cmd.metadata)
    else:
        revision = replace(cmd, action=action, target_order_id="prior", order_id="new")
    with pytest.raises(ValueError, match="venue"):
        run(config, [revision], route)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("route", ["direct", "prepared", "callback"])
def test_clearing_all_provenance_cannot_turn_a_mapped_order_into_an_ordinary_one(backend, route):
    config, cmd = lowered("okx_swap", backend)
    cmd.metadata.clear()
    with pytest.raises(ValueError, match="venue"):
        run(config, [cmd], route)
