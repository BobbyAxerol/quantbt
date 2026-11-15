"""Exact transport DTO controls; no imports of Matplotlib or financial code."""
import pytest

from tools.q121_runtime.visual166_worker import canonical_plan

FIGURES = []


def test_tuple_page_tiles_match_exact_saved_json_without_dropping_fields():
    source = dict(jobs=[dict(id="joint", pages=1, width=720, tiles=[[("equity", 2, 0)]])],
                  identity="exact", unavailable=["R/Q"], financial_invocations=0)
    result = canonical_plan(source)
    assert result == dict(jobs=[dict(id="joint", pages=1, width=720, tiles=[[["equity", 2, 0]]])],
                          identity="exact", unavailable=["R/Q"], financial_invocations=0)
    assert isinstance(source["jobs"][0]["tiles"][0][0], tuple)


def test_changed_job_values_are_not_normalized_into_identity():
    original = dict(id="joint", view_digest="one", tiles=[[("equity", 2, 0)]])
    changed = dict(id="joint", view_digest="two", tiles=[[("equity", 2, 0)]])
    assert canonical_plan(original) != canonical_plan(changed)


def test_nonfinite_plan_does_not_become_silent_json_metadata():
    with pytest.raises(ValueError):
        canonical_plan(dict(pages=float("nan")))
