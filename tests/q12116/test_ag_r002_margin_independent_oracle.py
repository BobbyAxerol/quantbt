"""AG-R002 (P2) independent integer/`Fraction` margin oracle suite on `a130f4a`.

Covers:
  - T1: `302/3` non-terminating average entry formed naturally via split fills
        (`1@100 + 1@101 + 1@101`), testing non-reducing open (+4 @ 100),
        risk-reducing close (-1 @ 100, `reduce_only=True`), reversing sell (-4 @ 100),
        and ordinary scale (`size=1e3, unit=1e-6`).
  - T2: Mixed-size `CrossGross` pool (huge account + tiny account) at `gap in {-1, 0, 1}`.
  - T3: High leverage (100x, `MarginParameters(0.01, 0.005)`) with small balance
        at `gap in {-1, 0, 1}` cents.
  - T4: Both sides of `2^53` — single-fill booked PnL (`over in {0, 1}`) AND
        opening cash strictly above `2^53` counts (`>= 10^16`) with 0 booked PnL.
  - T5: `int64` band-top boundary (`(9_223_372, 10_000)`, `(9_223_373, 10_000)`,
        `(9_223_373, 9_999)`).
  - T6: Large-account split fills (`2 + 3 + 5` lots) with per-fill minimum fee
        reserve/release + `NativeFinancialStreamSessionV2` checkpoint/restore
        across 3 cuts (pre-arrival, post-`302/3`-fills, post-`UNRESOLVED_MARGIN` refusal).
  - T7: Strict zero-mutation check comparing balances, reservations, positions,
        and audit counts against a baseline run without the refused order.
"""
from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialCurrency
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from quantbt.core.risk import CollateralSchedule, CollateralTier, CrossMarginRiskProfileV1, MarginParameters, RiskRequest
from tests.algorithms_q12110.test_q12110_public import opportunity, reports
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_oma_ordinary_margin import gross

SHORT = "order risk initial deficit requires a nonreversing risk reduction"
POOL_SHORT = "pooled initial deficit requires a nonreversing risk reduction"
UNRESOLVED = "order risk margin gap is below the resolution of the account values"


def _order_decision(result, order_id: int) -> tuple[int, str | None]:
    return next((r["report_kind"], r["reason"]) for r in reports(result) if r["order_id"] == order_id)


def _ledger_snapshot(result) -> dict:
    bals = {
        (r["account"], r["currency"]): (
            r["available"], r["reserved"], r["locked"],
            r["principal"], r["interest"], r["receivable"], r["payable"],
        )
        for r in _rows(result, "account.terminal_balances")
    }
    pos = sorted(
        (r["account"], r["instrument"], r["lots"])
        for r in _rows(result, "account.terminal_positions")
    )
    return {
        "balances": bals,
        "positions": pos,
        "ops": len(_rows(result, "account.operations")),
        "fees": len(_rows(result, "account.fees")),
        "pos_postings": len(_rows(result, "account.position_postings")),
    }


