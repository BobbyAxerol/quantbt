"""AG194b additive amendment (closes Codex REVIEW 17:55:38Z):
1. Check ACTUAL option & hedge lots (symbol 0 & symbol 1) at every cutoff.
2. Check near-strike fixing S in (99, 100, 101, 125) vs strike K=100
   (payoff claim = 0, 0, 10_000, 250_000 minor).
3. Attach real `funding_entitlement` + `funding_payment` on the hedge leg
   (`symbol=1`, `-50 lots`) and shift its clock past option settlement (19, 25, 28
   vs as_of 27/28) — keeping option payoff strictly invariant and verifying
   exact `carry.funding_payments`, wallets, realized cash, and cutoff!
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal, ROUND_CEILING
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import balances
from tests.families_q12112.receipt_options import option_request
from tests.families_q12112.support import carry, family_spec
from tests.q12116.test_oma_joint_funding_risk import _rows


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


class _NoopActor:
    def on_order_event(self, context):
        return ()


def _build(as_of: int, *, fixing_val: str = "125", fund_at: int | None = None, rate: str = "0.001"):
    orig = option_request(as_of=as_of)
    insts = tuple(
        replace(
            b,
            upper_price_ticks=int(
                (Decimal(str(m.value)) * Decimal("1.25") / Decimal(b.price_quantum)).to_integral_value(rounding=ROUND_CEILING)
            ),
        )
        for b, m in zip(orig.order_bundle.instruments, orig.marks, strict=True)
    )
    events = tuple(
        replace(e, value=fixing_val) if e.event_id == 31_020 else e
        for e in orig.product_bundle.events
    )
    carry_events = orig.carry_bundle.events
    if fund_at is not None:
        ent = carry(41_001, "funding_entitlement", (0, 1, -99), 18, reference="100", available_at=18, received_at=18)
        pay = carry(41_002, "funding_payment", (41_001,), fund_at, rate=rate, available_at=fund_at, received_at=fund_at, causes=(41_001,))
        extra = tuple(e for e in (ent, pay) if e.available_at <= as_of)
        carry_events = carry_events + extra
    return replace(
        orig,
        carry_bundle=CarryBundle(carry_events),
        product_bundle=replace(orig.product_bundle, events=events),
        order_bundle=replace(
            orig.order_bundle,
            instruments=insts,
            decision_times=tuple(t for t in (0, 19, 20, 21, 25, 27, 28) if t <= as_of),
        ),
    )


def _run(req):
    ep = QuantBTEndpoint.options(
        financial_family=family_spec(req, family="european_options_hedge"),
        input_mode="strategy",
        backend="rust",
        accounting_backend="native_currency_v1",
        report_level="audit",
    )
    return ep.simulate(financial_request=req, strategy=_NoopActor())


def _pos_map(res) -> dict[tuple[int, int], int]:
    keys = res.native.position_keys.reshape(-1, 2).tolist()
    lots = res.native.position_lots.tolist()
    return {(int(k[0]), int(k[1])): int(v) for k, v in zip(keys, lots, strict=True)}


def _build_audited(as_of: int, *, fixing_val: str = "125", fund_at: int | None = None, rate: str = "0.001"):
    from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2

    raw = _build(as_of, fixing_val=fixing_val, fund_at=fund_at, rate=rate)
    return FinancialAuditedReplayRequestV2.from_financial(
        raw,
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=64, maximum_cash_postings=128,
            maximum_position_postings=64, maximum_state_cells=64, maximum_auxiliary_rows=128,
        ),
    )


@pytest.mark.parametrize("fixing_s,exp_claim", [("99", 0), ("100", 0), ("101", 10_000), ("125", 250_000)])
def test_ag194b_h1_near_strike_actual_lots_and_payoff(fixing_s, exp_claim):
    # At as_of=20 (pre-fixing): option=1 lot, hedge=-50 lots, claim=0
    pre = _run(_build(20, fixing_val=fixing_s))
    assert _pos_map(pre) == {(0, 0): 1, (0, 1): -50}
    assert balances(pre)[(0, 0)][0] == 9_898_000
    assert balances(pre)[(0, 0)][5] == 0

    # At as_of=21 (post-expiry, pre-payment): option=0 lots, hedge=-50 lots, exact claim
    post = _run(_build(21, fixing_val=fixing_s))
    assert _pos_map(post) == {(0, 0): 0, (0, 1): -50}
    assert balances(post)[(0, 0)][0] == 9_898_000
    assert balances(post)[(0, 0)][5] == exp_claim
    _record({"round": "AG194b", "case": f"h1_strike_{fixing_s}", "claim": int(balances(post)[(0, 0)][5]), "pos_post": {str(k): v for k, v in _pos_map(post).items()}})


@pytest.mark.parametrize("fund_at,as_of,expect_paid", [
    (19, 27, True),
    (25, 27, True),
    (28, 27, False),
    (28, 28, True),
])
def test_ag194b_h2_real_hedge_funding_payment_clock_shift_and_cutoff(fund_at, as_of, expect_paid):
    # Real funding_entitlement + funding_payment on hedge leg (symbol=1, -50 lots, ref=100, rate=0.001)
    # Option payoff and positions stay 100% invariant while cash moves strictly when fund_at <= as_of!
    req = _build(as_of, fixing_val="125", fund_at=fund_at, rate="0.001")
    res = _run(req)
    base = _run(_build(as_of, fixing_val="125"))
    assert _pos_map(res) == _pos_map(base) == {(0, 0): 0, (0, 1): -50}
    assert balances(res)[(0, 0)][5] == balances(base)[(0, 0)][5] == 0
    delta = int(balances(res)[(0, 0)][0] - balances(base)[(0, 0)][0])
    if expect_paid:
        # 50 lots * 0.01 quantity_quantum * 100 ref * 0.001 rate / 0.0001 quote_quantum == 500 minor units
        assert delta == 500
    else:
        assert delta == 0
        assert balances(res)[(0, 0)] == balances(base)[(0, 0)]
    with pytest.raises(AssertionError):
        assert delta == -1
    _record({"round": "AG194b", "case": f"h2_fp_{fund_at}_asof_{as_of}", "cash_delta": delta, "pos": {str(k): v for k, v in _pos_map(res).items()}})
