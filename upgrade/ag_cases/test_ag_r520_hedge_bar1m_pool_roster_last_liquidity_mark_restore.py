"""AG520. Accumulate every hedge fill and reconcile the pooled shortfall after the last print."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.core.financial_hedge import BAR1M_POOL_DELAY_CAPABILITY, BAR1M_POOL_ROSTER_CAPABILITY
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_hedge_bar1m_pool_roster import (
    C3,
    CALLER,
    END,
    ENTRY,
    LATER,
    MINUTE,
    SECOND_ARRIVAL_ORDER,
    SECOND_TRADER_ORDER,
    SHORT,
    PoolActor,
    _clock,
    _order_state,
    _rows,
    endpoint,
    facts,
    fills,
    pool_case,
    reports,
)

SEED = 20261520


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("volume", [16, 17])
@pytest.mark.parametrize("future_mark", ["65", "100"])
def test_ag520_h1a_shared_depth_vs_future_mark_isolation(
    request, feedback: str, volume: int, future_mark: str
):
    root, mkt = pool_case(target=1, future_mark=future_mark, volume=volume, delay=1)
    prepared = prepare_bar1m_close(root, mkt, feedback_policy=feedback)
    assert {BAR1M_POOL_ROSTER_CAPABILITY, BAR1M_POOL_DELAY_CAPABILITY} <= set(
        prepared.request.handshake.required_capabilities
    )
    res = endpoint().simulate(financial_request=root, market_inputs=mkt, strategy=PoolActor(), feedback_policy=feedback)
    output = fills(res)
    first_bar = {}
    for row in output:
        if _clock(row)[0] != C3:
            continue
        order_id = int(row["order_id"])
        amount = int(row["fill_delta_lots"])
        assert amount > 0
        first_bar[order_id] = first_bar.get(order_id, 0) + amount
    assert sum(first_bar.values()) == volume
    exp_short = 5 if volume == 16 else 6
    assert first_bar == {ENTRY: 10, SHORT: exp_short, SECOND_TRADER_ORDER: 1}
    assert sum(first_bar.values()) == volume

    held = future_mark == "100"
    positions = {(int(r["account"]), r["position_side"]): int(r["lots"]) for r in _rows(res, "account.terminal_positions")}
    exp_pos = {(0, "long"): 10, (0, "short"): -exp_short, (1, "long"): 1 if held else 0}
    assert positions == exp_pos
    delayed = [r for r in output if _clock(r)[0] > C3]
    if held:
        assert not delayed
    else:
        exit_fill, = delayed
        assert (int(exit_fill["order_id"]), int(exit_fill["fill_price_ticks"]), int(exit_fill["fill_delta_lots"])) == (
            SECOND_ARRIVAL_ORDER, 83, 1
        )
        seal = C3 + MINUTE
        assert _clock(exit_fill) == (seal, seal, seal + 20)
    got_bal = [int(r["available"]) for r in _rows(res, "account.terminal_balances")]
    exp_bal = [81, 22] if held else [81, 3]
    assert got_bal == exp_bal
    assert [int(r["count"]) for r in _rows(res, "account.fees")] == [2] * len(output)
    assert _order_state(res, ENTRY + 1)[:3] == (0, 4, "Working")
    pool, = res.native.risk_summary()["actual"]["margin_pools"]
    _record(
        {
            "round": "AG520",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "volume": volume, "future_mark": int(future_mark)},
            "clock": {"bar0_close": C3, "delayed_seal": C3 + MINUTE},
            "currency": "minor_units_int",
            "got": {
                "first_bar": first_bar,
                "positions": {f"{k[0]}_{k[1]}": v for k, v in positions.items()},
                "balances": got_bal,
                "pool_collateral": float(pool["eligible_collateral"]),
                "pool_shortfall": float(pool["maintenance_shortfall"]),
            },
            "exp": {"first_bar": {ENTRY: 10, SHORT: exp_short, SECOND_TRADER_ORDER: 1}, "balances": exp_bal},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("future_mark", ["65", "100"])
def test_ag520_h1b_restore_around_arrival_and_mark_divergence(
    request, feedback: str, future_mark: str
):
    root_65, mkt_65 = pool_case(target=1, future_mark="65", delay=1)
    root_100, mkt_100 = pool_case(target=1, future_mark="100", delay=1)
    assert mkt_65 != mkt_100
    root, mkt = (root_65, mkt_65) if future_mark == "65" else (root_100, mkt_100)
    prep = prepare_bar1m_close(root, mkt, feedback_policy=feedback)
    whole_actor = PoolActor()
    whole = endpoint().simulate(financial_request=root, market_inputs=mkt, strategy=whole_actor, feedback_policy=feedback)

    p_actor = PoolActor()
    with Bar1MCloseStreamV1(prep, horizon=C3 + 10) as warm:
        warm.drain(p_actor)
        ckpt = warm.checkpoint(caller_schema=CALLER, caller_state=json.dumps(p_actor.views).encode())
    cold, state = Bar1MCloseStreamV1.restore(prep, ckpt, expected_sha256=ckpt.fingerprint, caller_schema=CALLER)
    with cold:
        restored = PoolActor(json.loads(state))
        cold.append(END, expected_generation=0)
        cold.drain(restored)
        cold_res = cold.result(finalize=True)
    assert facts(cold_res) == facts(whole)
    assert restored.views == whole_actor.views
    got_bal = [int(r["available"]) for r in _rows(cold_res, "account.terminal_balances")]
    exp_bal = [81, 3] if future_mark == "65" else [81, 22]
    assert got_bal == exp_bal
    mutated = deepcopy(got_bal)
    mutated[1] += 1
    diff = _first_diff(mutated, exp_bal)
    assert diff
    _record(
        {
            "round": "AG520",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "future_mark": int(future_mark), "cut": C3 + 10},
            "clock": {"cut": C3 + 10, "delayed_seal": C3 + MINUTE},
            "currency": "minor_units_int",
            "got": {"balances": got_bal, "post_cut_inputs_differ": True, "mutation_diff": diff},
            "exp": {"balances": exp_bal},
        }
    )


@pytest.mark.parametrize("case", ["volume_16_no_double_count", "primary_delayed_close"])
def test_ag520_h2_regression_pool_baseline(request, case: str):
    if case == "volume_16_no_double_count":
        root, mkt = pool_case(volume=16, future_mark="100")
        res = endpoint().simulate(financial_request=root, market_inputs=mkt, strategy=PoolActor(), feedback_policy=FEEDBACK_POLICIES[0])
        first = {int(r["order_id"]): int(r["fill_delta_lots"]) for r in fills(res) if _clock(r)[0] == C3}
        assert first == {ENTRY: 10, SHORT: 5, SECOND_TRADER_ORDER: 1}
        got = {"first_bar_sum": sum(first.values())}
        exp = {"first_bar_sum": 16}
    else:
        root, mkt = pool_case(target=0, future_mark="65", delay=1)
        res = endpoint().simulate(financial_request=root, market_inputs=mkt, strategy=PoolActor(), feedback_policy=FEEDBACK_POLICIES[0])
        got_bal = [int(r["available"]) for r in _rows(res, "account.terminal_balances")]
        assert got_bal == [45, 22]
        got = {"balances": got_bal}
        exp = {"balances": [45, 22]}
    _record(
        {
            "round": "AG520",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"case": case},
            "clock": {},
            "currency": "minor_units_int",
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("guard", ["donor_cannot_trade", "worsens_pooled_deficit"])
def test_ag520_h3_guard_pool_rejections(request, guard: str):
    if guard == "donor_cannot_trade":
        root, mkt = pool_case(donor=True)
        with pytest.raises(ValueError, match="collateral-only member cannot trade") as exc:
            endpoint().simulate(financial_request=root, market_inputs=mkt, strategy=PoolActor(), feedback_policy=FEEDBACK_POLICIES[0])
        got = {"error": str(exc.value)}
        exp = {"error_match": "collateral-only member cannot trade"}
    else:
        root, mkt = pool_case(target=1, cash=(60, 60), arrival_price=64)
        res = endpoint().simulate(financial_request=root, market_inputs=mkt, strategy=PoolActor(), feedback_policy=FEEDBACK_POLICIES[0])
        rej, = [r for r in reports(res) if r["order_id"] == SECOND_ARRIVAL_ORDER]
        assert rej["reason"] == "order risk worsens pooled maintenance deficit"
        got = {"order_id": int(rej["order_id"]), "reason": rej["reason"]}
        exp = {"reason": "order risk worsens pooled maintenance deficit"}
    _record(
        {
            "round": "AG520",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "minor_units_int",
            "got": got,
            "exp": exp,
        }
    )
