"""Disjoint source-dispatch and original financial-account counter evidence.

This cold reducer never prepares, executes or authenticates a producer. Its
coverage is record reconciliation, not a financial, clock or full-study proof.
"""
from dataclasses import asdict,dataclass,field
import json

from .financial_work_capture import FinancialCaptureSnapshot
from .work_lineage import LineageSnapshot,LogicalTask,PhysicalAccount,SCHEMA as LINEAGE_SCHEMA
from .work_capture import CapturedSpan,_labels
from .source_work_reconciliation import claim_physical_execution_attempt,validate_reuse_identity
from .work_telemetry import (CounterEvidence,DEFINITIONS,ROLES,SOURCES,
                             _reduce_counter_evidence,_sha,_text)

SCHEMA="quantbt.actual_work.financial_ledger.v1"
KINDS=frozenset({"strategy_dispatch","financial_account","financial_preflight","financial_unresolved"})


def _need(value,reason):
    if not value:raise ValueError("financial work ledger: "+reason)


@dataclass(frozen=True,slots=True)
class FinancialWorkUnitV1:
    """One physical work unit; no invented prepared identity for dispatches."""
    unit_id:str
    kind:str
    source_span_id:int|None
    role:str|None
    task_ids:tuple[int,...]
    request_contract:str|None
    bridge_invocation:int|None
    terminal:bool
    capture_complete:bool
    outcome:str
    counters:tuple[CounterEvidence,...]
    reasons:tuple[str,...]=()

    def __post_init__(self):
        _text(self.unit_id,"unit_id")
        _need(type(self.kind) is str and self.kind in KINDS,"known work-unit kind")
        _need(self.role is None or type(self.role) is str and self.role in ROLES,"explicit role or unbound")
        _need(self.source_span_id is None or type(self.source_span_id) is int and self.source_span_id>0,
            "positive source span identity")
        _need(type(self.task_ids) is tuple and len(set(self.task_ids))==len(self.task_ids)
            and all(type(i) is int and i>0 for i in self.task_ids),"immutable task consumers")
        if self.request_contract is not None:_sha(self.request_contract,"request_contract")
        _need(self.bridge_invocation is None or type(self.bridge_invocation) is int and self.bridge_invocation>0,
            "positive actual bridge identity")
        _need(type(self.terminal) is bool and type(self.capture_complete) is bool,"explicit completeness")
        _need(type(self.outcome) is str and self.outcome in {"COMPLETE","FAILED","CANCELLED","PARTIAL"},
            "known work outcome")
        _need(self.terminal or self.outcome=="PARTIAL","nonterminal work is partial")
        _need(self.outcome!="PARTIAL" or not self.capture_complete,"partial work cannot certify complete capture")
        _need(type(self.reasons) is tuple and all(type(s) is str and s for s in self.reasons),"immutable reasons")
        _need(type(self.counters) is tuple and len(self.counters)==len(DEFINITIONS)
            and all(type(c) is CounterEvidence for c in self.counters)
            and {c.name for c in self.counters}==set(DEFINITIONS),"six typed immutable counter observations")
        if self.kind=="strategy_dispatch":
            _need(self.request_contract is None and self.bridge_invocation is None,
                "strategy observation is not a prepared financial request")
        if self.kind=="financial_account":
            _need(self.request_contract is not None and self.bridge_invocation is not None,
                "financial account needs its actual request and bridge")


