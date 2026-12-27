"""AG517. Compare total and remaining-lot amendments on the OKX and Binance adapters."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.adapters.binance_usdm_execution import BinanceUsdMExecutionAdapter
from quantbt.adapters.okx_swap_execution import OKXSwapExecutionAdapter
from quantbt.adapters.venue_order_effects import modeled_amend_quantity, observed_amend_effect
from quantbt.contracts._shared import ContractError
from tests.q12116.test_venue_order_effects import effect, unit_context, working

SEED = 20261517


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


@pytest.mark.parametrize(
    "venue,adapter,qty_field,terminal",
    [
        ("okx_swap", OKXSwapExecutionAdapter, "newSz", "FILLED"),
        ("binance_usdm", BinanceUsdMExecutionAdapter, "quantity", "CANCELED"),
    ],
)
@pytest.mark.parametrize("basis", ["total", "leaves"])
@pytest.mark.parametrize("cum_at_effect", [2, 3])
def test_ag517_h1a_total_and_leaves_with_late_fill_before_ack(
    request, venue: str, adapter, qty_field: str, terminal: str, basis: str, cum_at_effect: int
):
    ctx = unit_context(venue)
    mapper = adapter(ctx)
    old = working(ctx)  # filled=2, total=4, rev=7, recv=9, decision=10
    # total basis: amend total to exact cumulative filled (2)
    # leaves basis: amend leaves to 1 (total becomes 2+1=3 at submit)
    qty_lots = 2 if basis == "total" else 1
    req = mapper.amend(old, request_id="11", quantity_basis=basis, quantity_lots=qty_lots)
    exp_payload_qty = "2" if basis == "total" else "3"
    assert req.payload[qty_field] == exp_payload_qty
    exp_req_leaves = 0 if basis == "total" else 1
    assert req.requested_leaves_at_submit == exp_req_leaves
    if venue == "binance_usdm":
        assert req.method == "PUT"
        assert req.payload["orderId"] == 9_007_199_254_740_993
        assert req.payload["modifyId"] == 11
    else:
        assert req.payload["ordId"] == "9007199254740993"

    got_modeled = modeled_amend_quantity(req, cumulative_at_effect=cum_at_effect)
    if basis == "total":
        exp_modeled = (terminal, cum_at_effect, 0)
    else:
        exp_leaves = max(0, 3 - cum_at_effect)
        exp_modeled = (terminal, cum_at_effect, 0) if exp_leaves == 0 else ("WORKING", cum_at_effect, exp_leaves)
    assert got_modeled == exp_modeled

    eff_row = effect(
        ctx,
        request_id="11",
        state=exp_modeled[0],
        filled_lots=exp_modeled[1],
        working_lots=exp_modeled[2],
    )
    assert observed_amend_effect(req, eff_row, cutoff_ns=19) is None
    got_obs = observed_amend_effect(req, eff_row, cutoff_ns=20)
    assert got_obs == eff_row
    _record(
        {
            "round": "AG517",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ADAPTER",
            "params": {"venue": venue, "basis": basis, "qty_lots": qty_lots, "cum_at_effect": cum_at_effect},
            "clock": {"decision_ns": 10, "effect_econ_ns": 12, "effect_recv_ns": 20, "cutoff_pre": 19, "cutoff_post": 20},
            "currency": "lots_int",
            "got": {
                "payload_qty": req.payload[qty_field],
                "modeled": list(got_modeled),
                "pre_cutoff": None,
                "post_cutoff_state": got_obs.state,
                "post_cutoff_filled": int(got_obs.filled_lots),
                "post_cutoff_working": int(got_obs.working_lots),
            },
            "exp": {"payload_qty": exp_payload_qty, "modeled": list(exp_modeled)},
        }
    )


@pytest.mark.parametrize(
    "venue,adapter,terminal",
    [
        ("okx_swap", OKXSwapExecutionAdapter, "FILLED"),
        ("binance_usdm", BinanceUsdMExecutionAdapter, "CANCELED"),
    ],
)
@pytest.mark.parametrize("filled", [2, 3])
def test_ag517_h1b_post_cutoff_divergence_and_mutation(
    request, venue: str, adapter, terminal: str, filled: int
):
    ctx = unit_context(venue)
    req = adapter(ctx).amend(working(ctx), request_id="11", quantity_basis="total", quantity_lots=2)
    row_a = effect(ctx, request_id="11", state=terminal, filled_lots=2, working_lots=0)
    row_b = effect(ctx, request_id="11", state=terminal, filled_lots=3, working_lots=0)
    assert row_a != row_b
    assert observed_amend_effect(req, row_a, cutoff_ns=19) is None
    assert observed_amend_effect(req, row_b, cutoff_ns=19) is None
    chosen = row_a if filled == 2 else row_b
    got = observed_amend_effect(req, chosen, cutoff_ns=20)
    assert got == chosen
    got_summary = [got.state, int(got.filled_lots), int(got.working_lots)]
    mutated = deepcopy(got_summary)
    mutated[1] += 1
    diff = _first_diff(mutated, got_summary)
    assert diff
    _record(
        {
            "round": "AG517",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ADAPTER",
            "params": {"venue": venue, "filled": filled},
            "clock": {"cutoff_pre": 19, "cutoff_post": 20},
            "currency": "lots_int",
            "got": {"summary": got_summary, "post_cut_inputs_differ": True, "mutation_diff": diff},
            "exp": {"summary": [terminal, filled, 0]},
        }
    )


@pytest.mark.parametrize(
    "venue,adapter,terminal",
    [
        ("okx_swap", OKXSwapExecutionAdapter, "FILLED"),
        ("binance_usdm", BinanceUsdMExecutionAdapter, "CANCELED"),
    ],
)
def test_ag517_h2_regression_shrink_to_cumulative(request, venue: str, adapter, terminal: str):
    ctx = unit_context(venue)
    req = adapter(ctx).amend(working(ctx), request_id="11", quantity_basis="total", quantity_lots=2)
    row = effect(ctx, request_id="11", state=terminal, filled_lots=3, working_lots=0)
    assert observed_amend_effect(req, row, cutoff_ns=19) is None
    got = observed_amend_effect(req, row, cutoff_ns=20)
    assert got == row
    _record(
        {
            "round": "AG517",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ADAPTER",
            "params": {"venue": venue, "filled": 3},
            "clock": {"cutoff_post": 20},
            "currency": "lots_int",
            "got": {"state": got.state, "filled": int(got.filled_lots), "working": int(got.working_lots)},
            "exp": {"state": terminal, "filled": 3, "working": 0},
        }
    )


@pytest.mark.parametrize(
    "guard",
    ["cum_equals_total_working", "leaves_negative", "binance_filled_on_shrink", "revision_unavailable"],
)
def test_ag517_h3_guard_explicit_contract_errors(request, guard: str):
    if guard == "cum_equals_total_working":
        ctx = unit_context("okx_swap")
        req = OKXSwapExecutionAdapter(ctx).amend(working(ctx), request_id="11", quantity_basis="total", quantity_lots=2)
        with pytest.raises(ValueError, match="still-working exact order revision") as exc:
            modeled_amend_quantity(req, cumulative_at_effect=4)
    elif guard == "leaves_negative":
        ctx = unit_context("okx_swap")
        with pytest.raises((ContractError, ValueError)) as exc:
            OKXSwapExecutionAdapter(ctx).amend(working(ctx), request_id="n", quantity_basis="leaves", quantity_lots=-1)
    elif guard == "binance_filled_on_shrink":
        ctx = unit_context("binance_usdm")
        req = BinanceUsdMExecutionAdapter(ctx).amend(working(ctx), request_id="11", quantity_basis="total", quantity_lots=2)
        bad_row = effect(ctx, request_id="11", state="FILLED", filled_lots=2, working_lots=0)
        with pytest.raises(ContractError, match="AMEND_EFFECT_QUANTITY") as exc:
            observed_amend_effect(req, bad_row, cutoff_ns=20)
    else:
        ctx = unit_context("okx_swap")
        with pytest.raises(ContractError, match="ORDER_REVISION_UNAVAILABLE") as exc:
            OKXSwapExecutionAdapter(ctx).amend(
                replace(working(ctx), received_at_ns=11), request_id="late", quantity_basis="total", quantity_lots=3
            )
    _record(
        {
            "round": "AG517",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "lots_int",
            "got": {"error_type": type(exc.value).__name__, "error": str(exc.value)},
            "exp": {"rejected": True},
        }
    )
