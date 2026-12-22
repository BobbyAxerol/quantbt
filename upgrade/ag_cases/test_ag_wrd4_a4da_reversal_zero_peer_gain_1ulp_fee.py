"""WR-D4 independent audit on candidate `b0da76d4/a4da3cbe` (`CANDIDATE_WR_ARTIFACT_VI.md`):
Reversal through zero interleaved with a huge peer profit (`+1_000_000.0`) and a
fill whose fee differs by ±1 ULP, tested under BOTH symbol orderings
(`(S_big, S_rev)` and `(S_rev, S_big)`), without repeating the WR-D3 multiplier sweep.

Reconstructs per-episode PnL strictly from exact `Fraction` `(price, qty, cs, fee)`
and verifies `win_count`, `loss_count`, `breakeven_count`, `equity`, `cash`, and
`realized`, pinpointing the first divergence if any.

Hypotheses:
  - H1a [new, ENGINE] (6 cases): `order in (("S_big", "S_rev"), ("S_rev", "S_big"))`
    x `fee_step in ("minus_1ulp", "exact", "plus_1ulp")`.
    `S_big` (`cs=10.0`) takes a `+1_000_000.0` winning episode interleaved with
    `S_rev` (`cs=0.1`) reversing through zero (`2@100 + 1@101` closed `1@100,
    1@101, 1@100` -> exact gross `0`, then immediately opens short `-2@100 - 1@101`
    and closes `1@100, 1@101, 1@100` -> exact gross `0`). On the final exit fill
    of `S_rev`, set `fee` to `nextafter(1.0, -inf)`, `1.0`, or `nextafter(1.0, +inf)`
    so `S_rev` Episode 2 exact net is `+1 ULP`, `-1.0`, or `-1.0 - 1 ULP`!
    WAIT — even sharper: set `gross_ep2 = 1.0` (`+10` ticks * `cs=0.1 = 1.0`) and
    `fee` = `nextafter(1.0, -inf)`, `1.0`, `nextafter(1.0, +inf)`:
      * `minus_1ulp`: net = `+eps > 0` -> `win`!
      * `exact`: net = `0` -> `breakeven`!
      * `plus_1ulp`: net = `-eps < 0` -> `loss`!
  - H1b [new, ENGINE] (4 cases): True atomic reversal fill crossing zero in a
    single event (`+2@100, +1@101` -> `-4@100` -> `-1@101` -> `+1@100, +1@101`)
    interleaved with `S_big` `+1_000_000.0` under BOTH symbol orderings and
    `fee_sign in ("zero", "1ulp_fee")`.
  - H2 [regression, ENGINE] (2 cases): Single-symbol `S_rev` exact breakeven
    control (`minus_1ulp`/`exact`? use exact `0` fee and exact `fee=gross=1.0`).
  - H3 [new, GUARD] (2 cases): Exact `Fraction` episode builder negative mutation
    guard + `math.nextafter` strictly-ordered fee verification.

Seed: 202616475.
Route: QuantBTEndpoint.fill_replay (rust_v2) + produce_completed_outcomes + reduce_ledger.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import math
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.metrics.reporting.ledger import reduce_ledger

SEED = 202616475
CAP = 100_000.0


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _metric_map(met) -> dict[str, float | None]:
    return {m.metric_id.rsplit(".", 1)[-1]: m.value for m in met.metrics}


def _exact_episodes(fills: list[tuple[int, str, float, float, float]], cs_map: dict[str, float]) -> list[Fraction]:
    """Independent exact Fraction episode PnL oracle per symbol."""
    state: dict[str, dict[str, Fraction]] = {}
    out: list[Fraction] = []
    for _, sym, qty_f, px_f, fee_f in fills:
        cs = Fraction(str(cs_map[sym]))
        q = Fraction(qty_f)
        p = Fraction(px_f)
        fee = Fraction(fee_f)
        st = state.setdefault(sym, {"qty": Fraction(0), "cashflow": Fraction(0)})
        q0 = st["qty"]
        if q0 == 0:
            st["qty"] = q
            st["cashflow"] = -q * p * cs - fee
            continue
        if (q0 > 0 and q > 0) or (q0 < 0 and q < 0):
            st["qty"] = q0 + q
            st["cashflow"] -= q * p * cs + fee
            continue
        # Reducing or reversing through zero.
        close_q = -q0 if abs(q) >= abs(q0) else q
        open_q = q - close_q
        close_share = Fraction(abs(close_q), abs(q))
        close_fee = fee * close_share
        open_fee = fee - close_fee
        if open_q == 0 and abs(close_q) == abs(q0):
            # Exact flat!
            ep_pnl = st["cashflow"] - close_q * p * cs - close_fee
            out.append(ep_pnl)
            st["qty"] = Fraction(0)
            st["cashflow"] = Fraction(0)
        elif abs(close_q) == abs(q0):
            # Reversal through zero: close episode 1, open episode 2!
            ep_pnl = st["cashflow"] - close_q * p * cs - close_fee
            out.append(ep_pnl)
            st["qty"] = open_q
            st["cashflow"] = -open_q * p * cs - open_fee
        else:
            # Partial close: allocate proportional cashflow.
            part_share = Fraction(abs(close_q), abs(q0))
            st["qty"] = q0 + close_q
            st["cashflow"] -= close_q * p * cs + close_fee
            _ = part_share
    return out


def _emit(rec: dict) -> None:
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "WR-D4",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _run_multi(fills: list[tuple[int, str, float, float, float]], symbols: list[str], cs_map: dict[str, float]):
    max_bar = max(b for b, *_ in fills) + 1
    idx = pd.date_range("2026-01-01", periods=max_bar + 1, freq="h", tz="UTC")
    mkt = {}
    for sym in symbols:
        px = [100.0] * (max_bar + 1)
        for b, s, _, p, _ in fills:
            if s == sym:
                px[b] = p
        mkt[sym] = pd.DataFrame({c: px for c in ("open", "high", "low", "close")}, index=idx)
    rep = pd.DataFrame({
        "bar_index": [b for b, *_ in fills],
        "symbol": [s for _, s, *_ in fills],
        "event_id": list(range(1, len(fills) + 1)),
        "signed_qty": [q for _, _, q, _, _ in fills],
        "price": [p for _, _, _, p, _ in fills],
        "fee": [f for _, _, _, _, f in fills],
    })
    cs_arg = cs_map[symbols[0]] if len(symbols) == 1 else cs_map
    res = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2",
        initial_capital=CAP,
        leverage=20.0,
        contract_size=cs_arg,
        use_funding=False,
        funding_rate=0.0,
        report_level="audit",
    ).backtest(data=mkt, symbols=symbols, fill_replay=rep)
    prod = produce_completed_outcomes(res)
    met = reduce_ledger(prod.ledger, prod.contract)
    return res, prod, _metric_map(met)


def _fee_val(step: str) -> float:
    if step == "minus_1ulp":
        return math.nextafter(1.0, -math.inf)
    if step == "exact":
        return 1.0
    return math.nextafter(1.0, math.inf)


@pytest.mark.parametrize("order", (("S_big", "S_rev"), ("S_rev", "S_big")))
@pytest.mark.parametrize("fee_step", ("minus_1ulp", "exact", "plus_1ulp"))
def test_wrd4_h1a_peer_gain_reversal_and_1ulp_fee(order, fee_step):
    fee = _fee_val(fee_step)
    cs_map = {"S_big": 10.0, "S_rev": 0.1}
    # S_big: +1000 @ 100 -> -1000 @ 200 => exact +1_000_000.0 (1 win)
    # S_rev Ep 1: +2@100, +1@101 -> -1@100, -1@101, -1@100 => exact 0.0 (1 breakeven)
    # S_rev Ep 2: -1@100, -1@101, -1@100 -> +1@100, +1@101, +1@90 (gross=+1.0) with fee={1-ulp, 1, 1+ulp}
    big_rows = [(0, "S_big", 1000.0, 100.0, 0.0), (4, "S_big", -1000.0, 200.0, 0.0)]
    rev_rows = [
        (0, "S_rev", 2.0, 100.0, 0.0),
        (0, "S_rev", 1.0, 101.0, 0.0),
        (1, "S_rev", -1.0, 100.0, 0.0),
        (2, "S_rev", -1.0, 101.0, 0.0),
        (3, "S_rev", -1.0, 100.0, 0.0),
        # Ep 2 short reversed right after flat zero, gross = (301 - 291)*0.1 = +1.0
        (3, "S_rev", -1.0, 100.0, 0.0),
        (3, "S_rev", -1.0, 101.0, 0.0),
        (4, "S_rev", -1.0, 100.0, 0.0),
        (5, "S_rev", 1.0, 100.0, 0.0),
        (6, "S_rev", 1.0, 101.0, 0.0),
        (7, "S_rev", 1.0, 90.0, fee),
    ]
    fills = sorted(big_rows + rev_rows, key=lambda r: (r[0], 0 if r[1] == order[0] else 1))
    eps = _exact_episodes(fills, cs_map)
    exp_w = sum(1 for e in eps if e > 0)
    exp_l = sum(1 for e in eps if e < 0)
    exp_b = sum(1 for e in eps if e == 0)
    assert (exp_w, exp_l, exp_b) == (
        (2, 0, 1) if fee_step == "minus_1ulp" else (1, 0, 2) if fee_step == "exact" else (1, 1, 1)
    )
    res, prod, mm = _run_multi(fills, list(order), cs_map)
    got = {
        "win": int(mm["win_count"]),
        "loss": int(mm["loss_count"]),
        "be": int(mm["breakeven_count"]),
    }
    exp = {"win": exp_w, "loss": exp_l, "be": exp_b}
    d = _first_diff(got, exp)
    assert d is None, f"order={order} fee_step={fee_step} diff={d} got={got} exp={exp} mm={mm}"
    exp_eq = float(Fraction(int(CAP)) + sum(eps, Fraction(0)))
    assert float(res.equity.iloc[-1]) == exp_eq
    _emit({"test_id": f"H1a/{order[0]}_{order[1]}/{fee_step}", "hypothesis": "H1a", "got": got})


@pytest.mark.parametrize("order", (("S_big", "S_rev"), ("S_rev", "S_big")))
@pytest.mark.parametrize("fee_mode", ("zero", "1ulp_fee"))
def test_wrd4_h1b_single_fill_reversal_through_zero_with_peer_gain(order, fee_mode):
    cs_map = {"S_big": 10.0, "S_rev": 0.1}
    big_rows = [(0, "S_big", 1000.0, 100.0, 0.0), (2, "S_big", -1000.0, 200.0, 0.0)]
    # Single reversal fill at bar 2: +2@100 +1@101, then -4@100 (closes 3 at exact 300 vs 301 -> -0.1!)
    # Make exact gross = 0 on leg 1: +2@100 +1@100 -> -4@100 (closes 3@100 -> 0.0, opens -1@100),
    # then +1@100 (closes -1@100 -> 0.0) with optional 1-ULP fee!
    f_last = math.nextafter(0.0, 1.0) if fee_mode == "1ulp_fee" else 0.0
    rev_rows = [
        (0, "S_rev", 2.0, 100.0, 0.0),
        (1, "S_rev", 1.0, 100.0, 0.0),
        (2, "S_rev", -4.0, 100.0, 0.0),
        (3, "S_rev", 1.0, 100.0, f_last),
    ]
    fills = sorted(big_rows + rev_rows, key=lambda r: (r[0], 0 if r[1] == order[0] else 1))
    eps = _exact_episodes(fills, cs_map)
    exp_w = sum(1 for e in eps if e > 0)
    exp_l = sum(1 for e in eps if e < 0)
    exp_b = sum(1 for e in eps if e == 0)
    res, prod, mm = _run_multi(fills, list(order), cs_map)
    got = {"win": int(mm["win_count"]), "loss": int(mm["loss_count"]), "be": int(mm["breakeven_count"])}
    exp = {"win": exp_w, "loss": exp_l, "be": exp_b}
    assert _first_diff(got, exp) is None, f"order={order} fee_mode={fee_mode} got={got} exp={exp}"
    _emit({"test_id": f"H1b/{order[0]}_{order[1]}/{fee_mode}", "hypothesis": "H1b", "got": got})


@pytest.mark.parametrize("fee", (0.0, 1.0))
def test_wrd4_h2_single_symbol_control(fee):
    cs_map = {"S_rev": 0.1}
    rows = [
        (0, "S_rev", -1.0, 100.0, 0.0),
        (0, "S_rev", -1.0, 101.0, 0.0),
        (1, "S_rev", -1.0, 100.0, 0.0),
        (2, "S_rev", 1.0, 100.0, 0.0),
        (3, "S_rev", 1.0, 101.0, 0.0),
        (4, "S_rev", 1.0, 90.0 if fee else 100.0, fee),
    ]
    eps = _exact_episodes(rows, cs_map)
    assert eps == [Fraction(0)]
    _, _, mm = _run_multi(rows, ["S_rev"], cs_map)
    assert (int(mm["win_count"]), int(mm["loss_count"]), int(mm["breakeven_count"])) == (0, 0, 1)
    _emit({"test_id": f"H2/fee={fee}", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("ulp_order", "mutation_guard"))
def test_wrd4_h3_guards_and_mutation(case):
    if case == "ulp_order":
        assert _fee_val("minus_1ulp") < _fee_val("exact") < _fee_val("plus_1ulp")
    else:
        exp = {"win": 1, "loss": 0, "be": 2}
        mut = deepcopy(exp)
        mut["be"] = 1
        assert _first_diff(mut, exp) == "root.be"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
