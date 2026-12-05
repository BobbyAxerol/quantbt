"""The NEXT-00 issue #72 literal on the existing read-only APF surface."""

from dataclasses import asdict, replace
from hashlib import sha256
import json
import math
import subprocess
import sys

import pytest

from quantbt import QuantBTEndpoint
from quantbt.diagnostics.apf import (
    APFMandate,
    APFPlan,
    APFRecipe,
    DirectoryEvidenceSource,
    EvidenceError,
    InMemoryEvidenceSource,
    PortfolioBaseline,
    QuantBTDiagnostics,
    export_evidence,
)
from tests.apf_q12113.fixtures import reseal

from .fixtures import DAY, evidence


TRAIN_A = (.2, -.2, .2, -.2) + (0.,) * 13
TRAIN_B = (.4, .4, -.4, -.4) + (0.,) * 13
EVALUATION_A = (-.125, .125) * 8
EVALUATION_B = (.25, -.25) * 8


def comparison_inputs(train_a=TRAIN_A, train_b=TRAIN_B, evaluation_b=EVALUATION_B):
    capital = 1000.
    training_end = len(train_a) * DAY
    evaluation_end = training_end + len(EVALUATION_A) * DAY
    sources = (
        evidence("incumbent", train_a + EVALUATION_A, scale=capital),
        evidence("candidate", train_b + evaluation_b, scale=capital),
    )
    training = []
    for source, returns in zip(sources, (train_a, train_b), strict=True):
        original = evidence(source.manifest.key.run_id, returns, revision="1", scale=capital)
        data = original.record.data
        data["manifest"]["evidence_role"] = "IS"
        training.append(reseal(data))
    runs = tuple(bundle.manifest.key for bundle in sources)
    plan = APFPlan(
        evaluation_end, "USD", "USD", "UTC_24x7", DAY, purpose="CONTRIBUTION",
        allowed_roles=("strict_OOS",), allowed_stages=("research",),
    )
    baseline = PortfolioBaseline.from_dict(dict(
        schema="quantbt.apf_baseline.v1", baseline_id="issue-72", revision="1",
        available_at_ns=training_end, scope_id="issue-72", capital_source_digest="d" * 64,
        constituents=[dict(
            run_key=asdict(runs[0]), alpha_family_id="incumbent", allocated_capital=capital,
        )],
    ))
    request = dict(
        runs=runs, plan=plan, candidate=runs[1], baseline=baseline,
        analysis_recipe=APFRecipe(
            training_end, evaluation_end, "issue-72-literal", allocator="equal_weight",
            shrinkage=0., mi_bins=(-.5, 0., .5),
        ),
        mandate=APFMandate("diversifier", "proportional", capital, (0., .1), 0., 0., .001, .01, .01),
    )
    training_request = dict(
        runs=tuple(bundle.manifest.key for bundle in training),
        plan=replace(plan, asof_ns=training_end, purpose="POSITIONING", allowed_roles=("IS",)),
    )
    return (*sources, *training), request, training_request


def analyze(service, request, training_request):
    prefix = service.prepare_returns(**training_request)
    result = service.apf(training=prefix, **request)
    assert service.work["financial_replays"] == 0
    return result


