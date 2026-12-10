"""Literal P03 price path oracles through public V4 and BAR1M."""

from dataclasses import replace

import pytest

from quantbt import ChronologicalOHLCV1, QuantBTEndpoint
from quantbt.contracts.contingent import LevelSpecV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from tests.algorithms_q12110.test_q12110_public import (
    balances, commands, fills as financial_fills, template,
)
from tests.contracts.test_oma_minute_resolution import bundle
from tests.q12116.test_intrabar_literal_dual_touch import (
    COSTS,
    INDEX,
    OPENINGS,
    assert_round_trip,
    bracket,
    market_frame,
)
from tests.q12116.test_oma_bar1m_modeled_suffix import ZERO, TimedActor, suffix_market
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3, endpoint as bar1m_endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import protection_request


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("entry_bar", (1, 2), ids=("carried", "same-open"))
@pytest.mark.parametrize("path,winner,exit_price,fee", (
    ("OHLC", "take_profit", 110., .210),
    ("OLHC", "stop_loss", 90., .190),
))
def test_mac_p03_v4_single_exit_for_exact_dual_touch(runtime, entry_bar, path, winner, exit_price, fee):
    data = market_frame()
    data.loc[INDEX[2], ["open", "high", "low", "close"]] = [100., 112., 88., 100.]
    spec = replace(bracket(bar=entry_bar), stop_loss_price=90., take_profit_price=110.)
    endpoint = QuantBTEndpoint.native_event_bracket_orders(
        spec=spec, execution_contract=ChronologicalOHLCV1(OPENINGS, path),
        native_backend=runtime, report_level="audit", **COSTS,
    )
    result = endpoint.simulate(data=data)
    assert_round_trip(result, entry_bar=entry_bar, exit_price=exit_price, fees=fee)
    entry, exit_fill = result.fills
    assert entry.metadata["phase"] == "OPEN"
    assert (exit_fill.metadata["phase"], exit_fill.metadata["leg_role"]) == ("PATH", winner)
    loser = "stop-loss" if winner == "take_profit" else "take-profit"
    canceled = result.metadata["chronology_lifecycle_v1"].query("event_name == 'cancel'")
    assert canceled["order_id"].tolist() == [f"{spec.package_id}:{loser}"]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path,trigger,fill_price,terminal_nav", (
    ("OHLC", 110, 111, 20_011),
    ("OLHC", 90, 89, 19_989),
))
def test_mac_p03_bar1m_child_uses_first_tick_strictly_after_trigger(feedback, path, trigger, fill_price, terminal_nav):
    value = protection_request(stop_limit_distance=12)
    order_bundle = value.financial.order_bundle
    algorithms = order_bundle.algorithm_bundle
    task, = algorithms.tasks
    policy = replace(task.policy, stop=LevelSpecV1("distance_ticks", 10))
    task = replace(task, policy=policy, template=template(order_id=100, price_ticks=100, demand_count=1))
    order_bundle = replace(order_bundle, algorithm_bundle=replace(algorithms, tasks=(task,)))
    value = replace(value, financial=replace(value.financial, order_bundle=order_bundle))

    market = suffix_market(path, volume="2")
    bars = [source.to_dict() for source in market.execution_minutes.rows]
    bars[0]["payload"].update(open="100", high="112", low="88", close="100", volume="2")
    bars[1]["payload"].update(open="100", high="100", low="100", close="100", volume="0")
    market = replace(market, execution_minutes=bundle("mac-p03-dual-touch", (bars,), assets=ASSETS))
    result = bar1m_endpoint().simulate(
        financial_request=value, market_inputs=market, strategy=TimedActor(), feedback_policy=feedback,
    )
    entry_report, exit_report = financial_fills(result)
    assert [(row["side"], row["fill_price_ticks"], row["fill_delta_lots"], row["economic_at"],
             row["available_at"], row["received_at"]) for row in (entry_report, exit_report)] == [
        (1, 100, 1, C3, C3, C3 + 20), (-1, fill_price, 1, C3, C3, C3 + 20),
    ]
    audit = result.native.modeled_bar_path_fills_v1()
    assert audit["evidence_class"] == "modeled_path"
    entry, exit_fill = audit["rows"]
    assert (entry["bar_open_at"], entry["bar_close_at"], entry["segment"]) == (C2, C3, 0)
    # The child is born at its trigger. The equal-thirds priced path starts
    # its eligible suffix after that cursor, at the next modeled price tick.
    assert (exit_fill["path"], exit_fill["segment"], exit_fill["distance_ticks"]) == (path, 0, 11)
    protection = exit_fill["protection"]
    assert (protection["trigger_price_ticks"], protection["trigger_segment"],
            protection["trigger_distance_ticks"]) == (trigger, 0, 10)
    assert entry["report_id"] == entry_report["report_id"]
    assert exit_fill["report_id"] == exit_report["report_id"]
    assert protection["authorization_report_id"] == entry_report["report_id"]
    assert [(row["order_id"], row["side"]) for row in commands(result) if row["reduce_only"]] == [
        (exit_report["order_id"], -1),
    ]
    assert balances(result) == {(0, 0): (terminal_nav, *ZERO[1:]), (0, 1): ZERO}
    assert result.nav == terminal_nav
