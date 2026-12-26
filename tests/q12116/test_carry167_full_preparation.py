"""Authored cold source-chain witnesses; no endpoint, optimizer or native imports."""
import ast
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as NS

import pandas as pd
import pytest

from tests.q12116.carry_imports import carry_imports

ROOT = Path(__file__).resolve().parents[2]


with carry_imports():
    from examples._q121_carry_inputs import CarryFacts, make_request
    from quantbt.contracts._shared import canonical_json, content_digest
    from quantbt.core.financial_wfo import FinancialWfoPeriodV1
    from tools.q121_runtime import campaign164_store as store
    from tools.q121_runtime import carry167_full_preparation as prep
    from tools.q121_runtime.carry167_study_archive import Limits, Objects, PART

DAY, HOUR = 86_400_000_000_000, 3_600_000_000_000
LIMITS = Limits(max_bytes=48 * prep.MIB, max_object_bytes=16 * prep.MIB,
    max_records=114, max_accounts=1)


class Window:
    def __init__(self, h, *, index, params, source_signature, parts=(), **kwargs):
        self.h, self.index, self.params = h, index.copy(), dict(params)
        self.source_signature, self.parts = source_signature, tuple(parts)
        self.provider, self.interval_ns, self.delay = h.provider, HOUR, 1

    @property
    def period(self):
        return FinancialWfoPeriodV1(opening_at_ns=int(self.index[0].value) - HOUR,
            closing_at_ns=int(self.index[-1].value), interval_ns=HOUR,
            first_action_at_ns=int(self.index[0].value) + (self.delay - 1) * HOUR)

    def prepare(self, retention):
        children = self.parts or (self,)
        period = replace(children[0].period, closing_at_ns=children[-1].period.closing_at_ns)
        policies = tuple(NS(period=c.period, params=dict(c.params)) for c in children)
        self.h.prepared.append((self, retention))
        request = make_request(self.h.inputs.facts, NS(period=period, policies=policies, retention=retention))
        return NS(request=self.h.transform(request, self), strategy_factory=self.h.factory)


@pytest.fixture
def h(tmp_path, monkeypatch):
    value = NS(prepared=[], constructed=[], loaded=0, validated=0, factory_calls=0,
        transform=lambda request, window: request, now=0.0, rss=128 * 1024)
    index = pd.date_range("2022-01-01T01:00Z", periods=30 * 24, freq="h")
    start = int(index[0].value) - HOUR
    prices = tuple((start + i * HOUR, "2000.00", "2000.00") for i in range(-8, 30 * 24))
    funding = tuple((start + i * HOUR, "0.0001") for i in range(-8, 30 * 24 + 1, 8))
    facts = CarryFacts(prices, prices, funding, "a" * 64)
    frame = pd.DataFrame([[2000., 2001., 1999., 2000., 10.]] * len(index), index=index,
        columns=("open", "high", "low", "close", "volume"))
    folds = tuple(NS(fold_id=i, train_index=index[i * 24:(i + 2) * 24],
        test_index=index[(i + 2) * 24:(i + 3) * 24]) for i in range(28))
    value.provider = NS(provider_id="authored-carry", economics_id="e" * 64)
    value.inputs = NS(frame=frame, facts=facts, folds=folds, source_identity=facts.source_identity,
        market_identity="b" * 64, custody_identity="c" * 64,
        endpoint=NS(config=NS(wfo_financial_provider=value.provider)))
    def factory():
        value.factory_calls += 1
        pytest.fail("request preparation invoked the policy factory")
    value.factory = factory
    def constructor(**kwargs):
        value.constructed.append(kwargs)
        return Window(value, **kwargs)
    def stitch(children, calendar):
        return Window(value, index=calendar, params={}, parts=children,
            source_signature=content_digest([child.source_signature for child in children]))
    # Execute the qualified constructor/deployment bodies, with cold authored owners.
    source = ROOT / "tools/q121_runtime/wfo163_study.py"
    nodes = [node for node in ast.parse(source.read_bytes()).body
        if isinstance(node, ast.FunctionDef) and node.name in {"window", "deployment"}]
    original = ModuleType("tools.q121_runtime.wfo163_study")
    original.__dict__.update(FinancialWfoWindowV1=constructor, stitch_execution_windows=stitch,
        market_signature=lambda data, calendar: content_digest([int(t.value) for t in calendar]))
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), "exec"), original.__dict__)
    monkeypatch.setitem(sys.modules, original.__name__, original)
    monkeypatch.setattr(prep, "resource", NS(RUSAGE_SELF=0,
        getrusage=lambda who: NS(ru_maxrss=value.rss)))
    def load():
        value.loaded += 1
        return value.inputs
    def validate(inputs):
        assert inputs is value.inputs
        value.validated += 1
        return inputs.folds
    value.load, value.validate, value.entry = load, validate, prep._original_entry
    value.output = tmp_path / "preparation"
    def run(**kwargs):
        options = dict(preparation_entry=value.entry, validate_inputs=value.validate,
            clock=lambda: value.now)
        options.update(kwargs)
        return prep.prepare(value.load, value.output, **options)
    value.run = run
    with carry_imports():
        yield value


