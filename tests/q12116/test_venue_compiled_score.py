"""A retained command must see the same typed product in score and audit."""

from dataclasses import replace

import pytest

from quantbt.backends.native_event import NativeEventBackend, NativeEventConfig
from quantbt.core.preprocessor import build_event_market_arrays
from tests.q12116.test_venue_command_custody import lowered, market


def score(config, command, *edits):
    frame = market()
    idx = frame.index
    engine = NativeEventBackend(NativeEventConfig(
        account=config.account, execution=config.execution, native_backend=config.native_backend,
        execution_contract=config.execution_contract, fee_rate=0., use_funding=False,
    ))
    compiled = engine.compile_order_commands(idx, [command, *edits], ["ETH"])
    arrays = build_event_market_arrays(["ETH"], idx, {"ETH": frame.close}, {"ETH": frame.high},
                                      {"ETH": frame.low}, {"ETH": frame.close * 0.})
    return engine.run_compiled_tape_score(
        idx, compiled, market_arrays=arrays, opens={"ETH": frame.open},
        contract_size=config.contract_size, instruments=config.instruments,
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("venue", ["okx_swap", "binance_usdm"])
def test_compiled_score_is_bound_to_the_actual_venue_grid(backend, venue):
    config, cmd = lowered(venue, backend)
    result = score(config, cmd)
    assert result.fill_count == 1
    assert result.final_equity == pytest.approx(1001. if venue == "okx_swap" else 1000.01)
    wrong = replace(config, instruments={"ETH": replace(config.instruments["ETH"], tick_size=.25)})
    with pytest.raises(ValueError, match="venue"):
        score(wrong, cmd)


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_compiled_tape_distinguishes_equal_quantities_from_distinct_decisions(backend):
    from tests.q12116.test_venue_execution_clock import _mapped

    config, cmd = lowered("okx_swap", backend)
    idx = market().index
    earlier = _mapped("okx_swap", decision="2026-11-18T23:59:59Z")
    other = earlier.to_order_command(idx[1], execution_config=config, execution_index=idx,
                                     allow_modeled_execution=True)
    first = score(config, cmd)
    second = score(config, other)
    assert first.final_equity == second.final_equity
    key = "compiled_tape_fingerprint"
    assert first.metadata[key] != second.metadata[key]
