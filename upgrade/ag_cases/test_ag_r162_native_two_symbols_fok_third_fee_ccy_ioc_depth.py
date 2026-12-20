"""AG162 independent audit: Native event orderbook, TWO symbols, SAME account, competing for a
3RD FEE CURRENCY (currency=2) — NOT atomic triangle!
  - H1 (exact vs 1-minor-unit fee shortfall across 2 FOK orders):
       Two FOK buy orders (sym 0 @ 100 qty=1, sym 1 @ 100 qty=1; taker fee = 3 minor units of
       isolated fee-only currency 2 each, total needed = 6). With ccy2=6 BOTH fill; with ccy2=5
       (1 minor unit short!) the first wins and the second is rejected for fee currency shortage
       (reason='INSUFFICIENT_NATIVE_CURRENCY') with zero partial fill and zero stuck reserve.
  - H2 (reversed request priority / command order):
       Swapping which FOK arrives first flips the winner cleanly (sym 0 wins vs sym 1 wins) when
       ccy2=5, proving deterministic priority consumption of the 3rd fee wallet.
  - H3 (follow-up IOC checking remaining depth vs fee shortfall):
       After the competing FOKs settle (with ccy2=6 or 5), a follow-up IOC BUY on sym 0 requesting
       qty=3 against only 2 remaining displayed ask lots partially fills 2 lots (NO fee reject
       when ccy2 has room, depth-limited remainder canceled!), cleanly separating depth shortfall
       from fee shortfall (ccy2=0 rejects IOC with 0 fills!). Also checks delayed receipt clocks.
  - H4 (real-output mutation control):
       Mutating real wallet balances / fills fails the SAME comparator helper.

Goal: quantbt-ag-a535935-r160-r165 (GOAL_AG160_165_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261162.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, fills, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, place
from tests.q12116.test_fee_tier_working_cash import crossing
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261162


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _fill_tuples(out) -> list[tuple[int, int, int]]:
    return [
        (int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"]))
        for r in reports(out)
        if r["fill_delta_lots"]
    ]


def _assert_two_sym_ledger(
    actual_fills: list[tuple[int, int, int]],
    actual_wallets: dict[tuple[int, int], tuple[int, ...]],
    actual_reasons: list[tuple[int, str]],
    expected_fills: list[tuple[int, int, int]],
    expected_ccy: tuple[int, int, int, int],
    expected_reasons: list[tuple[int, str]],
) -> None:
    """Shared comparator for real outputs and mutated real outputs."""
    assert actual_fills == expected_fills, f"fills mismatch: {actual_fills} != {expected_fills}"
    ccy0, ccy1, ccy2, ccy3 = expected_ccy
    assert actual_wallets.get((0, 0), (0,) * 7) == (ccy0, 0, 0, 0, 0, 0, 0), (
        f"ccy0 mismatch: {actual_wallets.get((0, 0))} != {ccy0}"
    )
    assert actual_wallets.get((0, 1), (0,) * 7) == (ccy1, 0, 0, 0, 0, 0, 0), (
        f"ccy1 mismatch: {actual_wallets.get((0, 1))} != {ccy1}"
    )
    assert actual_wallets.get((0, 2), (0,) * 7) == (ccy2, 0, 0, 0, 0, 0, 0), (
        f"ccy2 (fee wallet) mismatch: {actual_wallets.get((0, 2))} != {ccy2}"
    )
    assert actual_wallets.get((0, 3), (0,) * 7) == (ccy3, 0, 0, 0, 0, 0, 0), (
        f"ccy3 (sym1 base) mismatch: {actual_wallets.get((0, 3))} != {ccy3}"
    )
    assert actual_reasons == expected_reasons, f"reasons mismatch: {actual_reasons} != {expected_reasons}"


def _two_sym_fee_ccy2_request(
    *,
    fee_ccy2: int,
    first_sym: int = 0,
    with_followup_ioc: bool = False,
    followup_qty: int = 3,
    delay: int = 4,
):
    """2 symbols (sym 0: base=1/quote=0; sym 1: base=3/quote=0), SAME account 0.
    Taker fee is charged in ISOLATED 3RD CURRENCY (currency=2): flat 3 minor units per lot!
    Displayed ask depth at price 101: 3 lots on sym 0, 3 lots on sym 1."""
    raw = crossing("depth", 3, 1, threshold=500, delay=delay, cash=1000)
    b = raw.order_bundle
    fee_spec = (OrderExecutionFee(currency=2, basis="native_per_lot", rate="3", minimum_count=0),)
    inst0 = replace(
        b.instruments[0],
        symbol=0,
        base=1,
        quote=0,
        maker_fees=fee_spec,
        taker_fees=fee_spec,
    )
    inst1 = replace(
        inst0,
        symbol=1,
        base=3,
        quote=0,
        maker_fees=fee_spec,
        taker_fees=fee_spec,
    )
    levels = ((-1, 101, 3), (1, 99, 3))
    rows = [
        book_event(1, 1, levels=levels),
        replace(book_event(51, 1, levels=levels), symbol=1, source_id=72, source_sequence=1, sequence=1),
    ]
    c_a = place(10, 4, price=101, lots=1, tif="fok")
    c_b = place(11, 5, price=101, lots=1, tif="fok")
    if first_sym == 0:
        c_a = replace(c_a, command=replace(c_a.command, symbol=0))
        c_b = replace(c_b, command=replace(c_b.command, symbol=1))
    else:
        c_a = replace(c_a, command=replace(c_a.command, symbol=1))
        c_b = replace(c_b, command=replace(c_b.command, symbol=0))

    cmds = [c_a, c_b]
    if with_followup_ioc:
        cmds.append(replace(place(12, 8, price=101, lots=followup_qty, tif="ioc"),
                            command=replace(place(12, 8, price=101, lots=followup_qty, tif="ioc").command, symbol=0)))

    return replace(
        raw,
        accounts=(0,),
        currencies=(raw.currencies[0], raw.currencies[1], raw.currencies[0], raw.currencies[1]),
        fx=(raw.fx[0], raw.fx[1], raw.fx[0], raw.fx[1]),
        opening_balances=(
            (0, 0, (1000, 0, 0, 0, 0, 0, 0)),
            (0, 2, (fee_ccy2, 0, 0, 0, 0, 0, 0)),
        ),
        carry_bundle=CarryBundle(()),
        order_bundle=replace(
            b,
            fee_profiles=(),
            instruments=(inst0, inst1),
            scheduled_commands=tuple(cmds),
            liquidity_bundle=replace(b.liquidity_bundle, events=tuple(rows)),
        ),
    )


@pytest.mark.parametrize("fee_ccy2", (6, 5))
@pytest.mark.parametrize("first_sym", (0, 1))
def test_ag162_h1_h2_two_foks_compete_for_third_fee_currency_exact_vs_short_and_priority(
    fee_ccy2: int, first_sym: int
):
    """H1/H2: Exact ccy2=6 fills both FOK orders (sym 0 & sym 1). Short by 1 minor (ccy2=5) fills
    ONLY the higher-priority (earlier) FOK and rejects the second with INSUFFICIENT_NATIVE_CURRENCY
    and 0 stuck reserve."""
    req = _two_sym_fee_ccy2_request(fee_ccy2=fee_ccy2, first_sym=first_sym, with_followup_ioc=False)
    out = replay(req, 20)
    got_fills = _fill_tuples(out)
    got_wallets = balances(out)
    got_reasons = [(r["order_id"], r["reason"]) for r in reports(out) if r["reason"]]

    if fee_ccy2 == 6:
        exp_fills = [(10, 101, 1), (11, 101, 1)]
        exp_ccy = (1000 - 202, 1, 0, 1)
        exp_reasons = []
    else:
        exp_fills = [(10, 101, 1)]
        exp_ccy = (1000 - 101, 1 if first_sym == 0 else 0, 2, 0 if first_sym == 0 else 1)
        exp_reasons = [(11, "INSUFFICIENT_NATIVE_CURRENCY")]

    _assert_two_sym_ledger(got_fills, got_wallets, got_reasons, exp_fills, exp_ccy, exp_reasons)
    assert out.native.reservation_resources.size == 0
    # Verify delayed receipt clock (+4) on every fill report.
    fill_reps = [r for r in reports(out) if r["fill_delta_lots"]]
    assert all(r["received_at"] == r["economic_at"] + 4 for r in fill_reps)

    _record({
        "round": "AG162",
        "case": f"fok_ccy2_{fee_ccy2}_first_{first_sym}",
        "fills": got_fills,
        "ccy2_left": got_wallets.get((0, 2), (0,))[0],
        "reasons": got_reasons,
        "seed": SEED,
    })


def test_ag162_h3_h4_followup_ioc_depth_vs_fee_shortfall_and_mutation():
    """H3: Follow-up IOC on sym 0 cleanly distinguishes DEPTH shortfall (ccy2=12 enough for 4 lots
    but only 2 displayed ask lots left after FOK 10 -> IOC fills 2 lots, remainder canceled, NO
    fee reason!) from FEE shortfall (ccy2=6 filled both FOKs leaving ccy2=0 -> IOC fills 0 with
    INSUFFICIENT_NATIVE_CURRENCY!).
    H4: Mutating real outputs fails the SAME comparator helper."""
    # Depth-limited follow-up IOC: ccy2=15 covers 6 (FOK10+FOK11) + 9 (IOC12 qty=3 reserve)!
    # IOC12 sees only 2 displayed ask lots left on sym 0 -> fills 2 (fee=6), refunds 3 reserve -> ccy2=3!
    req_depth = _two_sym_fee_ccy2_request(fee_ccy2=15, first_sym=0, with_followup_ioc=True, followup_qty=3)
    out_depth = replay(req_depth, 20)
    got_d_fills = _fill_tuples(out_depth)
    got_d_wallets = balances(out_depth)
    got_d_reasons = [(r["order_id"], r["reason"]) for r in reports(out_depth) if r["reason"]]
    _assert_two_sym_ledger(
        got_d_fills, got_d_wallets, got_d_reasons,
        [(10, 101, 1), (11, 101, 1), (12, 101, 2)],
        (1000 - 404, 3, 3, 1),
        [(12, "IMMEDIATE_REMAINDER_CANCELED")],
    )
    ioc_ord, = [r for r in orders(out_depth) if r["order_id"] == 12]
    assert ioc_ord["working"] == 0 and ioc_ord["terminal_remainder"] == 1

    # 1-minor fee-reserve shortfall control: ccy2=14 (6 spent + 8 left, 1 short of 9 reserve for qty=3!)
    req_res_short = _two_sym_fee_ccy2_request(fee_ccy2=14, first_sym=0, with_followup_ioc=True, followup_qty=3)
    out_res_short = replay(req_res_short, 20)
    _assert_two_sym_ledger(
        _fill_tuples(out_res_short),
        balances(out_res_short),
        [(r["order_id"], r["reason"]) for r in reports(out_res_short) if r["reason"]],
        [(10, 101, 1), (11, 101, 1)],
        (1000 - 202, 1, 8, 1),
        [(12, "INSUFFICIENT_NATIVE_CURRENCY")],
    )

    # Failed FOK 11 (ccy2=5, first_sym=0) leaves ccy2=2 & sym 1 depth untouched; follow-up IOC on sym 0
    # qty=1 also fails INSUFFICIENT_NATIVE_CURRENCY with 0 stuck reserve and full depth preserved.
    req_after_fail = _two_sym_fee_ccy2_request(fee_ccy2=5, first_sym=0, with_followup_ioc=True, followup_qty=1)
    out_after_fail = replay(req_after_fail, 20)
    _assert_two_sym_ledger(
        _fill_tuples(out_after_fail),
        balances(out_after_fail),
        [(r["order_id"], r["reason"]) for r in reports(out_after_fail) if r["reason"]],
        [(10, 101, 1)],
        (1000 - 101, 1, 2, 0),
        [(11, "INSUFFICIENT_NATIVE_CURRENCY"), (12, "INSUFFICIENT_NATIVE_CURRENCY")],
    )
    assert out_after_fail.native.reservation_resources.size == 0

    # Fee-limited follow-up IOC: ccy2=6 exhausted by FOK10 + FOK11 -> IOC12 gets 0 fills due to fee!
    req_fee = _two_sym_fee_ccy2_request(fee_ccy2=6, first_sym=0, with_followup_ioc=True, followup_qty=1)
    out_fee = replay(req_fee, 20)
    got_f_fills = _fill_tuples(out_fee)
    got_f_wallets = balances(out_fee)
    got_f_reasons = [(r["order_id"], r["reason"]) for r in reports(out_fee) if r["reason"]]
    _assert_two_sym_ledger(
        got_f_fills, got_f_wallets, got_f_reasons,
        [(10, 101, 1), (11, 101, 1)],
        (1000 - 202, 1, 0, 1),
        [(12, "INSUFFICIENT_NATIVE_CURRENCY")],
    )
    # Receipt clock check on rejected IOC
    rej_rep, = [r for r in reports(out_fee) if r["order_id"] == 12 and r["reason"]]
    assert rej_rep["received_at"] == rej_rep["economic_at"] + 4

    # H4: real-output mutation checks through SAME comparator
    with pytest.raises(AssertionError, match="ccy2"):
        _assert_two_sym_ledger(
            got_d_fills, got_d_wallets, got_d_reasons,
            [(10, 101, 1), (11, 101, 1), (12, 101, 2)],
            (1000 - 404, 3, 1, 1),
            [(12, "IMMEDIATE_REMAINDER_CANCELED")],
        )
    with pytest.raises(AssertionError, match="reasons mismatch"):
        _assert_two_sym_ledger(
            got_f_fills, got_f_wallets, got_f_reasons,
            [(10, 101, 1), (11, 101, 1)],
            (1000 - 202, 1, 0, 1),
            [],
        )

    _record({
        "round": "AG162",
        "case": "followup_ioc_depth_vs_fee",
        "depth_fills": got_d_fills,
        "depth_ioc_rem": ioc_ord["terminal_remainder"],
        "fee_fills": got_f_fills,
        "fee_reasons": got_f_reasons,
        "seed": SEED,
    })
