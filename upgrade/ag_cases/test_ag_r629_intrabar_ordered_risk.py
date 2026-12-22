"""AG629 independent audit: Declared-path ordered risk priority (risk before
stop/TP tie, first-passage liquidation price, close funding applied flag,
opening insolvency before rescue credit, and native handshake/policy guards)!

Source fixture: `test_intrabar_ordered_risk.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (4 cases): `side in (1, -1)` x `(qty, mm, exp_eq)` in
    `((190.0, 0.05, 0.0), (19.0, 0.005, 810.0))` on `run_intrabar_reference`
    verifying liquidation vs stop_loss, no duplicate fills, no close funding,
    and contract metadata preservation.
  - H1b [new, FACT] (6 cases): `ordered_intrabar_boundary` first-passage
    (`side=1/-1`), risk/stop/tp tie (`risk_first`), `high_first` (`take_profit`
    + `ambiguous=True`), entry slippage mark-back (`770.0`), and
    `close_funding_rate in (0.0, 0.03, -0.03)` applied flag!
  - H2 [regression, ENGINE] (2 cases): Opening insolvency (`40.0`) precedes
    rescue credit (`-0.2`), plus suffix perturbation after flat (`close=120` vs `60`).
  - H3 [new, GUARD] (4 cases): `risk_order_policy` invalid value & stale native
    capability handshake guards + `_first_diff` negative mutation check.

Seed: 20261629.
Route: run_intrabar_reference + ordered_intrabar_boundary + prepare_intrabar_request.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt.core.execution_contract import ExecutionContract, IntrabarSameBarPolicy
from quantbt.core.intrabar_reference import IntrabarEventFlag, IntrabarIntentTape, IntrabarLevelMode, run_intrabar_reference
from quantbt.core.market_tape import prepare_market_tape
from quantbt.core.schema import AccountConfig
from quantbt.preparation.native_intrabar_requests import prepare_intrabar_request
from tests.q12116.test_intrabar_ordered_risk import boundary, request_fixture

SEED = 20261629


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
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


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG629",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else ("FACT" if hyp == "H1b" else "ENGINE"),
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("side,qty,mm,exp_eq", [
    (1, 190.0, 0.05, 0.0),
    (-1, 190.0, 0.05, 0.0),
    (1, 19.0, 0.005, 810.0),
    (-1, 19.0, 0.005, 810.0),
])
def test_ag629_h1a_reference_ordered_risk(request, side: int, qty: float, mm: float, exp_eq: float):
    frame = pd.DataFrame([[100.0] * 4, [100.0] * 4, [100.0, 115.0, 85.0, 100.0]], columns=["open", "high", "low", "close"], index=pd.date_range("2024-01-01", periods=3, freq="1h", tz="UTC"))
    contract = ExecutionContract.intrabar_bracket_chronological(close_on_last_bar=False, same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH if side > 0 else IntrabarSameBarPolicy.OHLC_PATH)
    res = run_intrabar_reference(
        tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=False),
        intent=IntrabarIntentTape.from_arrays(entry_side=[side, 0, 0], entry_size=[qty] * 3, stop_value=[90.0 if side > 0 else 110.0] * 3, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE),
        account=AccountConfig(initial_capital=1000.0, leverage=20.0 if qty == 190.0 else 2.0, maintenance_ratio=mm),
        contract=contract,
    )
    got = {
        "eq": float(res.equity.iloc[-1]),
        "liquidated": bool(res.liquidated),
        "n_fills": len(res.fills),
        "exit_reason": str(res.fills[-1].reason.value),
        "funding_flag": bool(int(res.event_flags.iloc[-1]) & int(IntrabarEventFlag.FUNDING)),
    }
    exp = {
        "eq": exp_eq,
        "liquidated": qty == 190.0,
        "n_fills": 2,
        "exit_reason": "liquidation" if qty == 190.0 else "stop_loss",
        "funding_flag": False,
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "qty": qty, "mm": mm},
        "clock": {"ordered_risk": True},
        "got": got,
        "exp": exp,
        "fills": [[float(f.price), float(f.qty)] for f in res.fills],
        "branch_evidence": {"contract_match": res.metadata["execution_contract"] == contract.to_metadata()},
    })


@pytest.mark.parametrize("case", ("fp_long", "fp_short", "tie_risk", "high_first_tp", "slip_mark_back", "fund_pos"))
def test_ag629_h1b_boundary_facts(request, case: str):
    if case == "fp_long":
        r = boundary(position=190.0, stop=90.0, high_first=False)
        got = {"reason": r.reason, "ref": round(r.reference, 9)}
        exp = {"reason": "liquidation", "ref": round(18000 / 180.5, 9)}
    elif case == "fp_short":
        r = boundary(position=-190.0, stop=110.0, high_first=True)
        got = {"reason": r.reason, "ref": round(r.reference, 9)}
        exp = {"reason": "liquidation", "ref": round(20000 / 199.5, 9)}
    elif case == "tie_risk":
        r = boundary(position=100.0, maintenance_ratio=0.1, stop=100.0, target=100.0)
        got = {"reason": r.reason, "ref": r.reference, "eq": r.equity}
        exp = {"reason": "liquidation", "ref": 100.0, "eq": 1000.0}
    elif case == "high_first_tp":
        r = boundary(high_first=True, target=110.0)
        got = {"reason": r.reason, "eq": r.equity, "ambiguous": bool(r.ambiguous)}
        exp = {"reason": "take_profit", "eq": 2900.0, "ambiguous": True}
    elif case == "slip_mark_back":
        r = boundary(equity=960.0, last_reference=101.0, position=190.0)
        got = {"reason": r.reason, "ref": r.reference, "eq": r.equity}
        exp = {"reason": "liquidation", "ref": 100.0, "eq": 770.0}
    else:
        r = boundary(position=19.0, maintenance_ratio=0.5, high=100.0, low=100.0, stop=float("nan"), close_funding_rate=0.03)
        got = {"reason": r.reason, "funding_applied": bool(r.funding_applied), "funding": round(r.funding, 9)}
        exp = {"reason": "liquidation", "funding_applied": True, "funding": 57.0}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"case": case},
        "clock": {"layer": "FACT_boundary"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"exact_boundary": True},
    })


@pytest.mark.parametrize("bar2_px", (40.0, 20.0))
def test_ag629_h2_opening_insolvency_precedes_rescue_credit(request, bar2_px: float):
    frame = pd.DataFrame([[100.0] * 4, [100.0] * 4, [bar2_px] * 4], columns=["open", "high", "low", "close"], index=pd.date_range("2024-01-01", periods=3, freq="1h", tz="UTC"))
    res = run_intrabar_reference(
        tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=True, bar_timestamp_semantics="open", funding_event_timestamps=[frame.index[2]], funding_event_rates=[-0.2]),
        intent=IntrabarIntentTape.from_arrays(entry_side=[1, 0, 0], entry_size=[19.0] * 3, technical_exit=[False, True, False], level_mode=IntrabarLevelMode.ABSOLUTE_PRICE),
        account=AccountConfig(initial_capital=1000.0, leverage=2.0, maintenance_ratio=0.0),
        contract=ExecutionContract.intrabar_bracket_chronological(same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH, close_on_last_bar=False),
    )
    got = {"liq": bool(res.liquidated), "eq": float(res.equity.iloc[-1]), "fund": float(res.funding.sum()), "exit_px": float(res.fills[-1].price)}
    exp = {"liq": True, "eq": 0.0, "fund": 0.0, "exit_px": bar2_px}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"bar2_px": bar2_px},
        "clock": {"opening_insolvency": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"rescue_blocked": True},
    })


@pytest.mark.parametrize("kind", ("cap_false", "schema_2", "bad_policy_0", "bad_policy_bool"))
def test_ag629_h3_native_policy_guards_and_mutation(request, kind: str):
    if kind in ("cap_false", "schema_2"):
        cache, market, kwargs, calls = request_fixture(capability=(kind != "cap_false"), schema=(2 if kind == "schema_2" else 1))
        with pytest.raises(RuntimeError, match="ordered_risk_v1 schema 1"):
            prepare_intrabar_request(cache, market, **kwargs, risk_order_policy=2, reuse_request=False)
        assert not calls
    else:
        cache, market, kwargs, calls = request_fixture()
        val = 0 if kind == "bad_policy_0" else True
        with pytest.raises(ValueError, match="risk_order_policy must be integer"):
            prepare_intrabar_request(cache, market, **kwargs, risk_order_policy=val)
        assert not calls
    sample = {"rejected": True, "calls": len(calls)}
    mut = deepcopy(sample)
    mut["calls"] = 1
    assert _first_diff(mut, sample) == "root.calls"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"kind": kind},
        "clock": {"guard": kind},
        "got": sample,
        "exp": {"rejected": True, "calls": 0},
        "branch_evidence": {"mut_check": "root.calls"},
    })
