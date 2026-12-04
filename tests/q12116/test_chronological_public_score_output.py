"""Source/cold/fake scalar consumers only; never execute a financial account."""
import ast
from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, replace
import importlib
import importlib.abc
from pathlib import Path
import pickle
import re
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
REQUEST, TEMPLATE, POLICY, SCORE = (digit * 64 for digit in "1234")
DAY = 86_400_000_000_000
POLICY_NAMES = ("schema", "policy_fingerprint", "trading_days", "bar_annualization",
                "elapsed_days", "first_ns", "last_ns", "bars")
FLOAT_METRICS = ("initial_capital", "final_equity", "total_return_pct", "cagr_pct", "sharpe",
    "sortino", "calmar", "omega", "max_drawdown_pct", "avg_drawdown_pct", "profit_factor",
    "long_hitrate_pct", "short_hitrate_pct", "avg_win_pct", "avg_loss_pct", "expectancy_pct",
    "max_initial_margin", "max_maintenance_margin")
INT_METRICS = ("max_dd_duration_days", "avg_dd_duration_days", "num_trades")
WORK_INTS = ("entered_marks", "completed_marks", "bar_samples", "daily_samples",
             "finalization_attempts", "selected_samples")
WORK_NAMES = (*WORK_INTS, "finalized", "selected_population", "invalid_reason")
SIDECAR_NAMES = (*POLICY_NAMES, *("score_" + name for name in (*FLOAT_METRICS, *INT_METRICS)),
                 *("reducer_" + name for name in WORK_NAMES))


@pytest.fixture
def api(monkeypatch):
    root = ROOT / "src/quantbt"
    prefix = "_q12116_public_score_consumer"
    for suffix in ("", ".backends", ".core", ".metrics", ".metrics.reporting", ".results", ".preparation"):
        package = ModuleType(prefix + suffix)
        package.__path__ = [str(root.joinpath(*suffix.strip(".").split("."))) if suffix else str(root)]
        monkeypatch.setitem(sys.modules, prefix + suffix, package)

    class ColdImportsOnly(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if (fullname == "_quantbt_native" or fullname == "quantbt" or fullname.startswith("quantbt.")
                    or fullname in {prefix + ".backends.native_event", prefix + ".metrics.performance"}):
                raise AssertionError("forbidden public/native/metric-reducer import: " + fullname)
            return None

    monkeypatch.setattr(sys, "meta_path", [ColdImportsOnly(), *sys.meta_path])
    columns = importlib.import_module(prefix + ".backends.native_chronology_prepared_columns")
    output = importlib.import_module(prefix + ".backends.native_chronology_prepared_output")
    scalar = importlib.import_module(prefix + ".backends.native_chronology_public_score")
    owner = importlib.import_module(prefix + ".preparation.native_execution")
    # Reuse the existing packet factory without importing its public package tree.
    source = ROOT / "tests/q12116/test_chronological_prepared_output.py"
    tree = ast.parse(source.read_bytes())
    factory = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "packet")
    namespace = dict(np=np, ID=2**60 + 7, REQUEST=REQUEST, TEMPLATE=TEMPLATE, POLICY=POLICY,
        OUTPUT_SCHEMA=columns.OUTPUT_SCHEMA, REQUEST_SCHEMA=columns.REQUEST_SCHEMA,
        METRIC_COUNTS=columns.METRIC_COUNTS, METRIC_FLOATS=columns.METRIC_FLOATS)
    exec(compile(ast.Module(body=[factory], type_ignores=[]), str(source), "exec"), namespace)
    try:
        yield SimpleNamespace(columns=columns, output=output, scalar=scalar, owner=owner,
                              packet=namespace["packet"], prefix=prefix)
    finally:
        for name in tuple(sys.modules):
            if name.startswith(prefix + "."):
                sys.modules.pop(name, None)