@dataclass(frozen=True,slots=True)
class FinancialWorkLedgerV1:
    """Detached ledger plus full logical dispositions and source provenance."""
    lineage:LineageSnapshot
    financial:FinancialCaptureSnapshot|None
    units:tuple[FinancialWorkUnitV1,...]=field(init=False)
    reasons:tuple[str,...]=field(init=False)

    def __post_init__(self):
        units,reasons=_reconcile_snapshots(self.lineage,self.financial)
        _need(len({u.unit_id for u in units})==len(units),"disjoint unique work-unit IDs")
        object.__setattr__(self,"units",units)
        object.__setattr__(self,"reasons",reasons)

    def metadata(self):
        records={u.unit_id:u.counters for u in self.units}
        incomplete=frozenset(u.unit_id for u in self.units if not u.terminal or not u.capture_complete)
        counters=_reduce_counter_evidence(enabled=True,expected_ids=tuple(records),
            records=records,incomplete_ids=incomplete)
        # Unit evidence remains available when a global lineage gap blocks totals.
        if self.reasons:
            counters={name:{**value,"status":"UNAVAILABLE","value":None,
                "qualification_reasons":list(self.reasons)} for name,value in counters.items()}
        financial=self.financial
        actual=() if financial is None else financial.records
        result=dict(schema=SCHEMA,scope="DISJOINT_SOURCE_UNITS_NOT_ACCOUNT_OR_TRIAL_COUNTS",enabled=True,
            run_id=self.lineage.run_id,producer_revision=self.lineage.producer_revision,
            coverage_complete=not self.reasons and not incomplete,
            counters_available=not self.reasons and all(c["status"]!="UNAVAILABLE" for c in counters.values()),
            full_study_qualified=False,producer_attestation="REQUIRES_SEPARATE_SOURCE_AND_ARTIFACT_QUALIFICATION",
            source_clock_qualification="NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION",
            reasons=list(self.reasons),counters=counters,work_units=[asdict(u) for u in self.units],
            generation_ownership="ONE_SOURCE_DISPATCH_UNIT_FIRST_TASK_ROLE_ALL_CONSUMERS_RETAINED",
            generation_dispatches=sum(u.kind=="strategy_dispatch" for u in self.units),
            financial_bridge_records=len(actual),native_dispatch_attempts=sum(dict(r.calls)["batch"]+
                dict(r.calls)["construct"] for r in actual),
            native_invocations=sum(dict(r.calls)["batch"]+dict(r.calls)["construct"]>0 for r in actual),
            preaccount_attempts=sum(u.kind=="financial_preflight" for u in self.units),
            logical_tasks=[asdict(t) for t in self.lineage.logical_tasks],
            source_spans=[asdict(s) for s in self.lineage.source_spans],
            physical_accounts=[asdict(p) for p in self.lineage.physical_accounts],
            native_binding=None if financial is None else asdict(financial.binding),
            financial_records=[] if financial is None else financial.metadata()["records"],
            capture_closed=self.lineage.capture_closed,historical_timing_gates_changed=False)
        return json.loads(json.dumps(result,allow_nan=False))


def _counter(name,revision,value=None,*,status="MEASURED",reason=""):
    source=SOURCES[name] if status=="MEASURED" else (
        "missing_producer" if status=="UNAVAILABLE" else "execution_contract.not_applicable")
    return CounterEvidence(name,status,value,source,revision,reason)


def _na(name,revision,reason):
    return _counter(name,revision,status="NOT_APPLICABLE",reason=reason)


def _missing(name,revision,reason):
    return _counter(name,revision,status="UNAVAILABLE",reason=reason)


def _account_counters(row,python_revision,native_revision):
    work=row.native_work
    result=[]
    for name in DEFINITIONS:
        revision=native_revision if name in {"fills","commands","scored_bars"} else python_revision
        if name=="strategy_evaluations":
            value=_na(name,revision,"OWNED_BY_DISJOINT_STRATEGY_DISPATCH_UNITS")
        elif name=="callbacks":value=_counter(name,revision,row.user_callbacks)
        elif name=="native_boundary_calls":value=_counter(name,revision,row.execution_crossings)
        elif work is None:value=_missing(name,revision,"NATIVE_WORK_SNAPSHOT_MISSING")
        elif name=="fills":
            value=(_missing(name,revision,"NATIVE_COMMITTED_FILL_COUNT_UNAVAILABLE")
                if work.original_nonzero_fills is None else _counter(name,revision,work.original_nonzero_fills))
        elif name=="commands":
            value=(_counter(name,revision,work.submitted_commands) if work.command_status=="MEASURED" else
                _counter(name,revision,status=work.command_status,reason="NATIVE_ORDER_CONTRACT_"+work.command_status))
        else:
            value=_counter(name,revision,status=work.scored_bars_status,reason=work.scored_bars_reason)
        result.append(value)
    return tuple(result)


