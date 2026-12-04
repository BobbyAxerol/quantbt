"""Exact-wheel fixed WFO lineage controls, saved before financial assertions."""
from dataclasses import fields,replace
import json
import os
from pathlib import Path
import sys
import traceback

from . import qualify as q


def pure(context):
    from .joint166_full_inputs import isolated_packages
    from .joint166_source_boundary import SourceExecutionBoundary,execution_name
    from .packet_a_source import NoNative,no_runtime_io,IO_DENIALS
    isolated_packages(context.root)
    allowed={"quantbt.optimization.work_capture","quantbt.optimization.financial_work_capture",
        "quantbt.optimization.native_work_snapshot","quantbt.optimization.work_lineage",
        "quantbt.optimization.work_telemetry"}
    class Boundary(SourceExecutionBoundary):
        def find_spec(self,fullname,path=None,target=None):
            return None if fullname in allowed else super().find_spec(fullname,path,target)
        def verify_loaded(self):
            for name,module in tuple(sys.modules.items()):
                if execution_name(name) and name not in allowed and getattr(module,"__file__",None):
                    raise ValueError("public lineage cold execution import: "+name)
    native,execution=NoNative(),Boundary()
    sys.meta_path[:0]=[native,execution]
    sys.addaudithook(no_runtime_io)
    try:
        from .packet_native.worker import pure as run
        return run(context)
    finally:
        execution.verify_loaded()
        q.save(context.lane/"commands/pure/boundary.json",dict(native=native.denied,
            execution=execution.denied,io=IO_DENIALS,financial_invocations=0))
        if native.denied or execution.denied or IO_DENIALS:
            raise ValueError("public lineage cold boundary violation")


def surface(context):
    from .native_work167_public_surface import identity
    denied=[]
    def no_finance(frame,event,arg):
        name=getattr(arg,"__name__","") if event=="c_call" else frame.f_code.co_name if event=="call" else ""
        if name in {"run_financial_account_v1","from_financial_request","run_financial_replay"}:
            denied.append(name)
            raise RuntimeError("public lineage surface cannot execute financial accounts")
    sys.setprofile(no_finance)
    try:
        native,core,candidate,proof=identity(context)
        from quantbt.contracts.compatibility import BoundaryHandshakeV1,require_native_boundary
        from quantbt.optimization.native_work_snapshot import NativeWorkSnapshotV1
        require_native_boundary(BoundaryHandshakeV1(required_capabilities=("financial_actual_work_v1",)),native)
        actual={n for n in dir(native.FinancialActualWorkCore) if not n.startswith("_")}
        if native.FINANCIAL_ACTUAL_WORK_SCHEMA_VERSION!=1 or actual!={f.name for f in fields(NativeWorkSnapshotV1)}:
            raise ValueError("exact native financial work class/schema required")
    finally:
        sys.setprofile(None)
    if denied:raise ValueError("public lineage zero-account surface boundary violated")
    proof.update(native_source_sha256=q.digest(context.native_pins),getter_fields=sorted(actual),
        descriptor=native.q121_boundary_descriptor(),python_financial_invocations=0,
        financial_boundary_denials=denied)
    q.save(context.lane/"commands/surface/surface.json",proof)
    return 0


def persist_capture(capture,out,original):
    from quantbt.optimization.work_capture import _safe_note
    available={}
    for name,method in (("source",capture.snapshot),("work",capture.financial_snapshot),
                        ("lineage",capture.lineage_snapshot)):
        try:
            snapshot=method()
            value=None if snapshot is None else snapshot.metadata()
            q.save(out/(name+".json"),value)
            if (out/(name+".json")).stat().st_size>256*1024:
                raise ValueError("financial lineage JSON cap exceeded; full bytes retained")
            available[name]=dict(status="SAVED",snapshot_available=value is not None)
        except BaseException as error:
            available[name]=dict(status="FAIL_RETAINED",error_type=type(error).__name__)
            if original is not None:_safe_note(original,"lineage snapshot custody: "+type(error).__name__)
    try:
        q.save(out/"capture_status.json",available)
    except BaseException as error:
        if original is None:raise
        _safe_note(original,"lineage capture-status custody: "+type(error).__name__)
    if original is None and any(row["status"]!="SAVED" for row in available.values()):
        raise ValueError("incomplete public lineage snapshot custody")


