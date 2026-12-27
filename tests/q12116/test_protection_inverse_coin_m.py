"""AG-R003 Defect #1: Binance Coin-M / Inverse + Protection pre-mutation refusals.

- On Python `BinanceAccountRiskProfileV1`, `src/quantbt/core/risk.py:523` already
  refuses `orders.algorithm_bundle` before entering `_quantbt_native`.
- On direct Rust / non-Binance inverse `FinancialInstrument(..., product="inverse")`,
  `algorithm_guards.rs` refuses protective policies with Gtd children before any
  entry mutation (do NOT widen `Gtd` per Claude's CHANGES_REQUESTED 07:40:33Z).
- Non-protective Binance Coin-M IOC orders continue to work unchanged.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ProfitTarget
from tests.algorithms_q12110.test_q12110_public import fills, observation, task, template
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.risk_q12107.test_binance_account_margin import coin_market


def test_binance_coin_m_inverse_protection_refused_pre_mutation_in_python():
    base = coin_market(tif=None, horizon=40, cash=1000, coin_cash=50_000, quote=True)
    fin = base.financial
    book = fin.order_bundle
    binding = replace(book.instruments[0], lower_price_ticks=39_000, upper_price_ticks=41_000)
    parent = template(
        order_id=100, symbol=1, side=1, style="limit",
        price_ticks=40_000, demand_count=2, tif="gtc",
    )
    policy = AlgorithmBracket(
        activation="incremental", oco="fill", source="last",
        stop_ticks=39_500, stop_limit_ticks=39_400,
        take_profits=(ProfitTarget(trigger_ticks=40_500, limit_ticks=40_500, lots=2),),
    )
    mandate = task(
        policy, place=parent, locus="native",
        starts_at=1, submit_at=2, deadline_at=38, maximum_actions=8,
    )
    obs = (
        replace(observation(1, 5, 40_000), symbol=1),
        replace(observation(2, 15, 40_600), symbol=1),
    )
    new_book = replace(
        book,
        instruments=(binding,),
        scheduled_commands=(),
        algorithm_bundle=ExecutionAlgorithmBundle(tasks=(mandate,), observations=obs),
    )
    with pytest.raises(
        ValueError,
        match="Binance account margin requires one audited net account with qualified futures and spot",
    ):
        FinancialExecutionRequestV1(financial=replace(fin, order_bundle=new_book))


def test_binance_coin_m_non_protective_ioc_control_still_executes():
    res = _simulate(coin_market(tif="ioc", horizon=30, cash=1000, coin_cash=10_000, quote=True))
    assert [(r["order_id"], r["fill_delta_lots"], r["side"]) for r in fills(res)] == [(41, 2, -1)]
