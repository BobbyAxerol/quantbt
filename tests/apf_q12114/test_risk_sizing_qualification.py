"""Bounded public, source-only controls for declared APF gross-risk sizing."""

from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict, replace
import json
import math

import pytest

from quantbt.diagnostics.apf import (
    APFMandate, APFRecipe, APFRiskComparisonV1, EvidenceBudget, EvidenceError,
    InMemoryEvidenceSource, PortfolioBaseline, QuantBTDiagnostics, ResourceLimit,
)
from tests.apf_q12113.fixtures import DAY, plan, reseal
from .fixtures import evidence


POLICY_DIGEST = "d" * 64
CAPITAL_SOURCE = "declared-capital-snapshot"
EXPOSURE_SOURCE = "declared-gross-snapshot"
MATCHED = "MATCHED_DECLARED_GROSS_BASIS"
DIFFERENT = "DIFFERENT_AS_RUN_RISK_SIZING"
REPLAY_REQUIRED = "RISK_STANDARDIZATION_OR_ACTUAL_JOINT_REPLAY_REQUIRED"
BUDGET = EvidenceBudget(
    max_runs=2, max_rows=128, max_scan_entries=2, max_manifest_bytes=16 * 1024,
    max_artifact_bytes=64 * 1024, max_total_bytes=256 * 1024,
    cache_bytes=512 * 1024,
)


def _row(table, time, value, *, scope, available=None, **changes):
    row = dict(
        schema=("quantbt.apf.capital_risk_observation.v1" if table == "capital"
                else "quantbt.apf.gross_exposure_observation.v1"),
        time_ns=time, available_at_ns=time if available is None else available,
        scope_id=scope, currency="USD", revision="risk-1",
        source_id=CAPITAL_SOURCE if table == "capital" else EXPOSURE_SOURCE,
    )
    if table == "capital":
        row["capital"] = value
    else:
        row.update(gross_notional=value, measure_id="gross_notional_v1",
                   sizing_policy_digest=POLICY_DIGEST)
    row.update(changes)
    return row


def _bundle(run="a", *, returns=(.5, -.5), capitals=(100, 150), gross=(100, 150),
            sizing_policy=POLICY_DIGEST):
    data = evidence(run, returns, scale=100.).record.data
    data["manifest"]["source_revisions"].extend(
        dict(source_id=source, revision="risk-1", kind="capital",
             depends_on=[], independent=True)
        for source in (CAPITAL_SOURCE, EXPOSURE_SOURCE)
    )
    for table, values in (("capital", capitals), ("exposure", gross)):
        if values is not None:
            data["tables"][table] = [
                _row(table, i * DAY, value, scope=run,
                     **({"sizing_policy_digest": sizing_policy} if table == "exposure" else {}))
                for i, value in enumerate(values)
            ]
    return reseal(data)


def _owner(*bundles):
    return QuantBTDiagnostics(InMemoryEvidenceSource(bundles, budget=BUDGET), budget=BUDGET)


def _options(bundles, **changes):
    result = dict(
        runs=tuple(b.manifest.key for b in bundles),
        plan=plan(asof_ns=max(b.manifest.record.data["clock"]["end_ns"] for b in bundles),
                  frequency_ns=DAY),
        risk_comparison=APFRiskComparisonV1(maximum_age_ns=DAY),
    )
    result.update(changes)
    return result


def _risk(result):
    return result.to_dict()["comparability"]["risk_comparison"]


def _run(result, run="a"):
    return next(r for r in _risk(result)["runs"] if r["run_key"]["run_id"] == run)


def _pair(result):
    return result.to_dict()["comparability"]["pairs"][0]


def _cache_state(owner):
    return dict(owner.work), owner.retained_cache_bytes


