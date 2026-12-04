"""Actual native admission chains; later requests retain their suffix role."""
from dataclasses import dataclass,field
import hashlib
from .financial_stream_before import FinancialInputClockV2,FinancialStreamBeforeV2,prepare_financial_stream_before,_native_before_data
from .financial_execution_binding import FinancialRequestBindingV1,_sha,_integer,_read_native
from .financial_outcome_pages import _encode,_decode,_metadata
from .outcome_source import OutcomeInvalid,OutcomeUnavailable

METADATA_KEY="financial_execution_binding_v2"
STATUS="BOUND_ACTUAL_EXECUTION_NOT_OUTCOME_POPULATION"

def _stream_native(native):
    reader=getattr(native,"financial_stream_metadata_v2",None)
    if not callable(reader):raise OutcomeUnavailable("native owner lacks actual V2 stream provenance")
    value=reader()
    if value is None:raise OutcomeUnavailable("native output was not executed by a V2 stream owner")
    return _decode(_encode(value))

def _stream_fields(wire):
    data=_decode(wire)
    keys={"schema","root_identity","execution_source","finalized","admissions","account_owner","account_generation","frontier","chunk_complete"}
    if set(data)!=keys or data["schema"]!="quantbt.financial_input_stream.v2":raise OutcomeInvalid("native stream provenance schema mismatch")
    _sha(data["root_identity"],"native root")
    for key in ("account_owner","account_generation"):_integer(data[key],key,1 if key=="account_owner" else 0,(1<<64)-1)
    if type(data["finalized"]) is not bool or type(data["chunk_complete"]) is not bool:raise OutcomeInvalid("native stream completion flags required")
    rows=data["admissions"]
    if type(rows) is not list or not 1<=len(rows)<=4096:raise OutcomeInvalid("native admission roster bound")
    previous=None;latest=None
    row_keys={"before_json","before_sha256","generation","input_identity","horizon","sealed_through","financial_events","carry_events","duplicate_inputs"}
    for index,row in enumerate(rows):
        if type(row) is not dict or set(row)!=row_keys or type(row["before_json"]) is not str:raise OutcomeInvalid("native admission row schema")
        _integer(row["generation"],"native generation",0,(1<<64)-1)
        if row["generation"]!=index:raise OutcomeInvalid("native admission generation gap")
        _sha(row["before_sha256"],"native before witness");_sha(row["input_identity"],"native input")
        _integer(row["horizon"],"native horizon")
        if row["sealed_through"] is not None:
            _integer(row["sealed_through"],"inclusive native input seal")
            if row["sealed_through"]>row["horizon"]:raise OutcomeInvalid("native input seal exceeds horizon")
        for key in ("financial_events","carry_events","duplicate_inputs"):
            if index==0:
                if row[key] is not None:raise OutcomeInvalid("root admission counts were not observed as append counts")
            else:_integer(row[key],key,0,(1<<64)-1)
        latest=FinancialStreamBeforeV2(wire_json=row["before_json"].encode("ascii"));before=latest._fields()
        if latest.identity!=row["before_sha256"] or before["generation"]!=index or before["closing_ns"]!=row["horizon"] or before["execution_source"]!=data["execution_source"]:
            raise OutcomeInvalid("native admitted input differs from its before witness")
        if previous is not None and (before["previous_before_sha256"]!=previous["before_sha256"]
                or before["previous_input_identity"]!=previous["input_identity"] or row["horizon"]<previous["horizon"]):
            raise OutcomeInvalid("native before/suffix chain does not join its actual predecessor")
        previous=row
    if not data["chunk_complete"]:raise OutcomeUnavailable("financial stream has no complete admitted chunk result")
    _integer(data["frontier"],"actual stream frontier")
    if data["frontier"]!=rows[-1]["horizon"]:raise OutcomeInvalid("native stream frontier differs from admitted result horizon")
    return data,latest

