"""Authored role, custody and source guards; no native or financial execution."""
import ast
import builtins
from copy import deepcopy
from datetime import datetime, timezone
from functools import partial
from hashlib import sha256
import inspect
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as NS

import numpy as np
import pytest

from tests.q12116.carry_imports import carry_imports, carry_import_scope as carry_import_scope

ROOT = Path(__file__).resolve().parents[2]
with carry_imports():
    from tools.q121_runtime import carry167_roles as roles
    from tools.q121_runtime import carry167_score_supplement as codec
    from tools.q121_runtime import carry167_study_archive as archive
    from .test_carry167_study_archive import account, read
    from .test_carry167_study_capture import capture as study_capture, h
    from quantbt.metrics.financial_wfo import FinancialWfoStatus as Status


CASES = ("early-score", "late-score", "forward-score", "late-audit")
PARAMS = dict(funding_lookback=33, entry_bps=1.2)
CLOCKS = {
    "early-score": (1577923200000000000, 1640995200000000000, 730),
    "late-score": (1648857600000000000, 1711929600000000000, 730),
    "forward-score": (1711929600000000000, 1714521600000000000, 30),
    "late-audit": (1648857600000000000, 1711929600000000000, 730),
}
SCORE_FIELDS = ("end_times_ns", "nav", "unit_nav", "returns", "valid", "sample_status", "sample_reasons",
    "opening_at_ns", "opening_nav", "status", "reason", "original_fill_count", "bankruptcy_at_ns",
    "raw_sharpe", "total_return", "mean_return", "max_drawdown")
NATIVE_FIELDS = ("nav", "balance_keys", "balance_counts", "position_keys", "position_lots",
                 "position_basis", "position_realized_counts")
BINDINGS = ROOT / "tools/q121_runtime/carry167_coordinator_bindings.py"
COORDINATOR = ROOT / "tools/q121_runtime/carry167_coordinator.py"


class StringSubclass(str):
    pass


class IntSubclass(int):
    pass


def projection(name):
    opening, closing, days = CLOCKS[name]
    return dict(opening_at_ns=opening, closing_at_ns=closing, daily_endpoints=days,
                retention="audit" if name == "late-audit" else "score")


def complete_rows():
    return {name: dict(**roles.specification(name),
        status="PASS_CURRENT_REFERENCE_ROLE_CONTROL", native_invocations=1,
        projection=projection(name), archive=dict(schema=archive.REFERENCE_SCHEMA),
        parity_sha256="a" * 64, independent_fill_oracle_passed=name == "late-audit")
        for name in CASES}


@pytest.fixture(autouse=True)
def bounded_fixture(tmp_path):
    yield
    assert sum(path.stat().st_size for path in tmp_path.rglob("*") if path.is_file()) < 8 * 1024**2


def test_exact_registered_roles_parameters_and_original_clocks():
    assert roles.CASES == CASES
    assert roles.PARAMS == PARAMS
    assert roles.CLOCKS == CLOCKS
    assert CLOCKS["late-score"] == CLOCKS["late-audit"]
    assert CLOCKS["late-score"][1] == CLOCKS["forward-score"][0]


@pytest.mark.parametrize("name", CASES)
def test_role_specification_has_one_account_no_search_and_defensive_parameters(name):
    expected = dict(case=name, params=PARAMS,
        retention="audit" if name == "late-audit" else "score",
        fold=0 if name == "early-score" else 27,
        window="forward" if name == "forward-score" else "IS",
        financial_invocations=1, optimizer_proposals=0)
    first, second = roles.specification(name), roles.specification(name)
    assert first == second == expected
    assert first is not second and first["params"] is not second["params"]
    assert first["params"] is not roles.PARAMS
    first["params"]["entry_bps"] = 999
    first["params"]["extra"] = "not registered"
    first["retention"] = "none"
    assert roles.specification(name) == expected
    assert roles.PARAMS == PARAMS


@pytest.mark.parametrize("name", [None, True, 0, 27, [], {}, b"late-score", "",
    "late", "late-score ", "LATE-SCORE", "late-forward", StringSubclass("late-score")])
def test_unknown_or_non_exact_role_names_are_rejected(name):
    with pytest.raises(ValueError, match="role"):
        roles.specification(name)
    with pytest.raises(ValueError, match="role"):
        roles.check_projection(name, {})


