"""Hedge funding posts once even if receipt follows both option payments."""

from dataclasses import replace

import pytest

from tests.families_q12112.support import carry
from tests.q12116.test_literal_options_lifecycle import plans, execute


@pytest.mark.parametrize("received", [19, 21, 25, 27, 28])
@pytest.mark.parametrize("rate, funding", [("0.001", 500), ("-0.001", -500)])
def test_hedge_funding_receipt(received, rate, funding):
    plan = next(p for p in plans() if p["name"] == "final-payment")
    raw = plan["request"]
    raw = replace(
        raw,
        as_of=28,
        order_bundle=replace(
            raw.order_bundle, decision_times=(*raw.order_bundle.decision_times, 28)
        ),
    )
    ent = carry(42_001, "funding_entitlement", (0, 1, 99), 18, reference="100")
    pay = carry(
        42_002,
        "funding_payment",
        (42_001,),
        19,
        rate=rate,
        received_at=received,
        causes=(42_001,),
    )
    bundle = replace(raw.carry_bundle, events=raw.carry_bundle.events + (ent, pay))
    out, actor = execute(dict(plan, request=replace(raw, carry_bundle=bundle)))
    # Short 50 lots of 0.01, reference 100. A rate of 0.001 credits
    # 0.05 quote, or exactly 500 units at the quote quantum of 0.0001.
    assert out.native.balance_counts.tolist() == [
        10_148_000 + funding,
        0,
        0,
        0,
        0,
        0,
        0,
    ]
    positions = dict(
        zip(
            map(tuple, out.native.position_keys.reshape(-1, 2)),
            out.native.position_lots,
            strict=True,
        )
    )
    assert positions == {(0, 0): 0, (0, 1): -50}
    assert out.nav == pytest.approx(1002.3 + funding / 10000, rel=0, abs=1e-10)
    # Multiple reports can arrive on the same tick. Check every callback
    # before receipt, then the final view at each tick after draining it.
    paid = {19: 0, 20: 0, 21: 0, 25: 100_000, 27: 250_000, 28: 250_000}
    last = {}
    changes = []
    prior = 9_898_000
    for row in actor.rows:
        t = row["received_at"]
        if t < 19:
            continue
        cash = row["known_balances"][0]
        if cash != prior:
            changes.append((t, cash - prior))
            prior = cash
        last[t] = cash
    assert last == {
        t: 9_898_000 + amount + (funding if t >= received else 0)
        for t, amount in paid.items()
    }
    assert sorted(changes) == sorted(
        [(received, funding), (25, 100_000), (27, 150_000)]
    )