def document(root, name):
    value = store.json_object(store.read_file(root, name, prep.HEADER))
    if value.get("schema") == prep.SCHEMA + ".lossless_document":
        value = store.json_object(Objects(root / "objects", LIMITS).get(value["object"]))
    return value


def rows(h):
    return document(h.output, "manifest.json")["cases"]


def test_complete_exact_114_original_source_chain_and_controller_summary(h):
    result = h.run()
    assert result == document(h.output, "result.json")
    assert result["status"] == "PASS_CURRENT_CARRY_REQUEST_SHARING_ZERO_ACCOUNTS"
    assert (result["IS_preparations"], result["forward_preparations"], result["continuous_preparations"]) == (56, 56, 2)
    assert result["financial_invocations"] == result["optimizer_proposals"] == h.factory_calls == 0
    assert len(h.prepared) == result["preparations"] == 114 and h.loaded == h.validated == 1
    assert Counter(row["binding"]["role"] for row in rows(h)) == {"is": 56, "forward": 56, "continuous": 2}
    assert len(h.constructed) == 168
    assert all(row["route"] == "event_driven" and row["provider"] is h.provider for row in h.constructed)
    assert result["full_study_admitted"] is result["whole_study_bound"] is False
    assert result["original_lineage"] == dict(preparation_02=0, preparation_03=0, current=114)
    assert all(len(row["binding"]["policies"]) == 28 for row in rows(h)[-2:])
    assert rows(h)[-1]["binding"]["period"]["opening_at_ns"] == int(h.inputs.folds[0].test_index[0].value) - HOUR
    assert not (h.output / "failure.json").exists()


def test_full_requests_facts_frame_and_every_case_roundtrip_with_actual_inventory(h):
    result = h.run()
    objects = Objects(h.output / "objects", LIMITS)
    records = rows(h)
    for row, (window, retention) in zip(records, h.prepared):
        children = window.parts or (window,)
        value = NS(period=replace(children[0].period, closing_at_ns=children[-1].period.closing_at_ns),
            policies=tuple(NS(period=c.period, params=dict(c.params)) for c in children), retention=retention)
        expected = canonical_json(make_request(h.inputs.facts, value)).encode()
        assert objects.get(row["request"]["object"]) == expected
        assert row["binding"] == document(h.output, row["case_record"]["path"])["binding"]
    dependencies = result["dependencies"]
    assert objects.get(dependencies["facts"]) == canonical_json(h.inputs.facts).encode()
    assert len(json.loads(objects.get(dependencies["frame"]))["values"]) == len(h.inputs.frame)
    unique = {row["request"]["object"]["sha256"]: row["request"]["object"] for row in records}
    parts = {(p["shard"], p["encoded_sha256"]): p for ref in unique.values() for p in ref["parts"]}
    census = result["inventory"]["requests"]
    assert census["hashes"] == sorted(unique) and census["unique_objects"] == len(unique)
    assert census["raw_bytes"] == sum(ref["raw_bytes"] for ref in unique.values())
    assert census["encoded_bytes"] == sum(part["encoded_bytes"] for part in parts.values())
    assert census["unique_encoded_parts"] == len(parts)
    assert result["storage"]["allocated_bytes"] > 0 and result["readback_seconds"] == 0