def execute(context,kind):
    from .native_work167_public_surface import identity
    from .lineage167_public_inputs import definitions,market
    from .lineage167_public_capture import retain_invocations
    from .lineage167_public_oracle import account,score,lineage,require,check_request
    from .limited165.packets import write_packet,read_packet
    from .wfo163_study_archive import StudyEvidenceArchive
    from .wfo163_study_reporting import retain,retain_account,account_parity,values
    from quantbt.optimization.work_capture import capture_actual_work
    from quantbt.optimization.work_lineage import task_scope
    from quantbt.optimization.financial_work_capture import NativeWorkBinding
    from quantbt.wfo_execution import execute_window
    native,core,candidate,origin=identity(context)
    out=context.lane/"cases"/kind
    out.mkdir(parents=True,exist_ok=False)
    maximum=7 if kind=="public-fixed" else 2
    q.save(out/"intent.json",dict(kind=kind,financial_attempt_slots=maximum,optimizer_proposals=0,
        source_seal_sha256=q.digest(context.lane/"seal.json"),origin=origin,pid=os.getpid(),
        scope="SYNTHETIC_TECHNICAL_FIXED_PARAMS_NOT_ALPHA_ECONOMICS"))
    binding=NativeWorkBinding(origin["extension"],origin["extension_sha256"],q.digest(context.native_pins),
        q.digest(context.lane/"commands/surface/receipt.json"))
    sealed=json.loads((context.lane/"seal.json").read_bytes())
    revision=sealed["python_producer_revision"]
    requests={};capture=None;error=None;custody=None;results=[]
    archive=StudyEvidenceArchive(out/"research",maximum_bytes=8*1024**2,codec="gzip")
    money=[]
    def publish(path,result):
        manifest=write_packet(path,result,binding=dict(kind=kind,wheel_sha256=candidate["wheel_sha256"],
            native_source_sha256=binding.native_source_sha256,**result.metadata),
            provenance=dict(kind="actual_native",fidelity="REGISTERED_SYNTHETIC_COUNTER_CONTROL_NOT_VENUE"),
            failure_custody=True)
        q.save(path.parent/(path.name+"-packet-reference.json"),
            dict(manifest_sha256=manifest["manifest_sha256"]))
        saved=read_packet(path,manifest_sha256=manifest["manifest_sha256"])
        require(saved.manifest["complete_output"] and not saved.result.capture_errors,
            "complete original success/partial packet custody")
        return dict(path=str(path.relative_to(context.root)),manifest=manifest,
            native=saved.result.native,**result.metadata)
    def retain_request(row,request):
        # Keep reconstructable request bytes before either validation or finance.
        retain(archive,f"request-{row['source_span_id']}",request)
        q.save(out/"attempts"/f"{row['invocation']:03d}-request-manifest.json",archive.manifest())
        check_request(request,kind="public-fixed" if kind=="selected-only" else kind,
            ordinal=row["invocation"]+(5 if kind=="selected-only" else 0))
    def validate(saved,request,row):
        checked=account(saved["native"],request)
        q.save(out/"accounts"/f"{row['invocation']:03d}-account-check.json",checked)
        money.append(checked)
    def no_optimizer(frame,event,arg):
        if event=="call" and frame.f_globals.get("__name__","").startswith("quantbt.") \
                and frame.f_code.co_name in {"optimize_params","_run_optuna"}:
            raise RuntimeError("public lineage control cannot open optimizer")
    sys.setprofile(no_optimizer)
    try:
        with retain_invocations(out,maximum=maximum,request_by_span=requests,publish=publish,
                retain_request=retain_request,validate=validate) as custody, \
                capture_actual_work(run_id="public-lineage-"+kind,producer_revision=revision,
                    native_work_binding=binding,lineage=True,maximum_records=1000) as capture:
            from .lineage167_public_inputs import endpoint
            namespace=definitions()
            endpoint=endpoint(namespace)
            frame=market();before=frame.copy(deep=True)
            retain(archive,"input-market",frame)
            if kind=="public-fixed":
                result=endpoint.backtest(data=frame,params={"scale":1})
                results.append(result)
                retain_account(archive,"public-deployment",result)
                wf=result.metadata["walk_forward"]
                artifact=wf["research_audit"]
                for name in artifact.table_names:
                    for chunk in artifact.chunks(name):archive.append(chunk)
                for name in ("params","fold_table","trial_table","candidate_table","best_trial"):
                    retain(archive,"public-"+name,wf[name])
                payload=result.metadata["walk_forward_result"].oos_output
                for retention in ("score","audit"):
                    labels=(("generation_contract","prebuilt_financial_window_no_strategy_dispatch_v1"),
                        ("policy","same_sealed_deployment"),("retention",retention))
                    with task_scope("selected_replay",labels=labels):
                        replay=execute_window(replace(endpoint.config.wfo_execution_config,
                            report_level=retention),frame,payload)
                    results.append(replay)
                    retain_account(archive,"selected-"+retention,replay)
            elif kind=="selected-only":
                from .lineage167_public_inputs import FEB,MAR,APR,HOUR
                from quantbt.financial_wfo import FinancialWfoWindowV1,stitch_financial_windows
                from quantbt.optimization.meta_selection.observer import market_signature
                parent=json.loads((context.lane/"prefix-recovery.json").read_bytes())
                parts=[]
                ticks=frame.index.as_unit("ns").asi8
                for opening,closing in ((FEB,MAR),(MAR,APR)):
                    index=frame.index[(ticks>opening)&(ticks<=closing)]
                    parts.append(FinancialWfoWindowV1(route="event_driven",index=index,
                        provider=endpoint.config.wfo_financial_provider,params={"scale":1},interval_ns=HOUR,
                        source_signature=market_signature(frame,index)))
                # Keep the original padded presentation index; only policy parts
                # authorize the economic window and actual request clocks.
                payload=stitch_financial_windows(parts,frame.index)
                for retention in ("score","audit"):
                    labels=tuple(sorted(dict(generation_contract="prebuilt_financial_window_no_strategy_dispatch_v1",
                        policy="same_sealed_deployment",retention=retention,parent_run_id=parent["run_id"],
                        parent_financial_span=parent["deployment_span"],parent_request=parent["deployment_request"],
                        parent_source_clock_qualified=parent["source_clock_qualified"]).items()))
                    with task_scope("selected_replay",labels=labels):
                        replay=execute_window(replace(endpoint.config.wfo_execution_config,
                            report_level=retention),frame,payload)
                    results.append(replay)
                    retain_account(archive,"selected-"+retention,replay)
            else:
                from quantbt.walkforward import WalkForwardEngine
                from quantbt.backends.financial_wfo_scorer import FinancialWfoEndpointScorerV1
                from .lineage167_public_inputs import alias_configuration
                config=alias_configuration(endpoint.config.walkforward_config)
                scorer=FinancialWfoEndpointScorerV1(config=endpoint.config,wf_config=config)
                engine=WalkForwardEngine(endpoint.config.strategy_class,config,scorer)
                folds=engine.build_folds(frame.index)
                record=engine.evaluate_params_is(frame,folds,{"scale":1},trial_id=0)
                retain(archive,"fixed-is-record",record)
            import pandas as pd
            pd.testing.assert_frame_equal(frame,before,check_exact=True)
    except BaseException as failure:
        error=failure
        try:
            q.save(out/"failure.json",dict(exception_type=type(failure).__module__+"."+type(failure).__qualname__,
                traceback=traceback.format_exception(failure)))
        except BaseException as auxiliary:
            from quantbt.optimization.work_capture import _safe_note
            _safe_note(failure,"lineage failure manifest custody: "+type(auxiliary).__name__)
        raise
    finally:
        sys.setprofile(None)
        try:q.save(out/"research-manifest.json",archive.manifest())
        except BaseException as auxiliary:
            if error is None:raise
            from quantbt.optimization.work_capture import _safe_note
            _safe_note(error,"lineage research manifest custody: "+type(auxiliary).__name__)
        if capture is not None:persist_capture(capture,out,error)
        else:q.save(out/"capture_status.json",dict(status="CAPTURE_NOT_OPENED"))
    financial=capture.financial_snapshot()
    frozen=capture.lineage_snapshot()
    stored=StudyEvidenceArchive.from_manifest(out/"research",manifest_path=out/"research-manifest.json",
        manifest_sha256=q.digest(out/"research-manifest.json"),maximum_bytes=8*1024**2,
        maximum_raw_bytes=8*1024**2,maximum_packed_bytes=8*1024**2,
        maximum_total_raw_bytes=16*1024**2)
    for key in stored.entries:stored.read(key)
    require(len(custody.attempted)==maximum and len(custody.saved)==maximum,"exact financial debit/output roster")
    require(len(money)==maximum,"each saved account qualified before the next dispatch")
    daily=[]
    if kind=="public-fixed":
        deployment=next(t for t in frozen.logical_tasks if t.role=="deployment")
        reference=requests[deployment.financial_span_id]
        daily=[score(result.score,reference) for result in results]
        account_parity(results[1],results[2])
    if kind=="selected-only":
        from .lineage167_public_oracle import selected_replays
        reference=requests[custody.saved[0]["source_span_id"]]
        daily=[score(result.score,reference) for result in results]
        account_parity(*results)
        checked=selected_replays(frozen,financial,custody.saved,requests,parent)
    else:checked=lineage(frozen,financial,kind=kind,packets=custody.saved,requests=requests)
    q.save(out/"result.json",dict(status="PASS_EXACT_PUBLIC_FINANCIAL_LINEAGE",kind=kind,
        lineage=checked,accounts=money,daily=daily,native_invocations=maximum,
        optimizer_proposals=0,original_requests=len(requests),
        source_sha256=q.digest(out/"source.json"),work_sha256=q.digest(out/"work.json"),
        lineage_sha256=q.digest(out/"lineage.json"),research_manifest_sha256=q.digest(out/"research-manifest.json")))
    return 0