def test_issue72_literal_risk_and_archive_cli_parity(tmp_path, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("read-only APF entered the execution owner")

    monkeypatch.setattr(QuantBTEndpoint, "simulate", unexpected_execution)
    sources, request, training_request = comparison_inputs()
    memory = QuantBTDiagnostics(InMemoryEvidenceSource(sources))
    original = analyze(memory, request, training_request)
    analysis = original.to_dict()["analysis"]
    pair = analysis["dependence"][0]["diagnostics"]["unconditional"]
    assert pair["pearson_simple"]["value"] == pytest.approx(-1.)
    assert pair["mutual_information"]["value"] == pytest.approx(math.log(2.))
    assert pair["mutual_information"]["unit"] == "nats"
    assert pair["mutual_information"]["n"] == 16
    allocator = analysis["allocator"]
    fit = allocator["fit"]
    assert fit["observations"] == 17
    assert fit["fit_available_at_ns"] == training_request["plan"].asof_ns
    assert fit["covariance"]["status"] == "PSD"
    assert fit["covariance"]["matrix"][0] == pytest.approx([.01, 0.], abs=1e-12)
    assert fit["covariance"]["matrix"][1] == pytest.approx([0., .04], abs=1e-12)
    assert fit["weights"]["weights"] == [.5, .5]
    assert allocator["risk"]["variance"] == pytest.approx(.0125)
    assert allocator["risk"]["variance_components"] == pytest.approx([.0025, .01])
    assert allocator["capital_risk"]["variance"] == pytest.approx(12_500.)
    assert analysis["score_or_capital_mutation"] is False
    assert analysis["support"]["joint_observations"] == 16
    inverse_recipe = replace(request["analysis_recipe"], allocator="inverse_vol")
    inverse = analyze(memory, request | {"analysis_recipe": inverse_recipe}, training_request)
    weights = inverse.to_dict()["analysis"]["allocator"]["fit"]["weights"]
    assert weights["weights"] == pytest.approx([2. / 3., 1. / 3.])
    assert weights["cash_weight"] == pytest.approx(0.)

    archive = tmp_path / "archive"
    archive.mkdir()
    for bundle in sources:
        key = bundle.manifest.key
        export_evidence(bundle, archive / f"{key.run_id}-{key.revision}")
    directory = QuantBTDiagnostics(DirectoryEvidenceSource(archive))
    assert analyze(directory, request, training_request).to_json() == original.to_json()

    future = evidence("candidate", TRAIN_B + EVALUATION_B + (.375,), revision="3", scale=1000.)
    export_evidence(future, archive / "candidate-3")
    assert analyze(directory, request, training_request).identity == original.identity
    assert directory.work["analysis_cache_hits"] == 1
    later_request = request | {
        "runs": (request["runs"][0], future.manifest.key),
        "candidate": future.manifest.key,
    }
    with pytest.raises(EvidenceError, match="absent or unavailable at the catalog cutoff"):
        analyze(directory, later_request, training_request)
    assert directory.work["analysis_cache_hits"] == 1

    args = [sys.executable, "-B", "-m", "quantbt.diagnostics.apf", "--root", str(archive)]
    config = {
        "plan": asdict(request["plan"]),
        "analysis-recipe": asdict(request["analysis_recipe"]),
        "baseline": request["baseline"].record.data,
        "mandate": asdict(request["mandate"]),
        "training": {
            "roots": [str(archive)],
            "runs": [asdict(key) for key in training_request["runs"]],
            "plan": asdict(training_request["plan"]),
        },
    }
    for name, value in config.items():
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(value, allow_nan=False), encoding="utf-8")
        args.extend((f"--{name}", str(path)))
    for key in request["runs"]:
        args.extend(("--run", json.dumps(asdict(key))))
    args.extend(("--candidate", json.dumps(asdict(request["candidate"]))))
    output = tmp_path / "dossier"
    args.extend(("--output", str(output)))
    process = subprocess.run(args, capture_output=True, check=True, timeout=30)
    assert process.stdout == original.to_json().encode() + b"\n"
    assert (output / "report.json").read_bytes() == original.to_json().encode()
    assert (output / "report.md").read_text(encoding="utf-8") == original.markdown()
    marker = json.loads((output / "COMMITTED").read_bytes())
    assert marker == {
        name: sha256((output / name).read_bytes()).hexdigest()
        for name in ("report.json", "report.md")
    }


def test_issue72_negative_contribution_and_zero_variance_are_distinct():
    hedge = tuple(-2 * value for value in TRAIN_A)
    sources, request, training_request = comparison_inputs(train_b=hedge)
    service = QuantBTDiagnostics(InMemoryEvidenceSource(sources))
    analysis = analyze(service, request, training_request).to_dict()["analysis"]
    risk = analysis["allocator"]["risk"]
    assert risk["variance"] == pytest.approx(.0025)
    assert risk["variance_components"] == pytest.approx([-.0025, .005])

    zero_training = (0.,) * len(TRAIN_A)
    sources, request, training_request = comparison_inputs(
        train_a=zero_training, train_b=zero_training, evaluation_b=(0.,) * len(EVALUATION_B),
    )
    service = QuantBTDiagnostics(InMemoryEvidenceSource(sources))
    analysis = analyze(service, request, training_request).to_dict()["analysis"]
    metrics = analysis["dependence"][0]["diagnostics"]["unconditional"]
    assert metrics["pearson_simple"]["value"] is None
    assert metrics["pearson_simple"]["reason"] == "CONSTANT_SERIES"
    assert metrics["mutual_information"]["value"] == 0.
    risk = analysis["allocator"]["risk"]
    assert risk["status"] == "UNDEFINED_ZERO_VARIANCE"
    assert risk["variance"] == 0.
    assert risk["volatility_components"] is None


def test_issue72_refuses_incomplete_census_and_blocks_incomplete_common_calendar():
    sources, request, training_request = comparison_inputs()
    missing = tuple(bundle for bundle in sources if bundle.manifest.key != request["candidate"])
    with pytest.raises(EvidenceError, match="absent or unavailable at the catalog cutoff"):
        analyze(QuantBTDiagnostics(InMemoryEvidenceSource(missing)), request, training_request)

    altered = sources[1].record.data
    altered["tables"]["economic_path"][20]["status"] = "STALE"
    service = QuantBTDiagnostics(InMemoryEvidenceSource((sources[0], reseal(altered), *sources[2:])))
    analysis = analyze(service, request, training_request).to_dict()["analysis"]
    assert analysis["support"]["complete_calendar"] is False
    assert analysis["contribution"]["status"] == "BLOCKED"
    assert analysis["allocator"]["status"] == "UNAVAILABLE"
    assert analysis["dependence"][0]["diagnostics"]["lags"]["status"] == "BLOCKED"