def test_equal_requests_keep_independent_parameters_source_role_and_policy_bindings(h):
    h.run()
    low, high, *rest = rows(h)
    assert low["request"] == high["request"] and low["binding_sha256"] != high["binding_sha256"]
    assert low["binding"]["params"] == dict(funding_lookback=3, entry_bps=0.0)
    assert high["binding"]["params"] == dict(funding_lookback=60, entry_bps=2.0)
    high["binding"]["params"]["entry_bps"] = 999
    h.constructed[0]["params"]["funding_lookback"] = 999
    assert rows(h)[0]["binding"]["policies"][0]["params"]["funding_lookback"] == 3
    forward, audit = rows(h)[56:58]
    assert forward["request"]["object"] != audit["request"]["object"]
    assert forward["request"]["projection"]["request_contract"] != audit["request"]["projection"]["request_contract"]
    assert rest[-1]["binding"]["account_role"] == "continuous_deployment"
    assert rest[-1]["binding"]["bound_params"] == {}
    assert all(row["binding"]["params"] == prep.PARAMS for row in rows(h)[56:])


def test_case_parameter_dicts_are_independent_of_each_other_and_frozen_witness(h):
    values = list(prep.cases(h.inputs.folds))
    values[0]["params"]["funding_lookback"] = 999
    values[56]["params"]["entry_bps"] = 999
    assert values[2]["params"] == dict(funding_lookback=3, entry_bps=0.0)
    assert values[57]["params"] == prep.PARAMS == dict(funding_lookback=33, entry_bps=1.2)


@pytest.mark.parametrize("mismatch", ["bytes", "typed"])
def test_extreme_invariance_failure_retains_both_complete_original_case_records(h, monkeypatch, mismatch):
    if mismatch == "bytes":
        h.transform = lambda request, window: replace(request, order_bundle=replace(request.order_bundle,
            decision_times=())) if window.params.get("funding_lookback") == 60 else request
    else:
        from tools.q121_runtime import carry167_pilot_inputs
        original = carry167_pilot_inputs.request_projection
        def projection(request):
            value = original(request)
            if len(h.prepared) == 2: value["request_contract"] = "d" * 64
            return value
        monkeypatch.setattr(carry167_pilot_inputs, "request_projection", projection)
    with pytest.raises(ValueError, match="invariance failed"):
        h.run()
    assert document(h.output, "failure.json")["complete_case_records"] == 2
    assert document(h.output, "is-00-low.json")["binding"]["params"] != document(h.output, "is-00-high.json")["binding"]["params"]
    assert len(h.prepared) == 2 and not (h.output / "result.json").exists()


def test_changed_action_eligibility_is_not_merged_even_with_same_retention(h):
    spec = next(prep.cases(h.inputs.folds))
    window = h.entry(h.inputs, spec)
    custody = prep._Custody(h.output, LIMITS)
    encode = lambda value: canonical_json(value).encode()
    dependencies = {key: custody.body(raw) for key, raw in prep._source_bytes(h.inputs, encode).items()}
    first_binding = prep._binding(h.inputs, window, spec, dependencies, custody, encode)
    raw, first = prep._request(window.prepare("score").request, custody, encode)
    window.delay = 2
    changed_binding = prep._binding(h.inputs, window, spec, dependencies, custody, encode)
    changed_raw, second = prep._request(window.prepare("score").request, custody, encode)
    assert raw != changed_raw and first["object"] != second["object"]
    assert first["projection"]["request_contract"] != second["projection"]["request_contract"]
    assert first_binding["policies"] != changed_binding["policies"] and h.factory_calls == 0