@pytest.mark.parametrize("name", CASES)
def test_exact_horizons_use_original_daily_clocks(name):
    value = projection(name)
    assert roles.check_projection(name, value) is None
    opening, closing, days = CLOCKS[name]
    assert closing - opening == days * 86_400_000_000_000
    assert opening % 86_400_000_000_000 == closing % 86_400_000_000_000 == 0
    if name == "forward-score":
        assert datetime.fromtimestamp(opening // 10**9, timezone.utc).isoformat() == "2024-04-01T00:00:00+00:00"
        assert datetime.fromtimestamp(closing // 10**9, timezone.utc).isoformat() == "2024-05-01T00:00:00+00:00"
        assert days == 30
    else:
        assert days == 730


@pytest.mark.parametrize("name", CASES)
@pytest.mark.parametrize("field", ["opening_at_ns", "closing_at_ns", "daily_endpoints"])
@pytest.mark.parametrize("replacement", [None, True, False, "same", "float", "numpy", "subclass", "off-by-one"])
def test_projection_requires_strict_integer_types_and_exact_values(name, field, replacement):
    value = projection(name)
    original = value[field]
    alternatives = {"same": str(original), "float": float(original), "numpy": np.int64(original),
                    "subclass": IntSubclass(original), "off-by-one": original + 1}
    value[field] = alternatives[replacement] if type(replacement) is str else replacement
    with pytest.raises(ValueError, match="clocks/retention"):
        roles.check_projection(name, value)


@pytest.mark.parametrize("name", CASES)
@pytest.mark.parametrize("field", ["opening_at_ns", "closing_at_ns", "daily_endpoints", "retention"])
def test_projection_missing_fields_fail_closed(name, field):
    value = projection(name)
    del value[field]
    with pytest.raises(ValueError):
        roles.check_projection(name, value)


@pytest.mark.parametrize("name", CASES)
@pytest.mark.parametrize("retention", [None, True, "", "full", "SCORE", "none"])
def test_projection_cannot_change_retention(name, retention):
    value = projection(name)
    value["retention"] = retention
    with pytest.raises(ValueError):
        roles.check_projection(name, value)


@pytest.mark.parametrize("left,right", [("late-score", "late-audit"), ("early-score", "late-score"),
    ("late-score", "forward-score"), ("forward-score", "early-score")])
def test_another_role_projection_cannot_be_substituted(left, right):
    with pytest.raises(ValueError):
        roles.check_projection(left, projection(right))


@pytest.mark.parametrize("value", [None, [], (), NS(), 0])
def test_projection_must_be_an_exact_dictionary(value):
    with pytest.raises(ValueError):
        roles.check_projection("early-score", value)


class ExactFields:
    def __init__(self, values):
        self.values, self.accesses = values, []

    def __getattr__(self, name):
        self.accesses.append(name)
        if name not in self.values:
            raise AssertionError("audit or undeclared field accessed: " + name)
        return self.values[name]


def test_parity_payload_keeps_every_declared_score_and_terminal_native_field_never_audit():
    assert roles.SCORE_FIELDS == SCORE_FIELDS
    score = {name: object() for name in SCORE_FIELDS}
    native = {name: object() for name in NATIVE_FIELDS}
    value = NS(score=ExactFields(score), native=ExactFields(native))
    payload = roles.parity_payload(value)
    assert set(payload) == {"score", "native_economics"}
    assert set(payload["score"]) == set(SCORE_FIELDS)
    assert set(payload["native_economics"]) == set(NATIVE_FIELDS)
    assert value.score.accesses == list(SCORE_FIELDS)
    assert value.native.accesses == list(NATIVE_FIELDS)
    assert all(value.score.accesses.count(name) == 1 for name in SCORE_FIELDS)
    assert value.score.accesses[-4:] == ["raw_sharpe", "total_return", "mean_return", "max_drawdown"]
    for name, original in score.items():
        assert payload["score"][name] is original
    for name, original in native.items():
        assert payload["native_economics"][name] is original


def test_parity_payload_preserves_nulls_masks_negative_zero_and_original_fill_count():
    score = dict(end_times_ns=np.array([10, 20], dtype="<i8"), nav=np.array([100., 100.]),
        unit_nav=np.array([1., 1.]), returns=np.array([-0., 0.]), valid=np.array([False, True]),
        sample_status=(Status.INVALID, Status.VALID), sample_reasons=("authored unavailable", None),
        opening_at_ns=0, opening_nav=None, status=Status.ZERO_VARIANCE, reason="authored constant NAV",
        original_fill_count=0, bankruptcy_at_ns=None, raw_sharpe=None, total_return=0.0,
        mean_return=-0.0, max_drawdown=0.0)
    native = dict(nav=None, balance_keys=("USDT",), balance_counts=np.array([100], dtype="<i8"),
        position_keys=(), position_lots=np.array([], dtype="<i8"),
        position_basis=np.array([], dtype="<f8"), position_realized_counts=np.array([], dtype="<i8"))
    first = NS(score=NS(**score), native=NS(**native, audit=object()))
    second = NS(score=NS(**score), native=NS(**native, audit={"different": "detail"}))
    left, right = roles.parity_payload(first), roles.parity_payload(second)
    assert codec.encode(left) == codec.encode(right)
    assert left["score"]["opening_nav"] is None and left["native_economics"]["nav"] is None
    assert left["score"]["original_fill_count"] == 0
    assert left["score"]["returns"].tobytes() == score["returns"].tobytes()
    assert left["score"]["valid"] is score["valid"]
    assert left["score"]["status"] is Status.ZERO_VARIANCE and left["score"]["raw_sharpe"] is None
    assert left["score"]["sample_status"] is score["sample_status"]
    assert np.signbit(left["score"]["mean_return"])


def authored_score(name="forward-score", status=Status.VALID, **overrides):
    opening, _, count = CLOCKS[name]
    value = dict(end_times_ns=opening + np.arange(1, count + 1, dtype="<i8") * 86_400_000_000_000,
        nav=np.full(count, 100.), unit_nav=np.ones(count), returns=np.zeros(count), valid=np.ones(count, dtype=bool),
        sample_status=(Status.VALID,) * count, sample_reasons=(None,) * count,
        sample_count=count, opening_at_ns=opening, opening_nav=100., status=status,
        reason=None if status is Status.VALID else "authored undefined statistic", original_fill_count=0,
        bankruptcy_at_ns=None, raw_sharpe=1.25 if status is Status.VALID else None,
        total_return=0., mean_return=0., max_drawdown=0.)
    return NS(**{**value, **overrides})


@pytest.mark.parametrize("name", CASES)
@pytest.mark.parametrize("status", [Status.VALID, Status.ZERO_VARIANCE, Status.INSUFFICIENT])
def test_score_admission_preserves_valid_and_explicitly_undefined_measurements(name, status):
    score = authored_score(name, status)
    before = codec.encode({field: getattr(score, field) for field in SCORE_FIELDS})
    assert roles.validate_score(score, projection(name)) is None
    assert codec.encode({field: getattr(score, field) for field in SCORE_FIELDS}) == before
    assert score.status is status
    if status is not Status.VALID:
        assert score.raw_sharpe is None


@pytest.mark.parametrize("status", [Status.INVALID, Status.BANKRUPT, Status.CENSORED,
    Status.UNSUPPORTED_WITH_ATTACHED_FLOW_FEES, "VALID", None])
def test_invalid_or_untyped_status_cannot_pass_with_finite_nav_and_true_mask(status):
    score = authored_score(status=status)
    assert np.isfinite(score.nav).all() and score.valid.all()
    with pytest.raises(ValueError, match="invalid/bankrupt/incomplete"):
        roles.validate_score(score, projection("forward-score"))


@pytest.mark.parametrize("when", [CLOCKS["forward-score"][0], CLOCKS["forward-score"][1],
    CLOCKS["forward-score"][1] + 1])
def test_bankruptcy_marker_rejects_otherwise_valid_even_when_after_the_window(when):
    with pytest.raises(ValueError, match="invalid/bankrupt/incomplete"):
        roles.validate_score(authored_score(bankruptcy_at_ns=when), projection("forward-score"))


@pytest.mark.parametrize("field,bad", [("sample_count", 29), ("sample_count", 31),
    ("opening_at_ns", CLOCKS["forward-score"][0] + 1),
    ("sample_status", (Status.VALID,) * 29),
    ("sample_status", (Status.VALID,) * 29 + (Status.INVALID,)),
    ("sample_status", (Status.VALID,) * 29 + ("VALID",))])
def test_score_admission_rejects_incomplete_samples_wrong_clock_and_bad_sample_status(field, bad):
    with pytest.raises(ValueError, match="invalid/bankrupt/incomplete"):
        roles.validate_score(authored_score(**{field: bad}), projection("forward-score"))


def test_score_admission_rejects_unavailable_sample_even_with_finite_nav():
    score = authored_score()
    score.valid[-1] = False
    with pytest.raises(ValueError, match="invalid/bankrupt/incomplete"):
        roles.validate_score(score, projection("forward-score"))


@pytest.mark.parametrize("bad", [0., -1., float("nan"), float("inf"), -float("inf")])
def test_score_admission_rejects_nonpositive_or_nonfinite_daily_nav(bad):
    score = authored_score()
    score.nav[-1] = bad
    with pytest.raises(ValueError, match="invalid/bankrupt/incomplete"):
        roles.validate_score(score, projection("forward-score"))


@pytest.mark.parametrize("bad", [None, 0., -1., float("nan"), float("inf"), -float("inf")])
def test_score_admission_requires_positive_finite_opening_nav(bad):
    with pytest.raises(ValueError, match="invalid/bankrupt/incomplete"):
        roles.validate_score(authored_score(opening_nav=bad), projection("forward-score"))


@pytest.mark.parametrize("raw", [None, float("nan"), float("inf"), -float("inf")])
def test_valid_status_requires_finite_sharpe(raw):
    with pytest.raises(ValueError, match="valid Sharpe must be finite"):
        roles.validate_score(authored_score(raw_sharpe=raw), projection("forward-score"))


@pytest.mark.parametrize("status", [Status.ZERO_VARIANCE, Status.INSUFFICIENT])
@pytest.mark.parametrize("raw", [0., 1.25, float("nan")])
def test_undefined_sharpe_must_stay_null_not_zero_or_another_number(status, raw):
    score = authored_score(status=status, raw_sharpe=raw)
    with pytest.raises(ValueError, match="undefined Sharpe must remain null"):
        roles.validate_score(score, projection("forward-score"))
    assert score.raw_sharpe is raw


@pytest.mark.parametrize("option", ["omitted", "none", "matching"])
def test_expected_actual_request_hash_match_or_default_delegates_once_and_preserves_result(h, option):
    assert inspect.signature(study_capture.record_study).parameters["expected_request_sha256"].default is None
    options = {} if option == "omitted" else dict(expected_request_sha256=
        sha256(h.raw).hexdigest() if option == "matching" else None)
    originals = [getattr(owner, name) for owner, name in h.hooks]
    with h.context(**options) as recorder:
        answer = h.execute()
        assert recorder.expected_request_sha256 == options.get("expected_request_sha256")
    assert answer is h.wrapper and answer.score is h.score
    assert h.delegate_calls == 1 and len(h.writer.requests) == len(h.writer.accounts) == len(h.writer.native) == 1
    assert h.writer.requests[0][0] == h.raw and h.writer.finished == [(0, answer)]
    stages = [entry[0] for entry in h.log]
    assert all(stages.count(stage) == 1 for stage in ("encode", "register", "begin", "delegate", "finish"))
    assert [getattr(owner, name) for owner, name in h.hooks] == originals


def test_changed_actual_request_hash_stops_before_registration_account_or_delegate_and_retains_failure(h):
    expected = sha256(h.raw).hexdigest()
    h.raw += b"actual request changed after preparation"
    originals = [getattr(owner, name) for owner, name in h.hooks]
    with h.context(expected_request_sha256=expected) as recorder:
        with pytest.raises(ValueError, match="actual request differs from prepared identity"):
            h.execute()
        assert recorder.failed and h.writer.poisoned
        with pytest.raises(ValueError, match="closed or failed"):
            h.execute()
    assert h.delegate_calls == 0 and not h.getter_inputs
    assert not h.writer.requests and not h.writer.accounts and not h.writer.native and not h.writer.finished
    assert not h.partial_packets and not h.writer.rows("native_dispatch")
    assert len(h.writer.rows("window_intent")) == 1
    failure, = h.writer.rows("window_failure")
    assert failure["account"] is None and failure["original_error_preserved"] is True
    assert failure["partial_custody"] == "UNAVAILABLE_NO_ATTACHED_NATIVE_NOT_INVENTED"
    assert not h.writer.rows("window_complete")
    assert [getattr(owner, name) for owner, name in h.hooks] == originals


@pytest.mark.parametrize("bad", [True, 1, "", "a" * 63, "a" * 65, "A" * 64, "g" * 64,
    b"a" * 64, StringSubclass("a" * 64)])
def test_invalid_expected_request_hash_cannot_install_hooks_or_touch_writer(h, bad):
    originals = [getattr(owner, name) for owner, name in h.hooks]
    with pytest.raises(ValueError, match="canonical SHA256"):
        with h.context(expected_request_sha256=bad):
            pytest.fail("invalid expected hash installed a recorder")
    assert [getattr(owner, name) for owner, name in h.hooks] == originals
    assert not h.log and not h.writer.poisoned and h.delegate_calls == 0
    assert not h.writer.requests and not h.writer.accounts and not h.writer.native


def test_reconcile_four_complete_packets_is_not_full_study_or_speedup_admission():
    rows = complete_rows()
    before = deepcopy(rows)
    result = roles.reconcile(rows)
    assert rows == before
    assert result == dict(status="PASS_FOUR_REFERENCE_ROLE_CONTROLS_NOT_FULL_STUDY",
        native_invocations=4, optimizer_proposals=0, same_window_score_audit_pairs=1,
        full_study_admitted=False, whole_phase_qualified=False,
        timing_scope="INSTRUMENTED_ROLE_DIAGNOSTIC_NOT_MATCHED_SPEEDUP")


@pytest.mark.parametrize("name", CASES)
def test_reconcile_requires_every_registered_role(name):
    rows = complete_rows()
    del rows[name]
    with pytest.raises(ValueError):
        roles.reconcile(rows)


@pytest.mark.parametrize("roster", [None, [], (), {}, "four"])
def test_reconcile_rejects_non_packets_and_incomplete_rosters(roster):
    with pytest.raises(ValueError):
        roles.reconcile(roster)


def test_reconcile_rejects_extra_unregistered_account():
    rows = complete_rows()
    rows["extra-score"] = deepcopy(rows["early-score"])
    with pytest.raises(ValueError):
        roles.reconcile(rows)


@pytest.mark.parametrize("name", CASES)
@pytest.mark.parametrize("field,bad", [("status", "PASS"), ("case", "late"),
    ("native_invocations", 0), ("native_invocations", 2), ("native_invocations", True),
    ("native_invocations", 1.0), ("optimizer_proposals", 1),
    ("optimizer_proposals", False), ("optimizer_proposals", 0.0), ("retention", "none"),
    ("params", {}), ("params", dict(funding_lookback=33, entry_bps=1.1)),
    ("params", dict(funding_lookback=34, entry_bps=1.2)),
    ("archive", {}), ("archive", dict(schema=archive.SCHEMA)),
    ("archive", dict(schema="quantbt.q121167.complete_study_archive.native_refs.v2"))])
def test_reconcile_rejects_wrong_account_parameters_or_encoding(name, field, bad):
    rows = complete_rows()
    rows[name][field] = bad
    with pytest.raises(ValueError):
        roles.reconcile(rows)


@pytest.mark.parametrize("name", CASES)
def test_reconcile_rechecks_original_projection_for_every_role(name):
    rows = complete_rows()
    rows[name]["projection"]["closing_at_ns"] += 1
    with pytest.raises(ValueError):
        roles.reconcile(rows)


@pytest.mark.parametrize("field,bad", [("packet", None), ("packet", []),
    ("archive", None), ("archive", []), ("archive", "native_refs_v1")])
def test_reconcile_rejects_malformed_packets_and_archive_roots(field, bad):
    rows = complete_rows()
    if field == "packet":
        rows["early-score"] = bad
    else:
        rows["early-score"][field] = bad
    with pytest.raises(ValueError):
        roles.reconcile(rows)


def test_reconcile_requires_exact_late_score_audit_parity():
    rows = complete_rows()
    rows["late-audit"]["parity_sha256"] = "b" * 64
    with pytest.raises(ValueError, match="parity"):
        roles.reconcile(rows)


@pytest.mark.parametrize("bad", [None, "", "a" * 63, "a" * 65, "A" * 64, "g" * 64, True, 1])
def test_matching_malformed_hashes_cannot_impersonate_parity(bad):
    rows = complete_rows()
    rows["late-score"]["parity_sha256"] = rows["late-audit"]["parity_sha256"] = bad
    with pytest.raises(ValueError):
        roles.reconcile(rows)


@pytest.mark.parametrize("bad", [None, False, 0, 1, "PASS", [], {}])
def test_reconcile_requires_explicit_independent_fill_oracle_pass(bad):
    rows = complete_rows()
    rows["late-audit"]["independent_fill_oracle_passed"] = bad
    with pytest.raises(ValueError):
        roles.reconcile(rows)


def test_early_and_forward_parity_hashes_are_not_economic_equivalence_claims():
    rows = complete_rows()
    rows["early-score"]["parity_sha256"] = "c" * 64
    rows["forward-score"]["parity_sha256"] = "d" * 64
    assert roles.reconcile(rows)["same_window_score_audit_pairs"] == 1


class BindingHarness:
    """Load binding source with only stdlib and authored relative owners."""
    def __init__(self, monkeypatch):
        self.imports = []
        self.module = ModuleType("_carry167_role_bindings_authored")
        self.module.__file__, self.module.__package__ = str(BINDINGS), "_carry167_role_authored"
        self.module.__dict__["__builtins__"] = {**vars(builtins), "__import__": self.import_module}
        monkeypatch.setitem(sys.modules, self.module.__name__, self.module)
        exec(compile(BINDINGS.read_bytes(), str(BINDINGS), "exec"), self.module.__dict__)

    def import_module(self, name, globals=None, locals=None, fromlist=(), level=0):
        self.imports.append((name, tuple(fromlist or ()), level))
        if level:
            if name == "":
                assert tuple(fromlist) == ("qualify",)
                return NS(qualify=NS())
            if name == "carry167_coordinator":
                return NS(CONTRACT={}, OPS=frozenset(), StudyInputs=NS)
            if name == "carry167_study_archive":
                assert tuple(fromlist) == ("StudyArchive",)
                return NS(StudyArchive=archive.StudyArchive)
            raise AssertionError("forbidden actual relative owner: " + name)
        if name.split(".")[0] not in sys.stdlib_module_names:
            raise AssertionError("forbidden endpoint/native/optimizer import: " + name)
        return builtins.__import__(name, globals, locals, fromlist, level)


def test_writer_factory_default_identity_and_explicit_reference_partial(monkeypatch):
    binding = BindingHarness(monkeypatch).module
    assert binding.writer_factory() is archive.StudyArchive
    assert binding.writer_factory("inline_v1") is archive.StudyArchive
    factory = binding.writer_factory("native_refs_v1")
    assert type(factory) is partial and factory.func is archive.StudyArchive
    assert factory.args == () and factory.keywords == dict(supplement_encoding="native_refs_v1")
    parameter = inspect.signature(binding.actual_ops).parameters["supplement_encoding"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY and parameter.default == "inline_v1"


@pytest.mark.parametrize("encoding", [None, True, 0, "", "inline", "native_refs_v2",
    b"native_refs_v1", [], {}, StringSubclass("native_refs_v1")])
def test_unknown_writer_option_fails_before_target_mutation_or_actual_import(monkeypatch, tmp_path, encoding):
    harness = BindingHarness(monkeypatch)
    before = list(harness.imports)
    for operation in (harness.module.writer_factory, harness.module.actual_ops):
        with pytest.raises(ValueError, match="encoding"):
            operation(supplement_encoding=encoding)
    assert harness.imports == before
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("encoding", ["inline_v1", "native_refs_v1"])
def test_factory_authored_journal_roundtrip_preserves_full_supplement(monkeypatch, tmp_path, encoding):
    binding = BindingHarness(monkeypatch).module
    value = binding.writer_factory(encoding)(tmp_path / "study", binding=dict(source="AUTHORED"))
    number, _, _ = account(value, tmp_path)
    source = dict(array=np.array([20_000, -20], dtype="<i8"), score=None,
        status="UNDEFINED", reason="AUTHORED_ONLY", metadata=dict(extra_revision="future"))
    value.supplement(number, source)
    manifest = value.finalize(expected_chunks={})
    rows = read(value, manifest)
    expected = archive.REFERENCE_SCHEMA if encoding == "native_refs_v1" else archive.SCHEMA
    assert manifest["schema"] == expected and len(rows) == manifest["record_count"]
    assert {row["kind"] for row in rows} == {
        "binding", "request", "account_intent", "native_packet", "supplement", "source_chunk_roster"}
    row, = [row for row in rows if row["kind"] == "supplement"]
    assert codec.encode(row["decoded"]) == codec.encode(source)
    assert row["payload"]["account"] == number
    raw = value.objects.get(row["payload"]["object"])
    if encoding == "inline_v1":
        assert raw == codec.encode(source)
    else:
        envelope = codec.decode(raw)
        assert envelope["binding"]["account"] == number
        assert envelope["value"]["array"]["$carry167_native_array"]["path"] == ["balance_counts"]


def named_calls(node, name):
    return [item for item in ast.walk(node) if isinstance(item, ast.Call)
        and isinstance(item.func, ast.Name) and item.func.id == name]


def test_coordinator_forwards_only_explicit_sealed_option_with_old_default():
    tree = ast.parse(COORDINATOR.read_bytes())
    run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "run")
    assert run.body[0].value.func.id == "require_runtime"
    operation, = named_calls(run, "actual_ops")
    keyword, = operation.keywords
    assert keyword.arg == "supplement_encoding"
    option = keyword.value
    assert isinstance(option, ast.Call) and isinstance(option.func, ast.Attribute)
    assert option.func.value.id == "sealed" and option.func.attr == "get"
    assert [ast.literal_eval(arg) for arg in option.args] == ["study_supplement_encoding", "inline_v1"]
    assert not option.keywords
    inputs, = named_calls(run, "actual_inputs")
    coordinate, = named_calls(run, "coordinate")
    assert operation.lineno < inputs.lineno < coordinate.lineno


def test_actual_ops_selects_writer_before_any_examples_or_runtime_import():
    tree = ast.parse(BINDINGS.read_bytes())
    actual = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "actual_ops")
    assert isinstance(actual.body[0], ast.Assign)
    invocation = actual.body[0].value
    assert invocation.func.id == "writer_factory" and invocation.args[0].id == "supplement_encoding"
    namespace, = named_calls(actual, "SimpleNamespace")
    writer, = [keyword.value for keyword in namespace.keywords if keyword.arg == "writer"]
    assert isinstance(writer, ast.Name) and writer.id == "writer"


def source_function(path, name):
    return next(node for node in ast.parse(path.read_bytes()).body
        if isinstance(node, ast.FunctionDef) and node.name == name)


def test_role_runtime_executes_once_under_original_capture_then_reads_whole_archive_before_checks():
    execute = source_function(ROOT / "tools/q121_runtime/carry167_role_controls.py", "execute")
    invocation, = named_calls(execute, "execute_window")
    recorder, = named_calls(execute, "record_study")
    capture, = named_calls(execute, "capture_actual_work")
    assert {keyword.arg: ast.literal_eval(keyword.value) for keyword in recorder.keywords
        if keyword.arg in {"maximum_windows", "maximum_proposals"}} == {
            "maximum_windows": 1, "maximum_proposals": 1}
    expected, = [keyword.value for keyword in recorder.keywords if keyword.arg == "expected_request_sha256"]
    assert isinstance(expected, ast.Subscript) and expected.value.id == "prepared"
    assert ast.literal_eval(expected.slice) == "request_raw_sha256"
    assert recorder.lineno < invocation.lineno
    scope, = [node for node in ast.walk(execute) if isinstance(node, ast.With)
        and any(item.context_expr is recorder for item in node.items)]
    assert invocation in list(ast.walk(scope)) and any(item.context_expr is capture for item in scope.items)
    assert not any(invocation in list(ast.walk(node)) for node in ast.walk(execute)
        if isinstance(node, (ast.For, ast.While)))
    factory, = named_calls(execute, "writer_factory")
    assert [ast.literal_eval(arg) for arg in factory.args] == ["native_refs_v1"]
    finalized, = [node for node in ast.walk(execute) if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute) and node.func.attr == "finalize"]
    reader, = named_calls(execute, "iter_records")
    readback, = [node for node in ast.walk(execute) if isinstance(node, ast.For) and node.iter is reader]
    assert not any(isinstance(node, (ast.Break, ast.Return)) for node in ast.walk(readback))
    oracle, = named_calls(execute, "audit_actual_carry")
    parity, = [node for node in ast.walk(execute) if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute) and node.func.attr == "parity_payload"]
    assert invocation.lineno < finalized.lineno < readback.lineno < readback.end_lineno < oracle.lineno < parity.lineno
    census, = [node for node in ast.walk(execute) if isinstance(node, ast.If)
        and any(isinstance(item, ast.Constant) and item.value ==
            "complete actual role source/request/native/score/work census differs" for item in ast.walk(node))]
    assert readback.end_lineno < census.lineno < oracle.lineno
    validation, = [node for node in ast.walk(execute) if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute) and node.func.attr == "validate_score"]
    assert readback.end_lineno < validation.lineno < oracle.lineno
    assert validation.func.value.id == "roles"
    assert validation.args[0].value.id == "result" and validation.args[0].attr == "score"
    assert validation.args[1].id == "projection"
    oracle_save, = [node for node in ast.walk(execute) if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute) and node.func.attr == "save"
        and node.args and isinstance(node.args[0], ast.BinOp)
        and isinstance(node.args[0].right, ast.Constant) and node.args[0].right.value == "oracle.json"]
    oracle_check, = [node for node in ast.walk(execute) if isinstance(node, ast.If)
        and any(isinstance(item, ast.Constant) and item.value == "PASS_BOUNDED_ACTUAL_FILL_ORACLE"
            for item in ast.walk(node.test))]
    assert any(isinstance(node, ast.Raise) for node in oracle_check.body)
    status_check, = [node for node in ast.walk(oracle_check.test) if isinstance(node, ast.Compare)
        and isinstance(node.left, ast.Call) and isinstance(node.left.func, ast.Attribute)
        and node.left.func.value.id == "oracle" and node.left.func.attr == "get"]
    assert isinstance(status_check.ops[0], ast.NotEq)
    assert [ast.literal_eval(arg) for arg in status_check.left.args] == ["status"]
    passed, = [node for node in ast.walk(execute) if isinstance(node, ast.keyword)
        and node.arg == "independent_fill_oracle_passed"]
    assert oracle.lineno < oracle_save.lineno < oracle_check.lineno < passed.lineno
    calls = {node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(execute) if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))}
    assert not calls & {"backtest", "optimize", "optimize_params", "simulate", "fit", "create_study"}


