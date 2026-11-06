"""Read-only financial/execution/policy discrepancy contracts, never a matcher."""
from dataclasses import dataclass

from quantbt.mode5.dossier.records import Record

from .contracts import _revisions, integer, number, sha, text
from .errors import EvidenceError
from .normalization_inputs import revision_reasons

KINDS = {"recorded_fill_accounting", "observed_intent_execution", "policy_replay", "observed_record"}
MEASURES = ("quantity", "fill_price", "fee", "funding", "borrow", "reward", "nav")
BINDINGS = {"alpha_code_digest", "parameter_digest", "opening_state_digest", "capital_policy_digest",
            "market_snapshot_digest", "scope_id", "risk_numeraire", "currency", "execution_fidelity"}


@dataclass(frozen=True)
class ExecutionEvidence:
    record: Record

    def __post_init__(self):
        d = self.record.data
        if set(d) != {"schema","kind","bindings","available_at_ns","events","source_revisions","reconciliation","artifact_refs","observation_status"} or d["schema"] != "quantbt.apf_execution_evidence.v1":
            raise EvidenceError("versioned explicit execution evidence required")
        if d["kind"] not in KINDS or set(d["bindings"]) != BINDINGS:
            raise EvidenceError("explicit replay kind and full identity bindings required")
        for name,v in d["bindings"].items():
            sha(v) if name.endswith("digest") else text(v,name)
        integer(d["available_at_ns"])
        _revisions(d["source_revisions"])
        if d["reconciliation"] not in {"RECONCILED","UNRECONCILED","UNKNOWN"}:
            raise EvidenceError("explicit source reconciliation required")
        if d["observation_status"] not in {"modeled_control","original","reconciled_revision"}:
            raise EvidenceError("explicit observed versus modeled provenance required")
        if type(d["artifact_refs"]) is not list or any(type(v) is not str or not v for v in d["artifact_refs"]):
            raise EvidenceError("explicit artifact references required")
        if type(d["events"]) is not list or len(d["events"]) > 32768:
            raise EvidenceError("bounded explicit event list required")
        seen = set()
        for row in d["events"]:
            if set(row) != {"event_id","instrument_id","quantity_unit","economic_at_ns","available_at_ns","decision",*MEASURES}:
                raise EvidenceError("exact discrepancy-event fields required; do not guess units")
            text(row["event_id"])
            text(row["instrument_id"])
            text(row["quantity_unit"])
            if row["event_id"] in seen:
                raise EvidenceError("duplicate event identity requires an explicit source revision")
            seen.add(row["event_id"])
            integer(row["economic_at_ns"])
            integer(row["available_at_ns"])
            if row["available_at_ns"] < row["economic_at_ns"]:
                raise EvidenceError("execution observation cannot be known before economic event")
            if row["decision"] is not None:
                text(row["decision"])
            for name in MEASURES:
                number(row[name],name,nullable=True)

    @classmethod
    def from_dict(cls, data):
        return cls(Record.of(data))