def _assert_public(result):
    full = _risk(result)
    public = result.to_dict(public=True)["risk_comparison"]
    assert public["schema"] == full["schema"]
    assert public["counts"] == full["counts"]
    assert public["requested_intervals"] == sum(r["requested_intervals"] for r in full["runs"])
    assert public["supported_intervals"] == sum(r["supported_intervals"] for r in full["runs"])
    encoded = json.dumps(public, allow_nan=False)
    for field in ("policy_id", "sizing_policy_digest", "source_id", "revision", "runs"):
        assert '"' + field + '"' not in encoded
    for value in (POLICY_DIGEST, CAPITAL_SOURCE, EXPOSURE_SOURCE, full["policy_id"]):
        assert value not in encoded
    assert json.loads(result.to_json())["comparability"]["risk_comparison"] == full
    assert "Risk-Sizing Qualification" in result.markdown()


def test_policy_is_frozen_keyword_only_versioned_and_content_identified():
    policy = APFRiskComparisonV1(maximum_age_ns=0)
    assert asdict(policy) == dict(maximum_age_ns=0, measure_id="gross_notional_v1",
                                 maximum_rows=32768, schema_version=1)
    with pytest.raises(TypeError):
        APFRiskComparisonV1(0)
    with pytest.raises(TypeError):
        APFRiskComparisonV1(maximum_age_ns=0, schema_version=1)
    with pytest.raises(FrozenInstanceError):
        policy.maximum_age_ns = 1
    identities = {policy.identity, replace(policy, maximum_age_ns=1).identity,
                  replace(policy, measure_id="other-declared-measure").identity,
                  replace(policy, maximum_rows=200000).identity}
    assert len(identities) == 4
    assert replace(policy).identity == policy.identity
    for changes in ({"measure_id": "x" * 129}, {"measure_id": 1}, {"maximum_rows": True}):
        with pytest.raises(EvidenceError):
            replace(policy, **changes)


@pytest.mark.parametrize("changes", [
    {"maximum_age_ns": -1}, {"maximum_age_ns": True}, {"maximum_age_ns": .5},
    {"measure_id": ""}, {"maximum_rows": 0}, {"maximum_rows": 200001},
])
def test_policy_rejects_invalid_values(changes):
    with pytest.raises(EvidenceError):
        APFRiskComparisonV1(**(dict(maximum_age_ns=DAY) | changes))


def test_public_entries_require_the_exact_policy_type_before_cache_mutation():
    class DerivedPolicy(APFRiskComparisonV1):
        pass

    bundles = (_bundle(), _bundle("b"))
    owner, options = _owner(*bundles), _options(bundles)
    owner.prepare_returns(**options)
    before = _cache_state(owner)
    with pytest.raises(TypeError):
        DerivedPolicy(maximum_age_ns=DAY)
    for invalid in ({"maximum_age_ns": DAY}, object(), object.__new__(DerivedPolicy)):
        for endpoint in (owner.prepare_returns, owner.apf):
            with pytest.raises(TypeError):
                endpoint(**(options | {"risk_comparison": invalid}))
            assert _cache_state(owner) == before


def test_policy_tampering_is_revalidated_even_after_a_warm_request():
    bundles = (_bundle(), _bundle("b"))
    owner, options = _owner(*bundles), _options(bundles)
    owner.prepare_returns(**options)
    before = _cache_state(owner)
    for field, value in (("schema_version", 2), ("schema_version", True),
                         ("maximum_age_ns", -1), ("maximum_rows", 0), ("measure_id", None)):
        invalid = replace(options["risk_comparison"])
        object.__setattr__(invalid, field, value)
        with pytest.raises(EvidenceError):
            _ = invalid.identity
        for endpoint in (owner.prepare_returns, owner.apf):
            with pytest.raises(EvidenceError):
                endpoint(**(options | {"risk_comparison": invalid}))
            assert _cache_state(owner) == before


