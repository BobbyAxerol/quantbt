"""Build a small sealed synthetic APF regime dossier and its CLI inputs."""
from argparse import ArgumentParser
from dataclasses import asdict
import json
from pathlib import Path

from quantbt.diagnostics.apf import (
    APFMandate, APFPlan, APFRecipe, APFRegimeRunAccessV1, DirectoryEvidenceSource, EvidenceBundle,
    InMemoryEvidenceSource, QuantBTDiagnostics, export_evidence,
)
from quantbt.diagnostics.apf.regime_cli import dossier_from_config
from quantbt.diagnostics.quick_context import QuickContextV1, QuickSourceAccessV1, QuickStateV1
from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness


DAY = 86_400_000_000_000
PATHS = {
    "incumbent-a": (100., 102., 101., 105., 103., 107., 106., 110., 111.),
    "incumbent-b": (100., 101., 100.5, 101.5, 101., 104., 104.5, 104., 107.),
    "candidate": (100., 97., 98., 101., 102., 100., 104., 103., 106.),
}


def _bundle(name, levels, revision):
    end = (len(levels)-1)*DAY
    manifest = dict(schema="quantbt.run_evidence.v1",
        key=dict(source_namespace="synthetic",producer_id="ri-apf-example",run_id=name,revision=revision),
        alpha=dict(family_id=name,version_id="1",lineage_id=name,code_digest="a"*64,
                   parameter_binding=dict(kind="STATIC",digest="b"*64)),
        scope=dict(scope_id=name,kind="ACCOUNT",members=[],attribution="ACCOUNT_ONLY"),
        clock=dict(start_ns=0,end_ns=end,available_at_ns=end,watermark_ns=end,
                   calendar="UTC_24x7",frequency_ns=DAY),
        stage="research",execution_environment="synthetic",promotion_stage="research",
        evidence_role="IS",observation_status="modeled",status="COMMITTED",
        economics=dict(native_currency="USD",risk_numeraire="USD",capital_basis="FULL_ACCOUNT",
            valuation_basis="FULL_ECONOMIC_NAV",flow_contract="ATTESTED_NONE",flow_attestation="c"*64,
            execution_profile="synthetic",account_profile="netting",fee_profile="already_net",funding_profile="explicit"),
        reconciliation="RECONCILED",source_revisions=[dict(source_id="nav",revision="1",kind="valuation",
            depends_on=[],independent=True)],supersedes=None,worker_attempt="example",research_attempt="example")
    marks = [dict(time_ns=i*DAY,sequence=2,available_at_ns=i*DAY,equity=value,status="VALID",
                  segment_id="initial",active_exposure=None,event_refs=[]) for i,value in enumerate(levels)]
    return EvidenceBundle.from_frames(manifest,economic_path=marks)


def _grants(bundles, end):
    output, refs = [], []
    for bundle in bundles:
        manifest = bundle.manifest
        grant = QuickSourceAccessV1.bind(manifest.identity,"nav","1",role="development",
                                         start_ns=0,end_ns=end,ready_ns=end)
        output.append(asdict(APFRegimeRunAccessV1(manifest.key,(grant,))))
        refs.extend((manifest.identity,grant.witness.manifest_id))
    return output, refs


def example_inputs():
    evaluation = tuple(_bundle(name,levels,"full") for name,levels in PATHS.items())
    training = tuple(_bundle(name,levels[:5],"prefix") for name,levels in PATHS.items())
    runs = tuple(bundle.manifest.key for bundle in evaluation)
    grants, refs = _grants(evaluation,8*DAY)
    train_grants, train_refs = _grants(training,4*DAY)
    states = []
    for i, label in enumerate(("A","A","A","A","B","B","B"),1):
        witness = AccessWitness(f"example-state-source-{i}","development",(i-1)*DAY,i*DAY,i*DAY)
        states.append(QuickStateV1((i-1)*DAY,i*DAY,i*DAY,i*DAY,1,(i+1)*DAY,
                                  f"state-{i}",label,"development",(witness,)))
        refs.append(witness.manifest_id)
    context = QuickContextV1("example-axis","example-portfolio",tuple(states))
    refs.extend(context.witness(row).manifest_id for row in states)
    plan = APFPlan(8*DAY,"USD","USD","UTC_24x7",DAY,purpose="CONTRIBUTION",allowed_roles=("IS",),
                   allowed_stages=("research",))
    training_plan = APFPlan(4*DAY,"USD","USD","UTC_24x7",DAY,allowed_roles=("IS",),allowed_stages=("research",))
    recipe = APFRecipe(0,8*DAY,"example-apf",min_pair=2,tail_mass=.25,min_tail_mass=.5)
    baseline = dict(schema="quantbt.apf_baseline.v1",baseline_id="example",revision="1",available_at_ns=0,
        scope_id=context.scope_id,capital_source_digest="d"*64,
        constituents=[dict(run_key=asdict(run),alpha_family_id=run.run_id,allocated_capital=50.) for run in runs[:-1]])
    mandate = APFMandate("diversifier","proportional",100.,(0.,.1),0.,0.,0.,0.,0.)
    request = dict(schema="quantbt.apf.regime_request.v1",
        comparison=dict(context=asdict(context),clock_run=asdict(runs[0]),grants=grants,baseline=baseline,
                        candidate=asdict(runs[-1]),mandate=asdict(mandate),recipe=asdict(recipe)),
        access=asdict(AccessPolicy("example-review",("development",),tuple(refs),8*DAY,"diagnostic")),
        training_plan=asdict(training_plan),
        training_access=asdict(AccessPolicy("example-prefix",("development",),tuple(train_refs),8*DAY,"selection")),
        allocation=dict(training_grants=train_grants,training_start_ns=0,training_end_ns=4*DAY,
            decision_cutoff_ns=8*DAY,effective_at_ns=9*DAY,pretrade_at_ns=8*DAY,
            pretrade_weights=(.5,.5,0.),pretrade_cash=0.,fallback="cash",policy="inverse_vol",recipe=asdict(recipe)))
    return (*evaluation,*training),runs,plan,json.loads(json.dumps(request,allow_nan=False))


def run_example(output_root):
    root = Path(output_root)
    root.mkdir()
    archive = root/"archive"
    archive.mkdir()
    bundles,runs,plan,config = example_inputs()
    for bundle in bundles:
        key = bundle.manifest.key
        export_evidence(bundle,archive/f"{key.run_id}-{key.revision}")
    options = dict(config=config,plan=plan,runs=runs)
    memory = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    directory = QuantBTDiagnostics(DirectoryEvidenceSource(archive))
    expected = dossier_from_config(memory,**options)
    report = dossier_from_config(directory,**options)
    if report != expected:
        raise RuntimeError("folder and memory dossiers differ")
    report.export(root/"dossier")
    for name,payload in (("plan",asdict(plan)),("request",config),("runs",[asdict(run) for run in runs])):
        (root/f"{name}.json").write_text(json.dumps(payload,indent=2,allow_nan=False)+"\n")
    return report


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output_root")
    print(run_example(parser.parse_args().output_root).identity)