def test_missing_from_request_funding_prehistory_remains_pinned_separately(h):
    first = h.run()
    before = rows(h)[0]
    facts = h.inputs.facts
    h.inputs.facts = replace(facts, funding=((facts.funding[0][0], "0.0099"), *facts.funding[1:]))
    h.output = h.output.with_name("different-prefix")
    second = h.run()
    after = rows(h)[0]
    assert before["request"] == after["request"]
    assert first["dependencies"]["facts"] != second["dependencies"]["facts"]
    assert before["binding"]["prefix"]["sha256"] != after["binding"]["prefix"]["sha256"]
    assert before["binding"]["source_identity"] == after["binding"]["source_identity"]
    assert before["binding_sha256"] != after["binding_sha256"]


@pytest.mark.parametrize("change", ["frame", "facts", "source"])
def test_full_source_drift_fails_without_success_or_retry(h, change):
    original = h.entry
    def entry(inputs, spec):
        if not h.prepared:
            if change == "frame": inputs.frame.iloc[0, 4] = 999
            elif change == "source": inputs.source_identity = "d" * 64
            else: inputs.facts = replace(inputs.facts, funding=((inputs.facts.funding[0][0], "0.0099"), *inputs.facts.funding[1:]))
        return original(inputs, spec)
    with pytest.raises(ValueError, match="drift|pin differs"):
        h.run(preparation_entry=entry)
    assert not (h.output / "result.json").exists() and (h.output / "failure.json").is_file()
    assert len(h.prepared) == 114


@pytest.mark.parametrize("name", ["run_financial_account_v1", "from_financial_request",
    "run_financial_replay", "optimize_params", "_run_optuna"])
def test_forbidden_calls_are_stopped_by_original_guard_and_profile_is_restored(h, name):
    namespace, profile = {}, sys.getprofile()
    exec(f"def {name}():\n    raise AssertionError('forbidden body entered')", namespace)
    def entry(inputs, spec):
        namespace[name]()
    with pytest.raises(ValueError, match="execution boundary violated"):
        h.run(preparation_entry=entry)
    assert sys.getprofile() is profile and not h.prepared
    assert document(h.output, "failure.json")["complete_case_records"] == 0


@pytest.mark.parametrize("budget", ["records", "object", "time", "rss"])
def test_finite_limits_keep_available_prefix_without_truncation(h, budget):
    options = {}
    if budget == "records": options["limits"] = replace(LIMITS, max_records=1)
    elif budget == "object": options["limits"] = replace(LIMITS, max_object_bytes=1)
    elif budget == "rss": h.rss = 1024 * 1024 + 1
    else:
        original = h.entry
        def entry(inputs, spec):
            h.now = 901
            return original(inputs, spec)
        options["preparation_entry"] = entry
    with pytest.raises(ValueError): h.run(**options)
    assert (h.output / "failure.json").is_file() and not (h.output / "result.json").exists()
    assert len(h.prepared) == (1 if budget in {"records", "time"} else 0)
    with pytest.raises(FileExistsError): h.run()


def test_lossless_large_records_and_manifest_are_chunked_not_truncated(h, monkeypatch):
    original = prep._binding
    marker = "complete-original-row" * 20000
    def binding(*args, **kwargs):
        value = original(*args, **kwargs)
        if value["case"] == "is-00-low": value["future_field"] = marker
        return value
    monkeypatch.setattr(prep, "_binding", binding)
    h.run()
    assert rows(h)[0]["binding"]["future_field"] == marker
    assert document(h.output, "is-00-low.json")["binding"]["future_field"] == marker
    assert json.loads((h.output / "manifest.json").read_bytes())["schema"].endswith("lossless_document")
    assert len(rows(h)) == 114 and (h.output / "result.json").stat().st_size <= prep.HEADER


