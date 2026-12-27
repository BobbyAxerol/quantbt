"""W-M2: Principal vs equity oracle on alpha_portfolio(), t=15/16/17, funding credit, funding_correction, and spending recalled capital on b."""
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
import json

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio._capital import CapitalIntent
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.order_execution import OrderExecutionCommand
from tests.test_mac_p09_native_reference import PAYMENT_ID, _limit
from tests.test_mac_p11_joint import (
    A_CANCEL,
    A_ENTRY,
    A_EXIT,
    B_DENIED,
    B_ENTRY,
    DYNAMIC_CLOCKS,
    FundingAlpha,
    _inputs,
    _native_fills,
    _qualified_request,
    dynamic_request,
)


def _independent_oracle(*, claim_a=110, claim_b=0, recalled=30, fee_a=4, fee_b=2, funding_a=0, opening=1000, pre_recall_fee_a=2):
    """Independent integer ledger oracle distinguishing principal claims from sleeve equity.

    At recall frontier (t=15/16/17), alpha 'a' holds 4 lots @ 100 (IM = 80 at 20%), paid entry fee = 2,
    and funding_a has posted at t=11 (economic) / received at t=16.
    """
    claim_a_after = claim_a - recalled
    claim_b_after = claim_b + recalled
    treasury = opening - claim_a - claim_b
    pre_equity_a = claim_a - pre_recall_fee_a + funding_a
    post_equity_a = pre_equity_a - recalled
    terminal_equity_a = claim_a_after - fee_a + funding_a
    terminal_equity_b = claim_b_after - fee_b
    nav = opening + funding_a - fee_a - fee_b
    assert nav == claim_a_after + claim_b_after + treasury + (funding_a - fee_a - fee_b)
    return {
        "claim_a_after": claim_a_after,
        "claim_b_after": claim_b_after,
        "treasury": treasury,
        "pre_equity_a": pre_equity_a,
        "post_equity_a": post_equity_a,
        "terminal_equity_a": terminal_equity_a,
        "terminal_equity_b": terminal_equity_b,
        "nav": nav,
        "alpha_a_negative_before_recall": pre_equity_a <= 0,
        "alpha_a_negative_after_recall": post_equity_a <= 0,
    }


class TimedRecallPolicy:
    def __init__(self, *, recall_at=15, recall_amount=31):
        self.issued = []
        self.recall_at = recall_at
        self.recall_amount = recall_amount

    def on_capital_frontier(self, context):
        at = context.received_at
        intent = None
        if at == 2:
            intent = CapitalIntent("open-a", "grant", "a", 110)
        elif at == 9:
            intent = CapitalIntent("lock-a", "lock", "a")
        elif at == 13:
            intent = CapitalIntent("recall-pending", "reallocate", "a", self.recall_amount, allow_partial=True, target_alpha="b")
        elif at == self.recall_at and ("a", A_ENTRY) not in context.capital.holds:
            intent = CapitalIntent(f"recall-at-{self.recall_at}", "reallocate", "a", self.recall_amount, allow_partial=True, target_alpha="b")
        if intent is None or intent.action_key in self.issued:
            return None
        self.issued.append(intent.action_key)
        return (intent,)


def _req_with_funding(debit, *, correction=None):
    """debit > 0 means alpha 'a' PAYS debit (funding_count = -debit); debit < 0 means CREDIT (+|debit|)."""
    base = dynamic_request().financial
    fixing, payment = base.carry_bundle.events
    payment = replace(payment, rate=str(Decimal(debit) / Decimal(400)))
    events = [fixing, payment]
    if correction is not None:
        events.append(correction)
    return _qualified_request(replace(base, carry_bundle=CarryBundle(tuple(events))))


def _run_wm2(req, policy_factory, *, clocks=DYNAMIC_CLOCKS, create_b=None):
    def default_b(_):
        return FundingAlpha(1)

    spec, registry, market = _inputs(
        req,
        clocks,
        lambda _: FundingAlpha(0),
        default_b if create_b is None else create_b,
        lambda _: policy_factory(),
    )
    return QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec).backtest()


