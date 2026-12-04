"""Typed before-root/before-suffix witnesses, never a financial mutation."""
from dataclasses import dataclass,field
import hashlib
from .financial_execution_binding import _component,_request_identity,_sha,_integer
from .financial_outcome_pages import _encode,_decode
from .financial_reporting_context import prepare_financial_reporting_context
from .financial_stream_action import (ACTION_IMPORT_CONTEXT,ACTION_PLAN_CONTEXT,decode_stream_action_plan,validate_stream_action_plan)
from .outcome_source import OutcomeInvalid

SCHEMA="quantbt.financial.stream_before.v2"
MAX_BEFORE_BYTES=262_144

@dataclass(frozen=True,slots=True,kw_only=True)
class FinancialInputClockV2:
    operation_id:int
    source_id:int
    source_sequence:int
    def values(self):
        if type(self) is not FinancialInputClockV2:raise OutcomeInvalid("exact financial input clock V2 required")
        values=(self.operation_id,self.source_id,self.source_sequence)
        for value in values:_integer(value,"source clock",0,(1<<64)-1)
        return values

def _clocks(values):
    if type(values) is not tuple or any(type(v) is not FinancialInputClockV2 for v in values):
        raise OutcomeInvalid("immutable tuple of exact financial input clocks required")
    rows=tuple(v.values() for v in values)
    if len({v[0] for v in rows})!=len(rows):raise OutcomeInvalid("duplicate financial input source clock")
    return rows

@dataclass(frozen=True,slots=True,kw_only=True)
class FinancialStreamBeforeV2:
    wire_json:bytes
    identity:str=field(init=False)
    def __post_init__(self):
        self._fields();object.__setattr__(self,"identity",hashlib.sha256(self.wire_json).hexdigest())
    def _fields(self):
        if type(self) is not FinancialStreamBeforeV2 or type(self.wire_json) is not bytes or len(self.wire_json)>MAX_BEFORE_BYTES:
            raise OutcomeInvalid("exact bounded stream before witness required")
        data=_decode(self.wire_json)
        keys={"schema","role","generation","request_identity","transport_identity","opening_ns","closing_ns",
            "profile_revision","previous_before_sha256","previous_input_identity","execution_source","financial_clocks",
            "context_json","observation_requested"}
        if set(data)!=keys or data["schema"]!=SCHEMA:raise OutcomeInvalid("stream before schema mismatch")
        _integer(data["generation"],"generation",0,(1<<64)-1)
        _sha(data["request_identity"],"request")
        if data["transport_identity"] is not None:_sha(data["transport_identity"],"transport")
        _integer(data["opening_ns"],"opening");_integer(data["closing_ns"],"closing")
        _integer(data["profile_revision"],"profile",0,(1<<64)-1)
        if data["opening_ns"]>data["closing_ns"]:raise OutcomeInvalid("stream opening exceeds horizon")
        if data["execution_source"] not in ("native","recorded_reports") or type(data["observation_requested"]) is not bool:
            raise OutcomeInvalid("stream source or observation contract mismatch")
        if data["generation"]==0:
            if data["role"]!="BEFORE_ORIGINAL_EXECUTION" or data["previous_before_sha256"] is not None or data["previous_input_identity"] is not None or data["financial_clocks"]:
                raise OutcomeInvalid("root stream before witness mismatch")
        else:
            if data["role"]!="BEFORE_SUFFIX_ADMISSION":raise OutcomeInvalid("later request cannot claim before original execution")
            _sha(data["previous_before_sha256"],"parent witness");_sha(data["previous_input_identity"],"parent native input")
        if type(data["financial_clocks"]) is not list:raise OutcomeInvalid("stream financial clock roster required")
        ids=set()
        for row in data["financial_clocks"]:
            if type(row) is not list or len(row)!=3:raise OutcomeInvalid("stream clock tuple shape")
            for value in row:_integer(value,"clock",0,(1<<64)-1)
            if row[0] in ids:raise OutcomeInvalid("duplicate stream financial clock")
            ids.add(row[0])
        if type(data["context_json"]) is not str:raise OutcomeInvalid("retained reporting context required")
        context=_decode(data["context_json"].encode("ascii"))
        if context.get("valuation_asof_ns")!=data["closing_ns"]:raise OutcomeInvalid("reporting context horizon mismatch")
        if ACTION_PLAN_CONTEXT in context:
            if data["generation"] != 0:
                raise OutcomeInvalid("stream action membership must be declared before original execution")
            decode_stream_action_plan(context[ACTION_PLAN_CONTEXT])
        if ACTION_IMPORT_CONTEXT in context:
            from .financial_action_plan import FinancialActionPlanV6
            if data["generation"] != 0 or type(decode_stream_action_plan(context.get(ACTION_PLAN_CONTEXT))) is not FinancialActionPlanV6:
                raise OutcomeInvalid("before-root imported history requires the exact V6 action plan")
            _sha(context[ACTION_IMPORT_CONTEXT], "imported action history")
        return data
    def validate(self):
        self._fields();_sha(self.identity,"before witness")
        if hashlib.sha256(self.wire_json).hexdigest()!=self.identity:raise OutcomeInvalid("stream before witness changed")
    def context(self):
        data=self._fields();context=_decode(data["context_json"].encode("ascii"))
        for key in ("currency_units","instrument_units"):context[key]=tuple(tuple(row) for row in context[key])
        if "financial_transport_capabilities" in context:context["financial_transport_capabilities"]=tuple(context["financial_transport_capabilities"])
        return context,data["observation_requested"]
    def outcome_plan(self):
        context,_=self.context()
        return decode_stream_action_plan(context[ACTION_PLAN_CONTEXT]) if ACTION_PLAN_CONTEXT in context else None
    def action_import_identity(self):
        context,_=self.context()
        return context.get(ACTION_IMPORT_CONTEXT)
    def __reduce__(self):
        self.validate();return _restore_before,(self.wire_json,self.identity)

