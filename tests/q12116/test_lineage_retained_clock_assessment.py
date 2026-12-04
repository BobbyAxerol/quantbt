"""Explicit invalid-clock disposition never turns a bad source into PASS."""
from copy import deepcopy
from types import SimpleNamespace as NS

import pytest

from .test_lineage_public_controls import literal_lineage
from tools.q121_runtime.lineage167_public_inputs import JAN,FEB,HOUR
from tools.q121_runtime.lineage167_public_oracle import lineage,selected_replays
from tools.q121_runtime.lineage167_public_recovery import metadata_delta,CLOCK_BEFORE,CLOCK_AFTER,PUBLIC_SCOPE


def prefix():
    data,financial,packets,requests=literal_lineage("public-fixed")
    data["logical_tasks"]=data["logical_tasks"][:5]
    data["physical_accounts"]=data["physical_accounts"][:5]
    financial.records=financial.records[:5];packets=packets[:5]
    spans={t["financial_span_id"] for t in data["logical_tasks"]}
    requests={k:v for k,v in requests.items() if k in spans}
    data["source_spans"]=[s for s in data["source_spans"] if s["kind"]=="strategy_evaluation" or s["id"] in spans]
    data.update(physical_account_count=5,logical_task_count=5)
    source=next(s for s in data["source_spans"] if s["id"]==data["logical_tasks"][-1]["financial_span_id"])
    labels=dict(source["labels"]);labels.update(opening_at_ns=JAN,first_action_at_ns=JAN+HOUR)
    source["labels"]=list(labels.items())
    return data,financial,packets,requests,source


@pytest.mark.parametrize("change",[None,"extra_wrong_clock","wrong_old_clock","wrong_actual_request","source_rewritten"])
def test_explicit_retained_assessment_preserves_original_failure_and_all_bytes(change):
    data,financial,packets,requests,source=prefix()
    if change=="extra_wrong_clock":
        first=next(s for s in data["source_spans"] if s["kind"]=="financial_window")
        labels=dict(first["labels"]);labels["opening_at_ns"]+=HOUR;first["labels"]=list(labels.items())
    elif change in {"wrong_old_clock","source_rewritten"}:
        labels=dict(source["labels"]);labels["opening_at_ns"]=JAN+HOUR if change=="wrong_old_clock" else FEB
        source["labels"]=list(labels.items())
    elif change=="wrong_actual_request":requests[next(reversed(requests))]=next(iter(requests.values()))
    before=deepcopy(data);snapshot=NS(metadata=lambda:deepcopy(data))
    with pytest.raises(ValueError):lineage(snapshot,financial,kind="public-fixed",prefix=True,
        packets=packets,requests=requests)
    if change:
        with pytest.raises(ValueError):lineage(snapshot,financial,kind="public-fixed",prefix=True,
            retained_presentation_clock=True,packets=packets,requests=requests)
    else:
        result=lineage(snapshot,financial,kind="public-fixed",prefix=True,
            retained_presentation_clock=True,packets=packets,requests=requests)
        assert result["source_clock_qualified"] is False and len(result["clock_issues"])==1
        assert result["status"]!="PASS_EXACT_FIXED_LINEAGE_ROSTER"
    assert data==before


@pytest.mark.parametrize("change",[None,"financial_code","wrong_label","missing_fix"])
def test_complete_module_delta_allows_only_both_registered_metadata_repairs(change):
    attach='def attach_financial_wfo_result(result,wf_result,scorer):\n    metadata["actual_work_lineage"]=dict(scope="'+PUBLIC_SCOPE+'",**lineage.metadata())\n    return result\n'
    prefix='def execute_financial_window(config,window):\n    if current_capture() is not None:\n'
    block=lambda code:"".join("        "+line+"\n" for line in code.splitlines())
    before=attach+prefix+block(CLOCK_BEFORE)+'    return window\n'
    after=attach.replace('dict(scope="'+PUBLIC_SCOPE+'",**lineage.metadata())',
        '{**lineage.metadata(),"scope":"'+PUBLIC_SCOPE+'"}')+prefix+block(CLOCK_AFTER)+'    return window\n'
    if change=="financial_code":after=after.replace("return window","return config")
    elif change=="wrong_label":after=after.replace('first.opening_at_ns','last.opening_at_ns')
    elif change=="missing_fix":after=before
    if change:
        with pytest.raises(ValueError):metadata_delta(before,after,include_clock_fix=True)
    else:
        assert metadata_delta(before,after,include_clock_fix=True)["financial_execution_changed"] is False
        with pytest.raises(ValueError):metadata_delta(before,after)


def test_selected_replays_keep_parent_bad_clock_explicit():
    from .test_lineage_public_replays import fixture
    data,financial,packets,requests,parent=fixture()
    parent.update(status="FINANCIAL_PARENT_QUALIFIED_SOURCE_CLOCK_UNQUALIFIED",
        source_clock_qualified=False,original_source_bytes_rewritten=False)
    for task in data["logical_tasks"]:
        labels=dict(task["labels"]);labels["parent_source_clock_qualified"]=False
        task["labels"]=list(labels.items())
    checked=selected_replays(NS(metadata=lambda:deepcopy(data)),financial,packets,requests,parent)
    assert checked["source_clock_qualified"] is True and checked["parent_source_clock_qualified"] is False
    parent["original_source_bytes_rewritten"]=True
    with pytest.raises(ValueError):selected_replays(NS(metadata=lambda:deepcopy(data)),financial,packets,requests,parent)