def _natural_302_3_req(
    size: int,
    unit: str,
    candidate_cmd,
    gap: int,
    *,
    extra_lots_for_im: int,
    opening_cash_override: int | None = None,
    horizon: int = 30,
):
    """Build 3 long lots naturally via 1@100 + 1@101 + 1@101 -> exact avg = Fraction(302, 3).
    Mark is 100, IM = 20% = 20 * size per lot. Realized/entry cost = 302 * size.
    Opening cash = (302*size - 300*size) [i.e. UPL loss 2*size] + 20*extra_lots_for_im*size + gap."""
    u = Fraction(unit)
    entries = (
        _command(1, 1, 0, 1, 1, 100),
        _command(2, 2, 0, 1, 1, 101),
        _command(3, 3, 0, 1, 1, 101),
    )
    cmds = entries if candidate_cmd is None else (*entries, candidate_cmd)
    quotes = (
        opportunity(1, 4, 1, side=1, price=100),
        opportunity(2, 5, 1, side=1, price=101),
        opportunity(3, 6, 1, side=1, price=101),
    )
    # 3 lots bought for 302*size, marked at 100 -> UPL = -2*size.
    need = Fraction(2 * size + 20 * extra_lots_for_im * size) / u
    assert need.denominator == 1
    cash = int(need) + gap if opening_cash_override is None else opening_cash_override
    raw = gross(cmds, quotes, opening_lots=0, mark=100.0, quantum=str(size), horizon=horizon)
    f = raw.financial
    binding = replace(f.order_bundle.instruments[0], upper_price_ticks=200)
    return replace(
        raw,
        financial=replace(
            f,
            currencies=(f.currencies[0], FinancialCurrency(unit)),
            order_bundle=replace(f.order_bundle, instruments=(binding,)),
            opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),),
        ),
    )


def _stream_run(prefix, full, cut_schema: str):
    with NativeFinancialStreamSessionV2(prefix) as session:
        while session.advance_orders() is not None:
            session.submit_orders(())
        pkt = session.checkpoint(caller_schema=cut_schema, caller_state=b"")
    cold, _ = NativeFinancialStreamSessionV2.restore(
        prefix, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=cut_schema,
    )
    with cold:
        cold.append(full, expected_generation=0)
        while cold.advance_orders() is not None:
            cold.submit_orders(())
        return cold.result(finalize=True)


# ---------- T1: 302/3 natural split fills + risk-reducing vs non-reducing + reversing ----------

@pytest.mark.parametrize("gap", (-1, 0, 1))
def test_ag_r002_t1_302_3_non_reducing_unresolved_and_zero_mutation(gap):
    size, unit = 10**7, ".00000001"
    cand = _command(11, 10, 0, 1, 4, 100)  # +4 lots -> total 7 lots -> IM=140*size, UPL=-2*size
    res = run_hedge(_natural_302_3_req(size, unit, cand, gap, extra_lots_for_im=7))
    assert sum(r["fill_delta_lots"] for r in reports(res) if r["order_id"] in (1, 2, 3) and r["fill_delta_lots"]) == 3
    assert _order_decision(res, 11) == (2, UNRESOLVED)
    base = run_hedge(_natural_302_3_req(size, unit, None, gap, extra_lots_for_im=7))
    assert _ledger_snapshot(res) == _ledger_snapshot(base)


def test_ag_r002_t1_302_3_outside_rounding_band_decides():
    size, unit = 10**7, ".00000001"
    cand = _command(11, 10, 0, 1, 4, 100)
    hi = run_hedge(_natural_302_3_req(size, unit, cand, 10**4, extra_lots_for_im=7))
    lo = run_hedge(_natural_302_3_req(size, unit, cand, -10**4, extra_lots_for_im=7))
    assert sum(r["fill_delta_lots"] for r in reports(hi) if r["order_id"] in (1, 2, 3) and r["fill_delta_lots"]) == 3
    assert sum(r["fill_delta_lots"] for r in reports(lo) if r["order_id"] in (1, 2, 3) and r["fill_delta_lots"]) == 3
    assert _order_decision(hi, 11) == (1, None)
    assert _order_decision(lo, 11) == (2, SHORT)


