"""Compare two declared cash-spot BAR paths from the same admitted facts."""

from hashlib import sha256
import json

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES
from tests.q12116.test_oma_bar1m_close_stream import facts
from tests.q12116.test_oma_bar1m_suffix_protection import (
    ProtectionFeedbackActor, cor12_market, cor12_request, endpoint, fill_prices,
)

EXPECTED = {
    "OHLC": ([(1, 95, 10), (-1, 106, 4), (-1, 91, 6)], 20_020),
    "OLHC": ([(1, 95, 10), (-1, 91, 10)], 19_960),
}


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_paired_cash_spot_paths_retain_independent_native_ledgers(tmp_path, feedback):
    request = cor12_request()
    outcomes, arms = {}, {}
    for path, (expected_fills, nav) in EXPECTED.items():
        actor = ProtectionFeedbackActor()
        market = cor12_market(path, volume="21")
        outcome = endpoint().simulate(financial_request=request, market_inputs=market,
                                     strategy=actor, feedback_policy=feedback)
        assert fill_prices(outcome) == expected_fills
        assert outcome.nav == nav
        snapshot = facts(outcome)
        snapshot["balances"] = sorted(snapshot["balances"].items())
        arms[path] = {
            "outcome": snapshot,
            "fills": fill_prices(outcome),
            "fees": outcome.financial_audit_page("account.fees", 0)["rows"],
            "path_trace": outcome.native.modeled_bar_path_fills_v1(),
            "client_prefix": actor.prefix,
            "client_fill_views": actor.fill_views,
        }
        outcomes[path] = outcome

    left, right = arms["OHLC"], arms["OLHC"]
    assert left["client_prefix"] == right["client_prefix"]
    left_projection, right_projection = (row["outcome"]["projection"] for row in (left, right))
    assert left_projection["execution_minute_source"] == right_projection["execution_minute_source"]
    assert (left_projection["intraminute_path"], right_projection["intraminute_path"]) == ("OHLC", "OLHC")
    projection_keys = {"intraminute_path"}
    assert {k: v for k, v in left_projection.items() if k not in projection_keys} == {
        k: v for k, v in right_projection.items() if k not in projection_keys}
    assert left["outcome"]["plan"]["plan_fingerprint"] != right["outcome"]["plan"]["plan_fingerprint"]
    assert all(sum(row["count"] for row in arm["fees"]) == 0 for arm in arms.values())

    fill_delta = next(index for index, (row_a, row_b) in enumerate(zip(left["fills"], right["fills"]))
                      if row_a != row_b)
    assert fill_delta == 1
    lower, upper = sorted(outcome.nav for outcome in outcomes.values())
    assert upper-lower == 60 and (lower-20_000, upper-20_000) == (-40, 20)
    receipt = {
        "schema": "quantbt.oma.modeled_bar_path_scenarios.v2",
        "evidence": "declared_synthetic_paths",
        "pnl_bounds_established": False,
        "feedback": feedback,
        "scenario_ids": list(arms),
        "first_fill_divergence_index": fill_delta,
        "initial_quote": 20_000,
        "terminal_nav_range_in_tested_paths": [lower, upper],
        "quote_pnl_range_in_tested_paths": [lower-20_000, upper-20_000],
        "arm_sha256": {
            path: sha256(json.dumps(arm, sort_keys=True, allow_nan=False).encode()).hexdigest()
            for path, arm in arms.items()
        },
        "arms": arms,
    }
    (tmp_path / "modeled-bar-path-scenarios.json").write_text(
        json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