def test_multi_part_body_roundtrip_detects_corruption(h):
    custody = prep._Custody(h.output, LIMITS)
    raw = b"full-record:" + b"a" * PART + b"b" * PART
    ref = custody.body(raw)
    assert len(ref["parts"]) == 3 and custody.objects.get(ref) == raw
    part = ref["parts"][0]
    path = custody.objects.root / part["shard"] / (part["encoded_sha256"] + ".blob")
    path.chmod(0o644)
    encoded = path.read_bytes()
    path.write_bytes(encoded[:-1] + bytes([encoded[-1] ^ 1]))
    with pytest.raises(ValueError): custody.objects.get(ref)


def test_original_entry_error_keeps_completed_prefix_and_is_never_retried(h):
    original, calls = RuntimeError("original authored preparation failure"), []
    def entry(inputs, spec):
        calls.append(spec["case"])
        if len(calls) == 2: raise original
        return h.entry(inputs, spec)
    with pytest.raises(RuntimeError) as caught:
        h.run(preparation_entry=entry)
    assert caught.value is original and calls == ["is-00-low", "is-00-high"]
    assert document(h.output, "failure.json")["complete_case_records"] == 1
    assert document(h.output, "is-00-low.json")["binding"]["case"] == "is-00-low"
    assert not (h.output / "result.json").exists() and len(h.prepared) == 1


def test_public_run_binds_actual_loader_original_entry_validate_and_returns_zero(h, monkeypatch):
    calls = []
    for name, attributes in (("carry167_coordinator_bindings", dict(actual_inputs=h.load)),
            ("carry167_coordinator", dict(validate=h.validate))):
        module = ModuleType("tools.q121_runtime." + name)
        module.__dict__.update(attributes)
        monkeypatch.setitem(sys.modules, module.__name__, module)
    def prepare(loader, output, **kwargs):
        calls.append((loader, output, kwargs))
    from tools.q121_runtime.carry167_preparation_recovery import COMPLETION_PROOF_SHA256
    store.write_file(h.output.parent / "commands/prepare", "entry.json", store.json_bytes(dict(timeout=600.)))
    monkeypatch.setattr(prep, "prepare", prepare)
    assert prep.run(NS(lane=h.output.parent)) == 0
    assert calls == [(h.load, h.output, dict(preparation_entry=prep._original_entry,
        validate_inputs=h.validate, max_seconds=600., previous_root=h.output.parent.parent /
            "carry-full-preparation-03/preparation", previous_proof_sha256=COMPLETION_PROOF_SHA256,
        previous_prefix="completion110"))]
    assert h.loaded == 0


def test_preparation_source_has_no_execution_factory_or_optimizer_call():
    tree = ast.parse(Path(prep.__file__).read_bytes())
    names = {node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))}
    assert not names & {"backtest", "execute_window", "strategy_factory", "strategy_class", "CarryPolicy",
        "run_financial_account_v1", "optimize", "optimize_params", "create_study", "fit", "build_signal"}
    assert "canonical_identity" not in names
    assert {"_zero_account", "canonical_json", "request_projection", "deployment", "window"} <= names


def test_raw_byte_canonical_identity_matches_previous_encoder_without_second_render(h):
    from tools.q121_runtime.joint166_identity import canonical_identity
    custody = prep._Custody(h.output, LIMITS)
    for retention in ("score", "audit"):
        window = h.entry(h.inputs, next(prep.cases(h.inputs.folds)))
        request = window.prepare(retention).request
        calls = []
        def encode(value):
            calls.append(value)
            return canonical_json(value).encode()
        raw, row = prep._request(request, custody, encode)
        assert calls == [request]
        assert row["canonical_identity"] == canonical_identity(request)
        assert row["canonical_identity"] == dict(sha256=store.digest(raw), canonical_bytes=len(raw))
