"""Purpose-specific comparability and sample planning; no statistics/allocator."""
from quantbt.mode5.dossier.records import Record


def _intervals(panel, *, log=False, plan=None):
    field = "log_net_return" if log else "simple_net_return"
    return {(r["period_start_ns"], r["period_end_ns"]) for r in panel["rows"]
            if r[field] is not None and not r["reasons"] and
            (plan is None or r["data_role"] in plan.allowed_roles and r["stage"] in plan.allowed_stages)}


def comparability(bundles, panels, plan, *, risk_comparison=None):
    data = [p.data for p in panels]
    manifests = [b.manifest.record.data for b in bundles]
    pairs = []
    for i, left in enumerate(manifests):
        for j in range(i+1, len(manifests)):
            right = manifests[j]
            reasons, warnings = [], []
            a, b = data[i], data[j]
            common = _intervals(a) & _intervals(b)
            eligible_common = _intervals(a,plan=plan) & _intervals(b,plan=plan)
            log_common = _intervals(a, log=True) & _intervals(b, log=True)
            status = "SUPPORTED_COMPARISON"
            if len(common) < plan.min_overlap:
                reasons.append("INSUFFICIENT_OVERLAP")
                status = "INSUFFICIENT_OVERLAP"
            if a["status"] != "SUPPORTED_RETURN" or b["status"] != "SUPPORTED_RETURN":
                warnings.append("PARTIAL_RETURN_COVERAGE")
            if any(r["log_reason"] for p in (a, b) for r in p["rows"]):
                reasons.append("NONPOSITIVE_EQUITY_LOG_PANEL_BLOCKED")
            for m in (left, right):
                if m["evidence_role"] not in plan.allowed_roles or m["stage"] not in plan.allowed_stages:
                    warnings.append("RETROSPECTIVE_OR_INELIGIBLE_ROLE_DESCRIPTIVE_ONLY")
                if m["scope"]["kind"] == "SLEEVE" and m["scope"]["attribution"] != "RECONCILED_SLEEVE":
                    reasons.append("ATTRIBUTION_UNAVAILABLE")
                if m["economics"]["risk_numeraire"] != plan.risk_numeraire:
                    warnings.append("RISK_NUMERAIRE_REQUALIFICATION_REQUIRED")
                if m["clock"]["calendar"] != plan.calendar:
                    reasons.append("CALENDAR_INCOMPATIBLE")
                if m["clock"]["frequency_ns"] != plan.frequency_ns:
                    reasons.append("FREQUENCY_REQUIRES_EXPLICIT_RESAMPLING")
            if left["stage"] != right["stage"] or left["execution_environment"] != right["execution_environment"]:
                warnings.append("STAGES_ENVIRONMENTS_SEPARATE_NO_STITCHING")
            if left["alpha"]["lineage_id"] == right["alpha"]["lineage_id"]:
                warnings.append("SHARED_LINEAGE_NOT_INDEPENDENT_EVIDENCE")
            mismatched = [name for name in ("capital_basis", "account_profile", "execution_profile", "fee_profile", "funding_profile")
                          if left["economics"][name] != right["economics"][name]]
            if mismatched:
                warnings.append("AS_RUN_ECONOMICS_DIFFER:" + ",".join(mismatched))
                if plan.purpose == "CONTRIBUTION":
                    reasons.append("EXECUTION_REPLAY_REQUIRED")
            if warnings and status == "SUPPORTED_COMPARISON":
                status = "DESCRIPTIVE_ONLY"
            if reasons and status not in {"INSUFFICIENT_OVERLAP"}:
                status = "BLOCKED_COMPARISON"
            pairs.append(dict(left=left["key"], right=right["key"], status=status,
                simple_overlap=len(common), log_overlap=len(log_common),
                eligible_overlap=len(eligible_common), eligible_intervals=sorted(eligible_common),
                role_eligibility="QUALIFIED" if len(eligible_common) >= plan.min_overlap else "INSUFFICIENT_ELIGIBLE_ROLE_SUPPORT",
                intervals=sorted(common), reasons=sorted(set(reasons)), warnings=sorted(set(warnings)),
                remediation=["Supply qualified coincident intervals/FX/flow/capital evidence for blocked outputs."],
                log_dependence="NOT_RUN_Q12114" if len(common) == len(log_common) else "BLOCKED_INVALID_LOG_SUPPORT"))
    joint = set.intersection(*[_intervals(p,plan=plan) for p in data]) if data else set()
    result = dict(schema="quantbt.apf_comparability.v1", pairs=pairs,
        sample_plan=dict(pairwise="EXACT_COINCIDENT_INTERVALS", joint_intervals=sorted(joint),
            universe=[b.identity for b in bundles], covariance="NOT_RUN_Q12114_REESTIMATE_ON_SAMPLE_OR_UNIVERSE_CHANGE"),
        counts=dict(runs=len(manifests), families=len({m["alpha"]["family_id"] for m in manifests}),
                    lineages=len({m["alpha"]["lineage_id"] for m in manifests}),
                    research_attempts=len({m["research_attempt"] for m in manifests})),
        limitations=["Qualified returns do not establish capital contribution or venue execution.",
                     "Different risk sizing/leverage is not made equivalent by a logarithm."])
    if risk_comparison is not None:
        from .risk_comparability import qualify_risk
        result["risk_comparison"] = qualify_risk(bundles, panels, plan, risk_comparison, pairs)
    return Record.of(result)