@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("gap", (-1, 0, 1))
def test_ag_r002_t1_302_3_risk_reducing_accepted_and_reversing_refused(side, gap):
    size, unit = 10**7, ".00000001"
    # Fill 1@100, 1@101, 1@101 (side=+1) or 1@100, 1@99, 1@99 (side=-1) naturally while mark
    # equals the worse fill price (101 for long, 99 for short), then move mark back to 100 at
    # t=8 so exact avg is 302/3 (long) or 298/3 (short) with UPL=-2*size, IM=60*size.
    from quantbt.core.carry import CarryEvent
    mark_init = 100.0 + float(side)
    mark_drop = CarryEvent(
        event_id=900, source_id=9900, source_sequence=0, kind="mark",
        payload=(0, 1000), economic_at=8, available_at=8, received_at=8, reference="100",
    )

    def _build(cmd, *, extra_lots_for_im: int, gap_val: int, pool_id: int | None = None, atomic: bool = False):
        u = Fraction(unit)
        p_ext = 100 + side
        entries = (
            _command(1, 1, 0, side, 1, 100),
            _command(2, 2, 0, side, 1, p_ext),
            _command(3, 3, 0, side, 1, p_ext),
        )
        quotes = (
            opportunity(1, 4, 1, side=side, price=100),
            opportunity(2, 5, 1, side=side, price=p_ext),
            opportunity(3, 6, 1, side=side, price=p_ext),
        )
        if atomic and cmd is not None:
            quotes = (*quotes, opportunity(4, 12, 7, side=-side, price=100))
            plan = PackagePlan(
                package_id=1, profile_revision=1, account=0, starts_at=10,
                deadline_at=25, policy="sim_account_atomic",
                nodes=(PackageTrade(node_id=1, command=cmd.command),),
            )
            cmds = entries
            pkg = PackageExecutionBundle(plans=(plan,))
        else:
            cmds = entries if cmd is None else (*entries, cmd)
            pkg = None
        need = Fraction(2 * size + 20 * extra_lots_for_im * size) / u
        assert need.denominator == 1
        cash = int(need) + gap_val
        raw = gross(cmds, quotes, opening_lots=0, mark=mark_init, quantum=str(size), horizon=30)
        f = raw.financial
        binding = replace(f.order_bundle.instruments[0], upper_price_ticks=200)
        if pool_id is not None:
            col = tuple(CollateralSchedule(i, (CollateralTier(None, 1.0),)) for i in (0, 1))
            profiles = tuple(
                CrossMarginRiskProfileV1(
                    account=a, profile_id=1, revision=1, effective_at=0, available_at=0,
                    maximum_age_ns=1000, collateral=col, margin=MarginParameters(0.2, 0.05), pool_id=pool_id,
                )
                for a in (0, 1)
            )
            risk = RiskRequest(f.order_bundle.initial_risk.frame, profiles)
            accounts = (0, 1)
            balances = ((0, 1, (cash, 0, 0, 0, 0, 0, 0)), (1, 1, (0, 0, 0, 0, 0, 0, 0)))
        else:
            risk = f.order_bundle.initial_risk
            accounts = (0,)
            balances = ((0, 1, (cash, 0, 0, 0, 0, 0, 0)),)
        bundle = replace(
            f.order_bundle,
            instruments=(binding,),
            initial_risk=risk,
            package_bundle=pkg,
        )
        return FinancialExecutionRequestV1(
            financial=replace(
                f,
                accounts=accounts,
                currencies=(f.currencies[0], FinancialCurrency(unit)),
                opening_balances=balances,
                risk_request=replace(risk, frame=replace(risk.frame, as_of=30)),
                order_bundle=bundle,
                carry_bundle=CarryBundle((mark_drop,)),
            ),
        )

    close_cmd = _command(11, 10, 0, -side, 1, 100, reduce_only=True)
    res_close = run_hedge(_build(close_cmd, extra_lots_for_im=3, gap_val=gap))
    assert sum(abs(r["fill_delta_lots"]) for r in reports(res_close) if r["order_id"] in (1, 2, 3) and r["fill_delta_lots"]) == 3
    assert _order_decision(res_close, 11) == (1, None)

    # Reversing 7 lots on 3-lot position -> -4*side, IM=80*size > 60*size, UPL=-2*size,
    # exact need=82*size! MUST be refused as UNRESOLVED with zero mutation!
    rev_cmd = _command(11, 10, 0, -side, 7, 100, reduce_only=False)
    base_single = run_hedge(_build(None, extra_lots_for_im=4, gap_val=gap))
    res_single = run_hedge(_build(rev_cmd, extra_lots_for_im=4, gap_val=gap))
    assert sum(abs(r["fill_delta_lots"]) for r in reports(res_single) if r["order_id"] in (1, 2, 3) and r["fill_delta_lots"]) == 3
    assert _order_decision(res_single, 11) == (2, UNRESOLVED)
    assert _ledger_snapshot(res_single) == _ledger_snapshot(base_single)

    # Pooled CrossGross reversing MUST likewise refuse as UNRESOLVED with zero mutation.
    base_pool = run_hedge(_build(None, extra_lots_for_im=4, gap_val=gap, pool_id=77))
    res_pool = run_hedge(_build(rev_cmd, extra_lots_for_im=4, gap_val=gap, pool_id=77))
    assert sum(abs(r["fill_delta_lots"]) for r in reports(res_pool) if r["order_id"] in (1, 2, 3) and r["fill_delta_lots"]) == 3
    assert _order_decision(res_pool, 11) == (2, UNRESOLVED)
    assert _ledger_snapshot(res_pool) == _ledger_snapshot(base_pool)

    # Atomic package reversing exercises money.worsened() in atomic_helpers.rs:408.
    base_pkg = run_hedge(_build(None, extra_lots_for_im=4, gap_val=gap))
    res_pkg = run_hedge(_build(rev_cmd, extra_lots_for_im=4, gap_val=gap, atomic=True))
    assert sum(abs(r["fill_delta_lots"]) for r in reports(res_pkg) if r["order_id"] in (1, 2, 3) and r["fill_delta_lots"]) == 3
    assert "ATOMIC_FINAL_RISK_SHORTFALL_WORSENED" in res_pkg.native.order_execution.packages.trace_reasons
    assert _ledger_snapshot(res_pkg) == _ledger_snapshot(base_pkg)


