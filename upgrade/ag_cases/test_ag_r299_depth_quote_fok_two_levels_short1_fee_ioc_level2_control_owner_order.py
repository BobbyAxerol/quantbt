"""AG299 independent audit: A quote FOK targeting one lot at 100 and one at 101 falls short by
one fee unit in the shortfall case (`budget = 201 + 2*fee - shortfall`), paired
with IOC partial-fill control taking level 1 so follow-up order #11 takes
all four lots at level 2. After a failed FOK, #11 takes all five lots. Swap owners (`o_fok`, `o_ioc` across accounts 0 and 1),
verifying atomic rollback of both levels, per-account quote & base wallets,
fees, `lots_consumed`, and `FOK_INSUFFICIENT_ELIGIBLE_QUANTITY`.

Hypotheses:
  - H1 [ENGINE] (new, 16 cases): fee in (1, 2), shortfall in (1, 0),
    tif in ('fok', 'ioc'), swap_owners in (False, True).
    * Pure independent oracle checking fills, both accounts' quote & base
      `(available, reserved)`, fees, `lots_consumed`, and FOK reject reason.
    * Single-field mutations on copy of real `got` (`o_fok_cash`,
      `lots_consumed`) pinpoint cleanly.
  - H2 [ENGINE] (regression, 2 cases): `test_pending_quote_fok_restores_depth_with_single_suffix_consumption`
    + `test_quote_fok_affordable_residual_leaves_money_and_depth_for_next_order`
    subset (unit in ('quote_notional', 'quote_fee_inclusive'), fee=1).
  - H3 [GUARD] (new, 2 cases): Zero `demand_count` on either quote unit
    raises `ValueError`.

Seed: 20261299.
Route: native Q121 depth quote FOK/IOC (`WT=True` helpers only).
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
from quantbt.core.order_execution import OrderExecutionFee
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request as make_request
from tests.q12116.test_depth_quote_fok_residual import _assert_book, _audited, _request, _run
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance

SEED = 20261299


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "wallets", "fees", "lots_consumed", "fok_rejected"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("fee", [1, 2])
@pytest.mark.parametrize("shortfall", [1, 0])
@pytest.mark.parametrize("tif", ["fok", "ioc"])
@pytest.mark.parametrize("swap_owners", [False, True])
def test_ag299_h1_two_level_quote_fok_short1_fee_ioc_level2_control(
    request, fee: int, shortfall: int, tif: str, swap_owners: bool
):
    o_fok, o_ioc = (1, 0) if swap_owners else (0, 1)
    budget = 201 + 2 * fee - shortfall
    s1 = place(10, 2, tif=tif, price=200)
    first = replace(
        s1,
        command=replace(s1.command, account=o_fok, demand_unit="quote_fee_inclusive", demand_count=budget),
    )
    lots_11 = 6
    s2 = place(11, 3, tif="ioc", price=101, lots=lots_11)
    second = replace(s2, command=replace(s2.command, account=o_ioc))

    raw = make_request([book_event(1, 1, levels=((-1, 100, 1), (-1, 101, 4)))], [first, second])
    orders = raw.order_bundle
    fees = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=fee),)
    inst = replace(orders.instruments[0], maximum_lots=1000, maker_fees=fees, taker_fees=fees)
    raw = replace(
        raw,
        accounts=(0, 1),
        opening_balances=(
            (0, 0, (20_000, 0, 0, 0, 0, 0, 0)),
            (0, 1, (0, 0, 0, 0, 0, 0, 0)),
            (1, 0, (20_000, 0, 0, 0, 0, 0, 0)),
            (1, 1, (0, 0, 0, 0, 0, 0, 0)),
        ),
        order_bundle=replace(orders, instruments=(inst,)),
    )
    res = _run(raw)

    # Pure independent oracle (follow-up IOC demands 6 lots, sweeping full 1+4=5 book!)
    if shortfall == 1 and tif == "fok":
        exp_fills = [(11, 100, 1), (11, 101, 4)]
        o_fok_cost, o_fok_qty = 0, 0
        o_ioc_cost, o_ioc_qty = (100 + fee) + (4 * 101 + fee), 5
        fok_rejected = True
    elif shortfall == 1 and tif == "ioc":
        exp_fills = [(10, 100, 1), (11, 101, 4)]
        o_fok_cost, o_fok_qty = 100 + fee, 1
        o_ioc_cost, o_ioc_qty = 4 * 101 + fee, 4
        fok_rejected = False
    else:
        exp_fills = [(10, 100, 1), (10, 101, 1), (11, 101, 3)]
        o_fok_cost, o_fok_qty = (100 + fee) + (101 + fee), 2
        o_ioc_cost, o_ioc_qty = 3 * 101 + fee, 3
        fok_rejected = False

    exp_wallets = {
        (o_fok, 0): (20_000 - o_fok_cost, 0),
        (o_fok, 1): (o_fok_qty, 0),
        (o_ioc, 0): (20_000 - o_ioc_cost, 0),
        (o_ioc, 1): (o_ioc_qty, 0),
    }
    liq = res.native.order_execution.liquidity
    got_wallets = {
        (int(r["account"]), int(r["currency"])): (int(r["available"]), int(r["reserved"]))
        for r in res.financial_audit_page("account.terminal_balances", 0)["rows"]
    }
    got = {
        "fills": fills(res),
        "wallets": got_wallets,
        "fees": [int(r["count"]) for r in res.financial_audit_page("account.fees", 0)["rows"]],
        "lots_consumed": int(dict(zip(liq.counter_names, liq.counters, strict=True))["lots_consumed"]),
        "fok_rejected": "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY" in res.native.order_execution.report_reasons,
    }
    exp = {
        "fills": exp_fills,
        "wallets": exp_wallets,
        "fees": [fee] * len(exp_fills),
        "lots_consumed": o_fok_qty + o_ioc_qty,
        "fok_rejected": fok_rejected,
    }
    assert _first_diff(got, exp) is None, (fee, shortfall, tif, swap_owners, got, exp)

    mut_pins = None
    if fee == 1 and shortfall == 1 and tif == "fok" and not swap_owners:
        m1 = deepcopy(got)
        m1["wallets"][(o_fok, 0)] = (19_999, 0)
        assert _first_diff(m1, exp) == "wallets"
        m2 = deepcopy(got)
        m2["lots_consumed"] = 4
        assert _first_diff(m2, exp) == "lots_consumed"
        mut_pins = {"o_fok_cash_minus_1": "wallets", "lots_consumed": "lots_consumed"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG299",
        "kind": "new",
        "tag": "ENGINE",
        "fee": fee,
        "shortfall": shortfall,
        "tif": tif,
        "swap_owners": swap_owners,
        "lots_consumed": got["lots_consumed"],
        "fok_rejected": got["fok_rejected"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("unit", ["quote_notional", "quote_fee_inclusive"])
def test_ag299_h2_residual_and_restore_regression(request, unit: str):
    budget = 200 if unit == "quote_notional" else 202
    raw = _request(unit, budget, ((100, 1), (101, 4)), fee=1)
    result = _run(raw)
    _assert_book(result, [(11, 100, 1)], 1)
    assert "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY" in result.native.order_execution.report_reasons

    root = _audited(raw, 1)
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        owner.append(_audited(raw, 3), expected_generation=0)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, state = NativeFinancialStreamSessionV2.restore(
        root, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA,
    )
    with owner:
        assert state == CALLER_BYTES
        _advance(owner)
        _assert_book(owner.result(finalize=True), [(11, 100, 1)], 1)
    _record({"test_id": request.node.nodeid, "round": "AG299", "kind": "regression", "tag": "ENGINE", "unit": unit})


@pytest.mark.parametrize("unit", ["quote_notional", "quote_fee_inclusive"])
def test_ag299_h3_zero_quote_budget_guard(request, unit: str):
    scheduled = place(10, 2, tif="fok", price=200)
    with pytest.raises(ValueError, match="demand_count|positive"):
        replace(scheduled, command=replace(scheduled.command, demand_unit=unit, demand_count=0))
    _record({"test_id": request.node.nodeid, "round": "AG299", "kind": "new", "tag": "GUARD", "unit": unit})