def test_none_preserves_legacy_json_markdown_snapshot_identity_and_panel_cache():
    bundles = (_bundle(), _bundle("b"))
    owner, options = _owner(*bundles), _options(bundles)
    options.pop("risk_comparison")
    legacy = owner.prepare_returns(**options)
    for endpoint, explicit_none in ((owner.prepare_returns, True), (owner.apf, False), (owner.apf, True)):
        other = endpoint(**(options | ({"risk_comparison": None} if explicit_none else {})))
        assert other.identity == legacy.identity
        assert other.to_json() == legacy.to_json()
        assert other.to_json(public=True) == legacy.to_json(public=True)
        assert other.markdown() == legacy.markdown()
    assert "risk_comparison" not in legacy.to_dict()["comparability"]
    assert "risk_comparison" not in legacy.to_dict(public=True)
    assert "Risk-Sizing Qualification" not in legacy.markdown()
    assert owner.work["normalizations"] == 2 and owner.work["cache_hits"] == 6


def test_matched_declared_basis_keeps_raw_returns_and_discloses_limited_support():
    bundles = (_bundle(), _bundle("b"))
    owner, options = _owner(*bundles), _options(bundles)
    legacy = owner.prepare_returns(**(options | {"risk_comparison": None}))
    result = owner.prepare_returns(**options)
    risk, pair = _risk(result), _pair(result)
    assert risk["schema"] == "quantbt.apf_risk_comparison.v1"
    assert risk["policy_id"] == options["risk_comparison"].identity
    assert risk["measure_id"] == "gross_notional_v1" and risk["maximum_age_ns"] == DAY
    assert risk["counts"] == {MATCHED: 1, DIFFERENT: 0, "UNAVAILABLE": 0}
    assert risk["limitations"]
    assert pair["risk_qualification"] == dict(
        status=MATCHED, requested_intervals=2, supported_intervals=2, unsupported_intervals=0,
        ratio_difference_intervals=0, policy_difference_intervals=0,
        capital_difference_intervals=0, reasons=[])
    assert pair["status"] == "SUPPORTED_COMPARISON" and not pair["warnings"]
    for run in risk["runs"]:
        assert run["supported_intervals"] == run["requested_intervals"] == 2
        assert run["ratio_min"] == run["ratio_max"] == 1
        assert [r["period_start_ns"] for r in run["observations"]] == [0, DAY]
        assert [r["period_end_ns"] for r in run["observations"]] == [DAY, 2 * DAY]
        for row in run["observations"]:
            assert row["status"] == "SUPPORTED" and row["ratio"] == 1 and not row["reasons"]
            assert row["capital_observation"]["source_id"] == CAPITAL_SOURCE
            assert row["exposure_observation"]["source_id"] == EXPOSURE_SOURCE
    assert result.to_dict()["series"] == legacy.to_dict()["series"]
    assert result.to_dict()["snapshot_id"] == legacy.to_dict()["snapshot_id"]
    assert result.to_dict()["plan_id"] == legacy.to_dict()["plan_id"]
    _assert_public(result)


def test_exact_decimal_equal_ratios_do_not_hide_different_capital_histories():
    bundles = (_bundle(capitals=(.3, .6), gross=(.1, .2)),
               _bundle("b", capitals=(.6, 1.2), gross=(.2, .4)))
    result = _owner(*bundles).prepare_returns(**_options(bundles))
    qualification = _pair(result)["risk_qualification"]
    assert qualification["status"] == MATCHED
    assert qualification["ratio_difference_intervals"] == 0
    assert qualification["capital_difference_intervals"] == 2
    assert [r["capital_observation"]["capital"] for r in _run(result)["observations"]] == [.3, .6]
    assert [r["capital_observation"]["capital"] for r in _run(result, "b")["observations"]] == [.6, 1.2]