def test_role_lane_gates_runtime_dispatch_and_registers_exactly_four_one_account_grants():
    tree = ast.parse((ROOT / "tools/q121_runtime/carry167_role_lane.py").read_bytes())
    assignments = {node.targets[0].id: node.value for node in tree.body
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    grants = assignments["GRANTS"]
    assert isinstance(grants, ast.DictComp) and ast.literal_eval(grants.value) == 1
    assert isinstance(grants.key, ast.BinOp) and isinstance(grants.key.op, ast.Add)
    assert ast.literal_eval(grants.key.left) == "control-"
    assert grants.key.right.id == grants.generators[0].target.id
    assert grants.generators[0].iter.value.id == "roles" and grants.generators[0].iter.attr == "CASES"
    order = assignments["ORDER"].elts
    assert [ast.literal_eval(node) for node in order[:5]] == ["pure", "architecture", "stage", "surface", "prepare"]
    assert isinstance(order[5], ast.Starred) and order[5].value.id == "GRANTS"
    assert ast.literal_eval(order[6]) == "reconcile" and len(order) == 7
    worker = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "worker")
    assert worker.body[0].value.func.id == "verify"
    guard = next(node for node in worker.body if isinstance(node, ast.If))
    assert any(isinstance(node, ast.Raise) for node in guard.body)
    assert "entry.json" in {node.value for node in ast.walk(guard.test) if isinstance(node, ast.Constant)}
    assert "DEADLINE" in {node.id for node in ast.walk(guard.test) if isinstance(node, ast.Name)}
    for name in ("stage", "surface", "prepare", "execute"):
        call, = named_calls(worker, name)
        assert guard.end_lineno < call.lineno
    dispatch, = [node for node in worker.body if isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare) and isinstance(node.test.comparators[0], ast.Name)
        and node.test.comparators[0].id == "GRANTS"]
    invocation, = named_calls(dispatch, "execute")
    assert invocation.args[1].func.attr == "removeprefix"
    assert ast.literal_eval(invocation.args[1].args[0]) == "control-"


