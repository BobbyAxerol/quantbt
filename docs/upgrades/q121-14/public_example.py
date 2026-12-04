"""Runnable public synthetic APF research example, not an alpha or capital advice."""
from dataclasses import asdict
import numpy as np

from quantbt.diagnostics.apf import (APFPlan, APFRecipe, APFMandate, EvidenceBundle,
    InMemoryEvidenceSource, PortfolioBaseline, QuantBTDiagnostics)

DAY = 86400_000_000_000


def bundle(name, values, revision):
    end = len(values)*DAY
    meta = dict(schema="quantbt.run_evidence.v1",
        key=dict(source_namespace="public_synthetic",producer_id="q12114",run_id=name,revision=revision),
        alpha=dict(family_id=name,version_id="v1",lineage_id=name,code_digest="a"*64,
            parameter_binding=dict(kind="STATIC",digest="b"*64)),
        scope=dict(scope_id=name,kind="ACCOUNT",members=[],attribution="ACCOUNT_ONLY"),
        clock=dict(start_ns=0,end_ns=end,available_at_ns=end,watermark_ns=end,calendar="UTC_24x7",frequency_ns=DAY),
        stage="research",execution_environment="synthetic",promotion_stage="research",evidence_role="strict_OOS",
        observation_status="modeled",status="COMMITTED",economics=dict(native_currency="USD",risk_numeraire="USD",
            capital_basis="FULL_ACCOUNT",valuation_basis="FULL_ECONOMIC_NAV",flow_contract="ATTESTED_NONE",
            flow_attestation="c"*64,execution_profile="synthetic",account_profile="independent_sleeve",
            fee_profile="already_net",funding_profile="explicit_none"),reconciliation="RECONCILED",
        source_revisions=[dict(source_id="nav",revision=revision,kind="valuation",depends_on=[],independent=True)],
        supersedes=None,worker_attempt="one",research_attempt="registered_public_control")
    nav = 20000*np.r_[1.,np.cumprod(1+values)]
    return EvidenceBundle.from_frames(meta,economic_path=[dict(time_ns=j*DAY,sequence=0,available_at_ns=j*DAY,
        equity=float(v),status="VALID",segment_id="one",active_exposure=float(j%3!=0),event_refs=[]) for j,v in enumerate(nav)])


def request(*, variant="useful", rows=384, seed=731):
    a = np.resize(np.array([-.012,.013,.003,-.002]),rows)
    b = np.resize(np.array([.004,.001,-.003,.002]),rows)
    if variant == "useful":
        c = .5*a+.004
    elif variant == "cash":
        c = np.zeros(rows)
    elif variant == "clone":
        c = a.copy()
    elif variant == "harmful_tail":
        c = np.where(a<0,3*a,a*.1)
    elif variant == "noise":
        c = np.random.default_rng(seed).normal(0,.004,rows)
    else:
        raise ValueError("registered public control variant required")
    full = tuple(bundle(name,v,"2") for name,v in zip(("a","b","candidate"),(a,b,c)))
    prefix = tuple(bundle(name,v[:128],"1") for name,v in zip(("a","b","candidate"),(a,b,c)))
    runs = tuple(v.manifest.key for v in full)
    plan = APFPlan(rows*DAY,"USD","USD","UTC_24x7",DAY,purpose="CONTRIBUTION")
    train_plan = APFPlan(128*DAY,"USD","USD","UTC_24x7",DAY)
    train = QuantBTDiagnostics(InMemoryEvidenceSource(prefix)).apf(runs=tuple(v.manifest.key for v in prefix),plan=train_plan)
    baseline = PortfolioBaseline.from_dict(dict(schema="quantbt.apf_baseline.v1",baseline_id="public-p0",revision="1",
        available_at_ns=128*DAY,scope_id="fund",capital_source_digest="d"*64,
        constituents=[dict(run_key=asdict(k),alpha_family_id=k.run_id,allocated_capital=10000.) for k in runs[:2]]))
    mandate = APFMandate("diversifier","proportional",20000.,(0.,.05,.1),0.,0.,.00005,.02,.002)
    options = dict(runs=runs,plan=plan,analysis_recipe=APFRecipe(128*DAY,rows*DAY,"owner-approved-synthetic-v1"),
        candidate=runs[-1],baseline=baseline,mandate=mandate,training=train)
    return QuantBTDiagnostics(InMemoryEvidenceSource(full)),options,full,prefix,train_plan


if __name__ == "__main__":
    service,options,_,_,_ = request()
    result = service.apf(**options)
    print(result.markdown())