@pytest.mark.parametrize("difference", ["ratio", "policy"])
def test_ratio_or_policy_difference_is_not_epsilon_equalized_or_log_standardized(difference):
    amount = 10**18
    bundles = (_bundle(capitals=(amount, amount), gross=(amount, amount)),
               _bundle("b", capitals=(amount, amount),
                       gross=(amount + (difference == "ratio"),) * 2,
                       sizing_policy="e" * 64 if difference == "policy" else POLICY_DIGEST))
    result = _owner(*bundles).prepare_returns(**_options(bundles))
    pair, qualification = _pair(result), _pair(result)["risk_qualification"]
    assert qualification["status"] == DIFFERENT
    assert qualification["requested_intervals"] == qualification["supported_intervals"] == 2
    assert qualification["unsupported_intervals"] == 0
    assert qualification["ratio_difference_intervals"] == (2 if difference == "ratio" else 0)
    assert qualification["policy_difference_intervals"] == (2 if difference == "policy" else 0)
    assert qualification["capital_difference_intervals"] == 0
    assert qualification["reasons"] and pair["warnings"]
    assert pair["status"] == "DESCRIPTIVE_ONLY" and REPLAY_REQUIRED not in pair["reasons"]
    # The ratio case has coincident floats but unequal declared decimal products.
    assert all(r["ratio"] == 1 for run in _risk(result)["runs"] for r in run["observations"])
    assert _risk(result)["counts"][DIFFERENT] == 1


@pytest.mark.parametrize("case", [
    "missing_capital", "missing_exposure", "zero_capital", "negative_capital", "stale",
    "currency", "measure", "underflow", "overflow",
])
def test_unsupported_basis_is_unavailable_not_a_zero_or_matching_ratio(case):
    left, right = _bundle(), _bundle("b")
    data = right.record.data
    if case.startswith("missing_"):
        data["tables"].pop(case.removeprefix("missing_"))
    elif case in {"zero_capital", "negative_capital", "underflow", "overflow"}:
        capital = {"zero_capital": 0, "negative_capital": -1,
                   "underflow": 1e300, "overflow": 1e-300}[case]
        capital_rows = (data["tables"]["capital"][-1:]
                        if case in {"zero_capital", "negative_capital"}
                        else data["tables"]["capital"])
        for row in capital_rows:
            row["capital"] = capital
        if case in {"underflow", "overflow"}:
            for row in data["tables"]["exposure"]:
                row["gross_notional"] = 1e-300 if case == "underflow" else 1e300
    elif case == "stale":
        for table in ("capital", "exposure"):
            data["tables"][table] = data["tables"][table][:1]
    elif case == "currency":
        for row in data["tables"]["capital"]:
            row["currency"] = "USDT"
    else:
        for row in data["tables"]["exposure"]:
            row["measure_id"] = "different_measure_v1"
    right = reseal(data)
    bundles = (left, right)
    options = _options(bundles, risk_comparison=APFRiskComparisonV1(maximum_age_ns=0))
    result = _owner(*bundles).prepare_returns(**options)
    supported = 1 if case in {"stale", "zero_capital", "negative_capital"} else 0
    run, pair = _run(result, "b"), _pair(result)
    qualification = pair["risk_qualification"]
    assert qualification["status"] == "UNAVAILABLE"
    assert qualification["requested_intervals"] == 2
    assert qualification["supported_intervals"] == run["supported_intervals"] == supported
    assert qualification["unsupported_intervals"] == 2 - supported
    assert qualification["ratio_difference_intervals"] == qualification["policy_difference_intervals"] == 0
    assert qualification["reasons"] and pair["warnings"]
    for row in run["observations"][supported:]:
        assert row["status"] == "UNAVAILABLE" and row["ratio"] is None and row["reasons"]
    if not supported:
        assert run["ratio_min"] is run["ratio_max"] is None
    if case in {"zero_capital", "negative_capital"}:
        assert run["observations"][1]["capital_observation"]["capital"] <= 0
    if case in {"underflow", "overflow"}:
        reason = "GROSS_CAPITAL_RATIO_UNREPRESENTABLE" if case == "underflow" else "GROSS_CAPITAL_RATIO_NONFINITE"
        assert reason in qualification["reasons"]
    assert _risk(result)["counts"]["UNAVAILABLE"] == 1
    _assert_public(result)
    contribution = _owner(*bundles).prepare_returns(
        **(options | {"plan": replace(options["plan"], purpose="CONTRIBUTION")}))
    assert REPLAY_REQUIRED in _pair(contribution)["reasons"]
    assert _pair(contribution)["status"] == "BLOCKED_COMPARISON"


