"""Actual client revision-delay control, reusing the frozen economic recipe."""
from dataclasses import replace

import pytest

from quantbt.contracts import InformationViewV1
from tests.q12116.test_information_native_public import S, Policy, financial_request, information, execute


def plan():
    original = information("base")
    revisions = tuple(replace(row, known_ns=15*S, available_ns=16*S, received_ns=18*S)
                      if row.revision == 1 else row for row in original.revisions)
    delayed = InformationViewV1(original.keys, revisions, "explicit-synthetic-known-delay")
    return dict(name="known-delay", request=financial_request(), information=delayed,
        actor=Policy(use_information=True), expected_lots=3, expected_nav=19997.7, expected_fees="0.3")


def test_known_delay_input_and_revision_intervals_without_account():
    row = plan(); base = information("base"); delayed = row["information"]
    assert row["request"] == financial_request()
    assert delayed.keys == base.keys and len(delayed.revisions) == len(base.revisions)
    for before, after in zip(base.revisions, delayed.revisions, strict=True):
        if before.revision == 1:
            assert after == replace(before, known_ns=15*S, available_ns=16*S, received_ns=18*S)
        else:
            assert before == after
    for key in delayed.keys[2:]:
        assert base.as_of(key, actor="client", effective_at_ns=14*S, knowledge_at_ns=14*S).selected.revision == 1
        assert delayed.as_of(key, actor="client", effective_at_ns=14*S, knowledge_at_ns=14*S).selected.revision == 0
        assert delayed.as_of(key, actor="client", effective_at_ns=18*S, knowledge_at_ns=18*S).selected.revision == 1
    assert not row["actor"].entered and not row["actor"].added


def test_actual_native_known_revision_delay():
    row = plan(); result = execute(row); actor = row["actor"]
    assert result.nav == pytest.approx(19997.7, abs=1e-8)
    assert result.native.position_lots.tolist() == [3]
    assert result.native.order_execution.original_fill_count == 2
    assert [a["received_at"] for a in actor.actions] == [8*S, 14*S]
    middle = [r for r in actor.trace if 14*S <= r["received_at"] < 18*S]
    later = [r for r in actor.trace if r["received_at"] >= 18*S]
    assert middle and later
    assert all(s["selected"]["revision"] == 0 for r in middle for s in r["selections"][2:])
    assert all(s["selected"]["revision"] == 1 for r in later for s in r["selections"][2:])
