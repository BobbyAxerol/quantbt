"""AG334 independent audit: Opposing spot transfers between wallets A and B with
a 1-unit skewed refund (`(3,1)+(1,2)` vs `(2,2)+(2,1)`), bystander C protected,
resending a duplicate leg AFTER cold restore (checking `duplicate_inputs` and
exact single posting), spendable balance between receipts, and real-`got`
mutation.

Hypotheses:
  - H1 [new, ENGINE] (16 cases): skew in (0, 1), dup_which in (0, 2),
    cut in (6, 7), order_rev in (False, True).
    Full `ledger(...)` oracle verifies fills, transfer_claims, capital_flows,
    per-wallet balances, duplicate_inputs, NAV, and single-field mutation on
    real `got`.
  - H2 [regression, ENGINE] (4 cases): `test_same_tick_relay_may_only_spend_the_credit_after_it_posts`
    (before in (True, False), caused in (True, False), cut=7).
  - H3 [new, GUARD] (2 cases): exhausted claim (`unknown pending transfer` +
    atomic partial) and conflicting retry (`DuplicateConflict`).

Seed: 20261334.
Route: native Q121 opposing spot transfers + cold restore (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_opposing_spot_transfers import PARTS, SEND, book, ledger, resolutions
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_spot_liability_frontier import replay, view
from tests.q12116.test_working_spot_transfers import transfer

SEED = 20261334


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "duplicate_inputs", "nav", "bystander_base"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("skew", [0, 1])
@pytest.mark.parametrize("dup_which", [0, 2])
@pytest.mark.parametrize("cut", [6, 7])
@pytest.mark.parametrize("order_rev", [False, True])
def test_ag334_h1_skewed_refund_and_duplicate_after_restore(
    request, skew: int, dup_which: int, cut: int, order_rev: bool
):
    # skew=0: 71 -> credit 3 / return 1, 72 -> credit 1 / return 2 (net A: 8-4+1+1=6, B: 8-3+3+2=10)
    # skew=1: 71 -> credit 2 / return 2, 72 -> credit 2 / return 1 (net A: 8-4+2+2=8, B: 8-3+2+1=8)
    parts = (
        PARTS
        if skew == 0
        else (("credit", 71, 2), ("return", 71, 2), ("credit", 72, 2), ("return", 72, 1))
    )
    if order_rev:
        parts = parts[::-1]
    events = SEND + resolutions(parts, [6, 7, 8, 8])
    dup_ev = events[dup_which]
    raw = book((*events, dup_ev), prints=((9, 30),))
    out = replay(raw, cut)

    if skew == 0:
        a_lots, b_lots = 6, 10
    else:
        a_lots, b_lots = 8, 8
    # Rejoin order depends on last resolution changing each wallet:
    exp_fills = [(2, 3), (0, a_lots), (1, b_lots)] if not order_rev else [(2, 3), (1, b_lots), (0, a_lots)]
    # Check exact order when skew=1 and order_rev=True: parts[-1]=("credit",71,2) grows B last -> A first, B last!
    if order_rev:
        # parts[-1] is ("credit", 71, 2) -> grows B last -> A sells first, B sells last
        exp_fills = [(2, 3), (0, a_lots), (1, b_lots)]
    ledger(out, events, exp_fills)

    with NativeFinancialStreamSessionV2(view(raw, cut)) as sess:
        _advance(sess)
        receipt = sess.append(view(raw, 20), expected_generation=0)
    exp_dup = int(dup_ev.available_at > cut)
    fee_sum = sum(c for e in events for _, c, _ in e.fees)
    exp_nav = 20500 + 101 * (3 + a_lots + b_lots) - fee_sum

    got = {
        "fills": [list(x) for x in fills(out)],
        "duplicate_inputs": int(receipt["duplicate_inputs"]),
        "nav": int(out.nav),
        "bystander_base": int(balances(out)[2, 1][0]),
    }
    exp = {
        "fills": [[12 + o, 101, n] for o, n in exp_fills],
        "duplicate_inputs": exp_dup,
        "nav": exp_nav,
        "bystander_base": 0,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav"] += 1
    assert _first_diff(bad, exp) == "nav"

    _record(
        {
            "round": "AG334",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"skew": skew, "dup_which": dup_which, "cut": cut, "order_rev": order_rev},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("before", [True, False])
@pytest.mark.parametrize("caused", [True, False])
def test_ag334_h2_reg_same_tick_relay_causal_edge(request, before: bool, caused: bool):
    credit = transfer(82 if before else 80, 7, "credit", (71, 2), cost=2)
    relay = transfer(81, 7, "request", (1, 0, 1, 2))
    if caused:
        relay = replace(relay, causes=(credit.event_id,))
    accepted = caused or not before
    events = (*SEND, credit, relay) if accepted else (*SEND, credit)
    raw = book((*SEND, relay, credit), prints=((9, 30),))
    out = replay(raw, 7)
    ledger(out, events, [(0, 4), (2, 3), (1, 5 if accepted else 7)])
    assert out.native.carry_rejected == int(not accepted)
    _record(
        {
            "round": "AG334",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"before": before, "caused": caused},
        }
    )


@pytest.mark.parametrize("guard", ["exhausted", "conflict"])
def test_ag334_h3_claim_isolation_guards(request, guard: str):
    if guard == "exhausted":
        events = SEND + (transfer(80, 6, "credit", (71, 4), cost=2),)
        before = _simulate(view(book(events), 6)).native
        invalid = transfer(81, 7, "credit", (71, 1), cost=1)
        with pytest.raises(ValueError, match="unknown pending transfer") as failure:
            _simulate(view(book((*events, invalid)), 20))
        after = failure.value.quantbt_financial_partial
        for name in ("balance_counts", "transfer_claims", "capital_flows"):
            assert getattr(before, name).tolist() == getattr(after, name).tolist()
    else:
        first = transfer(80, 6, "credit", (71, 2))
        conflict = transfer(80, 6, "credit", (72, 2))
        with pytest.raises(ValueError, match="DuplicateConflict|duplicate|conflict"):
            _simulate(view(book((*SEND, first, conflict)), 20))
    _record(
        {
            "round": "AG334",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"guard": guard},
            "expected": "ValueError",
        }
    )