@pytest.mark.parametrize("table,changes", [
    ("capital", {"schema": "quantbt.apf.capital_risk_observation.v2"}),
    ("exposure", {"schema": "quantbt.apf.gross_exposure_observation.v2"}),
    ("exposure", {"scope_id": "aggregate-other-account"}),
    ("capital", {"source_id": "undeclared-source"}),
    ("exposure", {"source_id": "nav"}),
    ("capital", {"revision": "risk-2"}),
    ("exposure", {"revision": "risk-2"}),
    ("capital", {"capital": True}),
    ("exposure", {"gross_notional": -1}),
    ("exposure", {"sizing_policy_digest": "not-a-digest"}),
])
def test_malformed_even_future_rows_reject_before_warm_cache_mutation(table, changes):
    bundles = (_bundle(), _bundle("b"))
    owner, options = _owner(*bundles), _options(bundles)
    owner.prepare_returns(**options)
    before = _cache_state(owner)
    data = bundles[1].record.data
    row = data["tables"][table][-1]
    row.update(time_ns=10 * DAY, available_at_ns=10 * DAY)
    row.update(changes)
    owner.source = InMemoryEvidenceSource((bundles[0], reseal(data)), budget=BUDGET)
    for endpoint in (owner.prepare_returns, owner.apf):
        with pytest.raises(EvidenceError):
            endpoint(**options)
        assert _cache_state(owner) == before


def test_exact_row_fields_and_two_clock_types_are_required_without_fallback():
    bundles = (_bundle(), _bundle("b"))
    for table in ("capital", "exposure"):
        for defect in ("extra", "missing", "boolean_time", "float_availability", "early_availability"):
            data = bundles[1].record.data
            row = data["tables"][table][-1]
            if defect == "extra":
                row["inferred_leverage"] = 1
            elif defect == "missing":
                row.pop("currency")
            elif defect == "boolean_time":
                row["time_ns"] = True
            elif defect == "float_availability":
                row["available_at_ns"] = float(DAY)
            else:
                row["available_at_ns"] = DAY - 1
            changed = (bundles[0], reseal(data))
            owner = _owner(*changed)
            with pytest.raises(EvidenceError):
                owner.prepare_returns(**_options(changed))
            assert owner.retained_cache_bytes == owner.work["normalizations"] == 0


@pytest.mark.parametrize("table", ["capital", "exposure"])
def test_duplicate_two_clock_observations_are_conflicts_not_source_tiebreaks(table):
    original = _bundle()
    data = original.record.data
    duplicate = deepcopy(data["tables"][table][0])
    duplicate["source_id"] = "alternative-snapshot"
    data["manifest"]["source_revisions"].append(dict(
        source_id="alternative-snapshot", revision="risk-1", kind="capital",
        depends_on=[], independent=True))
    data["tables"][table].append(duplicate)
    changed = reseal(data)
    owner = _owner(changed)
    with pytest.raises(EvidenceError):
        owner.prepare_returns(**_options((changed,)))
    assert owner.retained_cache_bytes == owner.work["normalizations"] == 0


