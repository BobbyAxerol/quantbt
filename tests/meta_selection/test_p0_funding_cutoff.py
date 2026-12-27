"""A future funding change must move terminal NAV without changing an earlier decision."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantbt.core.schema import ExecutionConfig
from tests.meta_selection import test_qms06_prepared as q


def _run(data, target, policy, rate):
    endpoint = q.endpoint("active", prepared=policy, target=target)
    config = replace(
        endpoint.config,
        use_funding=True,
        funding_rate=rate.copy(),
        slippage=0.0002,
        execution=ExecutionConfig(slippage_bps=2.0),
        qty_step=0.001,
        min_qty=0.001,
        min_notional=5.0,
    )
    result, _ = q.execute(q.QuantBTEndpoint(config), data=data.copy())
    return result


def _prior_decisions(result, cutoff):
    return [
        (row["fold_id"], row["decision_sealed_at"], row["selected_params"])
        for row in q.sidecar(result)["records"]
        if pd.Timestamp(row["decision_sealed_at"]) < cutoff
    ]


@pytest.mark.parametrize("target", ["signal_notional", "pct_equity"])
def test_mixed_funding_tail_preserves_prior_decisions_and_ledger(target):
    data = q.market()
    data.index = data.index + pd.Timedelta(hours=8)
    rate = pd.Series(
        np.where(np.arange(len(data)) % 3 == 0, -0.0002, 0.0001), index=data.index
    )
    cutoff = data.index[-60]
    changed = rate.copy()
    changed.loc[cutoff:] = 0.0021

    by_rate = []
    for schedule in (rate, changed):
        ordinary, prepared = (
            _run(data, target, policy, schedule) for policy in ("off", "require")
        )
        q.assert_pools(ordinary, prepared)
        by_rate.append((ordinary, prepared))

    for original, perturbed in zip(*by_rate, strict=True):
        decisions = _prior_decisions(original, cutoff)
        assert len(decisions) == 5
        assert decisions == _prior_decisions(perturbed, cutoff)
        for name in ("equity", "positions", "returns", "fees", "funding"):
            # Some legacy result contracts expose costs only through equity.
            left = getattr(original, name, None)
            right = getattr(perturbed, name, None)
            if name in ("fees", "funding") and left is None:
                assert right is None
                continue
            assert left.index.equals(right.index)
            before = left.index < cutoff
            assert before.any()
            np.testing.assert_array_equal(left[before], right[before])
        assert original.equity.iloc[-1] != perturbed.equity.iloc[-1]
