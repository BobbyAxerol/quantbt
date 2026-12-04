"""Finite actual-work formulas and current literal-schema extraction, no engine."""
from dataclasses import replace

import pytest

from tools.q121_runtime.controller_controls import pilot_roster
from tools.q121_runtime.controller_bound_counts import derive
from tools.q121_runtime.controller_bound_schema import schemas, schema_layouts
from tools.q121_runtime import controller_output_inventory as inventory
from tools.q121_runtime.limited165.combined_goldens import ORDER_SCHEMA
from tools.q121_runtime.limited165.wire_schema import measure


@pytest.mark.parametrize("case_id", [f"B{i:02d}" for i in range(1,12)])
def test_finite_source_work_and_capacity_completion_not_cap_as_count(case_id):
    request = pilot_roster()[case_id]
    bounds, proof = derive(case_id, request)
    assert bounds.children <= 5 and bounds.reports == 2 * bounds.children
    assert bounds.dispatches == bounds.input_nodes + bounds.generated_nodes < 64
    assert bounds.operations <= 18 and bounds.account_reports <= 3
    assert bounds.carry_trace == len(request.financial.carry_bundle.events)
    assert proof["input_capacity_is_not_used_as_output_count"]
    assert not proof["execution_completed"] and not proof["financial_outcome_predicted"]
    assert proof["counts"]["dispatches"] < request.financial.carry_bundle.maximum_events


def test_prefix_equalities_and_identity_rejection():
    rows = pilot_roster()
    assert derive("B10", rows["B10"])[0] == derive("B11", rows["B11"])[0]
    changed = replace(rows["B01"], financial=replace(rows["B01"].financial, retention="score"))
    with pytest.raises(ValueError, match="exact registered"):
        derive("B01", changed)


def test_source_mutation_invalidates_all_fanout_terms(monkeypatch):
    real = inventory.digest
    monkeypatch.setattr(inventory,"digest",lambda p: "0"*64 if str(p).endswith("scheduling.rs") else real(p))
    with pytest.raises(ValueError,match="invalidation"):
        derive("B01",pilot_roster()["B01"])


def test_schema_parser_recovers_every_actual_fixed_column_and_enum():
    arrays, enums = schemas()
    assert arrays == [(name,dtype,width,list(columns)) for name,dtype,width,columns in ORDER_SCHEMA]
    assert enums[0][0] == "report_kind" and enums[-1][0] == "fee_basis"
    assert len(enums[0][1]) == 11
    for node in schema_layouts():
        assert measure(node) is not None


def test_schema_source_mutation_rejects_before_parsing(monkeypatch):
    real = inventory.digest
    monkeypatch.setattr(inventory,"digest",lambda p: "0"*64 if str(p).endswith("codes.rs") else real(p))
    with pytest.raises(ValueError,match="invalidation"):
        schemas()