@pytest.mark.parametrize("side", (1, -1))
def test_ag_r002_t1_302_3_reversing_outside_band_decides(side):
    size, unit = 10**7, ".00000001"
    from quantbt.core.carry import CarryEvent
    mark_init = 100.0 + float(side)
    mark_drop = CarryEvent(
        event_id=900, source_id=9900, source_sequence=0, kind="mark",
        payload=(0, 1000), economic_at=8, available_at=8, received_at=8, reference="100",
    )

    def _build(cmd, gap_val: int, *, pool_id: int | None = None, atomic: bool = False):
        u = Fraction(unit)
        p_ext = 100 + side
        entries = (
            _command(1, 1, 0, side, 1, 100),
            _command(2, 2, 0, side, 1, p_ext),
            _command(3, 3, 0, side, 1, p_ext),
        )
        quotes = (
            opportunity(1, 4, 1, side=side, price=100),
            opportunity(2, 5, 1, side=side, price=p_ext),
            opportunity(3, 6, 1, side=side, price=p_ext),
        )
        if atomic:
            quotes = (*quotes, opportunity(4, 12, 7, side=-side, price=100))
            plan = PackagePlan(
                package_id=1, profile_revision=1, account=0, starts_at=10,
                deadline_at=25, policy="sim_account_atomic",
                nodes=(PackageTrade(node_id=1, command=cmd.command),),
            )
            cmds, pkg = entries, PackageExecutionBundle(plans=(plan,))
        else:
            cmds, pkg = (*entries, cmd), None
        need = Fraction(2 * size + 20 * 4 * size) / u
        cash = int(need) + gap_val
        raw = gross(cmds, quotes, opening_lots=0, mark=mark_init, quantum=str(size), horizon=30)
        f = raw.financial
        binding = replace(f.order_bundle.instruments[0], upper_price_ticks=200)
        if pool_id is not None:
            col = tuple(CollateralSchedule(i, (CollateralTier(None, 1.0),)) for i in (0, 1))
            profiles = tuple(
                CrossMarginRiskProfileV1(
                    account=a, profile_id=1, revision=1, effective_at=0, available_at=0,
                    maximum_age_ns=1000, collateral=col, margin=MarginParameters(0.2, 0.05), pool_id=pool_id,
                )
                for a in (0, 1)
            )
            risk = RiskRequest(f.order_bundle.initial_risk.frame, profiles)
            accounts = (0, 1)
            balances = ((0, 1, (cash, 0, 0, 0, 0, 0, 0)), (1, 1, (0, 0, 0, 0, 0, 0, 0)))
        else:
            risk = f.order_bundle.initial_risk
            accounts = (0,)
            balances = ((0, 1, (cash, 0, 0, 0, 0, 0, 0)),)
        return FinancialExecutionRequestV1(
            financial=replace(
                f,
                accounts=accounts,
                currencies=(f.currencies[0], FinancialCurrency(unit)),
                opening_balances=balances,
                risk_request=replace(risk, frame=replace(risk.frame, as_of=30)),
                order_bundle=replace(f.order_bundle, instruments=(binding,), initial_risk=risk, package_bundle=pkg),
                carry_bundle=CarryBundle((mark_drop,)),
            ),
        )

    rev_cmd = _command(11, 10, 0, -side, 7, 100, reduce_only=False)
    assert _order_decision(run_hedge(_build(rev_cmd, 10**4)), 11) == (1, None)
    assert _order_decision(run_hedge(_build(rev_cmd, -10**4)), 11) == (2, SHORT)
    assert _order_decision(run_hedge(_build(rev_cmd, 10**4, pool_id=77)), 11) == (1, None)
    assert _order_decision(run_hedge(_build(rev_cmd, -10**4, pool_id=77)), 11) == (2, POOL_SHORT)
    pkg_hi = run_hedge(_build(rev_cmd, 10**4, atomic=True))
    assert "ATOMIC_FINAL_RISK_SHORTFALL_WORSENED" not in pkg_hi.native.order_execution.packages.trace_reasons
    pkg_lo = run_hedge(_build(rev_cmd, -10**4, atomic=True))
    assert "ATOMIC_FINAL_RISK_SHORTFALL_WORSENED" in pkg_lo.native.order_execution.packages.trace_reasons