def main(context,name):
    if name=="pure":return pure(context)
    if name=="cold-prefix":
        from .joint166_full_inputs import isolated_packages
        from .packet_a_source import NoNative,no_runtime_io
        isolated_packages(context.root)
        sys.meta_path.insert(0,NoNative())
        sys.addaudithook(no_runtime_io)
        from .lineage167_public_recovery import recover
        recover(context)
        return 0
    if name=="stage":
        from .dust164_candidate import stage
        stage(context.native_receipt,receipt_path=context.candidate,target=context.roots[2],
            wheel_directory=context.wheels,require_output_seal=True,python=context.python,
            scope="CURRENT_SOURCE_FINANCIAL_WFO_LINEAGE_NOT_INSTALLED_CORE_OR_RELEASE")
        return 0
    if name=="surface":return surface(context)
    if name.startswith("control-"):return execute(context,name.removeprefix("control-"))
    if name=="reconcile":
        rows=[json.loads((context.lane/"cases"/kind/"result.json").read_bytes())
            for kind in ("selected-only","exact-alias")]
        if any(row["status"]!="PASS_EXACT_PUBLIC_FINANCIAL_LINEAGE" for row in rows):
            raise ValueError("both exact public lineage controls required")
        parent=json.loads((context.lane/"prefix-recovery.json").read_bytes())
        q.save(context.lane/"reconciliation.json",dict(status="NINE_NATIVE_INVOCATIONS_RECONCILED_RETAINED_PARENT_CLOCK_UNQUALIFIED",
            native_invocations=5+sum(row["native_invocations"] for row in rows),
            logical_tasks=5+sum(row["lineage"]["logical_tasks"] for row in rows),
            strategy_evaluations=6+sum(row["lineage"]["strategy_evaluations"] for row in rows),
            primary_public_result="ORIGINAL_ATTACHMENT_FAIL_RETAINED_METADATA_COLD_FIX_QUALIFIED",
            fresh_full_public_return="REQUIRES_CURRENT_CARRY_STUDY",parent_run_id=parent["run_id"],
            retained_parent_source_clock_qualified=False,new_selected_replay_source_clock_qualified=True,
            optimizer_proposals=0))
        return 0
    raise ValueError("unregistered financial lineage public worker")