@pytest.mark.parametrize("recall_at", [15, 16, 17])
@pytest.mark.parametrize("debit", [40, 96, 120])
def test_wm2_principal_cap_invariant_across_t15_t16_t17_and_negative_nav_boundary(recall_at, debit):
    """Non-overlapping debits (-40 mild, -96 post<0/pre>0, -120 pre<=0) across t=15 (before), 16 (at), 17 (after funding receipt)."""
    oracle = _independent_oracle(funding_a=-debit)
    result = _run_wm2(_req_with_funding(debit), lambda: TimedRecallPolicy(recall_at=recall_at, recall_amount=31))
    decisions = {d.action_key: (d.status, d.accepted_count, d.reason) for d in result.capital_decisions}
    assert decisions["recall-pending"] == ("WAIT", 0, "PENDING_OWNER_RECEIPT")
    assert decisions[f"recall-at-{recall_at}"] == ("PARTIAL", 30, "RESOURCE_LIMIT")
    assert dict(result.capital.claims) == {"a": oracle["claim_a_after"], "b": oracle["claim_b_after"]}
    assert result.capital.treasury == oracle["treasury"]
    assert result.alpha("a").funding_count == -debit
    assert result.alpha("a").fee_count == 4
    assert result.alpha("b").fee_count == 2
    assert result.native_result.nav == oracle["nav"]
    assert result.signed_attribution_residual == 0
    assert [row.received_at for row in result.claim_boundaries] == [2, recall_at]

    ret_a = result.alpha_returns["a"]
    if oracle["alpha_a_negative_before_recall"]:
        assert ret_a.status == "NONPOSITIVE_FLOW_BOUNDARY_REQUIRES_NEW_SEGMENT"
    elif oracle["alpha_a_negative_after_recall"]:
        assert ret_a.status == "INVALID_REDEMPTION_CAPITAL"
    else:
        assert ret_a.status == "VALID"
        expected = Fraction(oracle["pre_equity_a"], 110) * Fraction(oracle["post_equity_a"] - 2, oracle["post_equity_a"]) - 1
        assert ret_a.total_return == pytest.approx(float(expected), abs=1e-12)


def test_wm2_funding_credit_does_not_expand_principal_recall_cap():
    """Positive funding credit (+100) does NOT raise recall cap above principal claim - IM (110 - 80 = 30)."""
    oracle = _independent_oracle(funding_a=+100)
    result = _run_wm2(_req_with_funding(-100), lambda: TimedRecallPolicy(recall_at=17, recall_amount=80))
    decisions = {d.action_key: (d.status, d.accepted_count, d.reason) for d in result.capital_decisions}
    assert decisions["recall-at-17"] == ("PARTIAL", 30, "RESOURCE_LIMIT")
    assert dict(result.capital.claims) == {"a": 80, "b": 30}
    assert result.capital.treasury == 890
    assert result.alpha("a").funding_count == 100
    assert result.native_result.nav == oracle["nav"]
    assert result.signed_attribution_residual == 0
    assert result.alpha_returns["a"].status == "VALID"
    expected = Fraction(oracle["pre_equity_a"], 110) * Fraction(oracle["post_equity_a"] - 2, oracle["post_equity_a"]) - 1
    assert result.alpha_returns["a"].total_return == pytest.approx(float(expected), abs=1e-12)


@pytest.mark.parametrize("corr_received", [14, 20])
def test_wm2_funding_correction_after_debit_preserves_principal_cap_and_updates_ledger(corr_received):
    """Revise -120 debit (rev 0, posted t=11, recv t=16) down to -20 (rev 1, posted t=13, recv 14 or 20)."""
    corr = CarryEvent(
        403,
        "funding_correction",
        (PAYMENT_ID,),
        13,
        13,
        503,
        0,
        rate=str(Decimal(20) / Decimal(400)),
        revision=1,
        received_at=corr_received,
        causes=(PAYMENT_ID,),
    )
    oracle = _independent_oracle(funding_a=-20)
    result = _run_wm2(_req_with_funding(120, correction=corr), lambda: TimedRecallPolicy(recall_at=17, recall_amount=31))
    decisions = {d.action_key: (d.status, d.accepted_count, d.reason) for d in result.capital_decisions}
    assert decisions["recall-at-17"] == ("PARTIAL", 30, "RESOURCE_LIMIT")
    assert dict(result.capital.claims) == {"a": 80, "b": 30}
    assert result.alpha("a").funding_count == -20
    assert result.native_result.nav == oracle["nav"]
    assert result.signed_attribution_residual == 0
    payments = result.native_result.financial_audit_page("carry.funding_payments", 0)["rows"]
    assert [(r["payment_id"], r["amount"], r["revision"]) for r in payments] == [
        (PAYMENT_ID, -20, 1),
    ]
    assert result.alpha_returns["a"].status == "VALID"
    expected = Fraction(oracle["pre_equity_a"], 110) * Fraction(oracle["post_equity_a"] - 2, oracle["post_equity_a"]) - 1
    assert result.alpha_returns["a"].total_return == pytest.approx(float(expected), abs=1e-12)


