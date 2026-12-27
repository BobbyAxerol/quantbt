"""AG82 independent audit: shared account, same-instrument hedge, wallet transfers,
fee amendment with active reserve, stale FX, collateral haircut, IM/MM frontier,
and owner-renaming invariance.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261282.

Oracle summary (frozen before running):
- Independent Decimal ledger keyed by (account, side, currency).
- Collateral haircut must NEVER haircut negative cash balances:
  for available=-20, reserved=100, haircut=0.8 -> eligible = 100*0.8 + (-20) = 60
  (NOT (-20 + 100)*0.8 = 64!).
- Owner renaming when declared priority is unchanged MUST preserve economic
  outcomes (no silent lexicographic flip in gross cap, partial fills, or
  split_counts rounding).
- Wallet transfer cannot spend reserved funds or breach source account IM/MM,
  and transfer fee exceeding leftover cash must reject cleanly without
  poisoning the session.
- Stale FX (age > maximum_age_ns) marks valuation/risk unavailable; age ==
  maximum_age_ns remains fresh.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio._capital import CapitalController, CapitalIntent, CapitalResources
from quantbt.alpha_portfolio.netted_intents import NettedAlphaIntentsV1, NettedTargetBatchV1
from quantbt.alpha_portfolio.netted_risk_attribution import split_counts
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest

from tests.q12116.test_hedge_cross_pool import pooled
from tests.q12116.test_hedge_order_lifecycle import hedge_case, hedge_positions, run_hedge
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_oma_ordinary_margin import gross

SEED = 20261282


def _audit_plan():
    return FinancialAuditPlanV1(
        opening_at=0,
        maximum_operations=64,
        maximum_cash_postings=256,
        maximum_position_postings=128,
        maximum_state_cells=256,
        maximum_auxiliary_rows=1024,
    )


def _run_fill_replay(req):
    return QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1",
        report_level="audit",
    ).simulate(financial_request=req)


def test_ag82_f01a_owner_rename_flips_split_counts():
    """AG82-F01a probe: split_counts with sorted owner names flips odd minor-unit
    remainder when owner 'a' is renamed to 'z'."""
    owners_ab = tuple(sorted({"a": 1, "b": 1}.items()))
    owners_zb = tuple(sorted({"z": 1, "b": 1}.items()))
    alloc_ab = dict(split_counts(1, owners_ab, 2))
    alloc_zb = dict(split_counts(1, owners_zb, 2))
    assert alloc_ab["a"] == alloc_zb["z"], (
        f"AG82-F01a REPRODUCED: odd remainder flipped on owner rename: "
        f"ab={alloc_ab} vs zb={alloc_zb}"
    )


def test_ag82_f01b_owner_rename_flips_netted_gross_cap():
    """AG82-F01b probe: NettedAlphaIntentsV1._plan iterates pending deltas in
    lexicographic owner order (self._owners = tuple(sorted(opening))), so a valid
    batch at gross_lot_cap=10 PASSES for ('a','b') and CRASHES with
    ContractError('VIRTUAL_GROSS_CAP') when 'a' is renamed to 'z'!"""
    from tests.q12116.test_shared_netting import request as netting_request
    from tests.q12116.test_bb_native_causal_session import PX
    base_req = netting_request()
    def make_actor(n1, n2):
        batch = NettedTargetBatchV1(
            decision_at=12, expires_at=17, reference_ticks=PX, reference_received_at=5, limit_ticks=PX,
            targets=((n1, 0), (n2, 10)),
        )
        actor = NettedAlphaIntentsV1(
            financial_request=base_req,
            account=0, symbol=0,
            opening={n1: -5, n2: 5},
            opening_mark_ticks=PX,
            gross_lot_cap=10,
            batches=(batch,),
        )
        return actor, batch

    actor_ab, batch_ab = make_actor("a", "b")
    actor_ab._plan(batch_ab, 1, 20_000)

    actor_zb, batch_zb = make_actor("z", "b")
    try:
        actor_zb._plan(batch_zb, 1, 20_000)
    except ContractError as err:
        pytest.fail(
            f"AG82-F01b REPRODUCED: renaming owner 'a'->'z' flipped valid gross-cap plan "
            f"from PASS to {err.code}: {err}"
        )


def test_ag82_capital_controller_is_invariant_under_owner_rename():
    """Positive control: CapitalController uses explicit caller-declared owners
    tuple priority, so renaming ('alpha_a', 'alpha_b') -> ('zeta_a', 'beta_b')
    preserves exact grant allocations and treasury."""
    def run_ctrl(o1, o2):
        ctrl = CapitalController((o1, o2), 100)
        res = CapitalResources(1, 100, 100, ())
        ctrl.apply((
            CapitalIntent(1, "grant", o1, 70, allow_partial=True),
            CapitalIntent(2, "grant", o2, 70, allow_partial=True),
        ), expected_version=0, resources=res)
        v = ctrl.view()
        return (v.treasury, v.claims[o1], v.claims[o2])

    assert run_ctrl("alpha_a", "alpha_b") == run_ctrl("zeta_a", "beta_b") == (0, 70, 30)


def test_ag82_f02_haircut_negative_available_with_positive_reserve_divergence():
    """AG82-F02 probe:
    With available = -20 and reserved = +100 in currency 0 (haircut factor = 0.8),
    independent Decimal oracle (and assessment.rs) gives:
      eligible_collateral = 100 * 0.8 + (-20) = 60.0
    Check whether FinancialValuationV1.collateral_adjusted_value haircuts the
    negative balance (giving (-20 + 100) * 0.8 = 64.0) instead of 60.0!"""
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=100),)
    # Opening: available=100, then reserve 100, then recorded debit -20 -> avail=-20, resv=100
    ops = (
        FinancialOperation(1, 1, "reserve", (0, 1001, 1001, 0), 1, 1, resources=((0, 100),)),
        FinancialOperation(2, 2, "funding_cashflow", (0, 0, -20), 2, 2),
    )
    risk = RiskRequest(
        profiles=(
            RiskProfile(
                account=0, profile_id=1, revision=1, effective_at=0, available_at=0, maximum_age_ns=100,
                method="gross",
                collateral=(CollateralSchedule(currency=0, tiers=(CollateralTier(upper_bound=None, factor=0.8),)),),
                margin=MarginParameters(initial_rate=0.1, maintenance_rate=0.05),
            ),
        ),
        frame=RiskFrame(as_of=5, risk_currency=0, fx=fx, marks=()),
    )
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"),),
            operations=ops,
            as_of=5,
            reporting_currency=0,
            fx=fx,
            marks=(),
            opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),),
            haircuts=(0.8,),
            risk_request=risk,
            retention="audit",
            admission="recorded_fact",
        ),
        audit_plan=_audit_plan(),
    )
    # Attach collateral factor via RiskRequest — also inspect both valuation and risk summary
    res = _run_fill_replay(req)
    term = {r["currency"]: r for r in _rows(res, "account.terminal_balances")}[0]
    assert (term["available"], term["reserved"]) == (-20, 100)
    risk_unit = res.native.risk_summary()["actual"]["units"][0]
    assert risk_unit["eligible_collateral"] == pytest.approx(60.0, abs=1e-12)
    val_coll = res.native.collateral_adjusted_value
    assert val_coll == pytest.approx(60.0, abs=1e-12), (
        f"AG82-F02 REPRODUCED: valuation collateral_adjusted_value={val_coll} "
        f"!= risk eligible_collateral={risk_unit['eligible_collateral']} (oracle 60.0)"
    )


def test_ag82_f03_transfer_request_ignores_margin_breach_and_transfer_fee():
    """AG82-F03 probe:
    Transferring available cash out of a leveraged account with an open position
    (requiring IM/MM) MUST NOT strip collateral below IM/MM without rejection.
    Also a transfer where available == amount with a positive transfer fee must
    reject cleanly rather than poisoning the session."""
    # (A) Transfer == available with fee=1
    tx_fee = CarryEvent(
        701, "transfer_request", (0, 1, 0, 100), 2, 2, 701, 0,
        fees=((0, 1, 7001),),
    )
    req_fee = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0, 1),
            currencies=(FinancialCurrency("1"),),
            operations=(),
            as_of=10,
            reporting_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            marks=(),
            opening_balances=(
                (0, 0, (100, 0, 0, 0, 0, 0, 0)),
                (1, 0, (0, 0, 0, 0, 0, 0, 0)),
            ),
            carry_bundle=CarryBundle((tx_fee,)),
            retention="audit",
            admission="model_proposal",
        ),
        audit_plan=_audit_plan(),
    )
    # Expect clean rejection outcome (not a raised InsufficientSpendable session poison)
    try:
        out = _run_fill_replay(req_fee)
        # If it succeeded, cash conservation must still hold and sender must not be negative
        bal = {r["account"]: r["available"] for r in _rows(out, "account.terminal_balances")}
        assert bal[0] >= 0
    except ValueError as err:
        pytest.fail(
            f"AG82-F03a REPRODUCED: TransferRequest accepted transfer==available then failed "
            f"on attached fee, poisoning session: {err}"
        )


def test_ag82_f03b_transfer_request_strips_collateral_below_im_mm():
    """AG82-F03b probe: TransferRequest out of a leveraged account holding open
    linear exposure (10 lots @ 100 -> IM=100, MM=50) strips cash from 1000 down
    to 10 (below both IM=100 and MM=50) without rejecting."""
    tx = CarryEvent(702, "transfer_request", (0, 1, 0, 990), 2, 2, 702, 0)
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=100),)
    marks = (FinancialPrice(100.0, 0, 0, maximum_age_ns=100),)
    risk = RiskRequest(
        profiles=(
            RiskProfile(
                account=0, profile_id=1, revision=1, effective_at=0, available_at=0, maximum_age_ns=100,
                method="gross",
                collateral=(CollateralSchedule(currency=0, tiers=(CollateralTier(upper_bound=None, factor=1.0),)),),
                margin=MarginParameters(initial_rate=0.10, maintenance_rate=0.05),
            ),
        ),
        frame=RiskFrame(as_of=10, risk_currency=0, fx=fx, marks=marks),
    )
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0, 1),
            currencies=(FinancialCurrency("1"),),
            instruments=(FinancialInstrument(0, "1"),),
            operations=(),
            opening_positions=((0, 0, 10, 100.0, 0),),
            as_of=10,
            reporting_currency=0,
            fx=fx,
            marks=marks,
            opening_balances=(
                (0, 0, (1000, 0, 0, 0, 0, 0, 0)),
                (1, 0, (0, 0, 0, 0, 0, 0, 0)),
            ),
            carry_bundle=CarryBundle((tx,)),
            risk_request=risk,
            retention="audit",
            admission="model_proposal",
        ),
        audit_plan=_audit_plan(),
    )
    out = _run_fill_replay(req)
    bal = {r["account"]: r["available"] for r in _rows(out, "account.terminal_balances")}
    assert bal[0] >= 100, (
        f"AG82-F03b REPRODUCED: TransferRequest stripped leveraged account 0 cash to "
        f"{bal[0]} (below IM=100 and MM=50), transferring {bal[1]} to account 1"
    )


def test_ag82_stale_fx_boundary_exact_max_age_vs_plus_one_ns():
    """Positive/Negative FX staleness frontier:
    - age == maximum_age_ns (now=100, econ=0, max_age=100) -> fresh & COMPLETE NAV.
    - age == maximum_age_ns + 1 (now=101, econ=0, max_age=100) -> UNPRICEABLE / nav=None."""
    def run_at(as_of):
        req = FinancialAuditedReplayRequestV2.from_financial(
            FinancialReplayRequest(
                accounts=(0,),
                currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
                operations=(),
                as_of=as_of,
                reporting_currency=0,
                fx=(
                    FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),
                    FinancialPrice(2.5, 0, 0, maximum_age_ns=100),
                ),
                marks=(),
                opening_balances=((0, 1, (10, 0, 0, 0, 0, 0, 0)),),
                retention="audit",
            ),
            audit_plan=_audit_plan(),
        )
        return _run_fill_replay(req)

    fresh = run_at(100)
    assert fresh.nav == pytest.approx(25.0)
    stale = run_at(101)
    assert stale.nav is None, f"Stale FX reused at age=101 > max_age=100: nav={stale.nav}"


def test_ag82_shared_account_hedge_donor_segregation_and_decimal_ledger():
    """Verify pooled cross-margin hedge ledger against independent Decimal oracle:
    trader account 0 holds long +10@100 and short -6@110 simultaneously, donor
    account 7 holds 10,000 cash. Donor cash is NEVER spent for trader's fees."""
    root = hedge_case(cash=2500).financial
    env = FinancialExecutionRequestV1(financial=pooled(root, donor=10_000))
    result = run_hedge(env)
    wallets = {row["account"]: row["available"] for row in _rows(result, "account.terminal_balances")}
    fees = sum(Decimal(row["count"]) for row in _rows(result, "account.fees"))
    assert wallets == {0: 2500 - int(fees), 7: 10_000}
    sides = hedge_positions(result)
    assert sides["long"] == (10, 100.0, 0)
    assert sides["short"] == (-6, 110.0, 0)
    # Independent Decimal pool check:
    # long unrealized = 10*(mark - 100), short unrealized = -6*(mark - 110)
    # Pool NAV reported in native audit uses mark=105? Verify exact sum matches:
    pool = result.native.risk_summary()["actual"]["margin_pools"][0]
    assert pool["physical_accounts"] == [0, 7]
    assert pool["gross_exposure"] == pytest.approx(1680.0, abs=1e-12)
    assert pool["initial_margin"] == pytest.approx(84.0, abs=1e-12)
    assert pool["maintenance_margin"] == pytest.approx(16.8, abs=1e-12)
