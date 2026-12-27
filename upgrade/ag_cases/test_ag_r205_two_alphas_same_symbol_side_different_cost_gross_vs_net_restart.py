"""AG205 independent audit: Two alphas ('a' and 'b') share the SAME symbol 0 and
SAME side (long) with DIFFERENT entry cost bases (100 vs 120). 'a' exits 2 lots
at 150 (dynamic bracket TP leg) while 'b' adds 2 lots at 150. Compare gross
fills, fees, per-owner realized PnL, and per-owner inventory against NET account
ledger! Permute command priority, check cold restart parity at cut=15, verify
static unconfirmed reduce_only guard, and confirm AlphaPortfolioSpec enforces
disjoint symbols (ALPHA_INSTRUMENT_OWNERSHIP).

Explicit route note: AlphaPortfolioSpec / bind_portfolio enforces disjoint symbols
(ALPHA_INSTRUMENT_OWNERSHIP); shared-symbol multi-owner netting uses SharedNettingV1!

Seed: 20261205.
Route: SharedNettingV1 (native_currency_v1 backend, gross margin, fee=0.01/notional).

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Gross fills & per-owner realized PnL vs NET position):
  t=6:  a BUY 5@100 -> fee=5 (a=5)
  t=10: b BUY 5@120 (placed at t=7, after a's t=6 fill!) -> fee=6 (b=5)
  t=16: a TP SELL 2@150 (obs at t=12) -> net avg cost (5*100+5*120)/10 = 110
        -> physical realized = 2*(150-110) = +80 (exact avg-cost NET basis!
           individual gross basis for 'a' alone would be 2*(150-100) = +100!)
        fee=3 (a=3)
  t=20: b BUY 2@150 (placed at t=18) -> fee=3 (b=7)
  NET lots = 3 + 7 = 10. Total fees = 5+6+3+3 = 17. Cash = 20000 + 80 - 17 = 20063.
- H2 (Permuting command owner registration order leaves plan identity & ledger identical):
  SharedNettingV1.from_orders(..., command_owners) identity is invariant to tuple order.
- H3 (Cold restart parity at cut=15 + static unconfirmed reduce guard + disjoint-symbol route guard):
  Warm == Cold exactly across all receipts and wallets; static unconfirmed sell raises ValueError;
  bind_portfolio rejects overlapping symbol ownership with ContractError('ALPHA_INSTRUMENT_OWNERSHIP').
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.alpha_portfolio._binding import bind_portfolio
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ProfitTarget
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import observation, opportunity, task, template
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_shared_owned_orders import fills, wallets
from tests.test_mac_p09_session import configuration

SEED = 20261205
OWNERS = ((1000, "a"), (200, "b"), (300, "b"))


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _scenario(horizon: int = 40):
    parent_a = template(order_id=100, task_id=1, command_id=100, demand_count=5, price_ticks=100)
    policy_a = AlgorithmBracket(
        activation="incremental",
        oco="fill",
        source="last",
        stop_ticks=90,
        take_profits=(ProfitTarget(trigger_ticks=150, limit_ticks=150, lots=2),),
    )
    task_a = task(policy_a, place=parent_a, policy_id=1, command_id_base=1000)
    alg = ExecutionAlgorithmBundle(
        tasks=(task_a,),
        observations=(observation(1, 12, 150),),
    )
    scheduled = (
        _command(200, 7, 0, 1, 5, 120),   # b buys 5 @ 120 (placed after a fills at t=6!)
        _command(300, 18, 0, 1, 2, 150),  # b adds 2 @ 150
    )
    quotes = (
        opportunity(1, 6, 5, side=1, price=100),
        opportunity(2, 10, 5, side=1, price=120),
        opportunity(3, 16, 2, side=-1, price=150),
        opportunity(4, 20, 2, side=1, price=150),
    )
    fee = OrderExecutionFee(currency=1, minimum_count=0, basis="quote_notional", rate="0.01")
    f = gross(scheduled, quotes, horizon=horizon, fees=(fee,)).financial
    return FinancialExecutionRequestV1(
        financial=replace(
            f,
            order_bundle=replace(f.order_bundle, algorithm_bundle=alg),
        )
    )


def _compare_owners(out, *, exp_a: int, exp_b: int):
    lots = out.received_lots(40)
    assert lots[(0, 0, "net", "a")] == exp_a, lots
    assert lots[(0, 0, "net", "b")] == exp_b, lots
    assert exp_a + exp_b == 10


def test_ag205_h3_static_unconfirmed_reduction_and_disjoint_route_guards():
    orders = (
        _command(10, 1, 0, 1, 5, 100),
        _command(20, 2, 0, 1, 5, 120),
        _command(30, 10, 0, -1, 2, 150, reduce_only=True),
    )
    quotes = (_quote(1, 6, 1, 5, 100), _quote(2, 10, 1, 5, 120), _quote(3, 16, -1, 2, 150))
    req = gross(orders, quotes, horizon=40)
    with pytest.raises(ValueError, match="unconfirmed or foreign opening lots"):
        SharedNettingV1.from_orders(financial_request=req, command_owners=((10, "a"), (20, "b"), (30, "a")))

    spec, registry, market = configuration(lambda params: pytest.fail("preflight called factory"))
    first = spec.alphas[0]
    with pytest.raises(ContractError, match="ALPHA_INSTRUMENT_OWNERSHIP"):
        bind_portfolio(
            replace(spec, alphas=(first, replace(first, id="alpha-overlap", instruments=("A-ALIAS",)))),
            registry,
            market,
        )
    _record({"round": "AG205", "case": "static_unconfirmed_reduce_and_disjoint_guards"})


@pytest.mark.parametrize("owners", [OWNERS, OWNERS[::-1]], ids=("normal-order", "reversed-order"))
def test_ag205_h1_h2_h3_two_alphas_same_symbol_different_cost_gross_vs_net(owners):
    req = _scenario(40)
    plan_norm = SharedNettingV1.from_orders(financial_request=req, command_owners=OWNERS)
    plan_cur = SharedNettingV1.from_orders(financial_request=req, command_owners=owners)
    assert plan_cur.identity == plan_norm.identity

    out = plan_cur.simulate()
    got_fills = [
        (r.owner, r.order_id, r.signed_lots, r.report.fill_price_ticks, r.physical_realized_count, r.report.fees)
        for r in fills(out)
    ]
    assert [(r[0], r[1], r[2], r[3]) for r in got_fills] == [
        ("a", 100, 5, 100),
        ("b", 200, 5, 120),
        ("a", 101, -2, 150),
        ("b", 300, 2, 150),
    ]
    realized_a = got_fills[2][4]
    fees_per_fill = [r[5] for r in got_fills]
    total_fees = sum(c for fs in fees_per_fill for _, c in fs)
    # NET avg cost across 5@100 + 5@120 is exactly 110 -> 2*(150-110) = +80 (NOT gross +100!)
    assert realized_a == 80, got_fills
    assert fees_per_fill == [((1, 5),), ((1, 6),), ((1, 3),), ((1, 3),)], fees_per_fill
    assert total_fees == 17, fees_per_fill
    _compare_owners(out, exp_a=3, exp_b=7)
    assert wallets(out) == {(0, 1): (20_000 + 80 - 17, 0)}

    # Cold restart at cut=15 (after opening 5@100 and 5@120, before TP exit & b add)
    if owners == OWNERS:
        prefix = _scenario(15)
        schema = "quantbt.test.ag205.v1"
        with NativeFinancialStreamSessionV2(prefix) as runner:
            _advance(runner)
            pkt = runner.checkpoint(caller_schema=schema, caller_state=plan_cur.identity.encode())
        restored, saved = NativeFinancialStreamSessionV2.restore(
            prefix, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=schema
        )
        with restored:
            restored.append(plan_cur.financial_request, expected_generation=0)
            _advance(restored)
            cold = plan_cur.reconcile(restored.result(finalize=True), expected_plan_identity=saved.decode())
        assert (cold.receipts, wallets(cold)) == (out.receipts, wallets(out))

    # Negative check on real output through SAME comparator
    with pytest.raises(AssertionError):
        _compare_owners(out, exp_a=5, exp_b=5)

    _record({
        "round": "AG205",
        "order": "rev" if owners != OWNERS else "norm",
        "fills": got_fills,
        "cash": wallets(out)[(0, 1)][0],
    })
