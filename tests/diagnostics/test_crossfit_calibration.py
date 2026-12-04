"""Registered finite controls for both chronological cross-fit sensitivities."""

from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import pytest

from quantbt.diagnostics import AccessPolicy, bind_regime_evidence_source
from quantbt.diagnostics.decisions.crossfit import PLAN_V2
from quantbt.diagnostics.decisions.crossfit_blocks import EVIDENCE_V2
from quantbt.diagnostics.decisions.report import ResearchDecisionReport
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record


REGISTRATION = json.loads(
    (Path(__file__).resolve().parents[2] / "docs/upgrades/ri/ri-crossfit-calibration-registration.json").read_bytes()
)


def _paths(seed):
    domain = REGISTRATION["seed_domain"]
    hashes = [sha256(f"{domain}|{seed}|{block}".encode()).digest()
              for block in range(REGISTRATION["clusters"])]
    relative_signs = [1 if digest[0] & 1 else -1 for digest in hashes]
    common_shocks = [2 if digest[1] & 1 else -2 for digest in hashes]
    return relative_signs, common_shocks


def _case(directory, profile, seed):
    config = REGISTRATION
    clock = config["windows_ns"]
    warm = config["training_only_clusters"]
    dominant = profile == "dominant"
    effect = config["alternatives_units"]["strong" if dominant else profile]
    signs, common = _paths(seed)
    coefficients = [effect + config["relative_shock_units"] * sign for sign in signs]
    bank = ["anchor", "specialist"]
    if dominant:
        bank.append("dominant")
    origins, blocks, observations = [], [], []
    scale = config["utility_scale"]
    cluster_size = config["outcomes_per_cluster"]
    for block, (coefficient, shock) in enumerate(zip(coefficients, common, strict=True)):
        ids = []
        for index, orientation in enumerate((1, -1)):
            key = f"origin-{block * cluster_size + index}"
            ids.append(key)
            start = len(origins) * clock["spacing"]
            end = start + clock["horizon"]
            origins.append(dict(id=key, start_ns=start, end_ns=end, market_block=f"market-{block}"))
            base = 3 + shock + orientation
            units = [base, base + orientation * coefficient]
            if dominant:
                units.append(base + config["dominant_advantage_units"])
            observations.append(dict(origin_id=key, state="A" if orientation > 0 else "B",
                state_known_ns=start - 1, candidates=[
                    dict(id=candidate, status="COMPLETE", utility=value / scale,
                         available_ns=end + 1, source=f"synthetic-{seed}-{key}-{candidate}")
                    for candidate, value in zip(bank, units, strict=True)
                ]))
        if block >= warm:
            blocks.append(dict(id=f"outer-{block}", fit_cutoff_ns=start - clock["spacing"], evaluation_ids=ids))
    economics = dict(contract_id="common-synthetic-net", currency="USD", opening_capital=100,
                     horizon_ns=clock["horizon"])
    plan = dict(schema=PLAN_V2, bank=f"bank-{profile}", ledger="synthetic-paired-outer",
        partition="two-known-states", metric="net_simple_mean.v1", candidates=bank, origins=origins,
        blocks=blocks, economics=economics, embargo_ns=clock["embargo"], **config["frozen_choices"])
    evidence = dict(schema=EVIDENCE_V2, plan_id=Record.of(plan).identity, economics=economics,
                    outcomes=observations)
    end = origins[-1]["end_ns"]
    ready = end + 2
    sources = []
    for name, payload, steps in (("plan", plan, (-2, -1, -1)), ("evidence", evidence, (0, end, ready))):
        record = Record.of(payload)
        path = directory / f"{name}.json"
        path.write_text(record.payload)
        witness = bind_regime_evidence_source(record.identity, role=config["role"],
            start_ns=steps[0], end_ns=steps[1], ready_ns=steps[2])
        sources.append(Source(name, str(path), record.identity, path.stat().st_size, witness))
    access = AccessPolicy("registered-crossfit-calibration", (config["role"],),
                          tuple(row.witness.manifest_id for row in sources), ready, "diagnostic")
    catalog = EvidenceCatalog(tuple(sources), access)
    report = ResearchDecisionReport.compare_crossfit(
        catalog=catalog, plan_ref=catalog.ref("plan"), evidence_ref=catalog.ref("evidence"), access=access,
        maximum_rows=config["budget"]["max_read_rows"], maximum_bytes=config["budget"]["max_report_bytes"],
    )
    return report, coefficients


def _paired_market_units(coefficients, outer, omit_train=None, dominant=False):
    if dominant:
        return 0, 0
    past_total = sum(value for i, value in enumerate(coefficients[:outer]) if i != omit_train)
    observed = coefficients[outer]
    return (observed if past_total > 0 else 0, -observed if past_total < 0 else 0)


