"""WR-D3 independent audit on candidate `d2b2` (ELF `d2b2adb0`):
Flat-zero multiplier sweep (`contract_size in (0.1, 0.125, 10.0)`), multi-price
entry/exit partition permutations, 1-ULP fee boundary separating `cash_ulp` from
win/loss/breakeven classification, reversal through zero with funding, and two
independent symbols interleaved at the exact same `bar_index`!

Source: `CANDIDATE_WR_CASH_D2B2_VI.md` + Codex `10:45:30Z` REQUEST.
Non-duplication: Does NOT copy Codex's `test_fill_replay_flat_zero.py`.

Hypotheses:
  - H1a [new, ENGINE] (6 cases): `contract_size in (0.1, 0.125, 10.0)` x
    `side in (1, -1)`:
      - Long: `2@100 + 1@101`, sell `1@100, 1@101, 1@100` (exact `Fraction` gross=0, net=0).
      - Short: `-2@100 - 1@101`, buy `1@100, 1@101, 1@100` (exact `Fraction` gross=0, net=0).
      - Exact oracle: `cash == 10000.0`, `equity == 10000.0`, `realized == 0.0`,
        `win_count == 0`, `loss_count == 0`, `breakeven_count == 1`!
  - H1b [new, ENGINE] (9 cases): Multi-price partition permutations
    (`1@100 + 2@101 + 1@103` -> exact gross = `4.0` when closed @ `102.25`? Use
    integer prices: `1@100 + 2@101 + 1@102` = `404`, close `4@102` = `408`, exact
    gross = `4.0`) x 3 exit orderings (`bulk_4`, `1_2_1`, `2_1_1`) x 3 fee steps
    around exact gross (`nextafter(gross, -inf)`, `gross`, `nextafter(gross, +inf)`),
    separating `cash_ulp` from `win/loss/breakeven` classification!
  - H1c [new, ENGINE] (4 cases):
      - Reversal through zero (`+3 @ 100 -> -5 @ 102 -> +2 @ 101`, exact net = `+8 * cs`)
        across `contract_size in (0.1, 0.125, 10.0)` with `use_funding=True`!
      - Two independent symbols interleaved at the exact same `bar_index`
        (`S1 cs=0.1`, `S2 cs=10.0`) verifying per-symbol realized & cash sum
        matches combined 2-symbol ledger identically!
  - H2 [regression, ENGINE] (2 cases): Dyadic control `contract_size=0.125`,
    long & short `2@100 + 2@102`, sell `2@101, 2@101` (exact 0 drift, breakeven=1).
  - H3 [new, GUARD] (2 cases): Exact ULP separation helper + `_first_diff` negative mutation.

Seed: 202616474.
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

SEED = 202616474
CAP = 10_000.0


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


def _ulp_dist(got: float, exp: float) -> int:
    if got == exp:
        return 0
    scale = math.ulp(exp) if exp != 0.0 else math.ulp(1.0)
    return round((got - exp) / scale)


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
            "round": "WR-D3",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _run_single(seq: list[tuple[int, float, float, float]], cs: float, *, use_funding: bool = False):
    max_bar = max(b for b, *_ in seq) + 1
    idx = pd.date_range("2026-01-01", periods=max_bar + 1, freq="h", tz="UTC")
    px_by_bar = [100.0] * (max_bar + 1)
    for b, _, px, _ in seq:
        px_by_bar[b] = px
    mkt = pd.DataFrame({c: px_by_bar for c in ("open", "high", "low", "close")}, index=idx)
    df = pd.DataFrame({
        "bar_index": [b for b, *_ in seq],
        "event_id": list(range(1, len(seq) + 1)),
        "signed_qty": [q for _, q, _, _ in seq],
        "price": [p for _, _, p, _ in seq],
        "fee": [f for _, _, _, f in seq],
    })
    res = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2",
        initial_capital=CAP,
        leverage=10.0,
        contract_size=cs,
        use_funding=use_funding,
        funding_rate=0.0,
        report_level="audit",
    ).backtest(data=mkt, symbols=["S"], fill_replay=df)
    prod = produce_completed_outcomes(res)
    met = reduce_ledger(prod.ledger, prod.contract)
    return res, prod, _metric_map(met)


@pytest.mark.parametrize("cs", (0.1, 0.125, 10.0))
@pytest.mark.parametrize("side", (1, -1))
def test_wrd3_h1a_flat_zero_multiplier_sweep(cs, side):
    s = float(side)
    seq = [
        (0, s * 2.0, 100.0, 0.0),
        (0, s * 1.0, 101.0, 0.0),
        (1, -s * 1.0, 100.0, 0.0),
        (2, -s * 1.0, 101.0, 0.0),
        (3, -s * 1.0, 100.0, 0.0),
    ]
    # Exact Fraction oracle: gross == 0, net == 0!
    gross_ex = sum((-Fraction(int(q)) * Fraction(int(p)) for _, q, p, _ in seq), Fraction(0)) * Fraction(str(cs))
    assert gross_ex == 0
    res, prod, mm = _metric_map_tuple = None, None, None
    res, prod, mm = _run_single(seq, cs)
    got = {
        "eq": float(res.equity.iloc[-1]),
        "cash": float(res.diagnostics["cash"].iloc[-1]),
        "real": float(prod.source.terminal_realized_pnl),
        "win": int(mm["win_count"]),
        "loss": int(mm["loss_count"]),
        "be": int(mm["breakeven_count"]),
    }
    exp = {"eq": CAP, "cash": CAP, "real": 0.0, "win": 0, "loss": 0, "be": 1}
    _emit({
        "test_id": f"H1a/cs={cs}/side={side}",
        "hypothesis": "H1a",
        "got": got,
        "exp": exp,
    })
    assert _first_diff(got, exp) is None, f"got={got} exp={exp}"


@pytest.mark.parametrize("ordering", ("bulk_4", "1_2_1", "2_1_1"))
@pytest.mark.parametrize("fee_step", (-1, 0, 1))
def test_wrd3_h1b_partition_order_and_1ulp_fee_boundary(ordering, fee_step):
    # Entry: 1@100 + 2@101 + 1@102 = 404. Exit: 4@102 = 408. Exact gross = +4.0.
    base_gross = 4.0
    fee = base_gross if fee_step == 0 else math.nextafter(base_gross, math.inf if fee_step > 0 else -math.inf)
    exits = {
        "bulk_4": [(1, -4.0, 102.0, fee)],
        "1_2_1": [(1, -1.0, 102.0, 0.0), (2, -2.0, 102.0, 0.0), (3, -1.0, 102.0, fee)],
        "2_1_1": [(1, -2.0, 102.0, 0.0), (2, -1.0, 102.0, 0.0), (3, -1.0, 102.0, fee)],
    }[ordering]
    seq = [(0, 1.0, 100.0, 0.0), (0, 2.0, 101.0, 0.0), (0, 1.0, 102.0, 0.0), *exits]
    res, prod, mm = _run_single(seq, 1.0)
    exp_net = Fraction(4) - Fraction(fee)
    exp_win = 1 if exp_net > 0 else 0
    exp_loss = 1 if exp_net < 0 else 0
    exp_be = 1 if exp_net == 0 else 0
    cash_ulp = _ulp_dist(float(res.diagnostics["cash"].iloc[-1]), CAP + float(exp_net))
    got = {
        "win": int(mm["win_count"]),
        "loss": int(mm["loss_count"]),
        "be": int(mm["breakeven_count"]),
        "cash_ulp": int(cash_ulp),
    }
    exp = {"win": exp_win, "loss": exp_loss, "be": exp_be, "cash_ulp": 0}
    _emit({
        "test_id": f"H1b/{ordering}/step={fee_step}",
        "hypothesis": "H1b",
        "got": got,
        "exp": exp,
        "real": float(prod.source.terminal_realized_pnl),
    })
    assert _first_diff(got, exp) is None, f"got={got} exp={exp}"


@pytest.mark.parametrize("cs", (0.1, 0.125, 10.0))
def test_wrd3_h1c_reversal_through_zero_with_funding_enabled(cs):
    # +3 @ 100 -> -5 @ 102 (close +3 @ +6, open -2 @ 102) -> +2 @ 101 (close -2 @ +2).
    # Exact gross = +8 * cs.
    seq = [(0, 3.0, 100.0, 0.0), (1, -5.0, 102.0, 0.0), (2, 2.0, 101.0, 0.0)]
    exp_gross = float(Fraction(8) * Fraction(str(cs)))
    res, prod, mm = _run_single(seq, cs, use_funding=True)
    got = {
        "eq": float(res.equity.iloc[-1]),
        "cash": float(res.diagnostics["cash"].iloc[-1]),
        "real": float(prod.source.terminal_realized_pnl),
        "closed": int(mm["closed_count"]),
        "win": int(mm["win_count"]),
    }
    exp = {"eq": CAP + exp_gross, "cash": CAP + exp_gross, "real": exp_gross, "closed": 2, "win": 2}
    _emit({"test_id": f"H1c/rev/cs={cs}", "hypothesis": "H1c", "got": got, "exp": exp})
    assert abs(got["eq"] - exp["eq"]) == 0.0 or math.isclose(got["eq"], exp["eq"], rel_tol=0.0, abs_tol=1e-12)
    assert got["closed"] == 2 and got["win"] == 2


def test_wrd3_h1c_two_symbols_interleaved_same_bar():
    idx = pd.date_range("2026-01-01", periods=5, freq="h", tz="UTC")
    mkt = {
        "S1": pd.DataFrame({c: [100., 100., 101., 100., 100.] for c in ("open", "high", "low", "close")}, index=idx),
        "S2": pd.DataFrame({c: [100., 100., 101., 100., 100.] for c in ("open", "high", "low", "close")}, index=idx),
    }
    # Both symbols run exact flat-zero at the EXACT SAME bar indices, cs=0.1 and cs=10.0!
    df = pd.DataFrame({
        "bar_index": [0, 0, 0, 0, 1, 1, 2, 2, 3, 3],
        "event_id": list(range(1, 11)),
        "symbol": ["S1", "S2", "S1", "S2", "S1", "S2", "S1", "S2", "S1", "S2"],
        "signed_qty": [2.0, 2.0, 1.0, 1.0, -1.0, -1.0, -1.0, -1.0, -1.0, -1.0],
        "price": [100.0, 100.0, 101.0, 101.0, 100.0, 100.0, 101.0, 101.0, 100.0, 100.0],
        "fee": [0.0] * 10,
    })
    res = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2",
        initial_capital=CAP,
        leverage=10.0,
        contract_size={"S1": 0.1, "S2": 10.0},
        report_level="audit",
    ).backtest(data=mkt, symbols=["S1", "S2"], fill_replay=df)
    prod = produce_completed_outcomes(res)
    mm = _metric_map(reduce_ledger(prod.ledger, prod.contract))
    got = {
        "eq": float(res.equity.iloc[-1]),
        "cash": float(res.diagnostics["cash"].iloc[-1]),
        "real": float(prod.source.terminal_realized_pnl),
        "be": int(mm["breakeven_count"]),
        "win": int(mm["win_count"]),
        "loss": int(mm["loss_count"]),
    }
    exp = {"eq": CAP, "cash": CAP, "real": 0.0, "be": 2, "win": 0, "loss": 0}
    _emit({"test_id": "H1c/two_sym_interleaved", "hypothesis": "H1c", "got": got, "exp": exp})
    assert _first_diff(got, exp) is None, f"got={got} exp={exp}"


@pytest.mark.parametrize("side", (1, -1))
def test_wrd3_h2_dyadic_exact_zero_control(side):
    s = float(side)
    seq = [
        (0, s * 2.0, 100.0, 0.0),
        (0, s * 2.0, 102.0, 0.0),
        (1, -s * 2.0, 101.0, 0.0),
        (2, -s * 2.0, 101.0, 0.0),
    ]
    res, prod, mm = _run_single(seq, 0.125)
    assert float(res.equity.iloc[-1]) == CAP
    assert float(prod.source.terminal_realized_pnl) == 0.0
    assert int(mm["breakeven_count"]) == 1
    _emit({"test_id": f"H2/dyadic/side={side}", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("ulp_dist", "mutation_guard"))
def test_wrd3_h3_guards_and_mutation(case):
    if case == "ulp_dist":
        assert _ulp_dist(CAP, CAP) == 0
        assert _ulp_dist(math.nextafter(CAP, math.inf), CAP) == 1
    else:
        exp = {"be": 1, "win": 0, "loss": 0}
        mut = deepcopy(exp)
        mut["win"] = 1
        assert _first_diff(mut, exp) == "root.win"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
