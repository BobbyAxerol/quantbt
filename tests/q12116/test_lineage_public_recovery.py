"""Pure restoration and narrow metadata-delta guards; no saved-account execution."""
from copy import deepcopy
import json
from types import SimpleNamespace as NS
from pathlib import Path

import pytest

from .test_lineage_public_controls import literal_lineage
from tools.q121_runtime.lineage167_public_oracle import lineage
from tools.q121_runtime.lineage167_public_recovery import metadata_delta,PUBLIC_SCOPE


@pytest.mark.parametrize("change",[None,"wrong_scope","other_statement","other_function","old_expression"])
def test_metadata_delta_authenticates_complete_module_not_only_target_function(change):
    before='def other():\n    return 1\ndef attach_financial_wfo_result(result,wf_result,scorer):\n    metadata["actual_work_lineage"]=dict(scope="'+PUBLIC_SCOPE+'",**lineage.metadata())\n    return result\n'
    after=before.replace('dict(scope="'+PUBLIC_SCOPE+'",**lineage.metadata())',
        '{**lineage.metadata(),"scope":"'+PUBLIC_SCOPE+'"}')
    if change=="wrong_scope":after=after.replace(PUBLIC_SCOPE,"WRONG")
    elif change=="other_statement":after=after.replace("return result","return scorer")
    elif change=="other_function":after=after.replace("return 1","return 2")
    elif change=="old_expression":before=before.replace("dict(scope=","dict(unregistered=")
    if change:
        with pytest.raises(ValueError):metadata_delta(before,after)
    else:assert metadata_delta(before,after)["financial_execution_changed"] is False


@pytest.mark.parametrize("change",[None,"missing_generation","wrong_parent","extra_account"])
def test_closed_five_account_prefix_is_not_full_seven_account_claim(change):
    data,financial,packets,requests=literal_lineage("public-fixed")
    data["logical_tasks"]=data["logical_tasks"][:5]
    data["physical_accounts"]=data["physical_accounts"][:5]
    financial.records=financial.records[:5];packets=packets[:5]
    spans={t["financial_span_id"] for t in data["logical_tasks"]}
    requests={k:v for k,v in requests.items() if k in spans}
    data["source_spans"]=[s for s in data["source_spans"] if s["kind"]=="strategy_evaluation" or s["id"] in spans]
    data.update(physical_account_count=5,logical_task_count=5)
    if change=="missing_generation":data["source_spans"].pop(0)
    elif change=="wrong_parent":data["logical_tasks"][-1]["generation_ids"]=[]
    elif change=="extra_account":data["physical_accounts"].append(data["physical_accounts"][-1])
    snapshot=NS(metadata=lambda:deepcopy(data))
    if change:
        with pytest.raises(ValueError):lineage(snapshot,financial,kind="public-fixed",prefix=True,
            packets=packets,requests=requests)
    else:
        assert lineage(snapshot,financial,kind="public-fixed",prefix=True,packets=packets,requests=requests)["physical_accounts"]==5
        with pytest.raises(ValueError):lineage(snapshot,financial,kind="public-fixed",packets=packets,requests=requests)


def test_empty_real_snapshot_restoration_rejects_unknown_derived_fields():
    from tools.q121_runtime.lineage167_public_recovery import typed_snapshots
    from quantbt.optimization.work_capture import capture_actual_work
    from quantbt.optimization.financial_work_capture import FinancialCaptureSnapshot,NativeWorkBinding
    with capture_actual_work(run_id="literal-restore",producer_revision="a"*64,lineage=True) as capture:
        pass
    source=capture.lineage_snapshot().metadata()
    bridge=FinancialCaptureSnapshot("literal-restore","a"*64,
        NativeWorkBinding("/tmp/literal-extension.so","b"*64,"c"*64,"d"*64),(),"VERIFIED_CLOSED",None)
    financial=json.loads(json.dumps(bridge.metadata()))
    restored,_=typed_snapshots(source,financial)
    assert restored.metadata()==source
    financial["unregistered"]=True
    with pytest.raises(ValueError,match="field roster"):typed_snapshots(source,financial)


def test_pinned_values_method_does_not_eager_import_reporting_facade():
    from tools.q121_runtime.lineage167_public_recovery import values_method
    from tools.q121_runtime.lineage167_public_inputs import admitted_request
    convert=values_method(Path(__file__).resolve().parents[2])
    request=admitted_request("public-fixed",1)
    value=convert(request)
    assert value["opening_balances"]==((0,0,(20000,0,0,0,0,0,0)),)
    assert value["observation_plan"]["opening_at"]==request.observation_plan.opening_at
    assert len(value["operations"])==31