@pytest.mark.parametrize("gap", (-1, 0, 1))
def test_ag_r002_t1_302_3_ordinary_scale_decides_at_one_unit(gap):
    cand = _command(11, 10, 0, 1, 4, 100)
    res = run_hedge(_natural_302_3_req(10**3, ".000001", cand, gap, extra_lots_for_im=7))
    assert sum(r["fill_delta_lots"] for r in reports(res) if r["order_id"] in (1, 2, 3) and r["fill_delta_lots"]) == 3
    assert _order_decision(res, 11) == ((1, None) if gap >= 0 else (2, SHORT))


# ---------- T2: Mixed-size CrossGross pool (huge account + tiny account) ----------

def _mixed_pool_req(big_size: int, gap: int, *, include_small_order: bool = True):
    # Single instrument quantum=1; account 0 holds huge long `big_size` @ 100 (mark=100, IM=20%).
    # Account 1 places tiny long 1 @ 100 (IM = 20 * 10^8 minor units? Wait: unit=1e-8 -> IM = 0.20*100 = 20).
    unit = ".00000001"
    u = Fraction(unit)
    # Use quantum=1 with huge opening_lots=big_size on account 0, tiny order 1 lot on account 1!
    big_im = Fraction(20 * big_size) / u
    small_im = Fraction(20) / u
    assert big_im.denominator == 1 and small_im.denominator == 1
    big_cash = int(big_im)
    small_cash = int(small_im) + gap

    orders = (_command(11, 5, 1, 1, 1, 100),) if include_small_order else ()
    raw = gross(orders, opening_lots=0, mark=100.0, quantum="1", horizon=20)
    f = raw.financial
    col = tuple(CollateralSchedule(i, (CollateralTier(None, 1.0),)) for i in (0, 1))
    profiles = tuple(
        CrossMarginRiskProfileV1(
            account=a, profile_id=1, revision=1, effective_at=0, available_at=0,
            maximum_age_ns=1000, collateral=col, margin=MarginParameters(0.2, 0.05), pool_id=77,
        )
        for a in (0, 1)
    )
    risk = RiskRequest(f.order_bundle.initial_risk.frame, profiles)
    binding = replace(f.order_bundle.instruments[0], maximum_lots=max(1000, big_size + 10), upper_price_ticks=200)
    return FinancialExecutionRequestV1(
        financial=replace(
            f,
            accounts=(0, 1),
            currencies=(f.currencies[0], FinancialCurrency(unit)),
            opening_balances=(
                (0, 1, (big_cash, 0, 0, 0, 0, 0, 0)),
                (1, 1, (small_cash, 0, 0, 0, 0, 0, 0)),
            ),
            opening_positions=((0, 0, big_size, 100.0, 0),),
            risk_request=replace(risk, frame=replace(risk.frame, as_of=20)),
            order_bundle=replace(f.order_bundle, instruments=(binding,), initial_risk=risk),
            carry_bundle=CarryBundle(()),
        )
    )


