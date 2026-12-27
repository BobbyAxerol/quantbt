"""AG342 independent audit: Spot liquid owned reduction — base borrow (`2`) +
`accrue_interest` (`1`), split selling into two orders (`1 lot` at `t=4` and
`1 lot` at `t=6`), inserting `pay_interest` (`1` base) at `t=5` between the two
sales, checking exact `owned` boundary (`gap in (-1, 0, 1)`), `base_fee`
(`True`/`False`), `tif` (`ioc`/`fok`), debt protection (`available >= principal + interest`),
`lots_consumed`, and real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): repay_between in (False, True), base_fee in (False, True),
    owned_gap in (-1, 0, 1), tif in ("ioc", "fok").
  - H2 [regression, ENGINE] (3 cases): `test_depth_spot_reduction_sums_base_fees_and_preserves_fok_atomicity`.
  - H3 [new, GUARD] (2 cases): `test_base_debt_and_fee_survive_restore_before_late_recorded_fill`
    ((2, False), (3, True) raise `ValueError("recorded spot reduce-only execution exceeds owned base")`).

Seed: 20261342.
Route: native Q121 spot depth + borrow/interest + reduce-only (WT=True).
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
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from tests.q12116.test_recorded_working_quantity_native import simulate
from tests.q12116.test_spot_liquid_owned_reduction import _financial, _native_book

SEED = 20261342


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("holdings", "lots_sold", "lots_consumed"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("repay_between", [False, True])
@pytest.mark.parametrize("base_fee", [False, True])
@pytest.mark.parametrize("owned_gap", [-1, 0, 1])
@pytest.mark.parametrize("tif", ["ioc", "fok"])
def test_ag342_h1_two_sales_interest_repay_between(
    request, repay_between: bool, base_fee: bool, owned_gap: int, tif: str
):
    # Borrow=2, initial accrued interest=1.
    # Sale 1 at t=4 needs `1 + base_fee` owned base.
    # Optional pay_interest(1) at t=5 reduces accrued interest 1 -> 0 (still deducts 1 base from available!).
    # Sale 2 at t=6 needs `1 + base_fee` owned base.
    # _financial(owned) borrows +2 base at t=0, so starting available base is owned+2
    # and liquid owned base above debt (principal=2 + interest=1) is owned-1.
    per_sale = 1 + int(base_fee)
    owned = 1 + 2 * per_sale + owned_gap
    req = _financial(owned, base_fee=base_fee)
    if repay_between:
        req = replace(
            req,
            operations=(*req.operations, FinancialOperation(72, 72, "pay_interest", (0, 1, 1), 5, 5)),
        )
    order = req.order_bundle
    tmpl = order.scheduled_commands[0]
    s1 = replace(
        tmpl, event_id=201, source_id=201, economic_at=4, available_at=4, received_at=4,
        command=replace(tmpl.command, command_id=101, order_id=101, demand_count=1, tif=tif),
    )
    s2 = replace(
        tmpl, event_id=202, source_id=202, economic_at=6, available_at=6, received_at=6,
        command=replace(tmpl.command, command_id=102, order_id=102, demand_count=1, tif=tif),
    )
    binding, = order.instruments
    if base_fee:
        fee = replace(binding.taker_fees[0], currency=1)
        binding = replace(binding, maker_fees=(fee,), taker_fees=(fee,))
    profile = LiquidityExecutionProfile(revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=100)
    event = LiquidityExecutionEvent(
        event_id=800, source_id=800, source_sequence=1,
        economic_at=1, available_at=1, received_at=1, symbol=0, epoch=1, sequence=1, kind="snapshot",
        levels=(LiquidityExecutionLevel(side=1, price_ticks=106, lots=2),),
    )
    req = replace(
        req,
        order_bundle=replace(
            order, scheduled_commands=(s1, s2), recorded_reports=(),
            instruments=(binding,), liquidity_bundle=LiquidityExecutionBundle(profile=profile, events=(event,)),
        ),
    )
    native = simulate(req).native
    holdings, sales = _native_book(native)
    book = native.order_execution.liquidity
    lots_consumed = int(dict(zip(book.counter_names, book.counters, strict=True))["lots_consumed"])

    # Independent oracle:
    # Start: quote=100, base_avail=owned+2 (includes +2 borrowed), debt_p=2, debt_i=1 (liquid_owned = owned - 1).
    # Sale 1 (t=4): fills 1 if liquid_owned >= per_sale.
    # pay_interest (t=5): pays 1 base, reduces debt_i 1->0 (liquid_owned unchanged!).
    # Sale 2 (t=6): fills 1 if remaining liquid_owned >= per_sale.
    liquid = owned - 1
    q_cash = 100
    base_avail = owned + 2
    sold = 0
    for idx in (1, 2):
        if liquid >= per_sale:
            liquid -= per_sale
            base_avail -= per_sale
            q_cash += 106 - (0 if base_fee else 1)
            sold += 1
        if idx == 1 and repay_between:
            base_avail -= 1
    rem_i = 0 if repay_between else 1
    assert base_avail >= 2 + rem_i
    exp_holdings = (q_cash, base_avail, 0, 2, rem_i, 0)
    got = {"holdings": list(holdings), "lots_sold": sold, "lots_consumed": lots_consumed}
    exp = {"holdings": list(exp_holdings), "lots_sold": sold, "lots_consumed": sold}
    assert len(sales) == sold
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["lots_consumed"] += 1
    assert _first_diff(bad, exp) == "lots_consumed"

    _record(
        {
            "round": "AG342",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "repay_between": repay_between,
                "base_fee": base_fee,
                "owned_gap": owned_gap,
                "tif": tif,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize(
    "owned,tif,quote,base,prices",
    [(4, "ioc", 206, 4, ["106"]), (4, "fok", 100, 6, []), (5, "fok", 311, 3, ["106", "105"])],
)
def test_ag342_h2_reg_depth_spot_fok_atomicity(request, owned, tif, quote, base, prices):
    req = _financial(owned)
    order = req.order_bundle
    entry = order.scheduled_commands[0]
    entry = replace(entry, economic_at=4, available_at=4, received_at=4, command=replace(entry.command, tif=tif))
    binding, = order.instruments
    fee = replace(binding.taker_fees[0], currency=1)
    binding = replace(binding, maker_fees=(fee,), taker_fees=(fee,))
    profile = LiquidityExecutionProfile(revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=100)
    event = LiquidityExecutionEvent(
        event_id=800, source_id=800, source_sequence=1,
        economic_at=1, available_at=1, received_at=1, symbol=0, epoch=1, sequence=1, kind="snapshot",
        levels=tuple(LiquidityExecutionLevel(side=1, price_ticks=p, lots=1) for p in (106, 105)),
    )
    req = replace(
        req,
        order_bundle=replace(
            order, scheduled_commands=(entry,), recorded_reports=(),
            instruments=(binding,), liquidity_bundle=LiquidityExecutionBundle(profile=profile, events=(event,)),
        ),
    )
    native = simulate(req).native
    holdings, sales = _native_book(native)
    assert holdings == (quote, base, 0, 2, 1, 0)
    assert [(count, px, at, known) for _, count, px, at, known in sales] == [(-1, px, 4, 4) for px in prices]
    _record(
        {
            "round": "AG342",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"owned": owned, "tif": tif},
        }
    )


@pytest.mark.parametrize("owned,base_fee", [(2, False), (3, True)])
def test_ag342_h3_debt_and_fee_survive_restore_guard(request, owned: int, base_fee: bool):
    full = _financial(owned, base_fee=base_fee)
    initial = replace(full.order_bundle, recorded_reports=full.order_bundle.recorded_reports[:1])
    req = FinancialExecutionRequestV1(financial=replace(full, as_of=14, order_bundle=initial))
    cfg = dict(execution_source="recorded_reports")
    with NativeFinancialStreamSessionV2(req, **cfg) as orig:
        _advance(orig)
        ckpt = orig.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    restored, caller = NativeFinancialStreamSessionV2.restore(
        req, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema=CALLER_SCHEMA, **cfg
    )
    with restored:
        assert caller == CALLER_BYTES
        restored.append(FinancialExecutionRequestV1(financial=full), expected_generation=0)
        with pytest.raises(ValueError, match="recorded spot reduce-only execution exceeds owned base"):
            _advance(restored)
    _record(
        {
            "round": "AG342",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"owned": owned, "base_fee": base_fee},
            "expected": "ValueError",
        }
    )
