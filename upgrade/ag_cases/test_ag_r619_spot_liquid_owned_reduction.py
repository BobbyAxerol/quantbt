"""AG619 independent audit: Native spot reduce-only separating liquid owned
inventory from base debt, base-denominated fees, IOC vs FOK atomicity, and
restore before late recorded fills!

Source fixture: `test_spot_liquid_owned_reduction.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `owned in (3, 4, 5)` x `tif in ("ioc", "fok")`
    x `first_depth in (1, 2)` on two-level depth book `[106:first_depth, 105:1]`
    with base-denominated fee (`currency=1`). Independent oracle computes
    liquid headroom `owned + 2 - 3 = owned - 1` and exact IOC/FOK fills!
  - H1b [new, ENGINE] (4 cases): `(owned, base_fee)` in `((0, False), (2, False),
    (3, False), (3, True))` on `modeled_spot_reduction_caps_lots_by_owned_base_and_fill_fee`.
  - H2 [regression, ENGINE] (2 cases): `liability in ("accrue_interest", "accrue_payable")`
    verifying clean execution at `owned=3` and refusal at `owned=2`.
  - H3 [new, GUARD] (2 cases): `cash_fee_revision_cannot_reduce_base_backing_below_accrued_debt`
    and `base_debt_and_fee_survive_restore_before_late_recorded_fill` (`owned=2`).

Seed: 20261619.
Route: NativeFinancialStreamSessionV2 + simulate.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import (
    LiquidityExecutionBundle,
    LiquidityExecutionEvent,
    LiquidityExecutionLevel,
    LiquidityExecutionProfile,
)
from quantbt.core.order_execution import OrderExecutionOpportunity
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from tests.q12116.test_recorded_working_quantity_native import simulate
from tests.q12116.test_spot_liquid_owned_reduction import _financial, _native_book

SEED = 20261619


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
            "round": "AG619",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": rec.get("exits", []),
            "raw_row_count": rec.get("raw_row_count", 0),
            "raw_total_lots": rec.get("raw_total_lots", 0),
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("owned", [3, 4, 5])
@pytest.mark.parametrize("tif", ["ioc", "fok"])
@pytest.mark.parametrize("first_depth", [1, 2])
def test_ag619_h1a_depth_base_fee_and_tif(
    request, owned: int, tif: str, first_depth: int
):
    req = _financial(owned)
    order = req.order_bundle
    entry = order.scheduled_commands[0]
    order_qty = int(entry.command.demand_count)
    entry = replace(
        entry,
        economic_at=4,
        available_at=4,
        received_at=4,
        command=replace(entry.command, tif=tif),
    )
    (binding,) = order.instruments
    fee = replace(binding.taker_fees[0], currency=1)
    binding = replace(binding, maker_fees=(fee,), taker_fees=(fee,))
    profile = LiquidityExecutionProfile(revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=100)
    event = LiquidityExecutionEvent(
        event_id=800,
        source_id=800,
        source_sequence=1,
        economic_at=1,
        available_at=1,
        received_at=1,
        symbol=0,
        epoch=1,
        sequence=1,
        kind="snapshot",
        levels=(
            LiquidityExecutionLevel(side=1, price_ticks=106, lots=first_depth),
            LiquidityExecutionLevel(side=1, price_ticks=105, lots=1),
        ),
    )
    req = replace(
        req,
        order_bundle=replace(
            order,
            scheduled_commands=(entry,),
            recorded_reports=(),
            instruments=(binding,),
            liquidity_bundle=LiquidityExecutionBundle(profile=profile, events=(event,)),
        ),
    )
    # Independent oracle: liquid base = (owned + 2) - (2 + 1) = owned - 1.
    # Each lot costs 1 base principal + 1 base fee = 2 base units per lot.
    free = owned - 1
    rem_qty = order_qty
    sim_sales = []
    for px, lvl in ((106, first_depth), (105, 1)):
        if rem_qty <= 0 or free < 2:
            break
        q = min(rem_qty, lvl, free // 2)
        if q > 0:
            sim_sales.append([-q, str(px), 4, 4])
            rem_qty -= q
            free -= 2 * q
    if tif == "fok" and sum(-s[0] for s in sim_sales) < order_qty:
        sim_sales = []
    quote_exp = 100 + sum(-s[0] * int(s[1]) for s in sim_sales)
    base_exp = (owned + 2) - sum(2 * (-s[0]) for s in sim_sales)
    native = simulate(req).native
    holdings, sales = _native_book(native)
    actual_sales = [[int(c), str(px), int(at), int(kn)] for _, c, px, at, kn in sales]
    got = {"holdings": list(holdings), "sales": actual_sales}
    exp = {"holdings": [quote_exp, base_exp, 0, 2, 1, 0], "sales": sim_sales}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["holdings"][0] += 1
    assert _first_diff(mut, exp) == "root.holdings[0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"owned": owned, "tif": tif, "first_depth": first_depth},
        "clock": {"order_qty": order_qty},
        "got": got,
        "exp": exp,
        "fills": actual_sales,
        "raw_row_count": len(actual_sales),
        "raw_total_lots": sum(abs(r[0]) for r in actual_sales),
        "branch_evidence": {"mut_check": "root.holdings[0]"},
    })


@pytest.mark.parametrize(
    "owned,base_fee,expected",
    [
        (0, False, [100, 2, 0, 2, 1, 0]),
        (2, False, [205, 3, 0, 2, 1, 0]),
        (3, False, [310, 3, 0, 2, 1, 0]),
        (3, True, [206, 3, 0, 2, 1, 0]),
    ],
)
def test_ag619_h1b_modeled_spot_owned_cap(request, owned: int, base_fee: bool, expected: list):
    req = _financial(owned)
    orders = req.order_bundle
    entry = replace(orders.scheduled_commands[0], economic_at=4, available_at=4, received_at=4)
    (binding,) = orders.instruments
    if base_fee:
        fee = replace(binding.taker_fees[0], currency=1)
        binding = replace(binding, maker_fees=(fee,), taker_fees=(fee,))
    opp = OrderExecutionOpportunity(
        event_id=800,
        source_id=800,
        source_sequence=1,
        economic_at=5,
        available_at=5,
        received_at=5,
        liquidity_id=800,
        symbol=0,
        side=-1,
        price_ticks=106,
        lots=2,
        role="taker",
        maximum_age_ns=0,
    )
    req = replace(
        req,
        order_bundle=replace(
            orders,
            scheduled_commands=(entry,),
            opportunities=(opp,),
            recorded_reports=(),
            instruments=(binding,),
        ),
    )
    holdings, sales = _native_book(simulate(req).native)
    actual_sales = [[int(c), str(px), int(at), int(kn)] for _, c, px, at, kn in sales]
    got = {"holdings": list(holdings), "sales": actual_sales}
    exp_lots = 0 if owned == 0 else 2 if owned == 3 and not base_fee else 1
    exp = {"holdings": expected, "sales": [[-exp_lots, "106", 5, 5]] if exp_lots else []}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["holdings"][1] += 1
    assert _first_diff(mut, exp) == "root.holdings[1]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"owned": owned, "base_fee": base_fee},
        "clock": {"modeled": True},
        "got": got,
        "exp": exp,
        "fills": actual_sales,
        "raw_row_count": len(actual_sales),
        "raw_total_lots": sum(abs(r[0]) for r in actual_sales),
        "branch_evidence": {"mut_check": "root.holdings[1]"},
    })


@pytest.mark.parametrize("liability", ["accrue_interest", "accrue_payable"])
def test_ag619_h2_regression_accrued_liability_backing(request, liability: str):
    held_debt = (1, 0) if liability == "accrue_interest" else (0, 1)
    clean, sales = _native_book(simulate(_financial(3, liability=liability)).native)
    with pytest.raises(ValueError, match="recorded spot reduce-only execution exceeds owned base") as failed:
        simulate(_financial(2, liability=liability))
    stopped, _ = _native_book(failed.value.quantbt_financial_partial)
    actual_sales = [[int(op), int(c), str(px), int(at), int(kn)] for op, c, px, at, kn in sales]
    assert clean == (309, 3, 0, 2, *held_debt)
    assert stopped == (204, 3, 0, 2, *held_debt)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"liability": liability},
        "clock": {"regression": "accrued_liability"},
        "got": {"clean": list(clean), "stopped": list(stopped)},
        "exp": {"clean": [309, 3, 0, 2, *held_debt], "stopped": [204, 3, 0, 2, *held_debt]},
        "fills": actual_sales,
        "raw_row_count": len(actual_sales),
        "raw_total_lots": sum(abs(r[1]) for r in actual_sales),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("kind", ["fee_revision", "restore_late_fill"])
def test_ag619_h3_base_backing_guards(request, kind: str):
    if kind == "fee_revision":
        original = _financial(4)
        fee = FinancialOperation(65, 65, "fee", (0,), 4, 4, fees=((1, 1, 900),), definition_revision=1)
        original = replace(original, operations=(*original.operations, fee))
        revised = replace(fee, available_at=16, fees=((1, 2, 900),), revision=1)
        correction = FinancialOperation(270, 65, "correction", (65,), 16, 16, revision=1, definition_revision=1, replacement=revised)
        with pytest.raises(ValueError, match="fill correction would invalidate an owned spot reduce-only execution") as err:
            simulate(FinancialExecutionRequestV1(financial=replace(original, operations=(*original.operations, correction))))
        got_err = type(err.value).__name__
    else:
        full = _financial(2, base_fee=False)
        initial = replace(full.order_bundle, recorded_reports=full.order_bundle.recorded_reports[:1])
        req = FinancialExecutionRequestV1(financial=replace(full, as_of=14, order_bundle=initial))
        cfg = dict(execution_source="recorded_reports")
        with NativeFinancialStreamSessionV2(req, **cfg) as orig:
            _advance(orig)
            cp = orig.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        restored, _ = NativeFinancialStreamSessionV2.restore(req, cp, expected_sha256=sha256(cp).hexdigest(), caller_schema=CALLER_SCHEMA, **cfg)
        with restored:
            restored.append(FinancialExecutionRequestV1(financial=full), expected_generation=0)
            with pytest.raises(ValueError, match="recorded spot reduce-only execution exceeds owned base") as err:
                _advance(restored)
            got_err = type(err.value).__name__
    assert got_err == "ValueError"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"kind": kind},
        "clock": {"guard": kind},
        "got": {"error": got_err},
        "exp": {"error": "ValueError"},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": kind},
    })
