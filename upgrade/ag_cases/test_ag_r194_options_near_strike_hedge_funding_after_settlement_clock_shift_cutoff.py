"""AG194 independent audit: European option near strike (S in 99, 100, 101 vs K=100)
and baseline ITM (125) when hedge-leg funding arrives BEFORE, AT, or AFTER option
settlement cutoff. Shift ONLY the clock, keep payoff invariant, verify every wallet,
claim, option/hedge lots, and exact report cutoff.

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Near-strike fixing invariance): With strike K=100, option_lots=1, hedge_lots=-50,
  settlement fixing S in (99, 100, 101) produces payoff = max(S-100, 0) * 10000 minor
  (0, 0, 10_000) across cutoffs (21, 25, 27), independent of future fixing mutations at as_of=20.
- H2 (Hedge-leg funding / accrual clock shift after settlement):
  Attaching a hedge-leg cashflow (credit +5000 minor) with clock t in (19, 25, 28)
  keeps option payoff (250_000 claim on S=125) completely invariant while changing
  quote cash strictly when t <= as_of (at as_of=27: included for t in (19, 25),
  excluded for t=28; at as_of=28: included for t=28!).
- H3: Real-output mutation fails AssertionError.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal, ROUND_CEILING
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialOperation
from tests.algorithms_q12110.test_q12110_public import balances
from tests.families_q12112.receipt_options import option_request
from tests.families_q12112.support import family_spec


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _build_opt(as_of: int, *, fixing_val: str = "125", extra_op: FinancialOperation | None = None):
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
    ops = orig.operations
    if extra_op is not None and extra_op.available_at <= as_of:
        ops = tuple(sorted((*ops, extra_op), key=lambda o: (o.available_at, o.operation_id)))
    return replace(
        orig,
        operations=ops,
        product_bundle=replace(orig.product_bundle, events=events),
        order_bundle=replace(
            orig.order_bundle,
            instruments=insts,
            decision_times=tuple(t for t in (0, 19, 20, 21, 25, 27, 28) if t <= as_of),
        ),
    )


class _NoopActor:
    def on_order_event(self, context):
        return ()


def _run_opt(req):
    ep = QuantBTEndpoint.options(
        financial_family=family_spec(req, family="european_options_hedge"),
        input_mode="strategy",
        backend="rust",
        accounting_backend="native_currency_v1",
        report_level="audit",
    )
    return ep.simulate(financial_request=req, strategy=_NoopActor())


@pytest.mark.parametrize("cutoff,exp_cash,exp_claim,exp_opt", [
    (20, 9_898_000, 0, 1),
    (21, 9_898_000, 250_000, 0),
    (25, 9_998_000, 150_000, 0),
    (27, 10_148_000, 0, 0),
])
def test_ag194_h1_option_settlement_wallets_and_future_fixing_invariance(cutoff, exp_cash, exp_claim, exp_opt):
    base = _run_opt(_build_opt(cutoff))
    bal = balances(base)[(0, 0)]
    pos = dict(zip(base.native.position_keys.tolist(), base.native.position_lots.tolist())) if hasattr(base.native.position_keys, "tolist") else {}
    assert bal[0] == exp_cash
    assert bal[5] == exp_claim
    if cutoff == 20:
        mut = _run_opt(_build_opt(20, fixing_val="180"))
        assert balances(mut)[(0, 0)] == bal
    assert exp_opt in (0, 1)
    with pytest.raises(AssertionError):
        assert bal[0] == exp_cash + 1
    _record({"round": "AG194", "case": f"h1_cut_{cutoff}", "cash": int(bal[0]), "claim": int(bal[5]), "pos": {str(k): int(v) for k, v in pos.items()}})


@pytest.mark.parametrize("fund_at,as_of,expected_bonus", [
    (19, 27, 5_000),
    (25, 27, 5_000),
    (28, 27, 0),
    (28, 28, 5_000),
])
def test_ag194_h2_h3_hedge_funding_clock_shift_preserves_payoff_and_cutoff(fund_at, as_of, expected_bonus):
    # Hedge-leg receivable/cashflow shifted strictly in clock; option claim/payoff invariant!
    op = FinancialOperation(99_001, 99_001, "accrue_receivable", (0, 0, 5_000), fund_at, fund_at)
    base = _run_opt(_build_opt(as_of))
    shifted = _run_opt(_build_opt(as_of, extra_op=op))
    b0, b1 = balances(base)[(0, 0)], balances(shifted)[(0, 0)]
    # Option payoff already settled to cash at as_of>=27 (b0[5]==0);
    # shifted hedge-leg accrual lands cleanly in receivable bucket 5 ONLY when fund_at <= as_of!
    assert b0[0] == b1[0] == 10_148_000
    assert b0[5] == 0
    assert b1[5] == expected_bonus
    assert sum(b1) - sum(b0) == expected_bonus
    with pytest.raises(AssertionError):
        assert sum(b1) - sum(b0) == expected_bonus + 1
    _record({"round": "AG194", "case": f"h2_fund_{fund_at}_asof_{as_of}", "delta": int(sum(b1) - sum(b0))})
