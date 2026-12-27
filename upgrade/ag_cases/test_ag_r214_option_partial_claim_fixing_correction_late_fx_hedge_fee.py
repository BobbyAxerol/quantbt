"""AG214 independent audit: Expiring European call option with partial claim paid
(100_000 at t=25 of 250_000 total; remaining 150_000 at t=27):
  - H1: Post-partial-payment fixing correction guard:
        * Duplicate ProductEvent(kind='fixing') with SAME event_id & revision=1
          raises ValueError('order bundle: conflicting event/operation ID in combined inputs').
        * Separate event_id fixing (revision=1, value='130', available_at=26) does NOT
          mutate the already-bound expiry claim (bal=[10148000], nav=1002.3), documenting
          the exact immutable fixing_event_id contract boundary (no forged manual payoff!).
  - H2: Concurrent hedge-leg funding (rate in ('0.002', '-0.002') -> exact ±1000 minor units
        on -50 lots * 0.01 * 100 at 0.0001 quote quantum) with receipt shifted across
        partial & final payment cutoffs (19, 25, 26, 27, 28); verify actor callback cash
        progression, remaining claim, final balance & NAV at every tick!
  - H3: Real-output negative mutation check via SAME comparator.

Seed: 20261214.
Route: QuantBTEndpoint.options (european_options_hedge, native_currency_v1).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.families_q12112.support import carry
from tests.q12116.test_literal_options_lifecycle import execute, plans

SEED = 20261214


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare_option(got_bal: list[int], got_nav: float, exp_bal: list[int], exp_nav: float):
    assert got_bal == exp_bal, (got_bal, exp_bal)
    assert got_nav == pytest.approx(exp_nav, rel=0, abs=1e-10), (got_nav, exp_nav)


def test_ag214_h1_post_partial_fixing_correction_guard_and_binding_boundary():
    plan = next(p for p in plans() if p["name"] == "final-payment")
    raw = plan["request"]
    fixing = next(e for e in raw.product_bundle.events if e.kind == "fixing")

    # Same event_id with revision=1 after partial payment MUST be rejected!
    dup_same_id = replace(fixing, available_at=26, received_at=26, value="130", revision=1)
    with pytest.raises(ValueError, match="conflicting event/operation ID"):
        execute(dict(plan, request=replace(raw, product_bundle=replace(raw.product_bundle, events=raw.product_bundle.events + (dup_same_id,)))))

    # New event_id fixing (revision=1, value='130') cannot mutate expiry already bound to fixing.event_id (31020)
    extra_id = replace(fixing, event_id=99_001, source_id=99_001, available_at=26, received_at=26, value="130", revision=1)
    out, _ = execute(dict(plan, request=replace(raw, product_bundle=replace(raw.product_bundle, events=raw.product_bundle.events + (extra_id,)))))
    _compare_option(out.native.balance_counts.tolist(), out.nav, [10_148_000, 0, 0, 0, 0, 0, 0], 1002.3)
    with pytest.raises(AssertionError):
        _compare_option(out.native.balance_counts.tolist(), out.nav + 1.0, [10_148_000, 0, 0, 0, 0, 0, 0], 1002.3)
    _record({"round": "AG214", "case": "h1_fixing_guard_and_immutable_binding", "nav": out.nav})


@pytest.mark.parametrize("received", [19, 25, 26, 27, 28])
@pytest.mark.parametrize("rate,funding", [("0.002", 1000), ("-0.002", -1000)])
def test_ag214_h2_h3_concurrent_hedge_funding_receipt_cutoffs(received: int, rate: str, funding: int):
    plan = next(p for p in plans() if p["name"] == "final-payment")
    raw = plan["request"]
    raw = replace(
        raw,
        as_of=28,
        order_bundle=replace(raw.order_bundle, decision_times=(*raw.order_bundle.decision_times, 28)),
    )
    ent = carry(43_001, "funding_entitlement", (0, 1, 99), 18, reference="100")
    pay = carry(43_002, "funding_payment", (43_001,), 19, rate=rate, received_at=received, causes=(43_001,))
    bundle = replace(raw.carry_bundle, events=raw.carry_bundle.events + (ent, pay))
    out, actor = execute(dict(plan, request=replace(raw, carry_bundle=bundle)))

    _compare_option(
        out.native.balance_counts.tolist(),
        out.nav,
        [10_148_000 + funding, 0, 0, 0, 0, 0, 0],
        1002.3 + funding / 10_000,
    )
    positions = dict(zip(map(tuple, out.native.position_keys.reshape(-1, 2)), out.native.position_lots, strict=True))
    assert positions == {(0, 0): 0, (0, 1): -50}

    paid = {19: 0, 20: 0, 21: 0, 25: 100_000, 27: 250_000, 28: 250_000}
    if received == 26:
        paid[26] = 100_000
    last = {}
    for row in actor.rows:
        t = row["received_at"]
        if t >= 19:
            last[t] = row["known_balances"][0]
    assert last == {t: 9_898_000 + amt + (funding if t >= received else 0) for t, amt in paid.items()}

    with pytest.raises(AssertionError):
        _compare_option([out.native.balance_counts.tolist()[0] + 1, 0, 0, 0, 0, 0, 0], out.nav, [10_148_000 + funding, 0, 0, 0, 0, 0, 0], 1002.3 + funding / 10_000)
    _record({"round": "AG214", "received": received, "rate": rate, "funding": funding, "cash": int(out.native.balance_counts.tolist()[0])})