def _restore_before(wire,identity):
    value=FinancialStreamBeforeV2(wire_json=wire)
    if value.identity!=identity:raise OutcomeInvalid("transported stream witness mismatch")
    return value

def prepare_financial_stream_before(request,*,financial_clocks=(),expected_generation=None,previous=None,
                                    execution_source="native",outcome_plan=None,action_import_identity=None):
    component,transport=_component(request)
    if component is None:raise OutcomeInvalid("financial stream requires exact audited native request")
    clocks=_clocks(financial_clocks)
    if any(row[0] not in {op.operation_id for op in component.operations} for row in clocks):
        raise OutcomeInvalid("financial source clock is not a declared raw operation")
    if expected_generation is None:
        if previous is not None or clocks:raise OutcomeInvalid("root cannot carry an append predecessor or replacement clocks")
        generation=0;prior_before=prior_input=None;role="BEFORE_ORIGINAL_EXECUTION"
    else:
        _integer(expected_generation,"expected generation",0,(1<<64)-2)
        if type(previous) is not dict or type(previous.get("generation")) is not int or previous.get("generation")!=expected_generation:
            raise OutcomeInvalid("actual native predecessor admission required")
        generation=expected_generation+1;role="BEFORE_SUFFIX_ADMISSION"
        prior_before=previous.get("before_sha256");prior_input=previous.get("input_identity")
        _sha(prior_before,"predecessor before");_sha(prior_input,"predecessor input")
    context=prepare_financial_reporting_context(request)
    if action_import_identity is not None:
        _sha(action_import_identity, "imported action history")
        context[ACTION_IMPORT_CONTEXT]=action_import_identity
    if outcome_plan is not None:
        if expected_generation is not None:
            raise OutcomeInvalid("stream action membership must be declared before original execution")
        context[ACTION_PLAN_CONTEXT]=validate_stream_action_plan(outcome_plan,request,execution_source=execution_source,
            action_import_identity=action_import_identity)
    if component.order_bundle is not None:
        context.update(order_schema=component.order_bundle.schema_version,order_execution_source=execution_source)
    return FinancialStreamBeforeV2(wire_json=_encode(dict(schema=SCHEMA,role=role,generation=generation,
        request_identity=_request_identity(component),transport_identity=transport,opening_ns=component.audit_plan.opening_at,
        closing_ns=component.as_of,profile_revision=component.profile_revision,previous_before_sha256=prior_before,
        previous_input_identity=prior_input,execution_source=execution_source,financial_clocks=clocks,
        context_json=_encode(context).decode("ascii"),observation_requested=component.observation_plan is not None)))

def _native_before_data(before,request,clocks,expected_generation,parent_before,parent_input,execution_source):
    if type(before) is not FinancialStreamBeforeV2:raise OutcomeInvalid("native stream requires typed before-admission witness")
    before.validate();data=before._fields()
    source=data["execution_source"] if execution_source is None else execution_source
    previous=None if expected_generation is None else dict(generation=expected_generation,before_sha256=parent_before,input_identity=parent_input)
    rebuilt=prepare_financial_stream_before(request,financial_clocks=clocks,expected_generation=expected_generation,
        previous=previous,execution_source=source,outcome_plan=before.outcome_plan(),
        action_import_identity=before.action_import_identity())
    if rebuilt!=before:raise OutcomeInvalid("stream request/context changed before native admission")
    return before.wire_json.decode("ascii"),source,_clocks(clocks)
