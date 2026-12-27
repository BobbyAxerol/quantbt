"""AG-R003-T8: Exact pre-mutation refusals for unsupported protection combinations."""
from __future__ import annotations

from dataclasses import replace

import pytest

from quantbt.core.financial_replay import native_financial_module
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import (
    AlgorithmBracket,
    AlgorithmTrailing,
    ExecutionAlgorithmBundle,
    ProfitTarget,
    TrailingDistance,
)
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import task, template
from tests.q12116.protected_tape import run, tape
from tests.q12116.test_product_order_expiry import expiry_request


def test_spot_short_protection_refused_before_mutation():
    base = tape(-1, "native", cut=20)
    fin = base.financial
    book = fin.order_bundle
    spot_inst = replace(book.instruments[0], kind="spot", base=0, quote=1, instrument=None)
    parent = template(side=-1, style="market", price_ticks=None, demand_count=5)
    mandate = task(
        AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5)),
        place=parent, locus="native", maximum_actions=8, deadline_at=40,
    )
    with pytest.raises(ValueError, match="spot protection is long-only; use a position instrument"):
        replace(
            book,
            instruments=(spot_inst,),
            algorithm_bundle=ExecutionAlgorithmBundle(tasks=(mandate,)),
        )


def test_spot_base_fee_protection_refused_before_mutation():
    base = tape(1, "native", cut=20)
    fin = base.financial
    book = fin.order_bundle
    base_fee = OrderExecutionFee(currency=0, basis="native_per_lot", rate="1", minimum_count=0)
    spot_inst = replace(
        book.instruments[0],
        kind="spot", base=0, quote=1, instrument=None,
        maker_fees=(base_fee,), taker_fees=(base_fee,),
    )
    with pytest.raises(
        ValueError,
        match="spot protection with base-denominated fees requires a net-acquired protection contract",
    ):
        replace(book, instruments=(spot_inst,))


def test_split_protection_command_capacity_guard_refused_before_mutation():
    base = tape(1, "native", cut=20)
    fin = base.financial
    book = fin.order_bundle
    parent = template(side=1, style="market", price_ticks=None, demand_count=4)
    policy = AlgorithmBracket(
        activation="incremental", oco="fill", source="last",
        stop_ticks=95,
        take_profits=(
            ProfitTarget(trigger_ticks=105, limit_ticks=105, lots=2),
            ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=2),
        ),
    )
    mandate = task(policy, place=parent, locus="native", maximum_actions=8, deadline_at=40)
    profile = replace(book.profile, maximum_commands_per_callback=3)
    with pytest.raises(ValueError, match="split protection exceeds command batch capacity"):
        replace(
            book,
            profile=profile,
            algorithm_bundle=ExecutionAlgorithmBundle(tasks=(mandate,)),
        )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_expiry_retire_missing_order_bundle_refused_before_mutation(cross):
    req, _ = expiry_request(21, cross=cross)
    broken = replace(req.financial, order_bundle=None)
    with pytest.raises(
        ValueError,
        match="product expiry retirement requires recorded gross order risk authority",
    ):
        native_financial_module(replace(req, financial=broken))


def test_modeled_path_rejects_client_locus_before_mutation():
    from quantbt.planning.bar1m import prepare_bar1m_close
    from tests.q12116.test_oma_bar1m_suffix_protection import cor12_market, cor12_request

    req = cor12_request()
    fin = req.financial
    algo = fin.order_bundle.algorithm_bundle
    client_task = replace(algo.tasks[0], locus="client")
    bad = FinancialExecutionRequestV1(
        financial=replace(
            fin,
            order_bundle=replace(
                fin.order_bundle,
                algorithm_bundle=replace(algo, tasks=(client_task,)),
            ),
        )
    )
    market = replace(cor12_market(), modeled_lifecycle_policy="native_limit_lifecycle_v1")
    with pytest.raises(ValueError, match="algorithm modeled path protection|native"):
        prepare_bar1m_close(bad, market, feedback_policy="SEQUENTIAL_FEEDBACK")
