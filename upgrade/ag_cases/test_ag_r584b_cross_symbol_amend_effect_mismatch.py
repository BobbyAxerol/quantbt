"""AG584b. cross symbol amend effect mismatch."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.adapters.venue_order_effects import observed_amend_effect
from quantbt.contracts._shared import ContractError

from tests.q12116.test_venue_amend_custody import increase
from tests.q12116.test_venue_order_effects import effect, unit_context, working
from tests.q12116.test_venue_revision_grid import VENUES

SEED = 2026158402
PAIR_SYMBOLS = {
    "okx_swap": ("ETH-USDT-SWAP", "BTC-USDT-SWAP"),
    "binance_usdm": ("ETHUSDT", "BTCUSDT"),
}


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
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG584-B",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "lots",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _make_edit(venue: str, adapter, venue_symbol: str, *, side: int = 1):
    ctx = replace(unit_context(venue), venue_symbol=venue_symbol)
    w = working(ctx, side=side)
    return adapter(ctx).amend(
        w, request_id="17", quantity_basis="leaves", quantity_lots=6, new_price_ticks=89
    )


@pytest.mark.parametrize("venue,adapter", VENUES)
@pytest.mark.parametrize(
    "state,filled,leaves,revision",
    [
        ("WORKING", 3, 5, 8),
        ("FILLED", 8, 0, 8),
        ("CANCELED", 6, 0, 8),
        ("REJECTED", 3, 1, 7),
    ],
)
@pytest.mark.parametrize("direction", ["a_gets_b", "b_gets_a"])
def test_ag584b_h1a_cross_symbol_amend_effect_mismatch(
    request, venue: str, adapter, state: str, filled: int, leaves: int, revision: int, direction: str
):
    sym_a, sym_b = PAIR_SYMBOLS[venue]
    edit_a = _make_edit(venue, adapter, sym_a)
    edit_b = _make_edit(venue, adapter, sym_b)
    # Same account_id, request_id, venue_order_id across two distinct venue_symbols.
    assert edit_a.context.account_id == edit_b.context.account_id
    assert edit_a.request_id == edit_b.request_id
    assert edit_a.working.venue_order_id == edit_b.working.venue_order_id
    assert edit_a.context.venue_symbol != edit_b.context.venue_symbol

    target_edit, other_edit = (edit_a, edit_b) if direction == "a_gets_b" else (edit_b, edit_a)
    row_same = effect(
        target_edit.context, request_id="17", revision=revision,
        state=state, filled_lots=filled, working_lots=leaves,
    )
    row_cross = effect(
        other_edit.context, request_id="17", revision=revision,
        state=state, filled_lots=filled, working_lots=leaves,
    )

    # t - 1 (cutoff=19): neither effect is received yet.
    pre_cross = observed_amend_effect(target_edit, row_cross, cutoff_ns=19)
    pre_same = observed_amend_effect(target_edit, row_same, cutoff_ns=19)
    assert pre_cross is None and pre_same is None

    # t (cutoff=20): cross-symbol effect MUST raise AMEND_EFFECT_MISMATCH; same-symbol MUST accept.
    with pytest.raises(ContractError, match="AMEND_EFFECT_MISMATCH") as ei:
        observed_amend_effect(target_edit, row_cross, cutoff_ns=20)
    accepted = observed_amend_effect(target_edit, row_same, cutoff_ns=20)
    assert accepted == row_same

    got = {
        "pre_cross_none": pre_cross is None,
        "code": ei.value.code,
        "same_accepted": accepted == row_same,
    }
    exp = {"pre_cross_none": True, "code": "AMEND_EFFECT_MISMATCH", "same_accepted": True}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["code"] = "AMEND_EFFECT_QUANTITY"
    assert _first_diff(mut, exp) == "root.code"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {
            "venue": venue, "state": state, "direction": direction,
            "target_symbol": target_edit.context.venue_symbol,
            "other_symbol": other_edit.context.venue_symbol,
        },
        "clock": {"t_minus_1": 19, "t": 20},
        "got": got,
        "exp": exp,
        "branch_evidence": {"same_ids_cross_symbol": True, "mut_check": "root.code"},
    })


@pytest.mark.parametrize("venue,adapter", VENUES)
@pytest.mark.parametrize("symbol_match", ["same", "cross"])
@pytest.mark.parametrize("side", [-1, 1])
def test_ag584b_h1b_late_request_accepted_ack_identity_order(
    request, venue: str, adapter, symbol_match: str, side: int
):
    sym_a, sym_b = PAIR_SYMBOLS[venue]
    edit_a = _make_edit(venue, adapter, sym_a, side=side)
    edit_b = _make_edit(venue, adapter, sym_b, side=side)
    src_ctx = edit_a.context if symbol_match == "same" else edit_b.context
    # Late REQUEST_ACCEPTED ACK arrives at received_at=25, AFTER an earlier t=20 effect.
    late_ack = effect(
        src_ctx, request_id="17", revision=7, state="REQUEST_ACCEPTED",
        filled_lots=3, working_lots=1,
        economic_at_ns=15, available_at_ns=16, received_at_ns=25,
    )
    pre = observed_amend_effect(edit_a, late_ack, cutoff_ns=24)
    assert pre is None
    if symbol_match == "same":
        at_ack = observed_amend_effect(edit_a, late_ack, cutoff_ns=25)
        assert at_ack is None
        got = {"pre_none": True, "at_25": "None"}
        exp = {"pre_none": True, "at_25": "None"}
    else:
        with pytest.raises(ContractError, match="AMEND_EFFECT_MISMATCH") as ei:
            observed_amend_effect(edit_a, late_ack, cutoff_ns=25)
        got = {"pre_none": True, "at_25": ei.value.code}
        exp = {"pre_none": True, "at_25": "AMEND_EFFECT_MISMATCH"}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"venue": venue, "symbol_match": symbol_match, "side": side},
        "clock": {"ack_econ": 15, "ack_recv": 25, "t_minus_1": 24, "t": 25},
        "got": got,
        "exp": exp,
        "branch_evidence": {"late_ack_identity_first": True},
    })


@pytest.mark.parametrize(
    "state,valid",
    [("WORKING", True), ("REJECTED", False)],
)
def test_ag584b_h2_inherited_quantity_authority_regression(request, state: str, valid: bool):
    venue, adapter = VENUES[0]
    edit = increase(venue, adapter, 1)
    row = effect(
        edit.context, request_id="17", revision=8, state=state,
        filled_lots=3, working_lots=5,
    )
    assert observed_amend_effect(edit, row, cutoff_ns=19) is None
    if valid:
        assert observed_amend_effect(edit, row, cutoff_ns=20) == row
        got, exp = {"code": "ACCEPTED"}, {"code": "ACCEPTED"}
    else:
        with pytest.raises(ContractError, match="AMEND_EFFECT_QUANTITY") as ei:
            observed_amend_effect(edit, row, cutoff_ns=20)
        got, exp = {"code": ei.value.code}, {"code": "AMEND_EFFECT_QUANTITY"}
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"state": state, "inherited_from": "test_venue_amend_custody.py"},
        "clock": {"t_minus_1": 19, "t": 20},
        "got": got,
        "exp": exp,
        "branch_evidence": {"inherited": True},
    })


@pytest.mark.parametrize("venue,adapter", VENUES)
@pytest.mark.parametrize("drift_field", ["account_id", "venue_order_id"])
def test_ag584b_h3_cross_account_and_order_mismatch_guard(
    request, venue: str, adapter, drift_field: str
):
    sym_a, _ = PAIR_SYMBOLS[venue]
    edit = _make_edit(venue, adapter, sym_a)
    row = effect(edit.context, request_id="17", revision=8, state="WORKING", filled_lots=3, working_lots=5)
    drifted = replace(row, **{drift_field: "other-id"})
    assert observed_amend_effect(edit, drifted, cutoff_ns=19) is None
    with pytest.raises(ContractError, match="AMEND_EFFECT_MISMATCH") as ei:
        observed_amend_effect(edit, drifted, cutoff_ns=20)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"venue": venue, "drift_field": drift_field},
        "clock": {"t_minus_1": 19, "t": 20},
        "got": {"code": ei.value.code},
        "exp": {"code": "AMEND_EFFECT_MISMATCH"},
        "branch_evidence": {"guard": drift_field},
    })
