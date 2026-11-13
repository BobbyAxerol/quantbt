from copy import deepcopy

import pytest

from tools.q121_runtime.packet_public.frontiers import check, select, ledger_prefix
from tools.q121_runtime.packet_public.ownership import check_prefix
from tools.q121_runtime.packet_public.synthetic import frontier


@pytest.mark.parametrize("case", ("G01", "G02", "G03"))
def test_independent_authored_literal_boundaries(case):
    row = frontier(case)
    out = check(case, row)
    assert out["pending_stop_lots"] == (2 if case == "G03" else 10)
    assert out["allocatable_lots"] == (0 if case == "G03" else 6)
    fills = [(1, 1, 10, 100)] + ([(3, -1, 2, 110), (5, -1, 3, 94)] if case == "G03" else [])
    assert ledger_prefix(row, fills=fills) == ({0: 1502, 1: 5} if case == "G03" else {0: 1000, 1: 10})


@pytest.mark.parametrize("case", ("G01", "G02", "G03"))
@pytest.mark.parametrize("field,value", (("actor", "client"), ("at", 100),
    ("phase", "client_report_applied"), ("report_id", None), ("event_id", 0),
    ("committed_operation_id", None), ("clocks", [4, 5, 9]), ("schema_version", 2)))
def test_clock_actor_phase_and_nullable_identity_follow_actual_emitter(case, field, value):
    row = frontier(case)
    setattr(row, field, value)
    if case == "G03" and field == "report_id":
        assert check(case, row)["status"] == "PASS_LITERAL_FRONTIER"
        return
    with pytest.raises(ValueError, match="Packet A frontier"):
        check(case, row)


@pytest.mark.parametrize("case", ("G01", "G02", "G03"))
@pytest.mark.parametrize("field", ("balances", "known_balances", "orders", "order_requests", "policies"))
def test_missing_full_obligation_domain_fails(case, field):
    row = frontier(case)
    setattr(row, field, [])
    with pytest.raises((ValueError, KeyError)):
        check(case, row)


@pytest.mark.parametrize("case", ("G01", "G02", "G03"))
def test_wrong_pending_definition_is_not_allowed(case):
    row = frontier(case)
    row.policies[0][5][3] = 6
    with pytest.raises(ValueError, match="pending vs allocatable"):
        check(case, row)


def test_exact_frontier_selection_rejects_ambiguous_and_timestamp_only_substitution():
    row = frontier("G01")
    assert select([row], at=5, phase=row.phase, report_id=300, event_id=700) is row
    with pytest.raises(ValueError, match="unique"):
        select([row, deepcopy(row)], at=5, phase=row.phase)
    with pytest.raises(ValueError, match="unique"):
        select([row], at=5, phase=row.phase, report_id=301)


def test_prefix_check_keeps_all_fields_and_catches_earlier_mutation():
    row = frontier("G01")
    suffix = frontier("G02")
    suffix.at = 20
    assert check_prefix([row], [deepcopy(row), suffix], cutoff=5)["frontiers"] == 1
    changed = deepcopy(row)
    changed.known_balances[0][2][0] += 1
    with pytest.raises(ValueError, match="future suffix"):
        check_prefix([row], [changed], cutoff=5)
