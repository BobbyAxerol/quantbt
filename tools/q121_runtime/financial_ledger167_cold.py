"""Reduce already retained immutable source/bridge snapshots; no execution."""
import json

from . import qualify as q

CASES=(
    ("retained-primary",".maturin/q121-16-7/attempt-001/financial-lineage-public-02/cases/public-fixed",6,5),
    ("selected",".maturin/q121-16-7/attempt-001/financial-lineage-completion-01/cases/selected-only",0,2),
    ("is-alias",".maturin/q121-16-7/attempt-001/financial-lineage-completion-01/cases/exact-alias",2,2),
)


def run(context):
    from .lineage167_public_recovery import typed_snapshots
    from quantbt.optimization.financial_work_ledger import build_financial_work_ledger
    from quantbt.optimization.work_telemetry import _reduce_counter_evidence
    results=[];units={};expected=[]
    for name,path,generations,accounts in CASES:
        folder=context.root/path
        raw_source=json.loads((folder/"lineage.json").read_bytes())
        raw_financial=json.loads((folder/"work.json").read_bytes())
        source,financial=typed_snapshots(raw_source,raw_financial)
        ledger=build_financial_work_ledger(source,financial)
        data=ledger.metadata()
        if not data["coverage_complete"] or not data["counters_available"]:
            raise ValueError("retained counter reconciliation incomplete: "+name+repr(data["reasons"]))
        if data["generation_dispatches"]!=generations or data["native_invocations"]!=accounts:
            raise ValueError("independent saved-case dispatch census mismatch")
        for key,value in (("callbacks",0),("fills",0),("commands",0),("native_boundary_calls",accounts)):
            if data["counters"][key]["status"]!="MEASURED" or data["counters"][key]["value"]!=value:
                raise ValueError("independent saved native counter mismatch: "+key)
        strategy=data["counters"]["strategy_evaluations"]
        if (strategy["status"],strategy["value"])!=(("MEASURED",generations) if generations else ("NOT_APPLICABLE",None)):
            raise ValueError("strategy ownership is not a copied account count")
        if (data["counters"]["scored_bars"]["status"],data["counters"]["scored_bars"]["value"])!=("NOT_APPLICABLE",None):
            raise ValueError("event-only native contract is not a guessed bar count")
        for unit in ledger.units:
            if unit.unit_id in units:raise ValueError("cross-run work unit collision")
            units[unit.unit_id]=unit.counters;expected.append(unit.unit_id)
        target=context.lane/(name+"-ledger.json")
        q.save(target,data)
        if target.stat().st_size>256*1024:
            raise ValueError("full financial ledger JSON retained above cap")
        results.append(dict(case=name,generations=generations,native_invocations=accounts,
            logical_tasks=len(source.logical_tasks),ledger_sha256=q.digest(target),
            lineage_sha256=q.digest(folder/"lineage.json"),work_sha256=q.digest(folder/"work.json"),
            source_clock_qualified=False if name=="retained-primary" else True,
            source_clock_basis="EXISTING_EXTERNAL_CLOCK_ORACLE_NOT_COUNTER_REDUCER"))
    counters=_reduce_counter_evidence(enabled=True,expected_ids=tuple(expected),records=units,
        incomplete_ids=frozenset())
    for key,value in (("strategy_evaluations",8),("callbacks",0),("fills",0),("commands",0),("native_boundary_calls",9)):
        if counters[key]["status"]!="MEASURED" or counters[key]["value"]!=value:
            raise ValueError("independent whole saved population mismatch: "+key)
    result=dict(status="PASS_RETAINED_FINANCIAL_COUNTER_POPULATION_NOT_CLOCK_OR_FULL_STUDY",
        cases=results,counters=counters,work_units=len(units),logical_tasks=11,
        native_invocations=9,generation_dispatches=8,new_financial_invocations=0,
        original_parent_source_clock_qualified=False,full_study_qualified=False,
        producer_qualification="PRIOR_EXACT_NATIVE_AND_SOURCE_RECEIPTS_RETAINED_NO_NEW_ATTESTATION")
    q.save(context.lane/"cold-reduction.json",result)
    return result