def test_wm2_alpha_b_spends_recalled_30_from_negative_equity_alpha_a_and_rejects_overspend():
    """While alpha 'a' is underwater (debit=-120 -> equity -14 before, -44 after), 'b' spends 22 of recalled 30; 2 lots (44 > 30) rejected."""
    B_OVERSIZE = (1 << 53) + 15

    class SpendB:
        def __init__(self):
            self.submitted = []

        def on_order_event(self, context):
            at = context.received_at
            cmd = None
            if at == 9:
                cmd = replace(_limit(B_DENIED, side=1, lots=1, price=100), symbol=1)
            elif at == 17:
                # 1 lot needs budget 22 <= 30 recalled; 2nd command for 1 more lot (total 44 > 30) must be denied
                cmd = replace(_limit(B_ENTRY, side=1, lots=1, price=100), symbol=1)
            elif at == 25:
                cmd = replace(_limit(B_OVERSIZE, side=1, lots=1, price=100), symbol=1)
            if cmd is not None and cmd.command_id not in self.submitted:
                self.submitted.append(cmd.command_id)
                context.submit(cmd)

        def snapshot_state(self):
            return json.dumps(self.submitted).encode("ascii")

        def restore_state(self, packet):
            self.submitted = list(json.loads(packet))

    # Ensure b wakes at t=25 to submit B_OVERSIZE (needs 22; b only has 30 - 22 = 8 remaining)
    base_req = _req_with_funding(120)
    orders_b = replace(
        base_req.financial.order_bundle,
        decision_times=tuple(sorted({*base_req.financial.order_bundle.decision_times, 25})),
    )
    req_b = replace(base_req, financial=replace(base_req.financial, order_bundle=orders_b))
    oracle = _independent_oracle(funding_a=-120)
    result = _run_wm2(
        req_b,
        lambda: TimedRecallPolicy(recall_at=17, recall_amount=31),
        clocks=(("a", (2, 25)), ("b", (9, 17, 25))),
        create_b=lambda _: SpendB(),
    )
    decisions = {d.action_key: (d.status, d.accepted_count, d.reason) for d in result.capital_decisions}
    assert decisions[f"native-order-{B_DENIED}-{B_DENIED}"] == ("REJECTED", 0, "RESOURCE_LIMIT")
    assert decisions[f"native-order-{B_ENTRY}-{B_ENTRY}"] == ("ACCEPTED", 22, "OK")
    assert decisions[f"native-order-{B_OVERSIZE}-{B_OVERSIZE}"] == ("REJECTED", 0, "RESOURCE_LIMIT")
    assert _native_fills(result) == [
        (A_ENTRY, 0, 0, 7, 4, "100"),
        (B_ENTRY, 0, 1, 20, 1, "100"),
        (A_EXIT, 0, 0, 29, -4, "100"),
    ]
    assert result.alpha("a").funding_count == -120
    assert result.alpha("a").fee_count == 4
    assert result.alpha("b").fee_count == 2
    assert result.alpha("b").net_lots == {1: 1}
    assert result.native_result.nav == oracle["nav"]
    assert result.signed_attribution_residual == 0
    assert result.alpha_returns["a"].status == "NONPOSITIVE_FLOW_BOUNDARY_REQUIRES_NEW_SEGMENT"
    assert result.alpha_returns["b"].status == "VALID"
    assert result.alpha_returns["b"].total_return == pytest.approx(-2 / 30)
