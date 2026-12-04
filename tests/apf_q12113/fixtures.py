"""Public synthetic APF evidence. No private alpha, market data or optimizer."""
from copy import deepcopy

from quantbt.diagnostics.apf.contracts import APFPlan, EvidenceBundle, EvidenceManifest, RunKey

DAY = 86_400_000_000_000
YEAR = 365*DAY


def manifest(*, run="r", end=YEAR, currency="USD", flow="ATTESTED_NONE", **changes):
    d = dict(schema="quantbt.run_evidence.v1",
        key=dict(source_namespace="synthetic", producer_id="q12113", run_id=run, revision="1"),
        alpha=dict(family_id=run, version_id="v1", lineage_id=run, code_digest="a"*64,
                   parameter_binding=dict(kind="STATIC", digest="b"*64)),
        scope=dict(scope_id="account", kind="ACCOUNT", members=[], attribution="ACCOUNT_ONLY"),
        clock=dict(start_ns=0, end_ns=end, available_at_ns=end, watermark_ns=end, calendar="UTC_24x7", frequency_ns=None),
        stage="research", execution_environment="simulated", promotion_stage="research",
        evidence_role="strict_OOS", observation_status="modeled", status="COMMITTED",
        economics=dict(native_currency=currency, risk_numeraire=currency, capital_basis="FULL_ACCOUNT",
            valuation_basis="FULL_ECONOMIC_NAV", flow_contract=flow,
            flow_attestation="c"*64 if flow == "ATTESTED_NONE" else None,
            execution_profile="synthetic", account_profile="netting", fee_profile="already_net", funding_profile="explicit"),
        reconciliation="RECONCILED",
        source_revisions=[dict(source_id="nav", revision="1", kind="valuation", depends_on=[], independent=True)],
        supersedes=None, worker_attempt="worker1", research_attempt=run+"-research")
    d.update(changes)
    return d


def mark(time, equity, *, sequence=2, **kwargs):
    return dict(time_ns=time, sequence=sequence, available_at_ns=time, equity=equity,
                status="VALID", segment_id="s1", active_exposure=None, event_refs=[], **kwargs)


def bundle(values=(100., 110.), *, times=(0, YEAR), meta=None, **tables):
    m = deepcopy(meta) if meta is not None else manifest(end=times[-1])
    return EvidenceBundle.from_frames(m, economic_path=[mark(t, v) for t, v in zip(times, values)], **tables)


def plan(**kwargs):
    args = dict(asof_ns=YEAR, reporting_currency="USD", risk_numeraire="USD", calendar="UTC_24x7", frequency_ns=None)
    args.update(kwargs)
    return APFPlan(**args)


def flow_manifest(*, end=YEAR):
    m = manifest(end=end, flow="EXPLICIT_EVENTS")
    m["source_revisions"].append(dict(source_id="flows", revision="1", kind="flow", depends_on=[], independent=True))
    return m


def flow(time, quantity, pre, post, *, source="investor", target="account", kind="DEPOSIT", sequence=1, **kwargs):
    return dict(flow_id="f1", time_ns=time, sequence=sequence, available_at_ns=time,
        kind=kind, from_scope=source, to_scope=target, quantity=quantity, currency="USD",
        pre_equity=pre, post_equity=post, legs=[], source_id="flows", revision="1", **kwargs)


def reseal(data):
    """Explicit synthetic mutation admission; never bypass a retained digest."""
    meta = deepcopy(data["manifest"])
    meta.pop("table_digest",None)
    return EvidenceBundle.from_frames(meta,**data["tables"])