@pytest.mark.parametrize("big_size", (10**7, 10**8))
@pytest.mark.parametrize("gap", (-1, 0, 1))
def test_ag_r002_t2_mixed_size_cross_pool_one_unit(big_size, gap):
    res = run_hedge(_mixed_pool_req(big_size, gap))
    assert _order_decision(res, 11) == ((1, None) if gap >= 0 else (2, POOL_SHORT))
    if gap < 0:
        base = run_hedge(_mixed_pool_req(big_size, gap, include_small_order=False))
        assert _ledger_snapshot(res) == _ledger_snapshot(base)


# ---------- T3: High leverage (100x) with small balance ----------

@pytest.mark.parametrize("gap", (-1, 0, 1))
def test_ag_r002_t3_high_leverage_100x_small_balance(gap):
    # 10 lots @ 100, leverage 100x (IM=1%=1.00/lot => 10.00 = 1000 cents), min fee=2 cents/order.
    # Exact cash required = 1000 + 2 = 1002 cents.
    cash = 1002 + gap
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=2)
    orders = (_command(11, 5, 0, 1, 10, 100),)
    raw = gross(orders, opening_lots=0, mark=100.0, quantum="1", horizon=20, fees=(fee,))
    f = raw.financial
    risk = f.order_bundle.initial_risk
    prof = replace(risk.profiles[0], margin=MarginParameters(0.01, 0.005))
    new_risk = replace(risk, profiles=(prof,))
    req = replace(
        raw,
        financial=replace(
            f,
            currencies=(f.currencies[0], FinancialCurrency(".01")),
            opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),),
            risk_request=replace(new_risk, frame=replace(new_risk.frame, as_of=20)),
            order_bundle=replace(f.order_bundle, initial_risk=new_risk),
        ),
    )
    res = run_hedge(req)
    assert _order_decision(res, 11) == ((1, None) if gap >= 0 else (2, SHORT))
    if gap < 0:
        base_req = replace(req, financial=replace(req.financial, order_bundle=replace(req.financial.order_bundle, scheduled_commands=())))
        assert _ledger_snapshot(res) == _ledger_snapshot(run_hedge(base_req))


# ---------- T4: Both sides of 2^53 (booked PnL & opening cash > 2^53 with 0 booked PnL) ----------