def reconcile_execution(expected, observed, *, mode, asof_ns):
    if not isinstance(expected,ExecutionEvidence) or not isinstance(observed,ExecutionEvidence):
        raise TypeError("immutable execution evidence required")
    integer(asof_ns)
    if mode not in KINDS-{"observed_record"}:
        raise EvidenceError("explicit accounting/intents/policy replay question required")
    a,b = expected.record.data,observed.record.data
    if a["kind"] != mode:
        raise EvidenceError("fixed intents/accounting cannot certify a policy replay")
    bound = {k:dict(expected=a["bindings"][k],observed=b["bindings"][k]) for k in BINDINGS
             if a["bindings"][k] != b["bindings"][k]}
    blockers = []
    if any(d["available_at_ns"]>asof_ns for d in (a,b)):
        blockers.append("EVIDENCE_VINTAGE_NOT_AVAILABLE")
    for d in (a,b):
        blockers.extend(revision_reasons(d))
    if any(k in bound for k in ("alpha_code_digest","parameter_digest","scope_id","currency","risk_numeraire")):
        blockers.append("IDENTITY_OR_UNIT_MISMATCH")
    left = {r["event_id"]:r for r in a["events"] if r["available_at_ns"] <= asof_ns}
    right = {r["event_id"]:r for r in b["events"] if r["available_at_ns"] <= asof_ns}
    gaps = []
    for key in sorted(set(left)|set(right),key=lambda k:(min(left.get(k,right.get(k))["economic_at_ns"],right.get(k,left.get(k))["economic_at_ns"]),k)):
        x,y = left.get(key),right.get(key)
        if x and y and (x["instrument_id"],x["quantity_unit"]) != (y["instrument_id"],y["quantity_unit"]):
            blockers.append("EVENT_INSTRUMENT_OR_QUANTITY_UNIT_MISMATCH")
        delta = {name:(y[name]-x[name] if x and y and x[name] is not None and y[name] is not None else None) for name in MEASURES}
        missing = [name for name in MEASURES if not x or not y or x[name] is None or y[name] is None]
        if x != y:
            gaps.append(dict(event_id=key,expected=x,observed=y,deltas=delta,unexplained_or_unavailable=missing,
                interpretation="EXPLANATORY_DISCREPANCY_NOT_IDENTIFIED_CAUSAL_ATTRIBUTION"))
    return Record.of(dict(schema="quantbt.apf_execution_bridge.v1",status="BLOCKED" if blockers else "EXPLANATORY_COMPARISON",
        mode=mode,asof_ns=asof_ns,expected_id=expected.record.identity,observed_id=observed.record.identity,
        binding_differences=bound,blockers=sorted(set(blockers)),discrepancies=gaps,first_divergence=gaps[0] if gaps else None,
        observed_events_retained=len(right),source_revisions=[a["source_revisions"],b["source_revisions"]],
        evidence_class="MODELED_CONTROL" if "modeled_control" in (a["observation_status"],b["observation_status"]) else "SUPPLIED_OBSERVATIONS",
        claims=dict(financial_reconciliation=mode=="recorded_fill_accounting" and not blockers and not gaps and bool(left)
                and all(all(row[name] is not None for name in MEASURES) for row in left.values()),
            simulator_fill_generation_verified=False,policy_rerun_question=mode=="policy_replay",
            actual_venue_parity=False,automatic_account_or_score_writes=False),
        limitations=["Observed fills are retained, never removed to match a simulator.",
            "Accounting, fixed-intent matching and fresh reactive policy runs answer separate questions.",
            "Replay is explicitly requested outside the analyzer through QuantBT, not triggered by return normalization.",
            "Missing event identifiers/fields remain unexplained; no residual is silently allocated."]))


def replay_request_manifest(*, bindings, mode, request_digest, native_artifact_digest, state_dependent):
    if set(bindings) != BINDINGS or mode not in KINDS-{"observed_record"}:
        raise EvidenceError("fully bound explicit replay request required")
    for value in (request_digest,native_artifact_digest):
        sha(value)
    if type(state_dependent) is not bool:
        raise EvidenceError("explicit reactive/exogenous policy contract required")
    if state_dependent and mode == "observed_intent_execution":
        claim = "EXOGENOUS_INTENTS_ONLY_POLICY_RERUN_REQUIRED_FOR_CHANGED_STATE"
    else:
        claim = "REQUEST_ONLY_NOT_EXECUTION_VERIFIED"
    return Record.of(dict(schema="quantbt.apf_replay_request.v1",bindings=bindings,mode=mode,
        financial_request_digest=request_digest,native_artifact_digest=native_artifact_digest,
        state_dependent=state_dependent,status=claim,automatic_execution=False,
        authority="EXISTING_QUANTBT_ENDPOINT_NATIVE_CURRENCY_V1"))