def _reference(coefficients, dominant=False):
    warm = REGISTRATION["training_only_clusters"]
    outer = range(warm, len(coefficients))
    original = [_paired_market_units(coefficients, index, dominant=dominant) for index in outer]
    mean = Fraction(sum(map(sum, original)), 2 * len(outer))
    fixed, refit = [], []
    for omit in range(len(coefficients)):
        include = [index for index in outer if index != omit]
        count = 2 * len(include)
        fixed.append(Fraction(sum(sum(original[index - warm]) for index in include), count))
        refit.append(Fraction(sum(sum(_paired_market_units(coefficients, index, omit, dominant))
                                  for index in include), count))
    return mean, fixed, refit, original


def _promotes(mean, fixed, refit, minimum):
    return mean >= minimum and min(fixed) > 0 and min(refit) > 0


@pytest.mark.parametrize("profile", ["null", "weak", "strong", "dominant"])
def test_registered_distribution_matches_independent_integer_reference(profile, tmp_path):
    config = REGISTRATION
    scale = config["utility_scale"]
    minimum = Fraction(config["decision"]["minimum_mean_gap_units"])
    count = config["seed_count"]
    digest = sha256()
    promotions = 0
    for seed in range(config["seed_start"], config["seed_start"] + count):
        report, coefficients = _case(tmp_path, profile, seed)
        data = report.data
        mean, fixed, refit, outer = _reference(coefficients, dominant=profile == "dominant")
        summary = data["summary"]
        assert summary["matched"] == summary["registered"] == 2 * len(outer)
        assert summary["full_origin_signed_gap"] == pytest.approx(float(mean / scale), abs=1e-15)
        for index, (block, pair) in enumerate(zip(data["blocks"], outer, strict=True),
                                               start=config["training_only_clusters"]):
            assert block["status"] == "FIT_READ"
            if profile == "dominant":
                assert block["static_winner"] == "dominant"
                assert block["state_winners"] == dict.fromkeys(("A", "B", "UNKNOWN"), "dominant")
            else:
                past_total = sum(coefficients[:index])
                assert block["static_winner"] == "anchor"
                assert block["state_winners"] == {
                    "A": "specialist" if past_total > 0 else "anchor",
                    "B": "specialist" if past_total < 0 else "anchor",
                    "UNKNOWN": "anchor",
                }
            assert [row["signed_gap"] for row in block["evaluation_rows"]] == [value / scale for value in pair]
        for name, expected in (("fixed_fit", fixed), ("refit", refit)):
            response = data[name]
            assert response["status"] == "OBSERVED"
            assert [item["omitted_market_block"] for item in response["deletions"]] == [
                f"market-{j}" for j in range(config["clusters"])
            ]
            actual = [item["full_origin_signed_gap"] for item in response["deletions"]]
            assert actual == pytest.approx([float(value / scale) for value in expected], abs=1e-15)
            assert response["range"] == pytest.approx([float(min(expected) / scale), float(max(expected) / scale)],
                                                       abs=1e-15)
        # The threshold sits on a binary grid. The fractional oracle and the
        # report rule must reach the same decision for every frozen case.
        observed = _promotes(summary["full_origin_signed_gap"], data["fixed_fit"]["range"],
                            data["refit"]["range"], float(minimum / scale))
        assert observed == _promotes(mean, fixed, refit, minimum)
        promotions += observed
        digest.update(report.payload.encode())
    if profile == "null":
        assert promotions <= config["decision"]["registered_null_maximum_promotions"]
    elif profile == "strong":
        assert promotions >= config["decision"]["registered_strong_minimum_promotions"]
    elif profile == "dominant":
        assert promotions == 0
    print(f"CROSSFIT_CALIBRATION {profile} {count} {promotions} {digest.hexdigest()}")


def test_exhaustive_null_reference_qualifies_registered_rule():
    config = REGISTRATION
    minimum = Fraction(config["decision"]["minimum_mean_gap_units"])
    magnitude = config["relative_shock_units"]
    count = 0
    vectors = 0
    for values in product((-magnitude, magnitude), repeat=config["clusters"]):
        mean, fixed, refit, _ = _reference(values)
        count += _promotes(mean, fixed, refit, minimum)
        vectors += 1
    assert vectors == config["budget"]["null_oracle_vectors_per_role"]
    assert 0 < count <= config["decision"]["exact_null_maximum_promotions"]
    print(f"CROSSFIT_CALIBRATION exact-null {vectors} {count}")