def test_future_corrections_preserve_early_selections_and_carry_only_declared_age():
    original = _bundle(returns=(.1,) * 4, gross=(100, 300))
    data = original.record.data
    for table, correction, future in (("capital", 300, 200), ("exposure", 1500, 600)):
        data["tables"][table].extend([
            _row(table, DAY, correction, scope="a", available=2 * DAY),
            _row(table, 3 * DAY, future, scope="a"),
            _row(table, 9 * DAY, 999, scope="a"),
            _row(table, 0, 99999, scope="a", available=2 * DAY),
        ])
    original = reseal(data)
    owner = _owner(original)
    options = _options((original,), risk_comparison=APFRiskComparisonV1(maximum_age_ns=DAY))
    first = owner.prepare_returns(**options)
    before = _run(first)["observations"]
    assert [r["ratio"] for r in before] == [1, 2, 5, 3]
    assert before[1]["capital_observation"]["available_at_ns"] == DAY
    assert before[2]["capital_observation"]["available_at_ns"] == 2 * DAY
    changed = original.record.data
    changed["tables"]["capital"][2]["capital"] = 600
    changed["tables"]["exposure"][2]["gross_notional"] = 6000
    changed["tables"]["exposure"][3]["gross_notional"] = 800
    changed["tables"]["exposure"][4]["gross_notional"] = 12345
    corrected = reseal(changed)
    owner.source = InMemoryEvidenceSource((corrected,), budget=BUDGET)
    second = owner.prepare_returns(**options)
    after = _run(second)["observations"]
    assert before[:2] == after[:2]
    assert [r["ratio"] for r in after] == [1, 2, 10, 4]
    assert first.identity != second.identity
    for field in ("rows", "metrics"):
        assert first.to_dict()["series"][0]["panel"][field] == second.to_dict()["series"][0]["panel"][field]
    assert owner.work["normalizations"] == 2
    expired = owner.prepare_returns(**(options | {"risk_comparison": APFRiskComparisonV1(maximum_age_ns=0)}))
    assert _run(expired)["observations"][2]["ratio"] is None
    assert _run(expired)["observations"][2]["status"] == "UNAVAILABLE"


def test_row_budget_includes_inputs_runs_pairs_and_potential_intervals_without_truncation():
    bundles = (_bundle(), _bundle("b"))
    owner, options = _owner(*bundles), _options(bundles)
    owner.prepare_returns(**options)
    before = _cache_state(owner)
    # Eight source rows + two runs + one pair + four run intervals + two pair intervals.
    for maximum in (1, 16):
        with pytest.raises(ResourceLimit):
            owner.prepare_returns(**(options | {
                "risk_comparison": APFRiskComparisonV1(maximum_age_ns=DAY, maximum_rows=maximum)}))
        assert _cache_state(owner) == before
    result = owner.prepare_returns(**(options | {
        "risk_comparison": APFRiskComparisonV1(maximum_age_ns=DAY, maximum_rows=17)}))
    assert [r["requested_intervals"] for r in _risk(result)["runs"]] == [2, 2]
    assert _pair(result)["risk_qualification"]["requested_intervals"] == 2


def test_caller_mutation_cannot_poison_retained_risk_or_make_zero_gross_unavailable():
    bundles = (_bundle(gross=(0, 0)), _bundle("b", gross=(0, 0)))
    owner, options = _owner(*bundles), _options(bundles)
    first = owner.prepare_returns(**options)
    payload, identity = first.to_json(), first.identity
    detached = first.to_dict()
    detached["comparability"]["risk_comparison"]["runs"][0]["observations"][0]["ratio"] = 99
    detached["comparability"]["pairs"][0]["risk_qualification"]["status"] = "RISK_EQUIVALENT"
    source_copy = bundles[0].record.data
    source_copy["tables"]["capital"][0]["capital"] = -1
    again = owner.prepare_returns(**options)
    assert first.to_json() == again.to_json() == payload and again.identity == identity
    assert _pair(again)["risk_qualification"]["status"] == MATCHED
    for run in _risk(again)["runs"]:
        assert run["ratio_min"] == run["ratio_max"] == 0
        assert all(row["status"] == "SUPPORTED" and row["ratio"] == 0 for row in run["observations"])