def _validate_snapshots(lineage,financial):
    _need(type(lineage) is LineageSnapshot,"typed lineage snapshot")
    _need(financial is None or type(financial) is FinancialCaptureSnapshot,"typed financial snapshot")
    _sha(lineage.producer_revision,"producer_revision")
    _text(lineage.run_id,"run_id")
    _need(lineage.schema==LINEAGE_SCHEMA,"supported lineage schema")
    _need(type(lineage.logical_tasks) is tuple and type(lineage.source_spans) is tuple
        and type(lineage.physical_accounts) is tuple and type(lineage.reasons) is tuple,
        "immutable source collections")
    _need(all(type(t) is LogicalTask for t in lineage.logical_tasks)
        and all(type(s) is CapturedSpan for s in lineage.source_spans)
        and all(type(p) is PhysicalAccount for p in lineage.physical_accounts),"typed source children")
    _need(type(lineage.capture_closed) is bool and all(type(r) is str and r for r in lineage.reasons),
        "explicit closed state and source reasons")
    if financial is not None:
        _need((lineage.run_id,lineage.producer_revision)==(financial.run_id,financial.producer_revision),
            "source and financial identities must match")
    for task in lineage.logical_tasks:
        _need(type(task.id) is int and task.id>0,"positive task identity")
        _need(type(task.labels) is tuple and type(task.generation_ids) is tuple
            and type(task.bridge_invocations) is tuple,"immutable logical task fields")
        _labels(task.labels)
        _need(all(type(i) is int and i>0 for i in (*task.generation_ids,*task.bridge_invocations))
            and len(set(task.generation_ids))==len(task.generation_ids)
            and len(set(task.bridge_invocations))==len(task.bridge_invocations),"unique positive source/bridge links")
        for name in ("role","exception_type","execution_key","execution_attempt_id",
                     "reused_from_execution_attempt_id","window_exception_type","interruption_type"):
            value=getattr(task,name)
            if value is not None:_text(value,"task "+name)
        for name in ("source_task_id","financial_span_id"):
            value=getattr(task,name)
            _need(value is None or type(value) is int and value>0,"positive optional task source")
        if task.request_contract is not None:_sha(task.request_contract,"task request_contract")
        _need(type(task.generations_bound) is bool and type(task.account_entered) is bool,"explicit task state")
        for name in ("window_outcome","account_outcome"):
            value=getattr(task,name)
            _need(value is None or type(value) is str and value in {"COMPLETE","FAILED","CANCELLED","PARTIAL"},
                "typed nested task outcome")
        _need(type(task.outcome) is str and task.outcome in {"NOT_STARTED","PARTIAL","COMPLETE","FAILED","CANCELLED","REUSED"}
            and type(task.disposition) is str,"typed logical disposition")
    for account in lineage.physical_accounts:
        _need(type(account.invocation) is int and account.invocation>0 and type(account.capture_complete) is bool,
            "typed physical account identity/state")
        _sha(account.request_contract,"physical request_contract")
        for name in ("source_span_id","task_id"):
            value=getattr(account,name)
            _need(value is None or type(value) is int and value>0,"positive optional physical source")
        for name in ("exception_type","capture_error_type","cleanup_error_type"):
            value=getattr(account,name)
            if value is not None:_text(value,"physical "+name)
        _need(type(account.outcome) is str and account.outcome in {"COMPLETE","FAILED","CANCELLED","PARTIAL"},
            "typed physical outcome")


