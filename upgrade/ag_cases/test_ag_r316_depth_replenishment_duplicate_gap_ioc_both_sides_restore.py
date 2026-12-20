"""AG316 independent audit: Signed depth replenishment after a partial IOC fill,
duplicate snapshot, optional sequence gap (`previous=6` vs continuous
`previous=5`), `+add_lot` replenishment, and IOC orders on BOTH sides of the
gap across epoch-2 reset and cold stream restore.

Hypotheses:
  - H1 [ENGINE] (new, 16 cases): gap_mode in (False, True), add_lot in (0, 1),
    cut in (6, 12), fee in (1, 3).
    Independent integer oracle verifies fills on both sides of the gap, exact
    balances/fees, lots_consumed, gaps, resets, and cold restore parity.
  - H2 [ENGINE] (regression, 1 case): exact baseline
    `test_duplicate_snapshot_signed_replenishment_and_gap_reconcile` ledger.
  - H3 [GUARD] (new, 1 case): corrupted stream checkpoint SHA-256 rejected and
    single-field mutation on `gaps` caught by comparator.

Seed: 20261316.
Route: native Q121 depth + NativeFinancialStreamSessionV2 (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionFee
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261316


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "balances", "fees", "lots_consumed", "gaps", "resets"):
        if got[k] != exp[k]:
            return k
    return None


def _build_raw(*, gap_mode: bool, add_lot: int, fee_min: int):
    opening = book_event(1, 1, levels=((-1, 100, 3),))
    post_gap_ev = (
        book_event(7, 11, kind="delta", levels=((-1, 100, 100),), previous=6)
        if gap_mode
        else book_event(6, 11, kind="delta", levels=((-1, 100, 1),), previous=5)
    )
    events = (
        opening,
        opening,  # duplicate snapshot must be ignored
        book_event(2, 3, levels=((-1, 100, 3),), previous=1),
        book_event(3, 5, kind="absolute", levels=((-1, 100, 5),), previous=2),
        book_event(4, 7, kind="delta", levels=((-1, 100, 2 + add_lot),), previous=3),
        book_event(5, 9, kind="delta", levels=((-1, 100, -1),), previous=4),
        post_gap_ev,
        book_event(8, 13, epoch=2, reset=True, levels=((-1, 105, 2),)),
    )
    commands = (
        place(10, 2, lots=3, price=100, tif="ioc"),
        place(11, 4, lots=3, price=100, tif="ioc"),
        place(12, 6, lots=5, price=100, tif="ioc"),
        place(13, 8, lots=1, price=100, tif="ioc"),
        place(14, 10, lots=5, price=100, tif="ioc"),
        place(15, 12, lots=5, price=100, tif="ioc"),
        place(16, 14, lots=5, price=105, tif="ioc"),
    )
    raw = request(events, commands)
    fees = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=fee_min),)
    bundle = raw.order_bundle
    inst = replace(bundle.instruments[0], taker_fees=fees)
    return replace(raw, order_bundle=replace(bundle, instruments=(inst,)))


def _ledger(res) -> dict:
    bals = res.financial_audit_page("account.terminal_balances", 0)["rows"]
    ch = res.financial_audit_page("account.fees", 0)["rows"]
    liq = res.native.order_execution.liquidity
    cnt = dict(zip(liq.counter_names, liq.counters, strict=True))
    return {
        "fills": [list(x) for x in fills(res)],
        "balances": [[int(r["available"]), int(r["reserved"])] for r in bals],
        "fees": [int(r["count"]) for r in ch],
        "lots_consumed": int(cnt["lots_consumed"]),
        "gaps": int(cnt["gaps"]),
        "resets": int(cnt["resets"]),
    }


def _restore(prefix, full):
    with NativeFinancialStreamSessionV2(prefix) as sess:
        _advance(sess)
        pkt = sess.checkpoint(caller_schema="qbt.ag316.v1", caller_state=b"v1")
    cold, state = NativeFinancialStreamSessionV2.restore(
        prefix, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema="qbt.ag316.v1"
    )
    assert state == b"v1"
    with cold:
        cold.append(full, expected_generation=0)
        _advance(cold)
        return cold.result(finalize=True)


@pytest.mark.parametrize("gap_mode", [False, True])
@pytest.mark.parametrize("add_lot", [0, 1])
@pytest.mark.parametrize("cut", [6, 12])
@pytest.mark.parametrize("fee", [1, 3])
def test_ag316_h1_duplicate_gap_replenish_ioc_both_sides_restore(
    request, gap_mode: bool, add_lot: int, cut: int, fee: int
):
    raw = _build_raw(gap_mode=gap_mode, add_lot=add_lot, fee_min=fee)
    full = _audited(raw, 14)
    ep = QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    )
    batch = ep.simulate(financial_request=full)
    cold = _restore(_audited(raw, cut), full)

    # Order 14 sees: (2 + add_lot) - 1 (from order 13) - 1 (delta -1) = add_lot!
    exp_fills = [[10, 100, 3], [12, 100, 2], [13, 100, 1]]
    if add_lot:
        exp_fills.append([14, 100, add_lot])
    if not gap_mode:
        exp_fills.append([15, 100, 1])
    exp_fills.append([16, 105, 2])

    total_lots = sum(q for _, _, q in exp_fills)
    total_cost = sum(px * q for _, px, q in exp_fills)
    total_fees = fee * len(exp_fills)
    exp = {
        "fills": exp_fills,
        "balances": [[20000 - total_cost - total_fees, 0], [total_lots, 0]],
        "fees": [fee] * len(exp_fills),
        "lots_consumed": total_lots,
        "gaps": int(gap_mode),
        "resets": 1,
    }
    got_batch = _ledger(batch)
    got_cold = _ledger(cold)
    assert _first_diff(got_batch, exp) is None
    assert _first_diff(got_cold, exp) is None

    bad = deepcopy(got_batch)
    bad["gaps"] += 1
    assert _first_diff(bad, exp) == "gaps"

    _record(
        {
            "round": "AG316",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"gap_mode": gap_mode, "add_lot": add_lot, "cut": cut, "fee": fee},
            "got": got_batch,
            "exp": exp,
        }
    )


def test_ag316_h2_reg_baseline_depth_replenishment(request):
    raw = _build_raw(gap_mode=True, add_lot=1, fee_min=1)
    ep = QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    )
    got = _ledger(ep.simulate(financial_request=_audited(raw, 14)))
    assert got == {
        "fills": [[10, 100, 3], [12, 100, 2], [13, 100, 1], [14, 100, 1], [16, 105, 2]],
        "balances": [[19085, 0], [9, 0]],
        "fees": [1, 1, 1, 1, 1],
        "lots_consumed": 9,
        "gaps": 1,
        "resets": 1,
    }
    _record(
        {
            "round": "AG316",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
        }
    )


def test_ag316_h3_corrupted_checkpoint_sha_rejected(request):
    prefix = _audited(_build_raw(gap_mode=True, add_lot=1, fee_min=1), 6)
    with NativeFinancialStreamSessionV2(prefix) as sess:
        _advance(sess)
        pkt = sess.checkpoint(caller_schema="qbt.ag316.v1", caller_state=b"v1")
    with pytest.raises(ValueError, match="sha256|checksum|digest|mismatch"):
        NativeFinancialStreamSessionV2.restore(
            prefix, pkt, expected_sha256="a" * 64, caller_schema="qbt.ag316.v1"
        )
    _record(
        {
            "round": "AG316",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "expected": "ValueError",
        }
    )
