"""Cold recovery of five saved physical accounts, never an account executor."""
import ast
from dataclasses import fields,is_dataclass
import hashlib
import json

from . import qualify as q

PRIOR=".maturin/q121-16-7/attempt-001/financial-lineage-public-02"
RUNTIME="src/quantbt/backends/financial_wfo_runtime.py"
PUBLIC_SCOPE="THROUGH_PUBLIC_DEPLOYMENT_NOT_EXTERNAL_REPLAYS"
CLOCK_BEFORE='''period = window.period
labels = (("closing_at_ns", period.closing_at_ns), ("continuous_deployment", bool(window.parts)),
          ("first_action_at_ns", period.first_action_at_ns),
          ("opening_at_ns", period.opening_at_ns), ("retention", config.report_level),
          ("route", window.route), ("source_signature", window.source_signature))
'''
CLOCK_AFTER='''first = (window.parts[0] if window.parts else window).period
last = (window.parts[-1] if window.parts else window).period
labels = (("closing_at_ns", last.closing_at_ns), ("continuous_deployment", bool(window.parts)),
          ("first_action_at_ns", first.first_action_at_ns),
          ("opening_at_ns", first.opening_at_ns), ("retention", config.report_level),
          ("route", window.route), ("source_signature", window.source_signature))
'''


def need(value,reason):
    if not value:raise ValueError("cold WFO recovery: "+reason)


def values_method(root):
    from collections.abc import Mapping
    from enum import Enum
    import numpy as np
    import pandas as pd
    path=root/"tools/q121_runtime/wfo163_study_reporting.py"
    tree=ast.parse(path.read_bytes())
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="values"]
    need(len(nodes)==1,"one exact pinned pure values method")
    namespace=dict(pd=pd,np=np,Enum=Enum,Mapping=Mapping,fields=fields,is_dataclass=is_dataclass)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),"exec"),namespace)
    return namespace["values"]


def metadata_delta(before,after,*,include_clock_fix=False):
    """Authenticate registered metadata/label edits across the complete module."""
    old,new=ast.parse(before),ast.parse(after)
    functions=[n for n in old.body if isinstance(n,ast.FunctionDef) and n.name=="attach_financial_wfo_result"]
    need(len(functions)==1,"one attachment function")
    targets=[n for n in ast.walk(functions[0]) if isinstance(n,ast.Assign)
        and len(n.targets)==1 and isinstance(n.targets[0],ast.Subscript)
        and isinstance(n.targets[0].value,ast.Name) and n.targets[0].value.id=="metadata"
        and isinstance(n.targets[0].slice,ast.Constant) and n.targets[0].slice.value=="actual_work_lineage"]
    need(len(targets)==1,"one lineage mapping assignment")
    expected=ast.parse('dict(scope="'+PUBLIC_SCOPE+'", **lineage.metadata())').body[0].value
    need(ast.dump(targets[0].value)==ast.dump(expected),"original exact duplicate-scope expression")
    targets[0].value=ast.parse('{**lineage.metadata(), "scope":"'+PUBLIC_SCOPE+'"}').body[0].value
    need(type(include_clock_fix) is bool,"explicit clock delta contract")
    if include_clock_fix:
        execution=[n for n in old.body if isinstance(n,ast.FunctionDef) and n.name=="execute_financial_window"]
        need(len(execution)==1,"one financial window owner")
        condition=ast.dump(ast.parse("current_capture() is not None").body[0].value)
        blocks=[n for n in execution[0].body if isinstance(n,ast.If) and ast.dump(n.test)==condition]
        need(len(blocks)==1 and not blocks[0].orelse,"one original opt-in label block")
        need([ast.dump(n) for n in blocks[0].body]==[ast.dump(n) for n in ast.parse(CLOCK_BEFORE).body],
            "exact original presentation-index label block")
        blocks[0].body=ast.parse(CLOCK_AFTER).body
    need(ast.dump(old)==ast.dump(new),"only metadata mapping may change; full module AST")
    return dict(status="PASS_EXACT_METADATA_AND_CLOCK_LABEL_AST_DELTA" if include_clock_fix
        else "PASS_EXACT_METADATA_ONLY_AST_DELTA",financial_execution_changed=False)


def typed_snapshots(lineage,financial):
    from quantbt.optimization.work_capture import CapturedSpan
    from quantbt.optimization.work_lineage import LineageSnapshot,LogicalTask,PhysicalAccount
    from quantbt.optimization.financial_work_capture import (FinancialCaptureSnapshot,
        FinancialBridgeRecord,NativeWorkBinding)
    from quantbt.optimization.native_work_snapshot import NativeWorkSnapshotV1
    def restore(cls,row,derived=(),**changes):
        names={f.name for f in fields(cls)}
        need(set(row)==names|set(derived),"exact "+cls.__name__+" field roster")
        return cls(**{k:changes.get(k,row[k]) for k in names})
    tasks=tuple(restore(LogicalTask,t,labels=tuple(map(tuple,t["labels"])),
        generation_ids=tuple(t["generation_ids"]),bridge_invocations=tuple(t["bridge_invocations"]))
        for t in lineage["logical_tasks"])
    spans=tuple(restore(CapturedSpan,s,derived=("task_ids",) if s["kind"]=="strategy_evaluation" else (),
        labels=tuple(map(tuple,s["labels"]))) for s in lineage["source_spans"])
    physical=tuple(restore(PhysicalAccount,p) for p in lineage["physical_accounts"])
    base={f.name:lineage[f.name] for f in fields(LineageSnapshot)}
    base.update(logical_tasks=tasks,source_spans=spans,physical_accounts=physical,reasons=tuple(lineage["reasons"]))
    source=LineageSnapshot(**base)
    rows=tuple(restore(FinancialBridgeRecord,row,derived=("execution_crossings","capture_complete"),
        calls=tuple(map(tuple,row["calls"])),native_work=None if row["native_work"] is None
            else restore(NativeWorkSnapshotV1,row["native_work"])) for row in financial["records"])
    bridge=restore(FinancialCaptureSnapshot,financial,records=rows,
        binding=restore(NativeWorkBinding,financial["binding"]))
    need(source.metadata()==lineage,"complete source metadata roundtrip")
    need(json.loads(json.dumps(bridge.metadata()))==financial,"complete financial metadata roundtrip")
    return source,bridge