def _reconcile_snapshots(lineage,financial):
    _validate_snapshots(lineage,financial)
    sources={s.id:s for s in lineage.source_spans}
    tasks={t.id:t for t in lineage.logical_tasks}
    _need(len(sources)==len(lineage.source_spans) and len(tasks)==len(lineage.logical_tasks),"unique source/task IDs")
    _need(tuple(sources)==tuple(range(1,len(sources)+1)),"complete ordered source allocator census")
    _need(tuple(tasks)==tuple(range(1,len(tasks)+1)),"ordered allocated task IDs")
    reasons=set(lineage.reasons)
    if not lineage.capture_closed:reasons.add("capture_open")
    if financial is None:reasons.add("financial_binding_missing")
    elif financial.identity_status!="VERIFIED_CLOSED":reasons.add("financial_capture_incomplete")
    consumers={};claims={};units=[];attempts=set()
    for task in lineage.logical_tasks:
        if task.role not in ROLES:reasons.add(f"unbound_role:{task.id}")
        if task.outcome in {"NOT_STARTED","PARTIAL"}:reasons.add(f"task_{task.outcome.lower()}:{task.id}")
        if task.window_outcome=="PARTIAL":reasons.add(f"financial_scope_partial:{task.id}")
        for generation in task.generation_ids:
            consumers.setdefault(generation,[]).append(task.id)
            if generation not in sources or sources[generation].kind!="strategy_evaluation":
                reasons.add(f"generation_source_missing:{task.id}")
        if task.generation_ids and not task.generations_bound:reasons.add(f"generation_binding_missing:{task.id}")
        if task.disposition=="PHYSICAL":
            prebuilt=(task.role=="selected_replay" and dict(task.labels).get("generation_contract")
                =="prebuilt_financial_window_no_strategy_dispatch_v1")
            if not task.generation_ids and not prebuilt:reasons.add(f"generation_link_missing:{task.id}")
            if (task.source_task_id is not None or task.reused_from_execution_attempt_id is not None
                    or task.outcome=="REUSED"):
                reasons.add(f"physical_task_disposition_mismatch:{task.id}")
            claim_physical_execution_attempt(task,attempts)
            if task.financial_span_id is not None:
                if task.financial_span_id in claims:reasons.add(f"duplicate_source_claim:{task.financial_span_id}")
                claims[task.financial_span_id]=task
            else:reasons.add(f"financial_span_missing:{task.id}")
        elif task.disposition in {"ALIAS","CACHE_HIT"}:
            origin=tasks.get(task.source_task_id)
            if (origin is None or origin.id>=task.id or origin.disposition!="PHYSICAL" or origin.outcome!="COMPLETE"
                    or task.outcome!="REUSED"
                    or task.disposition=="CACHE_HIT" and (task.execution_key is None or task.execution_key!=origin.execution_key
                        or origin.execution_attempt_id is None
                        or task.reused_from_execution_attempt_id!=origin.execution_attempt_id)):
                reasons.add(f"unresolved_{task.disposition.lower()}:{task.id}")
            if (task.financial_span_id is not None or task.window_outcome is not None
                    or task.window_exception_type is not None or task.account_entered
                    or task.account_outcome is not None or task.bridge_invocations):
                reasons.add(f"reused_task_fresh_account_claim:{task.id}")
            validate_reuse_identity(task,origin)
        else:reasons.add(f"unknown_task_disposition:{task.id}")
    for source in lineage.source_spans:
        if source.outcome=="PARTIAL":reasons.add(f"source_partial:{source.id}")
        if source.kind!="strategy_evaluation":continue
        ids=tuple(consumers.get(source.id,()))
        role=None if not ids else tasks[ids[0]].role
        if role not in ROLES:
            role=None;reasons.add(f"generation_role_unbound:{source.id}")
        counters=tuple(_counter(name,lineage.producer_revision,1) if name=="strategy_evaluations" else
            _na(name,lineage.producer_revision,"OWNED_BY_FINANCIAL_ACCOUNT_NOT_STRATEGY_DISPATCH") for name in DEFINITIONS)
        complete=source.outcome!="PARTIAL"
        units.append(FinancialWorkUnitV1(f"{lineage.run_id}/generation/{source.id}","strategy_dispatch",source.id,
            role,ids,None,None,complete,complete,source.outcome,counters,
            () if source.exception_type is None else (source.exception_type,)))
    rows=() if financial is None else financial.records
    by_span={};owners=set();physical={p.invocation:p for p in lineage.physical_accounts}
    if len(physical)!=len(lineage.physical_accounts):reasons.add("duplicate_physical_account_ids")
    for row in rows:
        by_span.setdefault(row.source_span_id,[]).append(row)
        task=claims.get(row.source_span_id);source=sources.get(row.source_span_id)
        role=None if task is None or task.role not in ROLES else task.role
        record=physical.get(row.invocation)
        if task is None or source is None or source.kind!="financial_window":
            reasons.add(f"unmatched_bridge:{row.invocation}")
        elif task.request_contract!=row.request_contract or source.request_contract!=row.request_contract:
            reasons.add(f"bridge_request_mismatch:{row.invocation}")
        elif not task.account_entered or task.account_outcome!=row.outcome or task.window_outcome is None:
            reasons.add(f"task_account_status_mismatch:{task.id}")
        if (record is None or record.source_span_id!=row.source_span_id or record.request_contract!=row.request_contract
                or record.task_id!=(None if task is None else task.id) or record.outcome!=row.outcome
                or record.capture_complete!=row.capture_complete
                or (record.exception_type,record.capture_error_type,record.cleanup_error_type)
                !=(row.exception_type,row.capture_error_type,row.cleanup_error_type)):
            reasons.add(f"physical_account_join_mismatch:{row.invocation}")
        if row.native_work is not None:
            calls=dict(row.calls)
            if (calls["batch"],calls["construct"])!=((1,0) if row.route=="static" else (0,1)):
                reasons.add(f"native_dispatch_population_mismatch:{row.invocation}")
            # Generation is the account's commit cursor, not a new account.
            owner=row.native_work.account_owner
            if owner in owners:reasons.add(f"overlapping_native_owner:{row.invocation}")
            owners.add(owner)
        complete=row.capture_complete and row.outcome!="PARTIAL"
        notes=tuple(v for v in (row.exception_type,row.capture_error_type,row.cleanup_error_type) if v is not None)
        units.append(FinancialWorkUnitV1(f"{lineage.run_id}/account/{row.invocation}","financial_account",
            row.source_span_id,role,() if task is None else (task.id,),row.request_contract,row.invocation,
            row.outcome!="PARTIAL",complete,row.outcome,
            _account_counters(row,lineage.producer_revision,financial.binding.native_source_sha256),notes))
    if set(physical)!={r.invocation for r in rows}:reasons.add("physical_account_population_mismatch")
    for span,task in claims.items():
        source=sources.get(span);accounts=by_span.get(span,())
        if source is not None and source.kind=="financial_window":
            if source.request_contract!=task.request_contract:reasons.add(f"request_mismatch:{task.id}")
            if source.outcome!=task.window_outcome:reasons.add(f"financial_scope_status_mismatch:{task.id}")
            if accounts and source.phase=="prepare":reasons.add(f"bridge_before_execution_phase:{task.id}")
        if len(accounts)>1:reasons.add(f"duplicate_bridge:{task.id}")
        if accounts:
            if tuple(r.invocation for r in accounts)!=task.bridge_invocations:
                reasons.add(f"task_bridge_link_mismatch:{task.id}")
            continue
        if task.account_entered or task.bridge_invocations or task.account_outcome is not None:
            reasons.add(f"task_account_status_mismatch:{task.id}")
        if source is not None and source.kind=="financial_window":
            preflight=source.phase=="prepare" and source.outcome in {"FAILED","CANCELLED"}
            if not preflight:reasons.add(f"bridge_missing:{task.id}")
            counters=tuple(_na(name,lineage.producer_revision,"NO_ACCOUNT_DISPATCH_BEFORE_PREPARATION_FAILED")
                if preflight else _missing(name,lineage.producer_revision,"EXPECTED_ACCOUNT_CAPTURE_MISSING") for name in DEFINITIONS)
            complete=preflight and financial is not None and financial.identity_status=="VERIFIED_CLOSED"
            units.append(FinancialWorkUnitV1(f"{lineage.run_id}/preaccount/{task.id}",
                "financial_preflight" if preflight else "financial_unresolved",span,
                task.role if task.role in ROLES else None,(task.id,),
                source.request_contract,None,source.outcome!="PARTIAL",complete,source.outcome,counters,
                () if source.exception_type is None else (source.exception_type,)))
        else:reasons.add(f"financial_span_missing:{task.id}")
    for unit in units:
        if not unit.terminal or not unit.capture_complete:reasons.add(f"work_capture_incomplete:{unit.unit_id}")
    for source in lineage.source_spans:
        if source.kind=="financial_window" and source.id not in claims:
            reasons.add(f"unclaimed_financial_span:{source.id}")
    if not units:reasons.add("source_work_units_missing")
    return tuple(units),tuple(sorted(reasons))


def build_financial_work_ledger(lineage,financial,*,metric=None,controller=None,scoring_unit=None,controller_origins=()):
    """Reconcile immutable captures; never inspect native owners or execute work."""
    if type(controller_origins) is not tuple:
        raise TypeError("immutable financial controller origins required")
    if scoring_unit is not None or controller_origins:
        from .financial_controller_units import validate_scoring_unit
        validate_scoring_unit(scoring_unit)
        if scoring_unit is None or controller is None:
            raise ValueError("controller origins require explicit execution unit and controller capture")
    result=FinancialWorkLedgerV1(lineage,financial)
    if metric is not None:
        from .financial_metric_work import FinancialMetricWorkLedgerV2

        result=FinancialMetricWorkLedgerV2(result,metric)
    if controller is not None:
        from .financial_controller_ledger import FinancialControllerWorkLedgerV3

        result=FinancialControllerWorkLedgerV3(result,controller)
    if scoring_unit is not None:
        from .financial_controller_units import FinancialControllerExecutionLedgerV4
        result=FinancialControllerExecutionLedgerV4(result,controller_origins)
    return result
