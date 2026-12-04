from dataclasses import asdict
import numpy as np

from quantbt.diagnostics.apf import (APFPlan, APFRecipe, APFMandate, EvidenceBundle,
    InMemoryEvidenceSource, PortfolioBaseline, QuantBTDiagnostics)
from tests.apf_q12113.fixtures import DAY, manifest, mark


def evidence(run, returns, *, revision="2", lineage=None, scale=20000., statuses=None):
    times = np.arange(len(returns)+1,dtype=np.int64)*DAY
    values = scale*np.r_[1.,np.cumprod(1+np.asarray(returns))]
    m = manifest(run=run,end=int(times[-1]))
    m["key"]["revision"] = revision
    m["clock"]["frequency_ns"] = DAY
    m["scope"]["scope_id"] = run
    if lineage:
        m["alpha"]["lineage_id"] = lineage
    return EvidenceBundle.from_frames(m,economic_path=[dict(mark(int(t),float(v)),
        status="VALID" if statuses is None else statuses[j],active_exposure=float(j%3!=0)) for j,(t,v) in enumerate(zip(times,values))])


def study(*, candidate_returns=None, sizes=(0.,.1), funding="proportional", end=384, cash=0., cost=0., scale=20000.):
    x = np.resize(np.array([-.012,.013,.003,-.002]),end)
    y = np.resize(np.array([.004,.001,-.003,.002]),end)
    z = .5*x+.004 if candidate_returns is None else np.asarray(candidate_returns)
    full = [evidence(k,v,scale=scale) for k,v in zip(("a","b","c"),(x,y,z))]
    prefix = [evidence(k,v[:128],revision="1",scale=scale) for k,v in zip(("a","b","c"),(x,y,z))]
    runs = tuple(b.manifest.key for b in full)
    service = QuantBTDiagnostics(InMemoryEvidenceSource(full))
    plan = APFPlan(end*DAY,"USD","USD","UTC_24x7",DAY,purpose="CONTRIBUTION")
    train = QuantBTDiagnostics(InMemoryEvidenceSource(prefix)).apf(runs=tuple(b.manifest.key for b in prefix),
        plan=APFPlan(128*DAY,"USD","USD","UTC_24x7",DAY))
    recipe = APFRecipe(128*DAY,end*DAY,"public-synthetic-v1")
    baseline = PortfolioBaseline.from_dict(dict(schema="quantbt.apf_baseline.v1",baseline_id="p0",revision="1",
        available_at_ns=128*DAY,scope_id="fund",capital_source_digest="d"*64,
        constituents=[dict(run_key=asdict(k),alpha_family_id=k.run_id,allocated_capital=scale*.5)
            for k in runs[:2]]))
    mandate = APFMandate("diversifier",funding,scale,sizes,cash,cost,.00005,.02,.002)
    return dict(service=service,runs=runs,plan=plan,analysis_recipe=recipe,candidate=runs[-1],baseline=baseline,
        mandate=mandate,training=train), full


def execute(options):
    return options["service"].apf(**{k:v for k,v in options.items() if k!="service"})