@dataclass(frozen=True,slots=True,kw_only=True)
class FinancialStreamRequestBindingV2:
    stream_json:bytes
    identity:str=field(init=False)
    def __post_init__(self):
        self._fields();object.__setattr__(self,"identity",hashlib.sha256(self.stream_json).hexdigest())
    def _fields(self):
        if type(self) is not FinancialStreamRequestBindingV2:raise OutcomeInvalid("exact native stream request chain required")
        return _stream_fields(self.stream_json)
    def latest(self):return self._fields()[1]
    def _root(self):
        data,_=self._fields()
        return FinancialStreamBeforeV2(wire_json=data["admissions"][0]["before_json"].encode("ascii"))
    def outcome_plan(self):return self._root().outcome_plan()
    def action_import_identity(self):return self._root().action_import_identity()
    @property
    def request_identity(self):return self.latest()._fields()["request_identity"]
    @property
    def transport_identity(self):return self.latest()._fields()["transport_identity"]
    @property
    def opening_ns(self):return self.latest()._fields()["opening_ns"]
    @property
    def closing_ns(self):return self.latest()._fields()["closing_ns"]
    @property
    def profile_revision(self):return self.latest()._fields()["profile_revision"]
    def validate(self):
        self._fields();_sha(self.identity,"native admitted chain")
        if hashlib.sha256(self.stream_json).hexdigest()!=self.identity:raise OutcomeInvalid("native stream chain changed")
    def validate_request_chain(self, original_requests):
        """Check every original request against its actual before-admission witness."""
        self._validated_admission_clocks(original_requests)

    def _validated_admission_clocks(self, original_requests):
        """Return the raw financial source overrides of the admitted requests."""
        data, _ = self._fields()
        if hashlib.sha256(self.stream_json).hexdigest() != self.identity:
            raise OutcomeInvalid("native stream chain changed")
        rows = data["admissions"]
        if type(original_requests) is not tuple or len(original_requests) != len(rows):
            raise OutcomeInvalid("action FX requires the complete immutable original stream request chain")
        if not data["finalized"]:
            raise OutcomeUnavailable("action FX requires a finalized native stream")
        admission_clocks = []
        for row, original in zip(rows, original_requests, strict=True):
            before = FinancialStreamBeforeV2(wire_json=row["before_json"].encode("ascii"))._fields()
            FinancialRequestBindingV1(
                request_identity=before["request_identity"],
                transport_identity=before["transport_identity"],
                opening_ns=before["opening_ns"], closing_ns=before["closing_ns"],
                profile_revision=before["profile_revision"],
            ).validate_request(original)
            admission_clocks.append(tuple(map(tuple, before["financial_clocks"])))
        return tuple(admission_clocks)

    def to_metadata(self):
        self.validate();data,_=self._fields()
        return dict(schema="quantbt.financial.execution_binding.v2",role="NATIVE_ADMITTED_REQUEST_CHAIN",
            identity=self.identity,root_identity=data["root_identity"],generation=len(data["admissions"])-1,
            request_identity=self.request_identity,opening_ns=self.opening_ns,closing_ns=self.closing_ns,
            root_before_sha256=data["admissions"][0]["before_sha256"],current_before_sha256=data["admissions"][-1]["before_sha256"],
            finalized=data["finalized"],authority="TRUSTED_PYTHON_BEFORE_NATIVE_ADMISSION_NOT_VENUE_AUTHENTICATION")
    def __reduce__(self):
        self.validate();return _restore_request,(self.stream_json,self.identity)

def _restore_request(wire,identity):
    value=FinancialStreamRequestBindingV2(stream_json=wire)
    if value.identity!=identity:raise OutcomeInvalid("transported native stream chain mismatch")
    return value

@dataclass(frozen=True,slots=True,kw_only=True)
class FinancialExecutedBindingV2:
    request:FinancialStreamRequestBindingV2
    audit_header_json:bytes
    result_identity:str=field(init=False)
    def __post_init__(self):
        self._fields();object.__setattr__(self,"result_identity",self._identity())
    def _identity(self):return hashlib.sha256(_encode(["quantbt.financial.execution_binding.v2",self.request.identity,self.audit_header_json.decode("ascii")])).hexdigest()
    def _fields(self):
        if type(self) is not FinancialExecutedBindingV2 or type(self.request) is not FinancialStreamRequestBindingV2:
            raise OutcomeInvalid("exact executed stream binding required")
        self.request.validate();header=_decode(self.audit_header_json);_metadata(header);data,_=self.request._fields()
        if (header["declared_opening_at"],header["requested_as_of"],header["profile_revision"],header["account_owner"],header["account_generation"])!=(
                self.request.opening_ns,self.request.closing_ns,self.request.profile_revision,data["account_owner"],data["account_generation"]):
            raise OutcomeInvalid("actual native audit/header differs from admitted stream generation")
        return header
    def validate(self):
        self._fields();_sha(self.result_identity,"executed stream witness")
        if self._identity()!=self.result_identity:raise OutcomeInvalid("executed stream binding changed")
    def validate_native(self,native):
        self.validate()
        if _encode(_read_native(native))!=self.audit_header_json or _encode(_stream_native(native))!=self.request.stream_json:
            raise OutcomeInvalid("native output differs from executed stream header/provenance")
    def to_metadata(self):
        self.validate();header=self._fields()
        return dict(schema="quantbt.financial.execution_binding.v2",role="AFTER_ADMITTED_STREAM_GENERATION",status=STATUS,
            result_identity=self.result_identity,request=self.request.to_metadata(),account_owner=header["account_owner"],
            account_generation=header["account_generation"],financial_status=header["financial_status"],outcome_population_qualified=False)
    def __reduce__(self):
        self.validate();return _restore_executed,(self.request,self.audit_header_json,self.result_identity)

def _restore_executed(request,header,identity):
    value=FinancialExecutedBindingV2(request=request,audit_header_json=header)
    if value.result_identity!=identity:raise OutcomeInvalid("transported executed stream witness mismatch")
    return value

def complete_financial_stream_binding(native):
    try:
        binding=FinancialExecutedBindingV2(request=FinancialStreamRequestBindingV2(stream_json=_encode(_stream_native(native))),audit_header_json=_encode(_read_native(native)))
        binding.validate_native(native);return binding
    except BaseException as error:
        try:
            if getattr(error,"quantbt_financial_partial",None) is None:error.quantbt_financial_partial=native
        except BaseException:pass
        raise