def recover(context):
    from .limited165.packets import read_packet
    from .lineage167_public_inputs import admitted_request
    from .lineage167_public_oracle import lineage as qualify_lineage,account
    from .wfo163_study_archive import StudyEvidenceArchive
    from quantbt.core.research_audit import ColumnarResearchTableV1
    old=context.root/PRIOR;case=old/"cases/public-fixed"
    values=values_method(context.root)
    seal=json.loads((old/"seal.json").read_bytes())
    receipt=json.loads((old/"commands/control-public-fixed/receipt.json").read_bytes())
    failure=json.loads((case/"failure.json").read_bytes())
    need(receipt["status"]=="FAIL_RETAINED" and receipt["source_unchanged"] is True
        and receipt["exit_code"]==1 and receipt["observed_financial_bridge_invocations"]==5
        and receipt["observed_financial_bridge_dispatch_attempts"]==5
        and receipt["log_sha256"]==q.digest(old/"commands/control-public-fixed/command.log")
        and failure["exception_type"]=="builtins.TypeError"
        and "dict() got multiple values for keyword argument 'scope'" in "".join(failure["traceback"]),
        "retained original terminal attachment failure and five physical invocations")
    for name in ("source","work","lineage"):
        status=json.loads((case/"capture_status.json").read_bytes())[name]
        need(status==dict(status="SAVED",snapshot_available=True),"complete original "+name+" custody")
    preimage=json.loads((old/"pre-metadata-source.json").read_bytes())[RUNTIME]
    need(hashlib.sha256(preimage["source"].encode()).hexdigest()==preimage["sha256"]==seal["pins"][RUNTIME],
        "authenticated original failing source bytes")
    delta=metadata_delta(preimage["source"],(context.root/RUNTIME).read_text(),include_clock_fix=True)
    for name,sha in json.loads(context.native_pins.read_bytes()).items():
        need(q.digest(context.root/name)==sha,"unchanged native source: "+name)
    data=json.loads((case/"lineage.json").read_bytes())
    work=json.loads((case/"work.json").read_bytes())
    source,bridge=typed_snapshots(data,work)
    need(source.producer_revision==seal["python_producer_revision"],"original source revision unchanged")
    archive=StudyEvidenceArchive.from_manifest(case/"research",manifest_path=case/"research-manifest.json",
        manifest_sha256=q.digest(case/"research-manifest.json"),maximum_bytes=8*1024**2,
        maximum_raw_bytes=8*1024**2,maximum_packed_bytes=8*1024**2,maximum_total_raw_bytes=16*1024**2)
    for key in archive.entries:archive.read(key)
    requests={};packets=[];money=[]
    for ordinal,task in enumerate(source.logical_tasks,1):
        request=admitted_request("public-fixed",ordinal);span=task.financial_span_id
        key=f"request-{span}"
        expected=ColumnarResearchTableV1.from_records(table_name="study_evidence",chunk_id=key,
            records=[dict(label=key,payload=values(request))])
        need(archive.read(key).logical_digest==expected.logical_digest,"exact full archived request, not hash alone")
        requests[span]=request
        path=case/"accounts"/f"{ordinal:03d}"
        reference=json.loads(path.with_name(path.name+"-packet-reference.json").read_bytes())
        saved=read_packet(path,manifest_sha256=reference["manifest_sha256"])
        need(saved.manifest["complete_output"] and not saved.result.capture_errors,"complete original native packet")
        packets.append(dict(path=str(path.relative_to(context.root)),manifest=saved.manifest,
            native=saved.result.native,**saved.result.metadata))
        money.append(account(saved.result.native,request))
        need(json.loads(path.with_name(path.name+"-account-check.json").read_bytes())==money[-1],
            "original per-account gate matches cold remeasurement")
    checked=qualify_lineage(source,bridge,kind="public-fixed",packets=packets,requests=requests,prefix=True,
        retained_presentation_clock=True)
    deployment=source.logical_tasks[-1]
    result=dict(status="FINANCIAL_PARENT_QUALIFIED_SOURCE_CLOCK_UNQUALIFIED",run_id=source.run_id,
        deployment_span=deployment.financial_span_id,deployment_request=deployment.request_contract,
        lineage=checked,accounts=money,source_delta=delta,source_revision=source.producer_revision,
        original_public_result="FAIL_RETAINED_POST_FINANCE_ATTACHMENT",financial_invocations_new=0,
        source_clock_qualified=False,original_source_bytes_rewritten=False,
        old_seal_sha256=q.digest(old/"seal.json"),lineage_sha256=q.digest(case/"lineage.json"),
        work_sha256=q.digest(case/"work.json"),manifest_sha256=q.digest(case/"research-manifest.json"),
        maximum_native_packet_bytes=max(sum(p["manifest"]["payloads"][k]["raw_bytes"]
            for k in p["manifest"]["payloads"]) for p in packets))
    q.save(context.lane/"prefix-recovery.json",result)
    return result
