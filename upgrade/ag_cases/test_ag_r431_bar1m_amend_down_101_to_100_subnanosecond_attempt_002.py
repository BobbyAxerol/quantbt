"""AG431. Cross the rational amendment boundary with separate receipt clocks.
Check fill revision, execution at tick 101 and available versus locked balance."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_bar1m_rational_frontier import prices, visit
from tests.q12116.test_oma_bar1m_lifecycle import (
    AMENDED,
    C2,
    C3,
    ORDER,
    PRE_RECEIPT,
    RECEIPT,
    ZERO,
    LifecycleActor,
    amend,
    balances,
    execute,
    fill_rows,
    lifecycle_request,
    observed_update,
    schedule,
)
from tests.q12116.test_oma_bar1m_public_close import endpoint

SEED = 20261431


class _CallbackTraceActor(LifecycleActor):
    def __init__(self, scheduled):
        super().__init__(scheduled)
        self.callbacks: list[dict] = []

    def on_order_event(self, context):
        obs = context.observations
        fill_rids = [
            int(row[0])
            for row, code in zip(
                obs.received_report_ids.reshape(-1, 6),
                obs.received_report_codes.reshape(-1, 2),
                strict=True,
            )
            if int(code[0]) == 3
        ]
        cash = int(context.known_balance_count(0, 0, 0))
        quote_reserved = int(context.known_balance_count(0, 0, 1))
        base_avail = int(context.known_balance_count(0, 1, 0))
        base_locked = int(context.known_balance_count(0, 1, 1))
        self.callbacks.append({
            "at": int(context.received_at),
            "report_ids": [int(row[0]) for row in obs.received_report_ids.reshape(-1, 6)],
            "fill_report_ids": fill_rids,
            "cash": cash,
            "quote_reserved": quote_reserved,
            "base_avail": base_avail,
            "locked": base_locked,
        })
        super().on_order_event(context)


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


def _widened_request(submitted):
    req = lifecycle_request(submitted)
    fin = req.financial
    b = fin.order_bundle
    inst0 = replace(b.instruments[0], upper_price_ticks=2_500_000)
    return replace(req, financial=replace(fin, order_bundle=replace(b, instruments=(inst0, *b.instruments[1:]))))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("high", [200_100, 200_099])
@pytest.mark.parametrize("offset_ns", [99_999, 100_000, 100_001])
def test_ag431_h1_amend_down_101_to_100_subnanosecond(
    request, feedback: str, high: int, offset_ns: int
):
    touch_101: Fraction = visit("OHLC", high, 101)
    assert int(touch_101 - C2) == 100_000
    effect = C2 + offset_ns
    old_hit = touch_101 <= effect
    if offset_ns == 100_000:
        assert old_hit == (high == 200_100)

    submitted = schedule(amend(price=100), effect, limit=101)
    actor = _CallbackTraceActor(submitted)
    result = endpoint().simulate(
        financial_request=_widened_request(submitted),
        market_inputs=prices("OHLC", high),
        strategy=actor,
        feedback_policy=feedback,
    )
    fills = fill_rows(result)
    assert len(fills) == 1
    exp_rev = 1 if old_hit else 2
    # On the rising OHLC leg (100 -> 200_100/200_099), amending down to 100 after t=0 still
    # hits the next visited tick >= 100, which is 101 (price improvement!) at revision 2.
    exp_px = 101

    # Callback causality: cash stays 20_000 and base locked stays 1 until fill report receipt; record raw trace!
    assert len(actor.callbacks) > 0
    ats = [cb["at"] for cb in actor.callbacks]
    assert ats == sorted(ats)
    cash_seq_ok = all(
        cb["cash"] == (20_000 + exp_px if len(cb["fill_report_ids"]) > 0 else 20_000)
        for cb in actor.callbacks
    )
    locked_seq_ok = all(
        cb["locked"] == (1 if (cb["report_ids"] and not cb["fill_report_ids"]) else 0)
        for cb in actor.callbacks
    )
    base_avail_seq_ok = all(
        cb["base_avail"] == (1 if not cb["report_ids"] else 0)
        for cb in actor.callbacks
    )
    assert cash_seq_ok and locked_seq_ok and base_avail_seq_ok
    pre_quotes = sorted({cb["cash"] for cb in actor.callbacks if cb["at"] == PRE_RECEIPT})

    got = {
        "fill": list(fills[0]),
        "quote_bal": list(balances(result)[0, 0]),
        "base_bal": list(balances(result)[0, 1]),
        "pre_receipt_cash": pre_quotes,
        "callback_cash_causal": cash_seq_ok,
        "callback_locked_causal": locked_seq_ok,
    }
    exp = {
        "fill": [exp_rev, exp_px, 1, C3, C3, RECEIPT],
        "quote_bal": [20_000 + exp_px, *ZERO[1:]],
        "base_bal": [0, 0, *ZERO[2:]],
        "pre_receipt_cash": [20_000],
        "callback_cash_causal": True,
        "callback_locked_causal": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fill"][0] = 2 if exp_rev == 1 else 1
    assert _first_diff(bad, exp) == "fill"

    _record(
        {
            "round": "AG431",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "high": high, "offset_ns": offset_ns, "old_hit": old_hit},
            "callbacks": actor.callbacks,
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("shift", [-1, 0])
def test_ag431_h2_reg_turning_point_amend_baseline(request, feedback: str, shift: int):
    arrival = int(visit("OHLC", 113, 113)) + shift
    submitted = schedule(amend(price=113), arrival, limit=114)
    result, actor = execute(lifecycle_request(submitted), prices("OHLC", 113), submitted, feedback)
    observed_update(result, actor, submitted, AMENDED, revision=2, filled=0, working=1)
    hit = int(shift < 0)
    assert fill_rows(result) == ([(2, 113, 1, C3, C3, RECEIPT)] if hit else [])
    _record(
        {
            "round": "AG431",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "shift": shift},
        }
    )


@pytest.mark.parametrize("high", [200_100, 200_099])
def test_ag431_h3_default_band_rejects_widened_high(request, high: int):
    from quantbt.contracts._shared import ContractError
    submitted = schedule(amend(price=100), C2 + 100_000, limit=101)
    with pytest.raises(ContractError, match="BAR1M_PATH_PRICE_BAND") as exc_info:
        prepare_bar1m_close(lifecycle_request(submitted), prices("OHLC", high), feedback_policy=FEEDBACK_POLICIES[0])
    assert exc_info.value.code == "BAR1M_PATH_PRICE_BAND"
    _record(
        {
            "round": "AG431",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"high": high},
            "expected": "ContractError:BAR1M_PATH_PRICE_BAND",
            "rejected_layer": f"ContractError:{exc_info.value.code}",
        }
    )
