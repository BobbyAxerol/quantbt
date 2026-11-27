"""Run the RI Quick public path on a synthetic, sealed completed account."""

import argparse
from dataclasses import asdict
import json
from math import isclose
from pathlib import Path

from quantbt.diagnostics import (
    APFPlan,
    AccessPolicy,
    AccessWitness,
    DirectoryEvidenceSource,
    EvidenceBundle,
    InMemoryEvidenceSource,
    QuantBTDiagnostics,
    QuickCloseV1,
    QuickEfficiencyRuleV1,
    QuickSourceAccessV1,
    build_quick_efficiency_tape,
)
from quantbt.diagnostics.apf import export_evidence


HOUR = 3_600_000_000_000
OUTPUTS = ("STATE_NET_PNL", "STATE_PERIOD_RETURNS", "EPISODES", "CLOSED_ACTION_RECOVERY")


def completed_account():
    end = 3 * HOUR
    manifest = {
        "schema": "quantbt.run_evidence.v1",
        "key": {"source_namespace": "synthetic", "producer_id": "ri_quick_example",
                "run_id": "one_account", "revision": "1"},
        "alpha": {"family_id": "example", "version_id": "1", "lineage_id": "example",
                  "code_digest": "a" * 64, "parameter_binding": {"kind": "STATIC", "digest": "b" * 64}},
        "scope": {"scope_id": "account", "kind": "ACCOUNT", "members": [], "attribution": "ACCOUNT_ONLY"},
        "clock": {"start_ns": 0, "end_ns": end, "available_at_ns": end, "watermark_ns": end,
                  "calendar": "UTC_24x7", "frequency_ns": HOUR},
        "stage": "research", "execution_environment": "simulated", "promotion_stage": "research",
        "evidence_role": "IS", "observation_status": "modeled", "status": "COMMITTED",
        "economics": {"native_currency": "USD", "risk_numeraire": "USD", "capital_basis": "FULL_ACCOUNT",
                      "valuation_basis": "FULL_ECONOMIC_NAV", "flow_contract": "ATTESTED_NONE",
                      "flow_attestation": "c" * 64, "execution_profile": "synthetic",
                      "account_profile": "netting", "fee_profile": "already_net", "funding_profile": "explicit"},
        "reconciliation": "RECONCILED",
        "source_revisions": [{"source_id": "nav", "revision": "1", "kind": "valuation",
                              "depends_on": [], "independent": True}],
        "supersedes": None, "worker_attempt": "example-worker", "research_attempt": "example-research",
    }
    marks = [
        dict(time_ns=index * HOUR, sequence=2, available_at_ns=index * HOUR, equity=equity,
             status="VALID", segment_id="s1", active_exposure=None, event_refs=[])
        for index, equity in enumerate((100., 110., 88., 96.8))
    ]
    return EvidenceBundle.from_frames(manifest, economic_path=marks)


def quick_request(evidence):
    role = "development"
    rule = QuickEfficiencyRuleV1(HOUR, 2, .2, .8, 2 * HOUR)
    rule_access = AccessWitness(rule.identity, role, -4 * HOUR, -3 * HOUR, -3 * HOUR)
    bars = []
    for hour, close in enumerate((110., 120., 130., 120., 110.), start=-2):
        start, end = (hour - 1) * HOUR, hour * HOUR
        source = AccessWitness(f"example-close-{hour}", role, start, end, end)
        bars.append(QuickCloseV1(start, end, end, end, 1, close, source))
    cutoff = 3 * HOUR
    grants = (rule_access.manifest_id, *(bar.source.manifest_id for bar in bars))
    tape = build_quick_efficiency_tape(
        scope_id="example-market", bars=tuple(bars), rule=rule, rule_access=rule_access,
        access=AccessPolicy("example-tape", (role,), grants, cutoff, "diagnostic"),
    )
    source_binding = QuickSourceAccessV1.bind(evidence.manifest.identity, "nav", "1",
                                               role=role, start_ns=0, end_ns=cutoff, ready_ns=cutoff)
    account_grants = (evidence.manifest.identity, source_binding.witness.manifest_id)
    state_grants = tuple(tape.context.witness(row).manifest_id for row in tape.context.observations)
    access = AccessPolicy("example-review", (role,), grants + account_grants + state_grants, cutoff, "diagnostic")
    plan = APFPlan(asof_ns=cutoff, reporting_currency="USD", risk_numeraire="USD",
                   calendar="UTC_24x7", frequency_ns=HOUR, allowed_roles=("IS",))
    return dict(run=evidence.manifest.key, plan=plan, access=access, context=tape.context,
                source_dependencies=(source_binding,), path_kind="CONTINUOUS_ACCOUNT_ATTRIBUTION", outputs=OUTPUTS)


def run_example(output_root):
    root = Path(output_root)
    root.mkdir()
    evidence = completed_account()
    options = quick_request(evidence)
    export_evidence(evidence, root / "archive")
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    directory = QuantBTDiagnostics(DirectoryEvidenceSource(root / "archive"))
    dossier = memory.quick_dossier(**options)
    assert dossier == directory.quick_dossier(**options)
    data = dossier.data
    assert data["coverage"]["status"] == "PARTIAL"
    assert data["coverage"]["blocked"] == ["CLOSED_ACTION_RECOVERY"]
    analysis = data["analysis"]
    money = {row["label"]: row["net_pnl"] for row in analysis["state_net_pnl"]["states"]}
    assert isclose(money["EFFICIENT"], 18.8) and isclose(money["CHOP_LIKE"], -22.)
    episodes = analysis["episodes"]["episodes"]
    assert [episode["label"] for episode in episodes] == ["EFFICIENT", "CHOP_LIKE", "EFFICIENT"]
    assert isclose(episodes[-1]["opening_global_drawdown"], .2)
    assert memory.work["financial_replays"] == directory.work["financial_replays"] == 0

    # Pass the same exact reviewed input to the CLI. Keep export outside the archive.
    cli = dict(schema="quantbt.ri.quick_request.v1", access=asdict(options["access"]),
               context=asdict(options["context"]), source_dependencies=[asdict(x) for x in options["source_dependencies"]],
               path_kind=options["path_kind"], outputs=options["outputs"])
    for file, value in (("plan.json", asdict(options["plan"])), ("run.json", asdict(options["run"])),
                        ("quick-request.json", cli)):
        (root / file).write_text(json.dumps(value, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return dossier.export(root / "dossier")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", help="new directory for the synthetic archive and reports")
    print(run_example(parser.parse_args().output))
