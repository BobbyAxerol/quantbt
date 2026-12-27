"""AG333 independent audit: Spot sell rights after bust/correction — historical
seller vs rebate (`fee=-1`) vs base fee (`fee=1`), testing exact short-1 unit
boundary (`delta in (-1, 0, 1)`) with and without duplicate transport retries
across both `incremental` and `cumulative` report modes, verifying atomic
rollback (no op `22` in operations/cash_postings), exact balances, and single-
field mutation on real `got`.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): mode in (incremental, cumulative),
    fee in (-1, 1), delta in (-1, 0, 1), retry in (False, True) (lots=2).
    Verifies exact rollback (`delta < 0`) vs commit (`delta >= 0`), wallet
    conservation, operation absence, and real-`got` mutation.
  - H2 [regression, ENGINE] (4 cases): `test_signed_receipt_deltas_survive_retries_and_cold_restore`
    subset (mode in (incremental, cumulative), (7,2,-1,None,1) and (7,2,1,3,0)).
  - H3 [new, GUARD] (2 cases): simultaneous rebate + fee cannot be netted to
    backdate inventory (`q=7, cancel_at=13`, both report modes).

Seed: 20261333.
Route: native Q121 recorded_reports spot reduce-only corrections (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import orders
from tests.orders_q12108.test_public_recorded_reports import scheduled
from tests.q12116.test_recorded_spot_reduce_integrity import _native_rows
from tests.q12116.test_recorded_working_quantity_native import simulate
from tests.q12116.test_spot_sell_rights_after_bust import known, path, stream, wallet

SEED = 20261333


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path_f = Path(p)
    out = json.loads(path_f.read_text(encoding="utf-8")) if path_f.exists() else []
    out.append(entry)
    path_f.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("status", "correction_count", "op22_present", "wallet"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("fee", [-1, 1])
@pytest.mark.parametrize("delta", [-1, 0, 1])
@pytest.mark.parametrize("retry", [False, True])
def test_ag333_h1_bust_rebate_vs_fee_short1_rollback_retry(
    request, mode: str, fee: int, delta: int, retry: bool
):
    lots = 2
    q = 7 + max(0, lots + max(fee, 0) - 4) + delta
    raw = path(q, fee, lots, mode=mode, retry=retry)
    remaining = max(0, 4 - lots - max(0, fee))
    if delta < 0:
        with pytest.raises(
            ValueError, match="invalidate an owned spot reduce-only execution"
        ) as err:
            simulate(raw)
        n = err.value.quantbt_financial_partial
        op22 = any(row["operation_id"] == 22 for row in _native_rows(n, "account.operations"))
        assert all(row["operation_id"] != 22 for row in _native_rows(n, "account.cash_postings"))
        exp_wallet = [[0, 990 + 105 * lots, 0], [1, 10 - lots - fee - remaining - 3, remaining + 3]]
        exp = {"status": "rollback", "correction_count": 0, "op22_present": False, "wallet": exp_wallet}
        got = {
            "status": "rollback",
            "correction_count": int(n.order_execution.correction_count),
            "op22_present": op22,
            "wallet": [list(x) for x in wallet(n)],
        }
    else:
        n = simulate(raw).native
        op22 = any(row["operation_id"] == 22 for row in _native_rows(n, "account.operations"))
        exp_wallet = [[0, 2000 - 98 * q + 105 * lots, 0], [1, q - lots - fee - remaining - 3, remaining + 3]]
        exp = {"status": "commit", "correction_count": 1, "op22_present": True, "wallet": exp_wallet}
        got = {
            "status": "commit",
            "correction_count": int(n.order_execution.correction_count),
            "op22_present": op22,
            "wallet": [list(x) for x in wallet(n)],
        }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["wallet"][1][1] += 1
    assert _first_diff(bad, exp) == "wallet"

    _record(
        {
            "round": "AG333",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"mode": mode, "fee": fee, "delta": delta, "retry": retry},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("q,lots,fee,change,extra", [(7, 2, -1, None, 1), (7, 2, 1, 3, 0)])
def test_ag333_h2_reg_signed_receipt_deltas_restore(
    request, mode: str, q: int, lots: int, fee: int, change, extra: int
):
    params = dict(q=q, lots=lots, fee=fee, change=change, peer=3, extra=extra, mode=mode)
    full_views, direct = stream((30,), **params, retry=True)
    views, cold = stream(**params, retry=True)
    assert views == full_views == {t: known(t, q, lots, fee, change, extra) for t in range(4, 26)}
    assert orders(cold) == orders(direct)
    _record(
        {
            "round": "AG333",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"mode": mode, "q": q, "fee": fee, "change": change, "extra": extra},
        }
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_ag333_h3_simultaneous_rebate_not_netted_guard(request, mode: str):
    raw = path(7, lots=4, mode=mode)
    b = raw.order_bundle
    buy, sell, change = b.recorded_reports
    sell = replace(sell, operation=replace(sell.operation, fees=((1, -1, 705), (1, 1, 706))))
    cancel = scheduled(OrderExecutionCommand(action="cancel", command_id=14, order_id=12), 405, 13)
    raw = replace(
        raw,
        order_bundle=replace(
            b, scheduled_commands=(*b.scheduled_commands, cancel), recorded_reports=(buy, sell, change)
        ),
    )
    with pytest.raises(ValueError, match="invalidate an owned spot reduce-only execution") as err:
        simulate(raw)
    n = err.value.quantbt_financial_partial
    assert wallet(n) == [(0, 1410, 0), (1, 3, 3)]
    assert n.order_execution.correction_count == 0
    _record(
        {
            "round": "AG333",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"mode": mode},
            "expected": "ValueError",
        }
    )
