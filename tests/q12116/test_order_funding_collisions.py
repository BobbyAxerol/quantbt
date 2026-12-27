"""Replay partial orders across funding, correction and stale client frontiers."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import (
    AlgorithmTrailing,
    ExecutionAlgorithmBundle,
    TrailingDistance,
)
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import (
    observation,
    reports,
    task,
    template,
)
from tests.q12116.test_modeled_immediate_match_frontier import _event
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_owner_receipt_rights import (
    _quote,
    dynamic,
    gross,
)
from tests.q12116.test_shared_owned_orders import fills, wallets

from .test_physical_action_durable_receipts import _advance


def compound(side=1, fix=15, at=15, cut=60, total=4, rate="0.01", correction=True):
    value = dynamic(side, 10, total, 2)
    body = value.financial_request.financial
    b = body.order_bundle
    fee = OrderExecutionFee(
        currency=1, basis="quote_notional", rate=rate, minimum_count=0
    )
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(
            502, 19, "funding_payment", (501,), rate="0.01", received=27, causes=(501,)
        ),
    )
    if correction:
        events += (
            replace(
                _event(
                    503,
                    24,
                    "funding_correction",
                    (502,),
                    rate="-0.01",
                    received=30,
                    causes=(502,),
                ),
                revision=1,
            ),
        )
    events = (replace(events[0], available_at=at, received_at=at + 2), *events[1:])
    r = gross(
        tuple(c for c in b.scheduled_commands if c.available_at <= cut),
        tuple(q for q in b.opportunities if q.available_at <= cut),
        horizon=cut,
        fees=(fee,),
    )
    r = FinancialExecutionRequestV1(
        financial=replace(
            r.financial,
            carry_bundle=CarryBundle(tuple(e for e in events if e.available_at <= cut)),
        )
    )
    return r


def trial(cut=100, *, partial=2, fix=9):
    b = gross((), horizon=cut).financial
    policy = AlgorithmTrailing(
        source="last", distance=TrailingDistance(kind="ticks", value=5)
    )
    spec = task(
        policy, place=template(style="market", price_ticks=None), locus="native"
    )
    seen = tuple(
        observation(i, t, v)
        for i, (t, v) in enumerate(((5, 100), (6, 110), (7, 105), (11, 101)), 1)
        if t <= cut
    )
    quotes = (
        _quote(11, 4, 1, 5, 100),
        _quote(12, 8, -1, partial, 104),
        _quote(13, 12, -1, 5, 101),
    )
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(
            502, 10, "funding_payment", (501,), rate="0.01", received=14, causes=(501,)
        ),
    )
    alg = ExecutionAlgorithmBundle(tasks=(spec,), observations=seen)
    orders = replace(
        b.order_bundle,
        instruments=(replace(b.order_bundle.instruments[0], upper_price_ticks=130),),
        algorithm_bundle=alg,
        opportunities=tuple(q for q in quotes if q.available_at <= cut),
    )
    return FinancialExecutionRequestV1(
        financial=replace(
            b,
            order_bundle=orders,
            carry_bundle=CarryBundle(tuple(e for e in events if e.available_at <= cut)),
        )
    )


def restart(prefix, full):
    with NativeFinancialStreamSessionV2(prefix) as session:
        _advance(session)
        packet = session.checkpoint(
            caller_schema="qbt.funding-cross.v1", caller_state=b"v1"
        )
    cold, state = NativeFinancialStreamSessionV2.restore(
        prefix,
        packet,
        expected_sha256=sha256(packet).hexdigest(),
        caller_schema="qbt.funding-cross.v1",
    )
    assert state == b"v1"
    with cold:
        cold.append(full, expected_generation=0)
        _advance(cold)
        return cold.result(finalize=True)


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("fee", [1, -1])
@pytest.mark.parametrize(
    "fix,visible,eligible,cut",
    [
        (14, 14, (2, 0), 14),
        (15, 17, (5, 3), 18),
        (16, 16, (4, 3), 23),
        (16, 18, (4, 3), 26),
    ],
)
def test_funding_vintage_survives_partial_amend_and_cancel(
    side, fee, fix, visible, eligible, cut
):
    def tape(at=60):
        return compound(
            side=side, fix=fix, at=visible, cut=at, rate="0.01" if fee == 1 else "-0.01"
        )

    value = replace(dynamic(side, 10, 4, 2), financial_request=tape())
    expected = value.simulate()
    restored = restart(tape(cut), value.financial_request)
    split = value.reconcile(restored, expected_plan_identity=value.identity)
    assert split.receipts == expected.receipts and split.funding == expected.funding
    assert [(r.report.economic_at, r.signed_lots) for r in fills(split)] == [
        (6, 2 * side),
        (14, 3 * side),
        (14, 3 * side),
        (15, -side),
        (22, -2 * side),
    ]
    assert split.received_lots(24)[0, 0, "net", "a"] == 4 * side
    assert split.received_lots(25)[0, 0, "net", "a"] == 2 * side
    (bill,) = split.funding
    # The original signed charge is replaced by a credit, with a late receipt.
    allocation = tuple(zip(("a", "b"), (side * n for n in eligible), strict=True))
    assert bill.payment.entitled_lots == bill.payment.amount_counts == allocation
    assert (bill.payment.revision, bill.payment.received_at) == (1, 30)
    assert wallets(split) == {(0, 1): (20000 - 11 * fee + side * sum(eligible), 0)}
    assert sum(n for f in fills(split) for _, n in f.report.fees) == 11 * fee
    assert [r.report.working for r in split.receipts if r.report.kind == "Amended"] == [
        3
    ]


@pytest.mark.parametrize("partial", [1, 2, 4])
@pytest.mark.parametrize("fix,cut", [(8, 8), (9, 10), (9, 12)])
def test_trailing_exit_partial_fixing_and_unreceived_cash(partial, fix, cut):
    full = trial(partial=partial, fix=fix)
    original = _simulate(full)
    after = restart(trial(cut, partial=partial, fix=fix), full)
    assert reports(original) == reports(after)
    for page in (
        "account.cash_postings",
        "account.position_postings",
        "carry.funding_payments",
        "carry.entitlements",
    ):
        assert (
            original.financial_audit_page(page, 0)["rows"]
            == after.financial_audit_page(page, 0)["rows"]
        )
    assert [
        (r["economic_at"], r["received_at"], r["fill_delta_lots"])
        for r in reports(after)
        if r["fill_delta_lots"]
    ] == [(4, 7, 5), (8, 11, partial), (12, 15, 5 - partial)]
    eligible = 5 if fix == 8 else 5 - partial
    assert (
        after.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"]
        == -eligible
    )
    assert after.nav == 20000 + 4 * partial + (5 - partial) - eligible
