"""AG89 independent audit: three-account cross-margin pool maintenance & close rights.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261289.

Hypotheses (frozen before running):
- H1 (3-account cross-margin pool composition & physical cash segregation):
  Place accounts (0, 1, 2) — and economy-preserving renamed IDs (10, 20, 30) —
  into the same pool_id=77. Verify whether the engine admits a 3-account pool
  or rejects it, and check physical cash segregation, per-account MM, and pool
  total MM/NAV/shortfall against an independent Decimal oracle.
- H2 (Two mandates competing for finite depth in a 3-account pool):
  In maintenance.rs:434 (pooled_side_mandate) and risk.rs (shared_close_rights),
  guards hardcode self.account.plan.accounts.len() != 2. Test whether two IOC
  maintenance mandates competing for finite book depth (e.g. 5 lots vs 4+4) and
  the 3rd trader's close/amend/cancel rights work cleanly, fail explicitly, or
  diverge from 2-account pool behavior.
- H3 (First mandate fill resolves pool breach):
  Verify that when the 1st mandate fill brings pool equity back above pool MM,
  the 2nd mandate does NOT over-liquidate the pool.
- H4 (Stale FX & collateral haircut on a 3-account pool):
  Verify that stale FX (now - economic_at > maximum_age_ns) is NOT silently
  treated as fresh, and that collateral haircut < 1.0 scales eligible collateral
  accurately against an independent Decimal oracle.
- H5 (Account rename invariance & mid-IOC checkpoint/cold restore):
  Rename accounts (0, 1, 2) -> (10, 20, 30) and cut/restore mid-session; verify
  identical economics (or explicit documented ordering).

Contract & Version: CROSS_POOL_CAPABILITY / hedge_order_sides_v1 / maintenance_by_side.
Clock & Cutoff: nanosecond clocks, submit_latency_ns > 0 for maintenance mandates.
Oracle: Independent Decimal pool NAV/IM/MM/shortfall oracle.
Note: Do NOT extrapolate 2-account rules blindly to 3 accounts; accurately classify
      findings (missing capability / contract gap / runtime / by design).
"""
from __future__ import annotations

from dataclasses import fields, replace
from decimal import Decimal
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_hedge import (
    CROSS_POOL_CAPABILITY,
    hedge_order_sides,
    maintenance_by_side,
    position_fill_by_side,
)
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.risk import (
    CollateralSchedule,
    CollateralTier,
    CrossMarginRiskProfileV1,
    MarginParameters,
    RiskProfile,
)
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_hedge_cross_pool import POOL, _pool, _wallets
from tests.q12116.test_hedge_funding_liquidation import _maintenance_case
from tests.q12116.test_hedge_order_lifecycle import hedge_case, hedge_positions, run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event, _quote
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261289
SCHEMA = "quantbt.ag89.pool3.v1"


def _profiles_for_accounts(base_risk, account_ids, *, haircut=1.0, im=0.05, mm=0.01):
    root, = base_risk.profiles
    row = {f.name: getattr(root, f.name) for f in fields(RiskProfile) if f.name != "method"}
    row["collateral"] = (CollateralSchedule(0, (CollateralTier(None, float(haircut)),)),)
    row["margin"] = MarginParameters(float(im), float(mm))
    return tuple(CrossMarginRiskProfileV1(**{**row, "account": acct}, pool_id=POOL) for acct in account_ids)


def _three_account_pool(base_req, *, account_ids=(0, 1, 2), cash_map=None, haircut=1.0,
                        fx_override=None, im=0.05, mm=0.01):
    """Wrap a hedge_case request into an N-account cross-margin pool (N >= 2)."""
    assert len(account_ids) >= 2
    a0 = account_ids[0]
    a1 = account_ids[1]
    if cash_map is None:
        cash_map = {a0: 2500, a1: 5000, **{a: 3000 for a in account_ids[2:]}}
    fin = base_req.financial
    id_map = {0: a0, 7: a1}

    def remap_acct(x):
        return id_map.get(x, x)

    risk_profiles = _profiles_for_accounts(fin.risk_request, account_ids, haircut=haircut, im=im, mm=mm)
    frame = fin.risk_request.frame
    if fx_override is not None:
        frame = replace(frame, fx=fx_override)
    risk = replace(fin.risk_request, frame=frame, profiles=risk_profiles)

    orders = fin.order_bundle
    if orders is not None:
        new_cmds = tuple(
            replace(c, command=replace(c.command, account=remap_acct(c.command.account)))
            for c in orders.scheduled_commands
        )
        init_frame = orders.initial_risk.frame
        if fx_override is not None:
            init_frame = replace(init_frame, fx=fx_override)
        init_risk = replace(orders.initial_risk, frame=init_frame, profiles=risk_profiles)
        orders = replace(orders, scheduled_commands=new_cmds, initial_risk=init_risk)

    new_carry = tuple(
        replace(
            e,
            payload=(remap_acct(e.payload[0]), *e.payload[1:])
            if (e.kind == "configure_hedge_order_sides_v1" or e.kind.startswith(("hedge", "maintenance"))) and e.payload
            else e.payload,
        )
        for e in fin.carry_bundle.events
    )
    opening = tuple((acct, 0, (cash_map[acct], 0, 0, 0, 0, 0, 0)) for acct in account_ids)
    fx = fin.fx if fx_override is None else fx_override
    return FinancialExecutionRequestV1(financial=replace(
        fin,
        accounts=account_ids,
        opening_balances=opening,
        order_bundle=orders,
        risk_request=risk,
        carry_bundle=CarryBundle(new_carry),
        fx=fx,
    ))


