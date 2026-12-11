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
            fields = {"event_id","instrument_id","quantity_unit","economic_at_ns","available_at_ns","decision",*MEASURES}
            if "position_side" in row:
                fields.add("position_side")
                if type(row["position_side"]) is not str or row["position_side"] not in ("long", "short"):
                    raise EvidenceError("explicit long or short position side required")
            if set(row) != fields:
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


def reconcile_execution(expected, observed, *, mode, asof_ns, stage_review=None):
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
    incompatible_money = set(MEASURES) - {"quantity"} if {"currency", "risk_numeraire"} & bound.keys() else set()
    gaps = []
    for key in sorted(set(left)|set(right),key=lambda k:(min(left.get(k,right.get(k))["economic_at_ns"],right.get(k,left.get(k))["economic_at_ns"]),k)):
        x,y = left.get(key),right.get(key)
        if x == y:
            continue
        incompatible = incompatible_money
        if x and y and (x["instrument_id"],x["quantity_unit"]) != (y["instrument_id"],y["quantity_unit"]):
            blockers.append("EVENT_INSTRUMENT_OR_QUANTITY_UNIT_MISMATCH")
            incompatible = incompatible_money | {"quantity", "fill_price"}
        if x and y and x.get("position_side") != y.get("position_side"):
            blockers.append("EVENT_POSITION_SIDE_MISMATCH")
            incompatible = set(MEASURES)
        delta = {
            name: y[name] - x[name]
            if name not in incompatible and x and y and x[name] is not None and y[name] is not None else None
            for name in MEASURES
        }
        unavailable = [name for name, value in delta.items() if value is None]
        gaps.append(dict(event_id=key,expected=x,observed=y,deltas=delta,unexplained_or_unavailable=unavailable,
            interpretation="EXPLANATORY_DISCREPANCY_NOT_IDENTIFIED_CAUSAL_ATTRIBUTION"))
    complete = bool(left) and all(all(row[name] is not None for name in MEASURES) for row in left.values())
    out = dict(schema="quantbt.apf_execution_bridge.v1",status="BLOCKED" if blockers else "EXPLANATORY_COMPARISON",
        mode=mode,asof_ns=asof_ns,expected_id=expected.record.identity,observed_id=observed.record.identity,
        expected_bindings=a["bindings"],observed_bindings=b["bindings"],
        binding_differences=bound,blockers=sorted(set(blockers)),discrepancies=gaps,first_divergence=gaps[0] if gaps else None,
        observed_events_retained=len(right),source_revisions=[a["source_revisions"],b["source_revisions"]],
        financial_fields_complete=complete,
        evidence_class="MODELED_CONTROL" if "modeled_control" in (a["observation_status"],b["observation_status"]) else "SUPPLIED_OBSERVATIONS",
        claims=dict(financial_reconciliation=mode=="recorded_fill_accounting" and not blockers and not gaps and not bound and complete,
            simulator_fill_generation_verified=False,policy_rerun_question=mode=="policy_replay",
            actual_venue_parity=False,automatic_account_or_score_writes=False),
        limitations=["Observed fills are retained, never removed to match a simulator.",
            "Accounting, fixed-intent matching and fresh reactive policy runs answer separate questions.",
            "Replay is explicitly requested outside the analyzer through QuantBT, not triggered by return normalization.",
            "Missing event identifiers/fields remain unexplained; no residual is silently allocated."])
    if stage_review is not None:
        from .execution_stages import stage_comparison

        stage_blockers = [*out["blockers"], *(f"EXECUTION_BINDING_MISMATCH:{key}" for key in bound)]
        stages = stage_comparison(stage_review, expected_id=out["expected_id"], observed_id=out["observed_id"],
                                  asof_ns=asof_ns, bridge_blockers=stage_blockers)
        out["stage_comparison"] = stages
        if stages["blockers"]:
            out.update(status="BLOCKED", blockers=stages["blockers"])
            out["claims"]["financial_reconciliation"] = False
    return Record.of(out)


def validate_execution_bridge(record):
    if not isinstance(record,Record):
        raise EvidenceError("immutable bridge result required")
    d = record.data
    required = {"schema","mode","asof_ns","expected_bindings","observed_bindings","claims",
        "discrepancies","blockers","binding_differences","observed_events_retained","financial_fields_complete","status"}
    if not required <= set(d) or d["schema"] != "quantbt.apf_execution_bridge.v1" or d["mode"] not in KINDS-{"observed_record"}:
        raise EvidenceError("complete versioned bridge result required")
    integer(d["asof_ns"])
    integer(d["observed_events_retained"],"observed event count",minimum=0)
    if type(d["financial_fields_complete"]) is not bool or type(d["blockers"]) is not list or type(d["discrepancies"]) is not list:
        raise EvidenceError("typed bridge completeness/blocker/discrepancy fields required")
    for binding in (d["expected_bindings"],d["observed_bindings"]):
        if type(binding) is not dict or set(binding) != BINDINGS:
            raise EvidenceError("both bridge identity maps required")
        for name,value in binding.items():
            sha(value) if name.endswith("digest") else text(value,name)
    a,b = d["expected_bindings"],d["observed_bindings"]
    actual = {k:dict(expected=a[k],observed=b[k]) for k in BINDINGS if a[k] != b[k]}
    if actual != d["binding_differences"]:
        raise EvidenceError("bridge binding differences do not reconcile both identity maps")
    claims = d["claims"]
    names = {"financial_reconciliation","simulator_fill_generation_verified","policy_rerun_question","actual_venue_parity","automatic_account_or_score_writes"}
    if type(claims) is not dict or set(claims) != names or any(type(v) is not bool for v in claims.values()):
        raise EvidenceError("exact boolean replay claim vector required")
    if claims["simulator_fill_generation_verified"] or claims["actual_venue_parity"] or claims["automatic_account_or_score_writes"]:
        raise EvidenceError("this bridge contract does not certify matching/venue parity or authorize writes")
    if claims["policy_rerun_question"] != (d["mode"]=="policy_replay"):
        raise EvidenceError("policy claim must match the declared bridge question")
    if d["status"] != ("BLOCKED" if d["blockers"] else "EXPLANATORY_COMPARISON"):
        raise EvidenceError("bridge status contradicts blockers")
    stages = d.get("stage_comparison")
    if stages is not None:
        if (stages["schema"] != "quantbt.apf_execution_stage_comparison.v1"
                or stages["blockers"] != d["blockers"]
                or any(stages[key] != d.get(key) for key in ("expected_id", "observed_id"))
                or not integer(stages["as_known"]["cutoff_ns"]) <= integer(stages["restated_diagnostic"]["cutoff_ns"]) == d["asof_ns"]):
            raise EvidenceError("stage comparison must bind the execution bridge and its cutoff")
    if claims["financial_reconciliation"] and (d["mode"] != "recorded_fill_accounting" or actual or d["blockers"] or d["discrepancies"] or not d["financial_fields_complete"] or d["observed_events_retained"]<=0):
        raise EvidenceError("positive financial bridge claim contradicts retained evidence")
    return d


def replay_request_manifest(*, bindings, mode, request_digest, native_artifact_digest, state_dependent):
    if set(bindings) != BINDINGS or mode not in KINDS-{"observed_record"}:
        raise EvidenceError("fully bound explicit replay request required")
    for value in (request_digest,native_artifact_digest):
        sha(value)
    for name,value in bindings.items():
        sha(value) if name.endswith("digest") else text(value,name)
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