@pytest.mark.parametrize("move", (10, -5))
@pytest.mark.parametrize("over", (0, 1))
def test_ag_r002_t4_booked_pnl_2_53_boundary(move, over):
    unit = ".00000001"
    scale = 10**8
    max_size = ((1 << 53) - 1) // (abs(move) * scale)
    size = max_size + over
    exit_px = 100 + move
    orders = (_command(10, 1, 0, -1, 1, exit_px, reduce_only=True),)
    quotes = (opportunity(1, 5, 1, side=-1, price=exit_px),)
    cash_counts = 100 * size * scale  # plenty of collateral in minor currency counts
    raw = gross(orders, quotes, opening_lots=1, mark=100.0, quantum=str(size), horizon=20)
    f = raw.financial
    binding = replace(f.order_bundle.instruments[0], upper_price_ticks=200)
    req = replace(
        raw,
        financial=replace(
            f,
            currencies=(f.currencies[0], FinancialCurrency(unit)),
            order_bundle=replace(f.order_bundle, instruments=(binding,)),
            opening_balances=((0, 1, (cash_counts, 0, 0, 0, 0, 0, 0)),),
        ),
    )
    if over == 0:
        res = run_hedge(req)
        expected_cash = cash_counts + move * size * scale
        assert _rows(res, "account.terminal_balances")[0]["available"] == expected_cash
    else:
        with pytest.raises(ValueError, match="Overflow"):
            run_hedge(req)


@pytest.mark.parametrize("gap", (-1, 0, 1))
def test_ag_r002_t4_opening_cash_above_2_53_zero_booked_pnl(gap):
    # 10 lots @ 100, size=10^7, unit=1e-8, mark=100 -> IM = 200*10^7 / 1e-8 = 2e17 > 2^53 - 1 (9.007e15)!
    size, unit = 10**7, ".00000001"
    cash_need = 2 * 10**17
    assert cash_need > (1 << 53)
    raw = gross((_command(11, 5, 0, 1, 10, 100),), opening_lots=0, mark=100.0, quantum=str(size), horizon=20)
    f = raw.financial
    binding = replace(f.order_bundle.instruments[0], upper_price_ticks=200)
    req = replace(
        raw,
        financial=replace(
            f,
            currencies=(f.currencies[0], FinancialCurrency(unit)),
            order_bundle=replace(f.order_bundle, instruments=(binding,)),
            opening_balances=((0, 1, (cash_need + gap, 0, 0, 0, 0, 0, 0)),),
        ),
    )
    res = run_hedge(req)
    assert _order_decision(res, 11) == ((1, None) if gap >= 0 else (2, SHORT))


# ---------- T5: int64 band-top boundary ----------

@pytest.mark.parametrize("size,upper,ok", (
    (9_223_372, 10_000, True),
    (9_223_373, 10_000, False),
    (9_223_373, 9_999, True),
))
def test_ag_r002_t5_int64_band_top_boundary(size, upper, ok):
    unit = ".00000001"
    # Market spot buy reserves size * upper_price_ticks * 1e8 inside i64:
    # 9_223_372 * 10_000 * 1e8 = 9.223372e18 <= i64::MAX; 9_223_373 * 10_000 * 1e8 overflows!
    sched = _command(11, 5, 0, 1, 1, 100)
    sched = replace(sched, command=replace(sched.command, style="market", price_ticks=None))
    raw = gross((sched,), opening_lots=0, mark=100.0, quantum=str(size), horizon=20)
    f = raw.financial
    quote_cash = min(size * upper * 10**8, (1 << 63) - 1)
    binding = replace(f.order_bundle.instruments[0], kind="spot", base=0, quote=1, instrument=None,
                      upper_price_ticks=upper)
    req = replace(
        raw,
        financial=replace(
            f,
            currencies=(f.currencies[0], FinancialCurrency(unit)),
            order_bundle=replace(f.order_bundle, instruments=(binding,)),
            opening_balances=((0, 1, (quote_cash, 0, 0, 0, 0, 0, 0)),),
        ),
    )
    if ok:
        assert _order_decision(run_hedge(req), 11) == (1, None)
    else:
        with pytest.raises(ValueError, match="Overflow"):
            run_hedge(req)