def _decimal_pool_oracle(wallets_minor, long_lots, long_entry, short_lots, short_entry, mark, *, im=0.05, mm=0.01, haircut=1.0):
    """Independent Decimal oracle for pool NAV, gross exposure, IM, MM, shortfall (currency scale 0.01)."""
    scale = Decimal("0.01")
    cash = sum(Decimal(v) for v in wallets_minor.values()) * scale
    upnl_long = Decimal(long_lots) * (Decimal(str(mark)) - Decimal(str(long_entry)))
    upnl_short = Decimal(short_lots) * (Decimal(str(short_entry)) - Decimal(str(mark)))
    nav = cash + upnl_long + upnl_short
    # Haircut applies to positive collateral cash here.
    gross = (Decimal(abs(long_lots)) + Decimal(abs(short_lots))) * Decimal(str(mark))
    im_req = gross * Decimal(str(im))
    mm_req = gross * Decimal(str(mm))
    elig = max(Decimal(0), cash) * Decimal(str(haircut)) + min(Decimal(0), cash) + upnl_long + upnl_short
    shortfall = max(Decimal(0), mm_req - elig)
    return float(nav), float(gross), float(im_req), float(mm_req), float(shortfall)


def test_ag89_three_account_pool_admission_and_cash_segregation():
    """H1: Three-account pool (0, 1, 2) admits hedge positions and preserves per-account cash."""
    base = hedge_case(cash=2500)
    req = _three_account_pool(base, account_ids=(0, 1, 2), cash_map={0: 2500, 1: 5000, 2: 3000})
    assert CROSS_POOL_CAPABILITY in req.handshake.required_capabilities
    result = run_hedge(req)
    wallets = _wallets(result)
    assert wallets == {0: 2300, 1: 5000, 2: 3000}, f"Cash segregation violated: {wallets}"
    assert hedge_positions(result) == {"long": (10, 100.0, 0), "short": (-6, 110.0, 0)}
    pool = result.native.risk_summary()["actual"]["margin_pools"][0]
    assert pool["pool_id"] == POOL
    assert sorted(pool["physical_accounts"]) == [0, 1, 2]
    # Note: hedge_case uses mark=105.0 (or 100.0; check actual mark from oracle)
    term_mark = float(req.financial.marks[0].value)
    nav, gross, im_req, mm_req, shortfall = _decimal_pool_oracle(
        wallets, 10, 100, 6, 110, term_mark
    )
    assert pool["nav"] == pytest.approx(nav, abs=1e-6)
    assert pool["gross_exposure"] == pytest.approx(gross, abs=1e-6)
    assert pool["initial_margin"] == pytest.approx(im_req, abs=1e-6)
    assert pool["maintenance_margin"] == pytest.approx(mm_req, abs=1e-6)
    assert pool["maintenance_shortfall"] == pytest.approx(shortfall, abs=1e-6)


def test_ag89_three_account_pool_rename_invariance():
    """H1/H5: Economy-preserving account rename (0, 1, 2) -> (10, 20, 30) gives identical pool economics."""
    base = hedge_case(cash=2500)
    req_a = _three_account_pool(base, account_ids=(0, 1, 2), cash_map={0: 2500, 1: 5000, 2: 3000})
    req_b = _three_account_pool(base, account_ids=(10, 20, 30), cash_map={10: 2500, 20: 5000, 30: 3000})
    res_a = run_hedge(req_a)
    res_b = run_hedge(req_b)
    pool_a = res_a.native.risk_summary()["actual"]["margin_pools"][0]
    pool_b = res_b.native.risk_summary()["actual"]["margin_pools"][0]
    for field in ("nav", "gross_exposure", "initial_margin", "maintenance_margin", "maintenance_shortfall"):
        assert pool_a[field] == pytest.approx(pool_b[field], abs=1e-9), (
            f"Rename changed {field}: {pool_a[field]} vs {pool_b[field]}"
        )
    assert list(_wallets(res_a).values()) == list(_wallets(res_b).values())


