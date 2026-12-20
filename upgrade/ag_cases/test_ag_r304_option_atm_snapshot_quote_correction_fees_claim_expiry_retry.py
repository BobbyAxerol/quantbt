"""AG304 independent audit: Option ATM snapshot (`underlying == strike == 100_000.`)
with corrected quote sequence (`sequence_id=1` ask_size=2 vs corrected
`sequence_id=2` ask_size in (0, 1, 2), both row orders, prepared vs un-prepared
cache), measuring consumed qty, execution fees, settlement claim (`intrinsic=0.`
ATM vs `15.` ITM control), `PENDING_SETTLEMENT_VALUATION_UNAVAILABLE` at gap
clock, and retry right after expiry settlement receipt.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): prepared in (False, True),
    updated_size in (0., 1., 2.), reverse_rows in (False, True),
    intrinsic in (0., 15.).
    * Pure independent oracle for consumed lots, quote_sequence_id == 2,
      execution fees (1. per filled lot), settlement claim (`updated_size * intrinsic`),
      gap block iff `updated_size > 0.`, retry accepted at receipt, terminal cash & equity.
    * Single-field mutations on copy of real `got` (`consumed`, `settlement_claim`)
      pinpoint cleanly.
  - H2 [ENGINE] (regression, 4 cases): `ioc`/`fok` latest depth, prepared cache
    depth reset, and `source_delay=0` expiry posting.
  - H3 [GUARD] (new, 3 cases): `OPTION_SETTLEMENT_SOURCE_AFTER_POSTING`,
    `OPTION_SETTLEMENT_EVENT_REQUIRED`, and obsolete `snapshot_quote_policy`.

Seed: 20261304.
Route: `QuantBTEndpoint.options` (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import OptionInstrumentRegistry
from quantbt.core.schema import OrderSide
from quantbt.options.cache import OptionPreparedRunCache
from quantbt.options.execution import OptionExecutionConfig, execute_option_package
from tests.q12116.test_option_lifecycle_target_audit_closure import (
    END, LONG, OPTION, START, _engine, _event, _package, _quote,
)

SEED = 20261304


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("consumed", "seq_ids", "fees", "settlement_claim", "gap_blocked", "retry_filled", "cash", "equity"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("prepared", [False, True])
@pytest.mark.parametrize("updated_size", [0.0, 1.0, 2.0])
@pytest.mark.parametrize("reverse_rows", [False, True])
@pytest.mark.parametrize("intrinsic", [0.0, 15.0])
def test_ag304_h1_option_atm_snapshot_correction_fees_claim_expiry_retry(
    request, prepared: bool, updated_size: float, reverse_rows: bool, intrinsic: float
):
    gap = START + 7
    receipt = START + 11
    spec = replace(OPTION, expiry_ns=START + 5)
    live_spec = replace(OPTION, symbol="OPT-LIVE", expiry_ns=END + 10)
    old = {**_quote(START, spec, price=100.0, ask_size=2.0), "sequence_id": 1}
    latest = {**_quote(START, spec, price=100.0, ask_size=updated_size), "sequence_id": 2}
    rows = [latest, old] if reverse_rows else [old, latest]
    rows.extend([
        _quote(START, live_spec, price=100.0, ask_size=2.0),
        _quote(gap, live_spec, price=100.0, ask_size=2.0),
        _quote(receipt, live_spec, price=100.0, ask_size=2.0),
    ])
    specs = (spec, live_spec)
    registry = OptionInstrumentRegistry.from_iterable(specs)
    cache = OptionPreparedRunCache.from_chain(pd.DataFrame(rows), registry) if prepared else None
    packages = [
        _package(START, "a-one", spec),
        _package(START, "b-two", spec),
        _package(gap, "retry-blocked", live_spec),
        _package(receipt, "retry-after", live_spec),
    ]
    settlements = [_event(receipt, spec, source_clock=START + 5, intrinsic=intrinsic)]
    res = _engine(
        rows, packages, specs=specs, settlements=settlements,
        prepared_cache=cache, option_execution=OptionExecutionConfig(fee_rate=0.01),
    )

    spec_fills = [f for f in res.fills if f.symbol == spec.symbol]
    live_fills = [f for f in res.fills if f.symbol == live_spec.symbol]
    claim = float(res.settlements_report["cashflow"].sum()) if len(res.settlements_report) else 0.0
    gap_blocked = "PENDING_SETTLEMENT_VALUATION_UNAVAILABLE" in res.packages_report["reject_reason"].tolist()
    retry_after_filled = any(f.metadata["package_id"] == "retry-after" for f in live_fills)

    # Pure independent oracle
    exp_consumed = updated_size
    exp_retry_gap = 0.0 if updated_size > 0.0 else 1.0
    exp_total_live = exp_retry_gap + 1.0
    exp_fees = (exp_consumed + exp_total_live) * 1.0
    exp_claim = exp_consumed * intrinsic
    exp_cash = 1000.0 - 100.0 * (exp_consumed + exp_total_live) - exp_fees + exp_claim
    exp_equity = exp_cash + 100.0 * exp_total_live

    got = {
        "consumed": float(sum(f.qty for f in spec_fills)),
        "seq_ids": [int(f.metadata["quote_sequence_id"]) for f in spec_fills],
        "fees": float(res.fees.sum()),
        "settlement_claim": claim,
        "gap_blocked": gap_blocked,
        "retry_filled": retry_after_filled,
        "cash": float(res.cash_report["USD"].iloc[-1]),
        "equity": float(res.equity.iloc[-1]),
    }
    exp = {
        "consumed": exp_consumed,
        "seq_ids": [2] * int(exp_consumed),
        "fees": exp_fees,
        "settlement_claim": exp_claim,
        "gap_blocked": updated_size > 0.0,
        "retry_filled": True,
        "cash": exp_cash,
        "equity": exp_equity,
    }
    assert _first_diff(got, exp) is None, (prepared, updated_size, reverse_rows, intrinsic, got, exp)

    mut_pins = None
    if not prepared and updated_size == 1.0 and not reverse_rows and intrinsic == 15.0:
        m1 = deepcopy(got)
        m1["consumed"] = 2.0
        assert _first_diff(m1, exp) == "consumed"
        m2 = deepcopy(got)
        m2["settlement_claim"] = 0.0
        assert _first_diff(m2, exp) == "settlement_claim"
        mut_pins = {"consumed": "consumed", "settlement_claim": "settlement_claim"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG304",
        "kind": "new",
        "tag": "ENGINE",
        "prepared": prepared,
        "updated_size": updated_size,
        "reverse_rows": reverse_rows,
        "intrinsic": intrinsic,
        "gap_blocked": gap_blocked,
        "settlement_claim": claim,
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("tif", ["ioc", "fok"])
def test_ag304_h2a_ioc_fok_latest_depth_regression(request, tif: str):
    quotes = [
        {**_quote(START, ask_size=3.0), "sequence_id": 1},
        {**_quote(START, price=120.0, ask_size=1.0), "sequence_id": 2},
    ]
    original = _package(START, "first")
    first = replace(original, quantity=2.0, execution_policy="best_effort", legs=(replace(original.legs[0], tif=tif),))
    result = _engine(quotes, [first, _package(START, "second")])
    (fill,) = result.fills
    assert fill.metadata["package_id"] == ("first" if tif == "ioc" else "second")
    assert (fill.qty, fill.price) == (1.0, 120.0)
    _record({"test_id": request.node.nodeid, "round": "AG304", "kind": "regression", "tag": "ENGINE", "tif": tif})


def test_ag304_h2b_prepared_cache_resets_depth_regression(request):
    quotes = [_quote(START, ask_size=1.0)]
    registry = OptionInstrumentRegistry.from_iterable([OPTION])
    cache = OptionPreparedRunCache.from_chain(pd.DataFrame(quotes), registry)
    packages = [_package(START, "first"), _package(START, "second")]
    for _ in range(2):
        res = _engine(quotes, packages, prepared_cache=cache)
        assert sum(f.qty for f in res.fills) == 1.0
        assert res.fills[0].metadata["package_id"] == "first"
    _record({"test_id": request.node.nodeid, "round": "AG304", "kind": "regression", "tag": "ENGINE", "case": "cache_reset"})


def test_ag304_h2c_expiry_source_on_time_regression(request):
    spec = replace(OPTION, expiry_ns=END)
    ev = _event(END, spec, source_clock=END, intrinsic=15.0)
    res = _engine([_quote(START, spec)], [_package(START, "short", spec, OrderSide.SELL)], specs=(spec,), settlements=[ev], capital=102.0)
    assert res.settlements_report["cashflow"].tolist() == [-15.0]
    assert res.equity.iloc[-1] == 187.0
    _record({"test_id": request.node.nodeid, "round": "AG304", "kind": "regression", "tag": "ENGINE", "case": "expiry_on_time"})


@pytest.mark.parametrize("kind", ["source_after_posting", "missing_settlement", "obsolete_policy"])
def test_ag304_h3_option_lifecycle_guards(request, kind: str):
    if kind == "source_after_posting":
        spec = replace(OPTION, expiry_ns=END)
        ev = _event(END, spec, source_clock=END + 1, intrinsic=15.0)
        with pytest.raises(ValueError, match="OPTION_SETTLEMENT_SOURCE_AFTER_POSTING"):
            _engine([_quote(START, spec)], [_package(START, "short", spec, OrderSide.SELL)], specs=(spec,), settlements=[ev], capital=102.0)
    elif kind == "missing_settlement":
        with pytest.raises(ValueError, match="OPTION_SETTLEMENT_EVENT_REQUIRED"):
            _engine([_quote(START, LONG), _quote(START + 7)], [_package(START, "hold", LONG)], specs=(LONG, OPTION))
    else:
        quotes = [_quote(START)]
        reg = OptionInstrumentRegistry.from_iterable([OPTION])
        cache = OptionPreparedRunCache.from_chain(pd.DataFrame(quotes), reg)
        legacy = replace(cache.tape, signature=replace(cache.tape.signature, snapshot_quote_policy=None))
        with pytest.raises(ValueError, match="obsolete snapshot quote policy"):
            execute_option_package(_package(START, "one"), legacy)
    _record({"test_id": request.node.nodeid, "round": "AG304", "kind": "new", "tag": "GUARD", "guard": kind})
