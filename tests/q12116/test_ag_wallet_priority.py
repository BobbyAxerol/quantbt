"""AG82. Verify the entire release and allocation, including partial receipts."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio.netted_intents import (
    NettedAlphaIntentsV1,
    NettedTargetBatchV1,
)
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import (
    FinancialAuditedReplayRequestV2,
    FinancialAuditPlanV1,
)
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.risk import (
    CollateralSchedule,
    CollateralTier,
    MarginParameters,
    RiskFrame,
    RiskProfile,
    RiskRequest,
)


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


@pytest.mark.parametrize("name", ["a", "z"])
@pytest.mark.parametrize("direction", [-1, 1])
@pytest.mark.parametrize("parts", [(10,), (1, 2, 3, 4), (5, 5)])
def test_gross_release_precedes_growth_across_restore(name, direction, parts):
    from tests.q12116.test_bb_native_causal_session import PX
    from tests.q12116.test_shared_netting import request as netting_request

    base_req = netting_request()

    def make_actor(n1, n2):
        batch = NettedTargetBatchV1(
            decision_at=12,
            expires_at=17,
            reference_ticks=PX,
            reference_received_at=5,
            limit_ticks=PX,
            targets=((n1, 0), (n2, 10 * direction)),
        )
        actor = NettedAlphaIntentsV1(
            financial_request=base_req,
            account=0,
            symbol=0,
            opening={n1: -5 * direction, n2: 5 * direction},
            opening_mark_ticks=PX,
            gross_lot_cap=10,
            batches=(batch,),
        )
        return actor, batch

    actor, batch = make_actor(name, "b")
    actor._plan(batch, 1, 1, 20_000)
    done = 0
    for i, qty in enumerate(parts):
        r = SimpleNamespace(
            account=0,
            symbol=0,
            side=direction,
            fill_delta=qty,
            fill_price_ticks=PX,
            fees=((0, 1),),
            report_id=i + 1,
            economic_at=13,
            available_at=13,
            received_at=14,
        )
        actor._apply_fill(1, r, direction, 10 - done)
        done += qty
        assert sum(abs(b.lots) for b in actor.accounts.values()) <= 10
        assert actor.accounts[name].lots == direction * (min(done, 5) - 5)
        assert actor.accounts["b"].lots == direction * max(5, done)
        assert sum(b.quote_fee_counts for b in actor.accounts.values()) == i + 1
        packet = actor.snapshot_state()
        actor, _ = make_actor(name, "b")
        actor.restore_state(packet)
        assert actor.snapshot_state() == packet


@pytest.mark.parametrize("factor", [0.0, 0.5, 0.8, 1.0])
def test_negative_cash_is_not_discounted(factor):
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=100),)
    # Opening: available=100, then reserve 100, then recorded debit -20 -> avail=-20, resv=100
    ops = (
        FinancialOperation(1, 1, "reserve", (0, 1001, 1001, 0), 1, 1, resources=((0, 100),)),
        FinancialOperation(2, 2, "funding_cashflow", (0, 0, -20), 2, 2),
    )
    risk = RiskRequest(
        profiles=(
            RiskProfile(
                account=0,
                profile_id=1,
                revision=1,
                effective_at=0,
                available_at=0,
                maximum_age_ns=100,
                method="gross",
                collateral=(
                    CollateralSchedule(
                        currency=0,
                        tiers=(CollateralTier(upper_bound=None, factor=factor),),
                    ),
                ),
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
            haircuts=(factor,),
            risk_request=risk,
            retention="audit",
            admission="recorded_fact",
        ),
        audit_plan=_audit_plan(),
    )
    # Attach collateral factor via RiskRequest — also inspect both valuation and risk summary
    res = _run_fill_replay(req)

    expected = 100 * factor - 20
    assert res.nav == 80
    assert res.native.risk_summary()["actual"]["units"][0]["eligible_collateral"] == pytest.approx(expected)
    assert res.native.collateral_adjusted_value == pytest.approx(expected)


@pytest.mark.parametrize(
    "withdraw,fees,left,claim",
    [
        (99, (1,), 0, 99),
        (100, (1,), 100, 0),
        (101, (1,), 100, 0),
        (99, (1, 1), 100, 0),
        (100, (-1,), 1, 100),
    ],
)
def test_proposed_transfer_fee_is_atomic(withdraw, fees, left, claim):
    tx_fee = CarryEvent(
        701,
        "transfer_request",
        (0, 1, 0, withdraw),
        2,
        2,
        701,
        0,
        fees=tuple((0, n, 7001 + i) for i, n in enumerate(fees)),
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

    out = _run_fill_replay(req_fee).native
    assert out.balance_counts.reshape(-1, 7)[0].tolist() == [left, 0, 0, 0, 0, claim, 0]
    assert out.transfer_claims.tolist() == ([701, 0, 1, 0, claim] if claim else [])
    assert out.carry_rejected == int(not claim)
    if not claim:
        # A second, funded withdrawal can spend the entire original balance.
        valid = CarryEvent(702, "transfer_request", (0, 1, 0, 100), 3, 3, 702, 0)
        batch = replace(req_fee, carry_bundle=CarryBundle((tx_fee, valid)))
        nxt = _run_fill_replay(batch).native
        assert nxt.carry_rejected == 1
        assert nxt.transfer_claims.tolist() == [702, 0, 1, 0, 100]
        assert nxt.balance_counts.reshape(-1, 7)[0].tolist() == [0, 0, 0, 0, 0, 100, 0]


@pytest.mark.parametrize("mode", ["model_proposal", "recorded_fact"])
def test_terminal_margin_snapshot_is_not_transfer_authority(mode):
    tx = CarryEvent(702, "transfer_request", (0, 1, 0, 990), 2, 2, 702, 0)
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=100),)
    marks = (FinancialPrice(100.0, 0, 0, maximum_age_ns=100),)
    risk = RiskRequest(
        profiles=(
            RiskProfile(
                account=0,
                profile_id=1,
                revision=1,
                effective_at=0,
                available_at=0,
                maximum_age_ns=100,
                method="gross",
                collateral=(
                    CollateralSchedule(
                        currency=0,
                        tiers=(CollateralTier(upper_bound=None, factor=1.0),),
                    ),
                ),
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
            admission=mode,
        ),
        audit_plan=_audit_plan(),
    )

    out = _run_fill_replay(req).native
    assert out.balance_counts.reshape(-1, 7)[0, 0] == (1000 if mode == "model_proposal" else 10)
    assert out.transfer_claims.tolist() == ([] if mode == "model_proposal" else [702, 0, 1, 0, 990])