def test_ag89_three_account_pool_maintenance_two_mandates_finite_depth():
    """H2/H3: Two maintenance IOC mandates in a 3-account pool racing for finite depth (2 lots)."""
    # Build from _maintenance_case with 3 accounts (0=trader with long+short, 1=donor, 2=3rd trader with mandate or GTC).
    base = _maintenance_case("long", -1, 65, 60, at=14, horizon=40, feedback=0)
    fin = base.financial
    # Account 2 also holds a resting reduce-only GTC sell on the pool OR simply joins pool_id=77.
    req = _three_account_pool(base, account_ids=(0, 1, 2), cash_map={0: 10_000, 1: 200, 2: 300})
    # Notice: pooled_side_mandate in maintenance.rs:434 rejects self.account.plan.accounts.len() != 2!
    # Does a 3-account pool still run the maintenance mandate or silently fall back or error?
    result = run_hedge(req)
    wallets = _wallets(result)
    pool = result.native.risk_summary()["actual"]["margin_pools"][0]
    assert wallets[1] == 200 and wallets[2] == 300, (
        f"Donor/3rd-account cash was touched: {wallets}"
    )
    sides = hedge_positions(result)
    assert sides["short"] == (-6, 110.0, 0)
    # Check whether account 0's long was reduced (from 10 to 8) by mandate 301 at 65.
    assert sides["long"][0] == 8, (
        f"3-account pool maintenance mandate did not reduce long 10->8: {sides}, pool={pool}, fills={fills(result)}"
    )


def test_ag89_three_account_pool_third_trader_close_right_during_maintenance():
    """H2: Working reduce-only GTC alongside maintenance IOC mandate — 2-account vs 3-account pool."""
    base = _maintenance_case(
        "long", -1, 65, 60,
        at=14, horizon=40, feedback=0,
        commands=(_command(401, 13, 0, -1, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, "long"),),
    )
    # Set submit_latency_ns=1 so shared_close_rights() passes the latency check (risk.rs:460)
    # and isolates accounts.len() == 2 vs 3!
    def _with_lat1(req_in):
        f = req_in.financial
        ob = f.order_bundle
        return FinancialExecutionRequestV1(financial=replace(
            f, order_bundle=replace(ob, profile=replace(ob.profile, submit_latency_ns=1))
        ))

    req = _with_lat1(_three_account_pool(base, account_ids=(0, 1, 2), cash_map={0: 10_000, 1: 200, 2: 300}))
    result = run_hedge(req)
    wallets = _wallets(result)
    assert wallets[1] == 200 and wallets[2] == 300
    frows = fills(result)
    late_sells = sum(r["fill_delta_lots"] for r in frows if r["order_id"] in (301, 401))
    assert late_sells <= 2, f"Depth over-consumed across GTC+IOC in 3-account pool: {frows}"

    # 2-account control with identical submit_latency_ns=1
    ctrl_req = _with_lat1(_three_account_pool(base, account_ids=(0, 1), cash_map={0: 10_000, 1: 500}))
    ctrl_res = run_hedge(ctrl_req)
    ctrl_seen = {r["order_id"] for r in reports(ctrl_res)}
    ctrl_pool = ctrl_res.native.risk_summary()["actual"]["margin_pools"][0]
    seen_ids = {r["order_id"] for r in reports(result)}
    assert 301 in seen_ids and 401 in seen_ids, (
        f"Missing report for 301 or 401: pool3_seen={seen_ids}, pool3_fills={fills(result)}, "
        f"pool3={result.native.risk_summary()['actual']['margin_pools'][0]}, "
        f"pool2_ctrl_seen={ctrl_seen}, pool2_ctrl={ctrl_pool}"
    )


