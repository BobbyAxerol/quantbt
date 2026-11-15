"""Cross-run replay joins on literal cold packets, without financial execution."""
from copy import deepcopy
from types import SimpleNamespace as NS

import pytest

from .test_lineage_public_controls import literal_lineage
from tools.q121_runtime.lineage167_public_oracle import selected_replays


def fixture():
    data,financial,packets,requests=literal_lineage("public-fixed")
    parent=dict(status="PASS_RETAINED_FIVE_ACCOUNT_PREFIX",run_id="saved-parent",
        deployment_span=data["logical_tasks"][4]["financial_span_id"],
        deployment_request=data["logical_tasks"][4]["request_contract"])
    data["logical_tasks"]=data["logical_tasks"][5:]
    data["physical_accounts"]=data["physical_accounts"][5:]
    financial.records=financial.records[5:];packets=packets[5:]
    spans={t["financial_span_id"] for t in data["logical_tasks"]}
    requests={k:v for k,v in requests.items() if k in spans}
    data["source_spans"]=[s for s in data["source_spans"] if s["id"] in spans]
    data.update(physical_account_count=2,logical_task_count=2,strategy_evaluations=0)
    for ordinal,(task,row,packet,physical) in enumerate(zip(data["logical_tasks"],financial.records,
            packets,data["physical_accounts"],strict=True),1):
        labels=dict(task["labels"])
        labels.update(parent_run_id=parent["run_id"],parent_financial_span=parent["deployment_span"],
            parent_request=parent["deployment_request"])
        task.update(id=ordinal,labels=list(labels.items()),bridge_invocations=[ordinal])
        row.invocation=ordinal;packet["invocation"]=ordinal
        packet["manifest"]["binding"].update(invocation=ordinal,kind="selected-only")
        physical.update(invocation=ordinal,task_id=ordinal)
    return data,financial,packets,requests,parent


@pytest.mark.parametrize("change",[None,"parent_run","parent_request","parent_span","generation",
    "packet","duplicate_path","request","source_clock","bridge","physical","incomplete","counts"])
def test_selected_replay_rejects_wrong_parent_source_and_physical_joins(change):
    data,financial,packets,requests,parent=fixture()
    if change in {"parent_run","parent_request","parent_span"}:
        key={"parent_run":"parent_run_id","parent_request":"parent_request","parent_span":"parent_financial_span"}[change]
        labels=dict(data["logical_tasks"][0]["labels"]);labels[key]="wrong"
        data["logical_tasks"][0]["labels"]=list(labels.items())
    elif change=="generation":data["logical_tasks"][0]["generation_ids"]=[999]
    elif change=="packet":packets[0]["manifest"]["binding"]["invocation"]=99
    elif change=="duplicate_path":packets[1]["path"]=packets[0]["path"]
    elif change=="request":requests[next(iter(requests))]=next(reversed(requests.values()))
    elif change=="source_clock":
        labels=dict(data["source_spans"][0]["labels"]);labels["opening_at_ns"]+=1
        data["source_spans"][0]["labels"]=list(labels.items())
    elif change=="bridge":financial.records[0].source_span_id=999
    elif change=="physical":data["physical_accounts"][0]["task_id"]=999
    elif change=="incomplete":data["capture_closed"]=False
    elif change=="counts":packets[0]["native"].balance_counts[0]+=1
    snapshot=NS(metadata=lambda:deepcopy(data))
    if change:
        with pytest.raises(ValueError):selected_replays(snapshot,financial,packets,requests,parent)
    else:assert selected_replays(snapshot,financial,packets,requests,parent)["physical_accounts"]==2
