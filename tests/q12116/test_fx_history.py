"""F1 finite manifest, duplicate and causal-clock controls, without HTTP."""
from copy import deepcopy
import json

import pytest

from tools.q121_runtime.fx166_history import PLAN, START, END, merge_samples, validate_plan


def test_exact_registered_manifest():
    plan = json.loads(PLAN.read_bytes())
    validate_plan(plan)
    assert (END - START) // 3600 == 17522
    assert sum(row["maximum_body_bytes"] for row in plan["objects"]) == 7995392


@pytest.mark.parametrize("mutation", ["source", "currency", "date", "granularity", "size", "gap", "accounts"])
def test_mutated_manifest_blocks(mutation):
    plan = deepcopy(json.loads(PLAN.read_bytes()))
    row = plan["objects"][0]
    if mutation in ("source", "currency", "date", "granularity"):
        a, b = {"source": ("api.exchange.coinbase.com", "evil.test"),
                "currency": ("USDT-USD", "USDT-USDC"), "date": ("2021-12-31", "2022-12-31"),
                "granularity": ("3600", "86400")}[mutation]
        row["url"] = row["url"].replace(a, b)
    elif mutation == "size":
        row["maximum_body_bytes"] *= 2
    elif mutation == "gap":
        plan["objects"].pop()
    else:
        plan["financial_accounts"] = 1
    with pytest.raises(ValueError):
        validate_plan(plan)


def raw(stamp, close=1):
    return json.dumps([[stamp, 0.9, 1.2, 1, close, 1]]).encode()


def test_identical_overlap_dedup_keeps_gaps_not_zero():
    merged = merge_samples([("a", raw(START)), ("b", raw(START))])
    assert len(merged["rates"]) == 1
    assert merged["identical_overlaps"] == 1
    assert len(merged["missing_bucket_start_seconds"]) == 17521
    row = merged["rates"][0]
    assert row["economic_at_ns"] == (START + 3600) * 10**9
    assert row["available_at_ns"] == row["economic_at_ns"] + 10**6


def test_conflicting_overlap_blocks():
    with pytest.raises(ValueError, match="conflicting"):
        merge_samples([("a", raw(START)), ("b", raw(START, 1.1))])


def test_outside_rows_do_not_backfill_or_expand_scope():
    merged = merge_samples([("a", raw(START - 3600)), ("b", raw(END))])
    assert merged["rates"] == []
    assert merged["raw_outside_scope_rows"] == 2
    assert len(merged["missing_bucket_start_seconds"]) == 17522