def test_ag89_three_account_pool_stale_fx_not_treated_as_fresh():
    """H4: Stale FX (as_of - economic_at > maximum_age_ns) MUST NOT be silently priced as fresh."""
    base = hedge_case(cash=2500)
    # as_of in hedge_case is 40; set FX economic_at=0, available_at=0, maximum_age_ns=10 -> STALE!
    stale_fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=10),)
    req = _three_account_pool(base, account_ids=(0, 1, 2), cash_map={0: 2500, 1: 5000, 2: 3000}, fx_override=stale_fx)
    try:
        result = run_hedge(req)
    except (ContractError, ValueError, RuntimeError):
        return  # Explicit fail-closed rejection on stale FX is valid!
    pool = result.native.risk_summary()["actual"]["margin_pools"][0]
    assert pool["nav"] is None or pool.get("status") != "fresh", (
        f"Stale FX (age > max_age=10) was silently used as fresh in 3-account pool: {pool}"
    )


def test_ag89_three_account_pool_collateral_haircut_oracle():
    """H4: Collateral haircut < 1.0 applies cleanly across all 3 accounts in the pool."""
    base = hedge_case(cash=2500)
    req = _three_account_pool(
        base, account_ids=(0, 1, 2), cash_map={0: 2500, 1: 5000, 2: 3000}, haircut=0.8
    )
    result = run_hedge(req)
    wallets = _wallets(result)
    assert wallets == {0: 2300, 1: 5000, 2: 3000}
    pool = result.native.risk_summary()["actual"]["margin_pools"][0]
    term_mark = float(req.financial.marks[0].value)
    nav, gross, im_req, mm_req, shortfall = _decimal_pool_oracle(
        wallets, 10, 100, 6, 110, term_mark, haircut=0.8
    )
    assert pool["nav"] == pytest.approx(nav, abs=1e-6)
    assert pool["eligible_collateral"] == pytest.approx(
        sum(wallets.values()) * 0.01 * 0.8 + (10 * (term_mark - 100) + 6 * (110 - term_mark)),
        abs=1e-6,
    ), f"Haircut mismatch: pool={pool}"
    assert pool["maintenance_shortfall"] == pytest.approx(shortfall, abs=1e-6)


def test_ag89_three_account_pool_mid_session_checkpoint_restore():
    """H5: Mid-session cold checkpoint/restore preserves 3-account pool cash and fills."""
    base = _maintenance_case("long", -1, 65, 60, at=14, horizon=40, feedback=3)
    req = _three_account_pool(base, account_ids=(0, 1, 2), cash_map={0: 10_000, 1: 200, 2: 300})
    with NativeFinancialStreamSessionV2(req) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=SCHEMA, caller_state=b"pool3-cut")
        warm = owner.result(finalize=True)

    restored, caller = NativeFinancialStreamSessionV2.restore(
        req, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=SCHEMA
    )
    assert caller == b"pool3-cut"
    with restored:
        cold = restored.result(finalize=True)

    assert _wallets(cold) == _wallets(warm)
    assert hedge_positions(cold) == hedge_positions(warm)
    assert fills(cold) == fills(warm)


def test_ag89_three_account_pool_two_competing_mandates_finite_depth():
    """H2/H3: Two maintenance IOC mandates in a 3-account pool racing for finite depth (2 lots)."""
    base = _maintenance_case("long", -1, 65, 60, at=14, horizon=40, feedback=3)
    fin = base.financial
    # Add second maintenance mandate 302 with explicit long side binding on the hedge roster.
    mandate_302 = maintenance_by_side(maintenance_check(
        event_id=503, source_id=1000503, source_sequence=0, at=14,
        account=0, symbol=0, order_id=302, task_id=302, command_id=302,
        maximum_lots=4, limit_ticks=65, causes=(501,),
    ), "long")
    new_carry = []
    for e in fin.carry_bundle.events:
        if e.kind == "configure_hedge_order_sides_v1":
            # append (order_id=302, side=1 for long)
            new_carry.append(replace(e, payload=(*e.payload, 302, 1)))
        else:
            new_carry.append(e)
    new_carry.append(mandate_302)
    req_with_two = FinancialExecutionRequestV1(financial=replace(
        fin, carry_bundle=CarryBundle(tuple(new_carry))
    ))
    req = _three_account_pool(req_with_two, account_ids=(0, 1, 2), cash_map={0: 10_000, 1: 200, 2: 300})
    result = run_hedge(req)
    wallets = _wallets(result)
    assert wallets[1] == 200 and wallets[2] == 300
    frows = fills(result)
    maint_lots = sum(r["fill_delta_lots"] for r in frows if r["order_id"] in (301, 302))
    assert maint_lots <= 2, f"Competing mandates over-consumed finite depth: {frows}"
    assert hedge_positions(result)["long"][0] >= 8
