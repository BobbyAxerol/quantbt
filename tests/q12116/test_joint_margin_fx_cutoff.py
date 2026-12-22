"""Joint BAR1M risk must bind available FX independently of client delivery."""

from dataclasses import replace
import json

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle

from .test_bar1m_joint_margin import case
from .test_hedge_bar1m_pool_roster import (
    C3,
    END,
    FEEDBACK_POLICIES,
    LATER,
    PoolActor,
    endpoint,
    facts,
    fills,
    prepare_bar1m_close,
)
from .test_oma_bar1m_active_maintenance import (
    FX_ID,
    MANDATE_AT,
    MARK_AT,
    _clock,
    _clock_events,
    _rows,
)


def timed_market(market, minute, offset):
    active = market.active_maintenance
    points = active.point_risk
    groups = []
    changed = 0
    for req in points.source.request.requirements:
        series = [r.to_dict() for r in points.source.rows if r.kind == req.kind]
        if req.kind == "fx":
            deadline = START + MANDATE_AT + minute * MINUTE
            # Hold receipt constant strictly after the check. Only economic
            # availability on the account side crosses the deadline.
            series[minute].update(
                available_ns=deadline + offset, received_ns=deadline + 5
            )
            changed += 1
        groups.append(series)
    assert changed == 1
    source = bundle("joint-fx-cutoff", groups)
    bindings = tuple(
        replace(b, requirement=r)
        for b, r in zip(points.bindings, source.request.requirements, strict=True)
    )
    return replace(
        market,
        active_maintenance=replace(
            active, point_risk=replace(points, source=source, bindings=bindings)
        ),
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("minute", [0, 1], ids=["breach", "arrival"])
@pytest.mark.parametrize("offset", [-1, 0, 1], ids=["before", "at", "after"])
@pytest.mark.parametrize("mark", ["65", "100"])
def test_fx_availability_at_maintenance_deadline(
    feedback, minute, offset, mark, monkeypatch
):
    request, original = case(40, future=mark)
    market = timed_market(original, minute, offset)
    actor = PoolActor()
    kwargs = dict(
        financial_request=request,
        market_inputs=market,
        strategy=actor,
        feedback_policy=feedback,
    )
    if offset > 0:

        def fail_native(*args, **kw):
            pytest.fail("late FX reached native admission")

        monkeypatch.setattr(
            "quantbt.backends.financial_order_adapter.native_financial_module",
            fail_native,
        )
        with pytest.raises(ContractError, match="BAR1M_RISK_CAUSAL_ORDER"):
            endpoint().simulate(**kwargs)
        assert not actor.views
        return

    out = endpoint().simulate(**kwargs)
    check = MANDATE_AT + minute * MINUTE
    expected = (MARK_AT + minute * MINUTE, check + offset, check + 5)
    assert _clock(_clock_events(out)[FX_ID + minute]) == expected
    closed = 2 if mark == "65" else 0
    close = [
        (f["fill_delta_lots"], f["fill_price_ticks"], _clock(f))
        for f in fills(out)
        if f["order_id"] == LATER
    ]
    seal = C3 + MINUTE
    assert close == ([(2, 83, (seal, seal, seal + 20))] if closed else [])
    wallet = 85 + 24 - 3 * 2 - closed * 17 - 2 * bool(closed)
    assert (
        sum(r["available"] for r in _rows(out, "account.terminal_balances")) == wallet
    )
    (pool,) = out.native.risk_summary()["actual"]["margin_pools"]

    def nav(x):
        return 2 * (wallet + (11 - closed) * (x - 100) + 6 * (110 - x))

    assert pool["nav"] == nav(int(mark))
    assert pool["scenarios"][0]["nav"] == nav(40)
    assert pool["maintenance_margin"] == pytest.approx((nav(int(mark)) - nav(40)) / 10)

    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    prefix = PoolActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as warm:
        warm.drain(prefix)
        packet = warm.checkpoint(
            caller_schema="joint-fx", caller_state=json.dumps(prefix.views).encode()
        )
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema="joint-fx"
    )
    with cold:
        observed = PoolActor(json.loads(state))
        cold.append(END, expected_generation=0)
        cold.drain(observed)
        restored = cold.result(finalize=True)
    assert _clock(_clock_events(restored)[FX_ID + minute]) == expected
    assert facts(restored) == facts(out)
    assert observed.views == actor.views
    assert restored.native.risk_summary() == out.native.risk_summary()
