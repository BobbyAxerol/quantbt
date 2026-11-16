"""Tiny aggregation oracles, no native or historical archive read."""
from copy import deepcopy

import pytest

from .carry167_activity_inventory import summarize


def origins():
    def item(key, count):
        return dict(evaluation_id=key, activity=count, params=dict(x=2), status="VALID", metric_contract_id="metric")
    return [dict(task_id="a", origin="2022-01-01", is_days=730, forward_days=31,
        verification="unverified", is_ignored="not inferred", **{
            "is":[item("is-1", 4), item("is-2", 0), item("is-3", None)],
            "forward":[item("is-1", 2)]})]


def test_counts_missing_zero_and_repeated_forward_appearances_separately():
    source = origins()
    result = summarize(source, expected_origins=1, expected_metric_id="metric")
    assert result["populations"]["is"] == dict(known=2, sum_appearances=4, active=1, zero=1, missing=1, appearances=3)
    assert result["populations"]["forward"]["sum_appearances"] == 2
    assert result["maximum_witnesses"]["is"]["maximum"] == 4
    assert result["maximum_witnesses"]["is"]["representative"]["evaluation_id"] == "is-1"
    assert result["matched_730D_all_origins"] and not result["all_pools_have_128_records"]
    assert source == origins()


def test_tied_maximum_has_explicit_support_and_deterministic_single_resource_example():
    source = origins()
    source[0]["is"][1]["activity"] = 4
    source[0]["is"].reverse()
    row = summarize(source, expected_origins=1, expected_metric_id="metric")["maximum_witnesses"]["is"]
    assert row["tie_count"] == 2 and row["representative"]["evaluation_id"] == "is-1"


@pytest.mark.parametrize("change", ["origin", "verified", "evaluation", "metric", "negative", "boolean", "horizon"])
def test_invalid_population_units_or_authority_cannot_be_reported_as_fills(change):
    source = deepcopy(origins())
    if change == "origin": source.append(deepcopy(source[0]))
    elif change == "verified": source[0]["verification"] = "reviewed_import"
    elif change == "evaluation": source[0]["is"].append(deepcopy(source[0]["is"][0]))
    elif change == "metric": source[0]["is"][0]["metric_contract_id"] = "other"
    elif change == "negative": source[0]["is"][0]["activity"] = -1
    elif change == "boolean": source[0]["is"][0]["activity"] = True
    else: source[0]["is_days"] = float("nan")
    with pytest.raises(ValueError):
        summarize(source, expected_origins=len(source), expected_metric_id="metric")
