"""No-account negative admission checks for the exact directly approved roster."""
import pytest

from tools.q121_runtime import carry167_dedup_approved as operation


def plan():
    return dict(groups=[dict(paths=[str(i)]) for i in range(428)] + [dict(paths=["x"] * 2183)],
        roots=[str(operation.ROOT / n) for n in operation.base.TARGETS],
        potential_allocated_savings_bytes=3024433152)


def test_exact_roster_binding():
    value = plan()
    assert operation.qualified_plan(value, operation.PLAN_SHA) is value


@pytest.mark.parametrize("change", ("hash", "groups", "paths", "bytes", "roots"))
def test_reject_unapproved_roster(change):
    value, sha = plan(), operation.PLAN_SHA
    if change == "hash": sha = "0" * 64
    elif change == "groups": value["groups"].pop()
    elif change == "paths": value["groups"][0]["paths"].append("other")
    elif change == "bytes": value["potential_allocated_savings_bytes"] += 1
    else: value["roots"].reverse()
    with pytest.raises(ValueError, match="exact owner-approved429group plan required"):
        operation.qualified_plan(value, sha)