def test_role_allowance_caps_and_fourth_entry_does_not_double_debit(tmp_path):
    node = source_function(ROOT / "tools/q121_runtime/carry167_role_lane.py", "allowance")
    namespace = dict(json=json, time=NS(time=lambda: 1000),
        GRANTS={"control-" + name: 1 for name in CASES})
    exec(compile(ast.Module(body=[node], type_ignores=[]), "<authored-role-allowance>", "exec"), namespace)
    allowance = namespace["allowance"]
    context, sealed = NS(lane=tmp_path), dict(deadline=3000)

    def entry(name):
        path = tmp_path / "commands" / name / "entry.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(dict(financial_attempt_slots_debited=1)), encoding="ascii")

    for name in CASES[:3]:
        entry("control-" + name)
    fourth = "control-" + CASES[3]
    assert allowance(context, fourth, sealed, 100) == 120
    entry(fourth)
    assert allowance(context, fourth, sealed, 100) == 120
    assert allowance(context, "reconcile", sealed, 100) == 180
    assert allowance(context, fourth, sealed, 2250) == 120
    with pytest.raises(ValueError, match="full role and exit budget required"):
        allowance(context, fourth, sealed, 2251)
    receipt = tmp_path / "commands" / "pure" / "receipt.json"
    receipt.parent.mkdir()
    receipt.write_text(json.dumps(dict(wall_seconds=450)), encoding="ascii")
    assert allowance(context, "architecture", sealed, 100) == 150
    receipt.write_text(json.dumps(dict(wall_seconds=596)), encoding="ascii")
    with pytest.raises(ValueError, match="role command budget exhausted"):
        allowance(context, "architecture", sealed, 100)
    with pytest.raises(ValueError, match="role command budget exhausted"):
        allowance(context, "reconcile", sealed, 2370)
    entry("unregistered-fifth-debit")
    with pytest.raises(ValueError, match="four role account attempts exhausted"):
        allowance(context, fourth, sealed, 100)
