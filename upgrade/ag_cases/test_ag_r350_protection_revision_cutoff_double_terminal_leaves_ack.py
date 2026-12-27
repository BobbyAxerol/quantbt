"""AG350 independent audit: Protection revision cutoff — after partial fill
(`3` of `4`) and rejected amend (`17`), holds `state="REJECTED"` on BOTH
`term1` (`revision=9, working_lots=0, filled_lots=4, received_at_ns=23`) AND
`term2` (`revision=10, working_lots=second_leaves, filled_lots=4,
received_at_ns=term2_rx`), varying ONLY `second_leaves in (0, 1)` and ONLY
`term2_rx in (24, 25, 26)` against a FIXED `cutoff_ns = 25` across `okx_swap`
and `binance_usdm` and sibling states (`WORKING`, `CANCELED`), plus real-`got`
mutation.

Note: `quantbt.adapters.venue_order_effects` is a pure adapter contract (outside
endpoint `simulate()` call tracking, so `CALLS=0` is recorded honestly).

Hypotheses:
  - H1 [new, ENGINE] (24 cases): venue in ("okx_swap", "binance_usdm"),
    sibling in ("WORKING", "CANCELED"), second_leaves in (0, 1),
    term2_rx in (24, 25, 26), fixed cutoff_ns=25, both term1 & term2 REJECTED.
  - H2 [regression, ENGINE] (4 cases): `test_rejected_increase_keeps_old_leaves`
    subset (venue in ("okx_swap", "binance_usdm"), sibling in ("WORKING", "CANCELED"), outcome="FILLED", late=False).
  - H3 [new, GUARD] (2 cases): `test_terminal_restatement_cannot_add_fills_or_reopen`
    (state in ("FILLED", "CANCELED"), leaves=1 -> constructor ValueError / PROTECTION_TERMINAL_REGRESSION).

Seed: 20261350.
Route: quantbt.adapters.venue_order_effects (pure contract, CALLS=0).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.adapters.venue_order_effects import (
    observed_amend_effect,
    protection_pair_state,
    read_protection_pair_v1,
)
from quantbt.contracts._shared import ContractError
from tests.q12116.test_protection_revision_cutoff import pair
from tests.q12116.test_venue_order_effects import (
    BinanceUsdMExecutionAdapter,
    OKXSwapExecutionAdapter,
    effect,
    unit_context,
    working,
)

SEED = 20261350


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("status", "error_code", "state", "filled_lots", "remaining_lots"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("venue,adapter", [
    ("okx_swap", OKXSwapExecutionAdapter),
    ("binance_usdm", BinanceUsdMExecutionAdapter),
])
@pytest.mark.parametrize("sibling", ["WORKING", "CANCELED"])
@pytest.mark.parametrize("second_leaves", [0, 1])
@pytest.mark.parametrize("term2_rx", [24, 25, 26])
def test_ag350_h1_double_terminal_leaves_and_ack_cutoff(
    request, venue: str, adapter, sibling: str, second_leaves: int, term2_rx: int
):
    ctx = unit_context(venue)
    edit = adapter(ctx).amend(working(ctx), request_id="17", quantity_basis="total", quantity_lots=8)
    rejected = effect(ctx, request_id="17", state="REJECTED", received_at_ns=20)
    kwargs = pair(ctx, rejected)
    other = effect(
        ctx, event_id="peer", venue_order_id="21", state=sibling,
        working_lots=4 if sibling == "WORKING" else 0, filled_lots=0, received_at_ns=16,
    )
    term1 = effect(
        ctx, event_id="term1", request_id="18", revision=9, state="REJECTED",
        economic_at_ns=15, available_at_ns=16, received_at_ns=23,
        working_lots=0, filled_lots=4,
    )
    term2 = effect(
        ctx, event_id="term2", request_id="19", revision=10,
        state="REJECTED",
        economic_at_ns=15, available_at_ns=16, received_at_ns=term2_rx,
        working_lots=second_leaves, filled_lots=4,
    )
    assert ctx.profile.venue == venue
    assert other.state == sibling and other.working_lots == (4 if sibling == "WORKING" else 0)
    assert rejected.received_at_ns == 20 and term1.state == "REJECTED" and term1.received_at_ns == 23 and term1.working_lots == 0 and term1.filled_lots == 4
    assert term2.state == "REJECTED" and term2.received_at_ns == term2_rx and term2.working_lots == second_leaves and term2.filled_lots == 4
    assert observed_amend_effect(edit, rejected, cutoff_ns=19) is None
    assert observed_amend_effect(edit, rejected, cutoff_ns=20) == rejected
    rows = (rejected, other, term1, term2)

    after_terminal = "AWAITING_SIBLING_EFFECT" if sibling == "WORKING" else "TERMINAL"

    if second_leaves == 1 and term2_rx <= 25:
        with pytest.raises(ContractError) as exc_info:
            read_protection_pair_v1(rows, **kwargs, cutoff_ns=25)
        got = {"status": "error", "error_code": exc_info.value.code, "state": None, "filled_lots": None, "remaining_lots": None}
        exp = {"status": "error", "error_code": "PROTECTION_TERMINAL_REGRESSION", "state": None, "filled_lots": None, "remaining_lots": None}
        assert _first_diff(got, exp) is None
        bad = deepcopy(got)
        bad["error_code"] = "OTHER_ERROR"
        assert _first_diff(bad, exp) == "error_code"
    else:
        read = read_protection_pair_v1(rows, **kwargs, cutoff_ns=25)
        got = {"status": "ok", "error_code": None, "state": read.state, "filled_lots": int(read.filled_lots), "remaining_lots": int(read.remaining_lots)}
        exp = {"status": "ok", "error_code": None, "state": after_terminal, "filled_lots": 4, "remaining_lots": 0}
        assert _first_diff(got, exp) is None
        bad = deepcopy(got)
        bad["remaining_lots"] += 1
        assert _first_diff(bad, exp) == "remaining_lots"

    _record(
        {
            "round": "AG350",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "venue": venue,
                "sibling": sibling,
                "second_leaves": second_leaves,
                "term2_rx": term2_rx,
                "cutoff_ns": 25,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("venue,adapter", [
    ("okx_swap", OKXSwapExecutionAdapter),
    ("binance_usdm", BinanceUsdMExecutionAdapter),
])
@pytest.mark.parametrize("sibling", ["WORKING", "CANCELED"])
def test_ag350_h2_reg_rejected_increase_keeps_old_leaves(request, venue: str, adapter, sibling: str):
    ctx = unit_context(venue)
    rejected = effect(ctx, request_id="17", state="REJECTED", received_at_ns=20)
    kwargs = pair(ctx, rejected)
    other = effect(
        ctx, event_id="peer", venue_order_id="21", state=sibling,
        working_lots=4 if sibling == "WORKING" else 0, filled_lots=0, received_at_ns=16,
    )
    final = effect(
        ctx, event_id="last", request_id="18", revision=9, state="FILLED",
        economic_at_ns=15, available_at_ns=16, received_at_ns=23, working_lots=0, filled_lots=4,
    )
    read = read_protection_pair_v1((rejected, other, final), **kwargs, cutoff_ns=20)
    assert (read.filled_lots, read.remaining_lots) == (3, 1)
    _record(
        {
            "round": "AG350",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"venue": venue, "sibling": sibling},
        }
    )


@pytest.mark.parametrize("state", ["FILLED", "CANCELED"])
def test_ag350_h3_terminal_restatement_cannot_reopen(request, state: str):
    ctx = unit_context()
    first = effect(ctx, state=state, working_lots=0, filled_lots=2)
    kwargs = pair(ctx, first)
    repeat = replace(first, revision=9, event_id="repeat", received_at_ns=21)
    # Constructor rejects non-zero working_lots on FILLED/CANCELED directly;
    # REJECTED with working_lots=1 passes construction and triggers PROTECTION_TERMINAL_REGRESSION.
    with pytest.raises(ValueError, match="terminal effect cannot retain a working quantity"):
        effect(ctx, state=state, working_lots=1, filled_lots=2)
    bad = replace(repeat, event_id="bad", revision=10, state="REJECTED", received_at_ns=22, filled_lots=2, working_lots=1)
    assert protection_pair_state((bad, repeat, first), **kwargs, cutoff_ns=21) == ("AWAITING_EFFECT", 2)
    with pytest.raises(ContractError, match="PROTECTION_TERMINAL_REGRESSION"):
        protection_pair_state((bad, repeat, first), **kwargs, cutoff_ns=22)
    _record(
        {
            "round": "AG350",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"state": state},
            "expected": "ContractError",
        }
    )