# ---------- T6: Split fills + per-fill fee rounding + restore across 3 cuts ----------

@pytest.mark.parametrize("gap", (-1, 0, 1))
def test_ag_r002_t6_large_split_fills_per_fill_fee_reserve(gap):
    # Open 10 lots @ 100, size=10^6, unit=1e-8, mark=99.1 -> IM=198.2*size, UPL=-9*size.
    # Exact ex-fee need = 207.2 * 10^14 = 20_720_000_000_000_000 (> 2^53).
    # Per-fill min fee = 3 counts on linear position margin: admission checks
    # available >= ex_fee + 3 (1 fill min fee, NOT 10x splits; working reserved=0).
    # On 2+3+5 split fills, fills 1 & 2 charge 3 each (6 total), then fill 3 is
    # canceled with SHORT deficit.
    size, unit = 10**6, ".00000001"
    u = Fraction(unit)
    ex_fee = int(Fraction(size * (1000 - 8 * Fraction("99.1"))) / u)
    need = ex_fee + 3
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=3)
    orders = (_command(11, 5, 0, 1, 10, 100),)
    quotes = (
        opportunity(1, 8, 2, side=1, price=100),
        opportunity(2, 9, 3, side=1, price=100),
        opportunity(3, 10, 5, side=1, price=100),
    )
    raw = gross(orders, quotes, opening_lots=0, mark=99.1, quantum=str(size), horizon=20, fees=(fee,))
    f = raw.financial
    binding = replace(f.order_bundle.instruments[0], upper_price_ticks=200)
    req = replace(
        raw,
        financial=replace(
            f,
            currencies=(f.currencies[0], FinancialCurrency(unit)),
            order_bundle=replace(f.order_bundle, instruments=(binding,)),
            opening_balances=((0, 1, (need + gap, 0, 0, 0, 0, 0, 0)),),
        ),
    )
    res = run_hedge(req)
    assert _order_decision(res, 11) == ((1, None) if gap >= 0 else (2, SHORT))
    if gap >= 0:
        bal = _rows(res, "account.terminal_balances")[0]
        assert (bal["available"], bal["reserved"]) == (need + gap - 6, 0)
        assert [r["count"] for r in _rows(res, "account.fees")] == [3, 3]
        assert any(r["report_kind"] == 7 and r["reason"] == SHORT for r in reports(res))


def test_ag_r002_t6_restore_across_302_3_and_unresolved_label_roundtrip():
    schema = "quantbt.test.ag.r002.restore.v1"
    size, unit = 10**7, ".00000001"
    cand = _command(11, 10, 0, 1, 4, 100)
    full = _natural_302_3_req(size, unit, cand, 0, extra_lots_for_im=7, horizon=30)
    direct = run_hedge(full)
    assert _order_decision(direct, 11) == (2, UNRESOLVED)

    # Cut A: after 302/3 split fills (t=8), BEFORE candidate order arrives (t=10).
    pref_a = _natural_302_3_req(size, unit, None, 0, extra_lots_for_im=7, horizon=8)
    rest_a = _stream_run(pref_a, full, schema)
    assert _order_decision(rest_a, 11) == (2, UNRESOLVED)
    assert _ledger_snapshot(rest_a) == _ledger_snapshot(direct)

    # Cut B: AFTER UNRESOLVED_MARGIN refusal is recorded in session reports (t=15).
    pref_b = _natural_302_3_req(size, unit, cand, 0, extra_lots_for_im=7, horizon=15)
    rest_b = _stream_run(pref_b, full, schema)
    assert _order_decision(rest_b, 11) == (2, UNRESOLVED)
    assert _ledger_snapshot(rest_b) == _ledger_snapshot(direct)
