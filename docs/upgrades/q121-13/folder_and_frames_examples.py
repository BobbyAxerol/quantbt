"""Public synthetic notebook/script example; no strategy, optimizer or network.

Run: python folder_and_frames_examples.py --output /a/new/empty-parent/demo
The explicit demo root must not exist. The caller owns its later cleanup.
"""
import argparse
from dataclasses import asdict
import json
from pathlib import Path

from quantbt import APFPlan, EvidenceBundle, QuantBTDiagnostics, InMemoryEvidenceSource, DirectoryEvidenceSource
from quantbt.diagnostics.apf import export_evidence

YEAR = 365 * 86_400_000_000_000


def example_bundle():
    manifest = dict(schema="quantbt.run_evidence.v1",
        key=dict(source_namespace="public_synthetic", producer_id="q12113", run_id="deposit", revision="1"),
        alpha=dict(family_id="demonstration", version_id="v1", lineage_id="demonstration", code_digest="a"*64,
                   parameter_binding=dict(kind="STATIC", digest="b"*64)),
        scope=dict(scope_id="synthetic_account", kind="ACCOUNT", members=[], attribution="ACCOUNT_ONLY"),
        clock=dict(start_ns=0, end_ns=YEAR, available_at_ns=YEAR, watermark_ns=YEAR, calendar="UTC_24x7", frequency_ns=None),
        stage="research", execution_environment="simulated", promotion_stage="research",
        evidence_role="retrospective", observation_status="modeled", status="COMMITTED",
        economics=dict(native_currency="USD", risk_numeraire="USD", capital_basis="FULL_ACCOUNT",
            valuation_basis="FULL_ECONOMIC_NAV", flow_contract="EXPLICIT_EVENTS", flow_attestation=None,
            execution_profile="synthetic", account_profile="netting", fee_profile="already_net", funding_profile="explicit"),
        reconciliation="RECONCILED", source_revisions=[dict(source_id=name, revision="1", kind=kind,
            depends_on=[], independent=True) for name,kind in (("nav","valuation"),("flows","flow"))],
        supersedes=None, worker_attempt="worker1", research_attempt="example1")
    path = [dict(time_ns=t, sequence=2, available_at_ns=t, equity=v, status="VALID", segment_id="one",
                 active_exposure=None, event_refs=[]) for t,v in ((0,100.),(YEAR,165.))]
    flows = [dict(flow_id="deposit50",time_ns=YEAR//2,sequence=1,available_at_ns=YEAR//2,
        kind="DEPOSIT",from_scope="investor",to_scope="synthetic_account",quantity=50.,currency="USD",
        pre_equity=100.,post_equity=150.,legs=[],source_id="flows",revision="1")]
    return EvidenceBundle.from_frames(manifest, economic_path=path, cashflows=flows)


def run_example(output):
    root = Path(output)
    root.mkdir(exist_ok=False)
    bundle = example_bundle()
    plan = APFPlan(asof_ns=YEAR,reporting_currency="USD",risk_numeraire="USD",
                   calendar="UTC_24x7",frequency_ns=None,allowed_roles=("retrospective",))
    frames = QuantBTDiagnostics(InMemoryEvidenceSource((bundle,)))
    a = frames.apf(runs=(bundle.manifest.key,),plan=plan)
    archive = export_evidence(bundle,root/"archive")
    folder = QuantBTDiagnostics(DirectoryEvidenceSource(archive))
    b = folder.apf(runs=(bundle.manifest.key,),plan=plan)
    assert a.identity == b.identity
    metrics = a.to_dict()["series"][0]["panel"]["metrics"]
    assert abs(metrics["total_return"]["value"]-.1) < 1e-12
    assert abs(metrics["physical_funds_growth"]["value"]-.65) < 1e-12
    b.export(root/"report")
    (root/"plan.json").write_text(json.dumps(asdict(plan)),encoding="utf-8")
    return dict(result_id=a.identity, plan=asdict(plan), run_key=asdict(bundle.manifest.key),
        twr=metrics["total_return"], physical_funds_growth=metrics["physical_funds_growth"],
        folder_frames_parity=True, financial_replays=frames.work["financial_replays"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True)
    print(json.dumps(run_example(parser.parse_args().output),sort_keys=True,allow_nan=False))
