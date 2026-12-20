"""A later funding revision must not resample a trailing exit's inventory."""

from dataclasses import replace

import pytest

from tests.q12116.test_order_funding_collisions import (
    _event,
    _quote,
    _simulate,
    observation,
    reports,
    restart,
    trial,
)


def _tape(side, fix, partial, revision, until):
    base = trial(until, partial=partial, fix=fix)
    data = base.financial
    b = data.order_bundle
    alg = b.algorithm_bundle
    (spec,) = alg.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    # Ratchet by ten ticks, retrace five, hit only a fraction. The next
    # favorable extreme cannot rearm a second exit for the same inventory.
    observations = tuple(
        observation(i, t, 100 + side * v, received_at=t + 3)
        for i, (t, v) in enumerate([(5, 0), (6, 10), (7, 5), (11, 18)], 1)
        if t <= until
    )
    quotes = (
        _quote(11, 4, side, 5, 100),
        _quote(12, 8, -side, partial, 100 + 4 * side),
        _quote(13, 12, -side, 5, 100 + 17 * side),
    )
    correction = replace(
        _event(
            503,
            revision,
            "funding_correction",
            (502,),
            rate="-0.01",
            received=19,
            causes=(502,),
        ),
        revision=1,
    )
    carry = data.carry_bundle
    if revision <= until:
        carry = replace(carry, events=(*carry.events, correction))
    orders = replace(
        b,
        algorithm_bundle=replace(alg, tasks=(spec,), observations=observations),
        opportunities=tuple(q for q in quotes if q.available_at <= until),
    )
    return replace(
        base, financial=replace(data, order_bundle=orders, carry_bundle=carry)
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("partial", [1, 4])
@pytest.mark.parametrize("fix", [8, 9])
@pytest.mark.parametrize("revision", [11, 12, 13])
@pytest.mark.parametrize("cut", [10, 12, 15])
def test_fixed_lots_survive_same_tick_close_and_correction(
    side, partial, fix, revision, cut
):
    req = _tape(side, fix, partial, revision, 100)
    direct = _simulate(req)
    out = restart(_tape(side, fix, partial, revision, cut), req)
    assert reports(direct) == reports(out)
    for table in (
        "account.cash_postings",
        "account.position_postings",
        "carry.funding_payments",
        "carry.entitlements",
    ):
        assert (
            out.financial_audit_page(table, 0)["rows"]
            == direct.financial_audit_page(table, 0)["rows"]
        )
    legs = [r for r in reports(out) if r["fill_delta_lots"]]
    assert [
        (r["economic_at"], r["side"] * r["fill_delta_lots"], r["fill_price_ticks"])
        for r in legs
    ] == [
        (4, 5 * side, 100),
        (8, -partial * side, 100 + 4 * side),
        (12, -(5 - partial) * side, 100 + 17 * side),
    ]
    assert legs[1]["order_id"] == legs[2]["order_id"] != legs[0]["order_id"]
    eligible = side * (5 if fix == 8 else 5 - partial)
    (bill,) = out.financial_audit_page("carry.funding_payments", 0)["rows"]
    assert (bill["amount"], bill["revision"]) == (eligible, 1)
    assert out.nav == 20000 + 4 * partial + 17 * (5 - partial) + eligible