def policy(closing=(10, 20), trading_days=365):
    first, last = closing[0], closing[-1]
    span = last - first
    seconds = span // DAY * 86_400 + span % DAY // 1_000_000_000
    elapsed = (seconds + (span % 1_000_000_000 // 1_000) / 1_000_000.0) / 86_400.0
    deltas = np.diff(np.asarray(closing, dtype=np.int64)).astype(float) / 1_000_000_000.0
    annualization = 31_557_600.0 / float(np.median(deltas)) if len(deltas) else float(trading_days)
    return dict(schema="public-event-scalar-score-v1", policy_fingerprint=SCORE, trading_days=trading_days,
        bar_annualization=annualization, elapsed_days=elapsed, first_ns=first, last_ns=last, bars=len(closing))


def packet(api, profile="score", *, admitted=None):
    admitted = policy() if admitted is None else admitted
    raw = api.packet(profile)
    score = {**admitted, **{"score_" + name: 0.0 for name in FLOAT_METRICS},
             **{"score_" + name: 0 for name in INT_METRICS}}
    score.update(score_initial_capital=1000.0, score_final_equity=raw["final_equity"],
        score_sharpe=12.25, score_total_return_pct=-0.004, score_cagr_pct=-0.125,
        score_num_trades=2, score_max_initial_margin=raw["max_initial_margin"],
        score_max_maintenance_margin=raw["max_maintenance_margin"],
        reducer_entered_marks=2, reducer_completed_marks=2, reducer_bar_samples=2,
        reducer_daily_samples=0, reducer_finalization_attempts=1, reducer_finalized=True,
        reducer_selected_population="bar_returns", reducer_selected_samples=2, reducer_invalid_reason=None)
    raw["public_event_score_v1"] = score
    return raw


def decode(api, raw, *, admitted=None, fingerprint=SCORE, closing=(10, 20), **changes):
    opening = np.array([0, 10], dtype=np.int64) if closing == (10, 20) else np.asarray(closing, dtype=np.int64) - 1
    options = dict(opening_ns=opening,
        closing_ns=np.asarray(closing, dtype=np.int64), n_symbols=1, request_fingerprint=REQUEST,
        template_fingerprint=TEMPLATE, policy_fingerprint=POLICY,
        public_score_policy=policy(closing) if admitted is None else admitted, public_score_fingerprint=fingerprint)
    options.update(changes)
    return api.output.decode_chronological_request_output_v2(raw, **options)


def request(api, admitted, fingerprint=SCORE):
    market = api.owner.NativePreparedMarket(SimpleNamespace(), "market", ("A",), 1, 0, 0)
    template = api.owner.NativePreparedTemplate(
        SimpleNamespace(fingerprint=TEMPLATE, policy_fingerprint=POLICY), market, TEMPLATE, 1)
    core = SimpleNamespace(fingerprint=REQUEST, public_score_policy=admitted, public_score_fingerprint=fingerprint)
    return api.owner.NativePreparedRequest(core, template, REQUEST, "chronological_command_tape_v2", 1, "market")


class NativeOutput:
    fingerprint = REQUEST

    def __init__(self, raw):
        self.raw, self.exports, self.schema = raw, 0, raw["schema"]

    def as_dict(self):
        self.exports += 1
        return self.raw


def consume(api, output, prepared):
    return api.output.consume_chronological_output(output, prepared, opening_ns=np.array([0, 10]),
                                                 closing_ns=np.array([10, 20]), n_symbols=1)


def test_exact_fields_match_actual_rust_snapshot_receipt_and_encoder(api):
    rust = ROOT / "rust/crates/quantbt-engine/src"
    snapshot = (rust / "legacy_event_score.rs").read_text().split("pub struct ReactiveScoreSnapshotV1 {", 1)[1].split("}", 1)[0]
    work = (rust / "legacy_event_score_work.rs").read_text().split("pub struct ReducerWorkReceiptV1 {", 1)[1].split("}", 1)[0]
    score_types = dict(re.findall(r"pub (\w+): ([^,]+),", snapshot))
    work_types = dict(re.findall(r"pub (\w+): ([^,]+),", work))
    assert score_types == {**dict.fromkeys(FLOAT_METRICS, "f64"), **dict.fromkeys(INT_METRICS, "i64")}
    assert work_types == {**dict.fromkeys(WORK_INTS[:-1], "u64"), "selected_samples": "Option<u64>",
        "finalized": "bool", "selected_population": "Option<&'static str>", "invalid_reason": "Option<&'static str>"}
    encoder = (ROOT / "rust/native_event/src/chronological_public_score.rs").read_text()
    for macro, expected in (("scores", (*FLOAT_METRICS, *INT_METRICS)), ("work_fields", WORK_NAMES)):
        fields = re.search(r"\b" + macro + r"!\((.*?)\);", encoder, re.S).group(1)
        assert set(re.findall(r"\b\w+\b", fields)) == set(expected)
    assert len(SIDECAR_NAMES) == 38
    assert api.columns.PUBLIC_SCORE_FIELDS == set(SIDECAR_NAMES)
    assert api.columns.PUBLIC_SCORE_POLICY_FIELDS == set(POLICY_NAMES)


def test_long_positive_drawdown_plateau_admits_rounding_but_rejects_larger_error(api):
    count = 2_097_152
    drawdown = 0.5 - 2.0**-35
    accumulated = 0.0
    for _ in range(count):
        accumulated += drawdown
    maximum = drawdown * 100.0
    average = accumulated / count * 100.0
    assert average > maximum + 1e-9
    # The initial zero drawdown is excluded by the actual native accumulator.
    closing = np.arange(10, 10 + count + 1, dtype=np.int64)
    admitted = policy(closing)
    admitted.update(first_ns=int(closing[0]), last_ns=int(closing[-1]), elapsed_days=float(admitted["elapsed_days"]))
    raw = packet(api, admitted=admitted)
    score = raw["public_event_score_v1"]
    score.update(score_max_drawdown_pct=maximum, score_avg_drawdown_pct=average,
        reducer_entered_marks=len(closing), reducer_completed_marks=len(closing),
        reducer_bar_samples=len(closing), reducer_selected_samples=len(closing))
    assert api.columns._public_score(raw, admitted, SCORE, closing, 1) == {"public_event_score_v1"}
    rounding = (len(closing) + 3) * 2.0**-53
    error_bound = maximum * rounding / (1.0 - rounding)
    score["score_avg_drawdown_pct"] = maximum + error_bound * 2.0
    with pytest.raises(ValueError, match="public score drawdown/return ranges"):
        api.columns._public_score(raw, admitted, SCORE, closing, 1)


@pytest.mark.parametrize("profile", ["score", "compact", "audit"])
def test_disabled_shape_and_optional_constructor_defaults_remain_unchanged(api, profile):
    raw = api.packet(profile)
    result = decode(api, raw, public_score_policy=None, public_score_fingerprint=None)
    for restored in (result, copy(result), deepcopy(result), pickle.loads(pickle.dumps(result))):
        assert set(restored.as_dict()) == set(raw)
        assert restored.public_event_score_v1 is restored.public_score_policy is restored.public_score_fingerprint is None
        assert restored.summary.final_equity == raw["final_equity"]
    with pytest.raises(ValueError, match="no admitted public scalar score"):
        api.scalar.consume_chronological_public_score(result)


@pytest.mark.parametrize("profile", ["score", "compact", "audit"])
def test_opt_in_only_adds_the_exact_scalar_sidecar_without_rewriting_native_metrics(api, profile):
    raw = packet(api, profile)
    result = decode(api, raw)
    assert set(result.as_dict()) == set(api.packet(profile)) | {"public_event_score_v1"}
    assert result.as_dict()["public_event_score_v1"] == raw["public_event_score_v1"]
    assert result.native_metrics["native_metric_sharpe"] == 0.0
    assert dict(result.public_score_policy) == policy()
    assert result.public_score_fingerprint == SCORE != result.policy_fingerprint


@pytest.mark.parametrize("name", SIDECAR_NAMES)
def test_every_policy_metric_and_work_field_is_required(api, name):
    raw = packet(api)
    del raw["public_event_score_v1"][name]
    with pytest.raises(ValueError):
        decode(api, raw)


@pytest.mark.parametrize("name", ["future", "score_unknown", "reducer_observed_marks", "reducer_daily_points", "num_trades"])
def test_unknown_or_guessed_fields_are_not_admitted(api, name):
    raw = packet(api)
    raw["public_event_score_v1"][name] = 0
    with pytest.raises(ValueError):
        decode(api, raw)


@pytest.mark.parametrize("value", [None, {}, (), 1])
def test_selected_policy_requires_a_complete_mapping_sidecar(api, value):
    raw = packet(api)
    raw["public_event_score_v1"] = value
    with pytest.raises(ValueError):
        decode(api, raw)


def test_unrequested_missing_and_fingerprint_only_sidecars_reject(api):
    with pytest.raises(ValueError):
        decode(api, packet(api), public_score_policy=None, public_score_fingerprint=None)
    with pytest.raises(ValueError):
        decode(api, api.packet())
    with pytest.raises(ValueError):
        decode(api, api.packet(), public_score_policy=None)
    raw = api.packet()
    raw["public_event_score_v1"] = None
    with pytest.raises(ValueError):
        decode(api, raw, public_score_policy=None, public_score_fingerprint=None)


@pytest.mark.parametrize("name,value", [
    ("schema", "native-metric-v2"), ("policy_fingerprint", "5" * 64), ("trading_days", 252),
    ("bar_annualization", 365.0), ("elapsed_days", 1.0), ("first_ns", 9), ("last_ns", 21), ("bars", 3),
])
def test_full_admitted_policy_is_checked_even_when_sidecar_reuses_its_hash(api, name, value):
    raw = packet(api)
    raw["public_event_score_v1"][name] = value
    with pytest.raises(ValueError, match="admitted public score policy"):
        decode(api, raw)


@pytest.mark.parametrize("name,value", [
    ("schema", None), ("policy_fingerprint", "G" * 64), ("trading_days", True), ("trading_days", 0),
    ("trading_days", 2**63), ("bar_annualization", 365), ("bar_annualization", float("inf")),
    ("bar_annualization", 0.0), ("elapsed_days", float("nan")), ("elapsed_days", -1.0),
    ("first_ns", 9), ("last_ns", 21), ("first_ns", -(2**63)), ("bars", True), ("bars", 3),
])
def test_invalid_admission_is_not_validated_by_its_own_matching_payload(api, name, value):
    admitted = policy()
    admitted[name] = value
    with pytest.raises(ValueError):
        decode(api, packet(api, admitted=admitted), admitted=admitted)


@pytest.mark.parametrize("defect", ["missing", "extra", "fingerprint", "not_mapping"])
def test_admitted_policy_has_exactly_eight_fields_and_its_separate_identity(api, defect):
    admitted = policy()
    if defect == "missing":
        del admitted["trading_days"]
    elif defect == "extra":
        admitted["future"] = 1
    elif defect == "fingerprint":
        admitted["policy_fingerprint"] = "5" * 64
    else:
        admitted = list(admitted.items())
    with pytest.raises(ValueError):
        decode(api, packet(api), admitted=admitted)


@pytest.mark.parametrize("name", FLOAT_METRICS)
@pytest.mark.parametrize("value", [True, 0, None, np.float64(0.0), float("nan"), -float("inf")])
def test_metric_f64_types_and_undefined_values_are_strict(api, name, value):
    raw = packet(api)
    raw["public_event_score_v1"]["score_" + name] = value
    with pytest.raises(ValueError):
        decode(api, raw)


@pytest.mark.parametrize("name", FLOAT_METRICS)
def test_only_established_no_loss_or_downside_ratios_allow_positive_infinity(api, name):
    raw = packet(api)
    raw["public_event_score_v1"]["score_" + name] = float("inf")
    if name in {"omega", "profit_factor"}:
        raw["public_event_score_v1"].update(score_omega=float("inf"), score_profit_factor=float("inf"))
    if name in {"omega", "profit_factor", "sortino"}:
        assert decode(api, raw).as_dict()["public_event_score_v1"]["score_" + name] == float("inf")
    else:
        with pytest.raises(ValueError):
            decode(api, raw)


@pytest.mark.parametrize("name", INT_METRICS)
@pytest.mark.parametrize("value", [True, 0.0, np.int64(0), -1, 2**63])
def test_duration_and_activity_are_exact_i64_not_floats_or_bools(api, name, value):
    raw = packet(api)
    raw["public_event_score_v1"]["score_" + name] = value
    with pytest.raises(ValueError):
        decode(api, raw)


@pytest.mark.parametrize("name,value", [
    ("score_final_equity", 1000.0), ("score_max_initial_margin", 51.0),
    ("score_max_maintenance_margin", 0.6), ("score_initial_capital", 0.0),
    ("score_omega", 1.0), ("score_long_hitrate_pct", 100.1), ("score_short_hitrate_pct", -1.0),
    ("score_avg_drawdown_pct", -1.0), ("score_max_drawdown_pct", -1.0),
    ("score_avg_win_pct", -1.0), ("score_avg_loss_pct", 1.0),
    ("score_max_dd_duration_days", 1), ("score_num_trades", 0), ("score_num_trades", 3),
])
def test_account_projections_ranges_and_legacy_activity_support(api, name, value):
    raw = packet(api)
    raw["public_event_score_v1"][name] = value
    with pytest.raises(ValueError):
        decode(api, raw)


@pytest.mark.parametrize("average,accepted", [(10.0 + 0.5e-9, True), (10.0 + 2e-9, False), (-1e-12, False)])
def test_derived_drawdown_inequality_has_a_tight_percentage_point_tolerance(api, average, accepted):
    raw = packet(api)
    raw["public_event_score_v1"].update(score_max_drawdown_pct=10.0, score_avg_drawdown_pct=average)
    if accepted:
        assert dict(decode(api, raw).public_event_score_v1)["score_avg_drawdown_pct"] == average
    else:
        with pytest.raises(ValueError):
            decode(api, raw)


@pytest.mark.parametrize("name", ["final_equity", "max_initial_margin", "max_maintenance_margin"])
def test_account_projections_remain_exact_even_inside_derived_percentage_tolerance(api, name):
    raw = packet(api)
    raw["public_event_score_v1"]["score_" + name] = np.nextafter(raw[name], float("inf")).item()
    with pytest.raises(ValueError, match="public score/account projection"):
        decode(api, raw)


@pytest.mark.parametrize("name", WORK_INTS)
@pytest.mark.parametrize("value", [True, 1.0, np.int64(1), None, -1, 2**64])
def test_actual_work_counts_use_exact_u64_units(api, name, value):
    raw = packet(api)
    raw["public_event_score_v1"]["reducer_" + name] = value
    with pytest.raises(ValueError):
        decode(api, raw)


@pytest.mark.parametrize("name,value", [
    ("entered_marks", 1), ("completed_marks", 1), ("finalization_attempts", 0),
    ("finalization_attempts", 2), ("finalized", False), ("finalized", 1),
    ("invalid_reason", "DUPLICATE_FINALIZATION"), ("invalid_reason", False),
    ("bar_samples", 0), ("bar_samples", 3), ("daily_samples", 1),
    ("selected_population", None), ("selected_population", "daily_returns"), ("selected_samples", 1),
])
def test_incomplete_work_or_contradictory_sample_selection_is_rejected(api, name, value):
    raw = packet(api)
    raw["public_event_score_v1"]["reducer_" + name] = value
    with pytest.raises(ValueError):
        decode(api, raw)


@pytest.mark.parametrize("closing,daily", [((-1, 0), 1), ((-DAY, -1), 0), ((DAY - 1, DAY), 1),
    ((0, 10 * DAY), 1), ((10, 1_011), 0)])
@pytest.mark.parametrize("trading_days", [252, 365])
def test_selected_calendar_uses_closing_floor_days_gaps_and_public_microseconds(api, closing, daily, trading_days):
    admitted = policy(closing, trading_days)
    raw = packet(api, admitted=admitted)
    score = raw["public_event_score_v1"]
    score.update(reducer_daily_samples=daily, reducer_selected_population="daily_returns" if daily else "bar_returns",
                 reducer_selected_samples=1 if daily else 2)
    result = decode(api, raw, admitted=admitted, closing=closing)
    assert dict(result.public_score_policy) == admitted
    score["reducer_selected_samples"] += 1
    with pytest.raises(ValueError):
        decode(api, raw, admitted=admitted, closing=closing)


def test_nonfinite_return_skips_keep_actual_sample_receipts_without_metric_replay(api):
    closing = (0, DAY)
    admitted = policy(closing)
    raw = packet(api, admitted=admitted)
    raw["public_event_score_v1"].update(reducer_bar_samples=1, reducer_daily_samples=0,
        reducer_selected_population="daily_returns", reducer_selected_samples=0)
    result = decode(api, raw, admitted=admitted, closing=closing)
    assert result.as_dict()["public_event_score_v1"]["reducer_selected_samples"] == 0


def test_liquidation_does_not_shorten_required_reducer_work_or_invent_tail_metrics(api):
    raw = packet(api)
    raw.update(liquidated=True, liquidation_bar=0, liquidation_reason=2, final_equity=0.0,
               final_positions=np.zeros(1), native_metric_liquidated=True, native_metric_final_equity=0.0)
    raw["public_event_score_v1"].update(score_final_equity=0.0, score_total_return_pct=-100.0,
                                       score_cagr_pct=-100.0, score_num_trades=1)
    result = api.scalar.consume_chronological_public_score(decode(api, raw))
    assert result.liquidated and result.liquidation_bar == 0
    assert result.metrics["total_return_pct"] == -100.0
    assert result.metadata["reducer_work"]["completed_marks"] == 2
    raw["public_event_score_v1"]["reducer_completed_marks"] = 1
    with pytest.raises(ValueError):
        decode(api, raw)


def test_snapshot_seals_sidecar_and_admission_across_source_reset_copy_and_pickle(api):
    admitted = policy()
    raw = packet(api, admitted=admitted)
    result = decode(api, raw, admitted=admitted)
    admitted["trading_days"] = 1
    raw["public_event_score_v1"].clear()
    raw["final_positions"][0] = 99.0
    for restored in (result, copy(result), deepcopy(result), pickle.loads(pickle.dumps(result))):
        assert dict(restored.public_score_policy)["trading_days"] == 365
        assert dict(restored.public_event_score_v1)["score_sharpe"] == 12.25
        assert restored.summary.final_positions.tolist() == [1.0]
        exported = restored.as_dict()
        exported["public_event_score_v1"]["score_sharpe"] = -1.0
        assert dict(restored.public_event_score_v1)["score_sharpe"] == 12.25
        with pytest.raises(FrozenInstanceError):
            restored.public_event_score_v1 = None
        with pytest.raises(TypeError):
            restored.public_event_score_v1[0] = ("x", 0)
        with pytest.raises(ValueError):
            exported["final_positions"].setflags(write=True)


def test_reconstruction_validates_full_immutable_admission_not_just_saved_hash(api):
    result = decode(api, packet(api))
    admitted = dict(result.public_score_policy)
    admitted["trading_days"] = 252
    with pytest.raises(ValueError):
        replace(result, public_score_policy=tuple(sorted(admitted.items())))
    with pytest.raises(ValueError):
        replace(result, public_event_score_v1=None)
    with pytest.raises(ValueError):
        replace(result, public_event_score_v1=result.public_event_score_v1 + (result.public_event_score_v1[0],))
    exported = result.as_dict()
    exported["final_positions"].dtype = np.int64
    assert result.summary.final_positions.dtype == np.float64
    dict(result.values)["final_positions"].dtype = np.int64
    with pytest.raises(ValueError, match="header changed"):
        api.scalar.consume_chronological_public_score(result)
    with pytest.raises(ValueError, match="header changed"):
        pickle.dumps(result)


@pytest.mark.parametrize("defect", ["missing", "policy", "fingerprint", "work"])
def test_prepared_request_consumer_uses_admitted_policy_and_keeps_failure_custody(api, defect):
    admitted = policy()
    prepared = request(api, admitted)
    raw = packet(api)
    if defect == "missing":
        del raw["public_event_score_v1"]
    elif defect == "policy":
        admitted["bar_annualization"] *= 2.0
    elif defect == "fingerprint":
        prepared.core.public_score_fingerprint = "5" * 64
    else:
        raw["public_event_score_v1"]["reducer_finalized"] = False
    output = NativeOutput(raw)
    with pytest.raises(ValueError) as caught:
        consume(api, output, prepared)
    assert caught.value.quantbt_committed_native_output is output
    assert caught.value.quantbt_prepared_request is prepared
    assert output.exports == 1


def test_prepared_consumer_joins_exact_policy_and_disabled_old_getter_defaults(api):
    output = NativeOutput(packet(api))
    result = consume(api, output, request(api, policy()))
    assert output.exports == 1 and result.public_score_fingerprint == SCORE
    old = request(api, None, None)
    del old.core.public_score_policy
    del old.core.public_score_fingerprint
    assert "public_event_score_v1" not in consume(api, NativeOutput(api.packet()), old).as_dict()
    invalid = request(api, tuple(policy().items()))
    output = NativeOutput(packet(api))
    with pytest.raises(ValueError, match="exact dictionary"):
        consume(api, output, invalid)
    assert output.exports == 0


def test_scalar_adapter_lazily_reuses_existing_result_and_exact_legacy_metric_keys(api):
    assert api.prefix + ".core.results" not in sys.modules
    raw = packet(api)
    raw.update(total_funding=-1.25, native_metric_total_funding=-1.25)
    result = api.scalar.consume_chronological_public_score(decode(api, raw))
    result_class = importlib.import_module(api.prefix + ".core.results").NativeEventScalarScoreResult
    assert type(result) is result_class
    source = ast.parse((ROOT / "src/quantbt/backends/native_event.py").read_bytes())
    online = next(node for node in source.body if isinstance(node, ast.ClassDef) and node.name == "_OnlineScoreState")
    finish = next(node for node in online.body if isinstance(node, ast.FunctionDef) and node.name == "finish")
    legacy_keys = {key.value for node in finish.body if isinstance(node, ast.Return) for key in node.value.keys}
    assert set(result.metrics) == legacy_keys | {"max_initial_margin", "max_maintenance_margin",
        "total_fee", "total_funding", "total_turnover", "liquidated"}
    assert result.metrics == {**{name: raw["public_event_score_v1"]["score_" + name]
        for name in (*FLOAT_METRICS, *INT_METRICS)}, "total_fee": 0.04, "total_funding": -1.25,
        "total_turnover": 100.0, "liquidated": False}
    assert result.metrics["sharpe"] == 12.25 != raw["native_metric_sharpe"]
    assert all(type(result.metrics[name]) is int for name in INT_METRICS)
    assert result.final_equity == 999.96 and result.final_positions.tolist() == [1.0]
    assert (result.fill_count, result.event_count, result.rejected_count, result.canceled_count) == (1, 2, 0, 0)
    assert result.total_fee == 0.04 and result.total_turnover == 100.0
    assert result.max_initial_margin == 50.0 and result.max_maintenance_margin == 0.5
    assert result.full_report() == result.metrics
    with pytest.raises(ValueError, match="trading_days"):
        result.full_report(trading_days=252)
    assert set(result.metadata["lifecycle_counters"]) == {"fill_count", "event_count", "rejected_count", "canceled_count"}
    assert "legacy" in result.metadata["trade_count_definition"]
    assert "not_closed_trade_win_rate" in result.metadata["hitrate_definition"]
    assert result.metrics["num_trades"] == 2 != result.fill_count
    assert not {"pending_command_count", "expired_event_count", "filled_command_count", "execution_counters"} & set(result.metadata)
    assert not hasattr(result, "accounting")
    with pytest.raises(ValueError):
        result.final_positions.setflags(write=True)


def test_caller_metadata_cannot_replace_authoritative_identities_policy_or_account_facts(api):
    snapshot = decode(api, packet(api))
    false_metadata = dict(schema="fake", request_fingerprint="fake", template_fingerprint="fake",
        policy_fingerprint="fake", execution_policy_fingerprint="fake", public_score_fingerprint="fake",
        public_score_policy={}, trading_days=1, output_profile="fake", lifecycle_counters={"event_count": 99},
        reducer_work={}, total_fee=99.0, total_funding=99.0, total_turnover=99.0, annotation="kept")
    result = api.scalar.consume_chronological_public_score(snapshot, metadata=false_metadata)
    assert result.metadata["request_fingerprint"] == REQUEST
    assert result.metadata["template_fingerprint"] == TEMPLATE
    assert result.metadata["policy_fingerprint"] == result.metadata["execution_policy_fingerprint"] == POLICY
    assert result.metadata["public_score_fingerprint"] == SCORE
    assert result.metadata["public_score_policy"] == policy()
    assert result.metadata["schema"] == snapshot.schema and result.metadata["output_profile"] == "score"
    assert result.metadata["trading_days"] == 365 and result.event_count == 2 and result.total_fee == 0.04
    assert result.metadata["reducer_work"]["completed_marks"] == 2
    assert result.metadata["annotation"] == "kept" and false_metadata["total_fee"] == 99.0
    result.metrics["sharpe"] = -1.0
    result.metadata["public_score_policy"]["trading_days"] = 1
    assert dict(snapshot.public_event_score_v1)["score_sharpe"] == 12.25
    assert dict(snapshot.public_score_policy)["trading_days"] == 365


def test_invalid_scalar_input_does_not_import_result_or_invoke_a_reducer(api):
    with pytest.raises(TypeError):
        api.scalar.consume_chronological_public_score(object())
    for metadata in ([], {1: "bad"}):
        with pytest.raises(ValueError):
            api.scalar.consume_chronological_public_score(decode(api, packet(api)), metadata=metadata)
    assert api.prefix + ".core.results" not in sys.modules
