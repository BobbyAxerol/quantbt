"""Legacy step failures expose the authoritative financial/runtime boundary."""

from __future__ import annotations

import importlib.util

import numpy as np
import pytest


pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("_quantbt_native") is None,
    reason="quantbt-native extension is not installed in this environment",
)


def _session(*, bad_volume=False):
    import _quantbt_native as native

    prices = np.array([[100.0], [110.0], [120.0]])
    volumes = np.full((3, 1), 100.0)
    if bad_volume:
        volumes[2, 0] = -1.0
    prepared = native.FullPreparedMarketCore(
        np.array([0, 1, 2], dtype=np.int64),
        prices.copy(), prices + 1.0, prices - 1.0, prices.copy(),
        volumes, np.zeros((3, 1)), np.zeros(3, dtype=np.bool_),
    )
    session = native.FullReactiveSessionCore.from_prepared(
        prepared, np.array([1.0]), np.array([5.0]), np.array([0.001]),
        1000.0, 0.005, 0.0, False,
    )
    session.set_event_contract(2)
    return session


def _commands(*orders):
    codes = np.zeros((len(orders), 16), dtype=np.int64)
    values = np.zeros((len(orders), 3), dtype=np.float64)
    expiry = np.full(len(orders), -1, dtype=np.int64)
    for row, (order_id, order_type, price) in enumerate(orders):
        codes[row, 2] = 1
        codes[row, 3] = order_type
        codes[row, 6] = order_id
        codes[row, 7:11] = -1
        values[row, :2] = [1.0, price]
    return codes, values, expiry


@pytest.mark.parametrize("method", ["step", "step_typed"])
def test_q12103_legacy_structural_errors_preserve_value_error_and_do_not_poison(method):
    session = _session()
    step = getattr(session, method)
    initial = session.runtime_status()
    assert initial == session.runtime_status()
    assert initial["schema"] == "quantbt.session_runtime_status.v1"
    assert initial["committed_bar"] is None and initial["next_bar"] == 0
    assert initial["ready"] and not initial["poisoned"]
    assert initial["failure"] is None and initial["uncertain_bar"] is None

    with pytest.raises(ValueError, match="next bar") as caught:
        step(1, *_commands())
    assert type(caught.value) is ValueError
    assert caught.value.quantbt_session_diagnostics == initial
    assert session.runtime_status() == initial

    with pytest.raises(ValueError, match="shape"):
        step(0, np.empty((0, 15), dtype=np.int64), *_commands()[1:])
    assert session.runtime_status() == initial
    step(0, *_commands())
    step(1, *_commands((7, 0, 0.0), (8, 1, 50.0)))
    committed = session.runtime_status()
    assert committed["committed_bar"] == 1 and committed["next_bar"] == 2
    assert committed["equity"] == pytest.approx(999.89)
    assert committed["positions"] == [1.0] and committed["pending_orders"] == 1
    assert committed["financial_state_at_committed_boundary"]

    with pytest.raises(ValueError, match="next bar") as caught:
        step(1, *_commands())
    assert caught.value.quantbt_session_diagnostics == committed
    assert session.runtime_status() == committed
    step(2, *_commands())
    assert session.runtime_status()["ready"]


@pytest.mark.parametrize("method", ["step", "step_typed"])
def test_q12103_legacy_mutation_failure_preserves_fills_pending_orders_and_uncertainty(method):
    session = _session(bad_volume=True)
    step = getattr(session, method)
    step(0, *_commands())
    step(1, *_commands((7, 0, 0.0), (8, 1, 50.0)))
    committed = session.runtime_status()

    # The existing liquidity check runs after MTM and command admission. This
    # deliberately invalid bar exercises a real post-mutation engine error.
    with pytest.raises(ValueError, match="bar liquidity volume") as caught:
        step(2, *_commands((9, 1, 40.0)))
    assert type(caught.value) is ValueError
    partial = caught.value.quantbt_session_diagnostics
    assert partial == session.runtime_status()
    assert partial["committed_bar"] == partial["failure_committed_bar"] == 1
    assert partial["next_bar"] == 2 and partial["uncertain_bar"] == 2
    assert partial["tentative_bar"] is None
    assert partial["failure_code"] == "Invariant"
    assert partial["poisoned"] and not partial["ready"]
    assert not partial["financial_state_at_committed_boundary"]
    assert partial["positions"] == [1.0]
    assert partial["equity"] == pytest.approx(1009.89)
    assert partial["pending_orders"] == 2
    assert committed["equity"] == pytest.approx(999.89)
    assert committed["pending_orders"] == 1

    with pytest.raises(ValueError, match="Invariant") as retry:
        step(2, *_commands())
    assert retry.value.quantbt_session_diagnostics == partial
    assert session.runtime_status() == partial

    session.reset()
    reset = session.runtime_status()
    assert reset["epoch"] == partial["epoch"] + 1
    assert reset["committed_bar"] is None and reset["next_bar"] == 0
    assert reset["uncertain_bar"] is None and reset["failure"] is None
    assert reset["failure_code"] is None and reset["failure_committed_bar"] is None
    assert reset["ready"] and not reset["poisoned"]
    assert reset["equity"] == 1000.0 and reset["positions"] == [0.0]
    assert reset["pending_orders"] == 0
    assert partial["positions"] == [1.0] and partial["pending_orders"] == 2
    partial["positions"][0] = 99.0
    assert session.runtime_status()["positions"] == [0.0]
    step(0, *_commands())
    assert session.runtime_status()["committed_bar"] == 0