def test_public_dossier_keeps_plus_minus_fifty_mixture_and_blocks_unstandardized_contribution():
    bundles = (
        _bundle(returns=(.5, -.5, .25, -.2), capitals=(100, 150, 75, 93.75),
                gross=(100, 300, 150, 93.75)),
        _bundle("b", returns=(-.5, .5, -.25, .2), capitals=(100, 50, 75, 56.25),
                gross=(200, 50, 225, 112.5)),
    )
    owner, options = _owner(*bundles), _options(bundles)
    options["plan"] = replace(options["plan"], purpose="CONTRIBUTION")
    raw = owner.prepare_returns(**(options | {"risk_comparison": None}))
    options.update(
        candidate=bundles[1].manifest.key,
        analysis_recipe=APFRecipe(0, 4 * DAY, "declared-risk-short-v1", min_pair=2,
            rolling_window=2, lags=(0,), tail_mass=.5, min_tail_mass=1., block_size=2,
            min_blocks=2, draws=8, mi_bins=(-1., 0., 1.)),
        baseline=PortfolioBaseline.from_dict(dict(schema="quantbt.apf_baseline.v1",
            baseline_id="declared-risk-baseline", revision="1", available_at_ns=0,
            scope_id="fund", capital_source_digest="f" * 64,
            constituents=[dict(run_key=asdict(bundles[0].manifest.key), alpha_family_id="a",
                               allocated_capital=100.)])),
        mandate=APFMandate("diversifier", "proportional", 100., (0., .5), 0., 0., 0., 0., 0.),
    )
    result = owner.apf(**options)
    data, pair = result.to_dict(), _pair(result)
    assert data["series"] == raw.to_dict()["series"]
    rows = [s["panel"]["rows"][1:] for s in data["series"]]
    assert [r["simple_net_return"] for r in (rows[0][0], rows[1][0])] == [.5, -.5]
    simple_mix = [.5 * a["simple_net_return"] + .5 * b["simple_net_return"]
                  for a, b in zip(*rows)]
    assert simple_mix == pytest.approx([0., 0., 0., 0.], abs=1e-14)
    log_mix = .5 * rows[0][0]["log_net_return"] + .5 * rows[1][0]["log_net_return"]
    assert log_mix == pytest.approx(.5 * math.log(.75), abs=1e-14)
    assert log_mix != math.log1p(simple_mix[0])
    assert [r["ratio"] for r in _run(result)["observations"]] == [1, 2, 2, 1]
    assert [r["ratio"] for r in _run(result, "b")["observations"]] == [2, 1, 3, 2]
    qualification = pair["risk_qualification"]
    assert qualification["status"] == DIFFERENT
    assert qualification["requested_intervals"] == qualification["supported_intervals"] == 4
    assert qualification["ratio_difference_intervals"] == 4
    assert qualification["capital_difference_intervals"] == 2
    assert pair["warnings"] and REPLAY_REQUIRED in pair["reasons"]
    assert pair["status"] == "BLOCKED_COMPARISON"
    assert data["analysis"]["contribution"]["status"] == "BLOCKED"
    assert data["analysis"]["contribution"]["surface"] == []
    assert data["analysis"]["allocator"]["status"] == "UNAVAILABLE"
    assert data["analysis"]["score_or_capital_mutation"] is False
    assert len(result.to_json().encode()) <= 2 * 1024**2
    _assert_public(result)
    warm = owner.apf(**options)
    assert warm.to_json() == result.to_json()
    alternate = replace(options["risk_comparison"], maximum_rows=32769)
    changed = owner.apf(**(options | {"risk_comparison": alternate}))
    assert changed.identity != result.identity
    assert changed.to_dict()["snapshot_id"] == data["snapshot_id"]
    assert changed.to_dict()["series"] == data["series"]
    assert owner.work["analysis_runs"] == 2 and owner.work["analysis_cache_hits"] == 1
    assert owner.work["normalizations"] == 2 and owner.work["financial_replays"] == 0
    before = _cache_state(owner)
    object.__setattr__(alternate, "schema_version", 2)
    with pytest.raises(EvidenceError):
        owner.apf(**(options | {"risk_comparison": alternate}))
    assert _cache_state(owner) == before
