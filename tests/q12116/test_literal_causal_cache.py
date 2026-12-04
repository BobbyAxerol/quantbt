"""CAU-13 owner controls, authored source-only; main owns sealed execution.

The native node constructs immutable inputs only, never a runner or session.
Source gaps are findings, not a claim that arbitrary decision tapes are causal.
"""

from __future__ import annotations

import ast
import base64
from collections import Counter
from collections.abc import Mapping
from contextlib import nullcontext
from dataclasses import fields, is_dataclass, replace
from enum import Enum
from functools import partial
import hashlib
import inspect
import json
import os
from pathlib import Path
from types import SimpleNamespace
import traceback

import numpy as np
import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/q12116/fixtures"
PROTOCOL = FIXTURES / "causal_cache.json"
DEPS = (
    "src/quantbt/preparation/cache.py",
    "src/quantbt/preparation/native_execution.py",
    "src/quantbt/optimization/meta_selection/witness.py",
    "src/quantbt/optimization/meta_selection/observer.py",
    "src/quantbt/optimization/meta_selection/domains/contracts.py",
    "src/quantbt/metrics/_financial_wfo_identity.py",
    "src/quantbt/core/financial_replay.py",
    "src/quantbt/strategies/reactive_wfo.py",
    "src/quantbt/endpoint.py",
    "examples/wfo_meta_reactive_grid.py",
    "rust/native_event/src/lib.rs",
    "rust/crates/quantbt-execution/src/lib.rs",
    "tests/native_event/test_phase54a5_prepared_cache_boundary.py",
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _pack(value):
    if isinstance(value, Enum):
        return value.value
    if value is None or type(value) in (bool, int, float, str):
        return value
    if isinstance(value, np.generic):
        return _pack(value.item())
    if isinstance(value, np.ndarray):
        data = np.ascontiguousarray(value).tobytes()
        return dict(dtype=value.dtype.str, shape=list(value.shape), values=value.tolist(),
                    bytes_base64=base64.b64encode(data).decode("ascii"), sha256=_sha(data),
                    writeable=bool(value.flags.writeable))
    if isinstance(value, pd.Timestamp):
        return dict(iso=value.isoformat(), nanoseconds=int(value.value))
    if isinstance(value, pd.DatetimeIndex):
        return dict(timezone=str(value.tz), nanoseconds=_pack(value.as_unit("ns").asi8))
    if isinstance(value, pd.DataFrame):
        return dict(index=_pack(value.index), columns=list(value.columns),
                    dtypes=[str(dtype) for dtype in value.dtypes],
                    arrays={name: _pack(value[name].to_numpy()) for name in value})
    if isinstance(value, pd.Series):
        return dict(index=_pack(value.index), name=value.name, values=_pack(value.to_numpy()))
    if is_dataclass(value) and not isinstance(value, type):
        return dict(type=type(value).__module__ + "." + type(value).__qualname__,
                    fields={field.name: _pack(getattr(value, field.name)) for field in fields(value)})
    if isinstance(value, Mapping):
        return {str(key): _pack(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_pack(item) for item in value]
    raise TypeError("unregistered evidence type: " + type(value).__qualname__)


def _core(core):
    names = ("bars", "symbols", "prepared_bytes", "fingerprint", "template_fingerprint",
             "workload_kind", "output_profile", "source_market_bytes", "view_bytes",
             "audit_detail_row_limit", "order_ambiguity_capture_limit", "request_schema",
             "request_version", "protocol_version")
    return dict(type=type(core).__module__ + "." + type(core).__qualname__,
                python_id=id(core),
                getters={name: _pack(getattr(core, name)) for name in names if hasattr(core, name)})


def _handle(value):
    result = dict(type=type(value).__qualname__, python_id=id(value), core=_core(value.core))
    for field in fields(value):
        if field.name == "core":
            continue
        item = getattr(value, field.name)
        result[field.name] = _handle(item) if field.name in {"market", "template"} and item is not None else _pack(item)
    return result


class _Evidence:
    def __init__(self, node, destination):
        self.root = Path(destination)
        self.root.mkdir(parents=True, exist_ok=True)
        self.node, self.records, self.work = node, [], Counter()
        self.sources = {path: _sha((ROOT / path).read_bytes()) for path in DEPS}
        self.sources[str(Path(__file__).relative_to(ROOT))] = _sha(Path(__file__).read_bytes())
        self.sources[str(PROTOCOL.relative_to(ROOT))] = _sha(PROTOCOL.read_bytes())
        self.sources[str((FIXTURES / "causal_findings.json").relative_to(ROOT))] = _sha(
            (FIXTURES / "causal_findings.json").read_bytes())
        self.save("registration", dict(sources=self.sources, node=node,
                                      financial_invocations=0, fits=0))

    def save(self, label, data):
        payload = _json(_pack(data)).encode("ascii") + b"\n"
        path = self.root / ("cache_" + self.node + "_" + label + ".json")
        with path.open("xb") as stream:
            stream.write(payload)
        if len(payload) > 2 * 1024**2:
            raise AssertionError("full cache evidence retained; registered 2MiB record cap exceeded")

    def call(self, label, function, inputs, *, describe=lambda value: value, catch=()):
        ordinal = len(self.records)
        target = function.func if isinstance(function, partial) else function
        route = getattr(target, "__module__", type(target).__module__) + "." + getattr(
            target, "__qualname__", type(target).__qualname__)
        try:
            origin = inspect.getsourcefile(target)
        except TypeError:
            origin = None
        record = dict(label=label, route=route, input=_pack(inputs), status="STARTED",
                      source_path=origin,
                      source_sha256=_sha(Path(origin).read_bytes()) if origin else None,
                      work_before=dict(self.work))
        self.records.append(record)
        self.save("%03d_input" % ordinal, record)
        self.work[route] += 1
        try:
            result = function()
            record.update(status="RETURNED", output=_pack(describe(result)))
        except BaseException as error:
            record.update(status="RAISED", error=dict(type=type(error).__name__,
                          message=str(error), traceback=traceback.format_exc()))
            record["work_after"] = dict(self.work)
            self.save("%03d_output" % ordinal, record)
            if isinstance(error, catch):
                return error
            raise
        record["work_after"] = dict(self.work)
        self.save("%03d_output" % ordinal, record)
        return result

    def seal(self, **extra):
        self.save("complete", dict(records=self.records, sources=self.sources,
                                   work=dict(self.work), **extra))


@pytest.fixture
def evidence(request, tmp_path):
    return _Evidence(request.node.name, os.environ.get("Q121_EVIDENCE_DIR") or tmp_path)


def _frame():
    index = pd.date_range("2026-04-01", periods=8, freq="1D", tz="UTC")
    close = 100.0 + np.arange(8, dtype=np.float64)
    return pd.DataFrame(dict(open=close, high=close + 1, low=close - 1,
                             close=close, volume=np.full(8, 20.0)), index=index)


def _recorded_request():
    from quantbt.core.financial_replay import (
        FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
        FinancialReplayRequest,
    )

    fill = FinancialOperation(10, 20, "position_fill", (0, 0, 1), 10, 12,
                              price="100", fees=((0, 100, 1),))
    return FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency(".01"),), operations=(fill,),
        as_of=30, reporting_currency=0, fx=(FinancialPrice(1.0, 0, 0),),
        instruments=(FinancialInstrument(0, "1"),),
        opening_balances=((0, 0, (2_000_000, 0, 0, 0, 0, 0, 0)),),
        marks=(FinancialPrice(100.0, 0, 0),), retention="audit")


def test_recorded_fill_request_identity(evidence):
    from quantbt.metrics._financial_wfo_identity import request_identity

    base = _recorded_request()
    fill = base.operations[0]
    changes = dict(
        exact_copy=replace(base),
        fee=replace(base, operations=(replace(fill, fees=((0, 101, 1),)),)),
        fill_price=replace(base, operations=(replace(fill, price="101"),)),
        fill_quantity=replace(base, operations=(replace(fill, payload=(0, 0, 2)),)),
        fill_available=replace(base, operations=(replace(fill, available_at=13),)),
        fill_source=replace(base, operations=(replace(fill, source_event_id=21),)),
        fill_revision=replace(base, operations=(replace(fill, revision=1),)),
        profile_revision=replace(base, profile_revision=1),
        retention=replace(base, retention="score"),
        cutoff=replace(base, as_of=31),
        future_suffix=replace(base, operations=(fill, replace(fill, operation_id=11,
            source_event_id=21, economic_at=40, available_at=42, price="105"))),
    )
    identities = {}
    for label, request in dict(base=base, **changes).items():
        identities[label] = evidence.call(label, partial(request_identity, request),
                                          dict(owner="request_identity", request=request))
    evidence.seal(identities=identities, scope="typed recorded-fact input hashing, not admission or execution")
    assert identities["exact_copy"] == identities["base"]
    changed = [identity for label, identity in identities.items() if label not in {"base", "exact_copy"}]
    assert len(set(changed + [identities["base"]])) == len(changed) + 1
    assert all(len(identity) == 64 for identity in identities.values())
    assert base.operations == (fill,) and fill.price == "100" and fill.fees == ((0, 100, 1),)


def test_prepared_witness_prefix_and_header_identity(evidence):
    from quantbt.endpoint import EndpointConfig
    from quantbt.optimization.meta_selection.common import MetaRecordError
    from quantbt.optimization.meta_selection.observer import economics_identity, market_signature
    from quantbt.optimization.meta_selection.witness import PreparedMetricWitness

    frame = _frame()
    rates = pd.Series(np.arange(8, dtype=np.float64) / 10_000, index=frame.index)
    config = EndpointConfig(fee_rate=0.0002, funding_rate=rates, symbols=("ETHUSDT",))
    changed_fee = replace(config, fee_rate=0.0003)
    economics = {label: evidence.call("economics_" + label,
        partial(economics_identity, cfg), dict(config=cfg))
        for label, cfg in (("base", config), ("fee", changed_fee))}
    owners = []

    def owner(label, data, cfg):
        result = evidence.call(label, partial(PreparedMetricWitness, data, config=cfg),
            dict(frame=data, config=cfg), describe=lambda result: result.metadata)
        owners.append(result)
        return result

    def signature(label, witness, data, index):
        return evidence.call(label, partial(witness.market_signature, data, index),
                             dict(frame=data, index=index, before=witness.metadata))

    first = owner("owner_base", frame, config)
    index = frame.index[1:4]
    prefix = frame.iloc[:4]
    signatures = dict(base=signature("prefix_base", first, prefix, index),
                      repeat=signature("prefix_repeat", first, prefix, index),
                      copied=signature("prefix_copy", first, prefix.copy(deep=True), index))
    signatures["reference"] = evidence.call("prefix_reference",
        partial(market_signature, frame, index, config=config), dict(frame=frame, index=index, config=config))
    suffix = frame.copy(deep=True)
    suffix.loc[suffix.index[4:], ["open", "high", "low", "close"]] += 10.0
    suffix_rates = rates.copy(deep=True)
    suffix_rates.iloc[4:] += 0.01
    suffix_config = replace(config, funding_rate=suffix_rates)
    second = owner("owner_suffix", suffix, suffix_config)
    signatures["suffix_prefix"] = signature("suffix_prefix", second, suffix.iloc[:4], index)
    signatures["base_full"] = signature("base_full", first, frame, frame.index[1:])
    signatures["suffix_full"] = signature("suffix_full", second, suffix, suffix.index[1:])
    inside = frame.copy(deep=True)
    inside.iloc[2, inside.columns.get_loc("close")] += 0.5
    third = owner("owner_prefix_mutation", inside, config)
    signatures["inside"] = signature("inside", third, inside.iloc[:4], index)
    signatures["later_cutoff"] = signature("later_cutoff", first, frame.iloc[:5], frame.index[1:5])
    inside_rates = rates.copy(deep=True)
    inside_rates.iloc[2] += 0.01
    fourth = owner("owner_funding_mutation", frame, replace(config, funding_rate=inside_rates))
    signatures["funding"] = signature("funding", fourth, prefix, index)
    headers = {}
    header_args = dict(initial_capital=20_000.0, economics_id=economics["base"],
                       metric_id="literal-existing-header-contract", input_signature=signatures["base"])
    for label, calendar, args in (
        ("base", index, header_args), ("repeat", index, header_args),
        ("fee", index, dict(header_args, economics_id=economics["fee"])),
        ("input", index, dict(header_args, input_signature=signatures["inside"])),
        ("cutoff", frame.index[1:5], header_args),
    ):
        headers[label] = evidence.call("header_" + label,
            partial(first.header, calendar, **args),
            dict(index=calendar, arguments=args, before=first.metadata), describe=lambda value: value.hexdigest())
    pristine = headers["base"].hexdigest()
    headers["base"].update(b"independent-original-result")
    isolated = evidence.call("header_after_caller_update", partial(first.header, index, **header_args),
        dict(index=index, arguments=header_args), describe=lambda value: value.hexdigest())
    validation = [evidence.call("validate_%d" % ordinal, witness.validate_source,
                               dict(before=witness.metadata)) for ordinal, witness in enumerate(owners)]
    frame.iloc[2, frame.columns.get_loc("close")] += 0.25
    lookup_error = evidence.call("post_mutation_before_validation",
        partial(first.market_signature, frame.iloc[:4], index),
        dict(frame=frame.iloc[:4], index=index, before=first.metadata), catch=(MetaRecordError,))
    mutation_error = evidence.call("source_mutation", first.validate_source,
        dict(frame=frame, before=first.metadata), catch=(MetaRecordError,))
    metadata = [witness.metadata for witness in owners]
    for ordinal, witness in enumerate(owners):
        evidence.call("close_%d" % ordinal, witness.close, dict(before=witness.metadata))
    evidence.seal(signatures=signatures, headers={name: value.hexdigest() for name, value in headers.items()},
                  pristine_header=pristine, isolated_header=isolated.hexdigest(),
                  prefix_mutation_lookup_error=str(lookup_error),
                  metadata_before_close=metadata, metadata_after_close=[w.metadata for w in owners])
    assert signatures["base"] == signatures["repeat"] == signatures["copied"] == signatures["reference"] == signatures["suffix_prefix"]
    assert signatures["base_full"] != signatures["suffix_full"]
    assert all(signatures[name] != signatures["base"] for name in ("inside", "later_cutoff", "funding"))
    assert economics["base"] != economics["fee"]
    assert headers["repeat"].hexdigest() == isolated.hexdigest() == pristine
    assert headers["base"].hexdigest() != pristine
    assert all(headers[name].hexdigest() != pristine for name in ("fee", "input", "cutoff"))
    assert type(lookup_error) is MetaRecordError and str(lookup_error) == "META_WITNESS_SOURCE_MUTATED"
    assert metadata[0]["market_hits"] == 1 and metadata[0]["reference_fallbacks"] == 1
    assert metadata[0]["header_hits"] == 2 and metadata[0]["header_misses"] == 4
    assert validation == [None] * 4
    assert type(mutation_error) is MetaRecordError and str(mutation_error) == "META_WITNESS_SOURCE_MUTATED"
    assert all(w.metadata["closed"] and w.metadata["retained_bytes"] == 0 for w in owners)


def test_permission_guards_and_payload_provenance_gap(evidence):
    from quantbt.optimization.meta_selection.common import MetaRecordError
    from quantbt.optimization.meta_selection.domains.contracts import (
        EvaluationBinding, EvaluationStage, InputKind,
    )
    from quantbt.metrics._financial_wfo_identity import request_identity

    index = _frame().index[:4]
    payload = _recorded_request()
    identity = evidence.call("payload_identity", partial(request_identity, payload), dict(request=payload))
    arguments = dict(domain="financial_request", input_kind=InputKind.FINANCIAL_REQUEST,
        stage=EvaluationStage.CURRENT_IS, index=index, params={}, payload=payload,
        input_signature=identity, information_as_of=index[-1])
    outcomes = {}
    roster = dict(
        current=arguments,
        future_index=dict(arguments, information_as_of=index[-2]),
        forward_valid=dict(arguments, stage=EvaluationStage.POST_SEAL_FORWARD,
            index=index[2:], information_as_of=index[0], decision_sealed_at=index[1]),
        forward_unsealed=dict(arguments, stage=EvaluationStage.POST_SEAL_FORWARD,
            index=index[2:], information_as_of=index[0], decision_sealed_at=index[2]),
        forward_after_cutoff=dict(arguments, stage=EvaluationStage.POST_SEAL_FORWARD,
            index=index[2:], information_as_of=index[1], decision_sealed_at=index[0]),
    )
    # This actual acceptance witnesses the missing payload/signature join; it is
    # not a proposed causal permission or a replacement for the caller's guard.
    other_payload = replace(payload, profile_revision=1)
    roster["unverified_payload_gap"] = dict(arguments, payload=other_payload)
    other_fee = replace(payload, operations=(replace(payload.operations[0], fees=((0, 101, 1),)),))
    roster["other_economics_payload_gap"] = dict(arguments, payload=other_fee)
    future_payload = replace(payload, as_of=int(index[-1].value), operations=(replace(
        payload.operations[0], economic_at=int(index[-1].value) + 1,
        available_at=int(index[-1].value) + 2),))
    future_identity = evidence.call("future_payload_identity", partial(request_identity, future_payload),
                                    dict(request=future_payload))
    roster["future_payload_gap"] = dict(arguments, payload=future_payload, input_signature=future_identity)
    for label, args in roster.items():
        outcomes[label] = evidence.call(label, partial(EvaluationBinding, **args),
                                       args, catch=(MetaRecordError,))
    evidence.seal(outcomes={label: (dict(type=type(value).__name__, message=str(value))
        if isinstance(value, BaseException) else _pack(value)) for label, value in outcomes.items()},
        gap="EvaluationBinding validates calendar/seal, not payload hash or producer information frontier")
    assert isinstance(outcomes["current"], EvaluationBinding)
    assert isinstance(outcomes["forward_valid"], EvaluationBinding)
    for name, message in (("future_index", "META_DOMAIN_FUTURE_INPUT"),
                          ("forward_unsealed", "META_DOMAIN_UNSEALED_FORWARD"),
                          ("forward_after_cutoff", "META_DOMAIN_UNSEALED_FORWARD")):
        assert type(outcomes[name]) is MetaRecordError and str(outcomes[name]) == message
    gap = outcomes["unverified_payload_gap"]
    assert isinstance(gap, EvaluationBinding) and gap.payload is other_payload
    assert gap.payload != outcomes["current"].payload and gap.input_signature == identity
    assert isinstance(outcomes["other_economics_payload_gap"], EvaluationBinding)
    assert outcomes["other_economics_payload_gap"].payload.operations[0].fees == ((0, 101, 1),)
    assert outcomes["other_economics_payload_gap"].input_signature == identity
    assert isinstance(outcomes["future_payload_gap"], EvaluationBinding)
    assert outcomes["future_payload_gap"].payload.operations[0].available_at > future_payload.as_of
    assert future_identity != identity


def test_existing_strategy_owner_rejects_live_state_reuse(evidence):
    from examples.wfo_meta_reactive_grid import PreparedGrid
    from quantbt.strategies.reactive_wfo import (
        PreparedReactiveWfoStrategyAdapterV1, PreparedReactiveWfoUnsupported, ReactiveWfoTaskV1,
    )

    index = _frame().index
    task = ReactiveWfoTaskV1("literal-cache", "candidate-3", 0, "is", 0, 4, 0, 3,
        index[0], index[3], index[4], index[-1], 731, "literal-market")
    stats = dict(strategy_builds=0)
    prepared = PreparedGrid()
    adapter = PreparedReactiveWfoStrategyAdapterV1(prepared, nullcontext(), {}, index,
        "literal-market", "literal-cache", _stats=stats)
    first = evidence.call("first", partial(adapter.build_strategy, params={"window": 3}, task=task),
        dict(task=task, params=dict(window=3)), describe=lambda value: dict(
            python_id=id(value), task=value.task, state=value.quantbt_state_fingerprint()))
    other_task = replace(task, candidate_id="candidate-5", seed=732)
    second = evidence.call("fresh", partial(adapter.build_strategy, params={"window": 5}, task=other_task),
        dict(task=other_task, params=dict(window=5)), describe=lambda value: dict(
            python_id=id(value), task=value.task, state=value.quantbt_state_fingerprint()))
    # The field and fingerprint semantics come from the existing example.
    first.fill_feedback_count = 1
    changed_state = evidence.call("existing_state_fingerprint", first.quantbt_state_fingerprint,
                                  dict(fill_feedback_count=1, window=first.window))

    class ReusingGrid(PreparedGrid):
        def build_strategy(self, *, params, task):
            return first

    adapter.prepared = ReusingGrid()
    rejected = evidence.call("live_reuse", partial(adapter.build_strategy,
        params={"window": 3}, task=other_task), dict(task=other_task, params=dict(window=3),
        retained_python_id=id(first), existing_state=changed_state), catch=(PreparedReactiveWfoUnsupported,))
    final_first = evidence.call("final_first_state", first.quantbt_state_fingerprint,
                                dict(window=first.window, fill_feedback_count=first.fill_feedback_count))
    final_second = evidence.call("final_second_state", second.quantbt_state_fingerprint,
                                 dict(window=second.window, fill_feedback_count=second.fill_feedback_count))
    evidence.call("close_adapter", adapter.close, dict(stats=stats))
    evidence.seal(first_state=final_first, second_state=final_second,
                  first_id=id(first), second_id=id(second), stats=stats,
                  gap="Live-object isolation is not a mutable-state content-addressed tape cache")
    assert first is not second and first.task is task and second.task is other_task
    assert changed_state == final_first == (3, 1) and final_second == (5, 0)
    assert type(rejected) is PreparedReactiveWfoUnsupported
    assert str(rejected) == ("reactive WFO build_strategy reused one mutable strategy object across tasks; "
                             "return a fresh object or explicitly declare quantbt_stateless_reactive_v1=True")
    assert stats["strategy_builds"] == 2 and len(adapter._live_mutable_by_id) == 2
    assert adapter._closed
    assert first.fill_feedback_count == 1  # Rejection occurs before reset.


class _NativeConstructionWitness:
    """Count then delegate to real constructors; never manufacture core identity."""

    def __init__(self, native, evidence):
        self.native, self.evidence, self.counts = native, evidence, Counter()
        self.NativeExecutionTemplateCore = SimpleNamespace(from_prepared=self.template)
        self.NativeExecutionRequestCore = SimpleNamespace(from_template_command_tape=self.request)

    def construct(self, name, constructor, args, kwargs, limit):
        self.counts[name] += 1
        self.evidence.save("native_%s_%02d_intent" % (name, self.counts[name]),
            dict(constructor=name, ordinal=self.counts[name], limit=limit,
                 args=[_core(arg) if isinstance(arg, (self.native.FullPreparedMarketCore,
                     self.native.NativeExecutionTemplateCore, self.native.NativeExecutionRequestCore))
                     else _pack(arg) for arg in args],
                 kwargs=kwargs))
        if self.counts[name] > limit:
            raise AssertionError("unregistered native constructor: " + name)
        result = constructor(*args, **kwargs)
        self.evidence.save("native_%s_%02d_return" % (name, self.counts[name]), _core(result))
        return result

    def FullPreparedMarketCore(self, *args, **kwargs):
        return self.construct("market", self.native.FullPreparedMarketCore, args, kwargs, 2)

    def template(self, *args, **kwargs):
        return self.construct("template", self.native.NativeExecutionTemplateCore.from_prepared,
                              args, kwargs, 3)

    def request(self, *args, **kwargs):
        return self.construct("request", self.native.NativeExecutionRequestCore.from_template_command_tape,
                              args, kwargs, 10)


def _market_inputs():
    frame = _frame()
    return dict(timestamps_ns=np.ascontiguousarray(frame.index.asi8, dtype=np.int64),
        **{name + "s": np.ascontiguousarray(frame[name].to_numpy()[:, None])
           for name in ("open", "high", "low", "close", "volume")},
        funding=np.zeros((8, 1), dtype=np.float64), funding_mask=np.zeros(8, dtype=np.bool_),
        symbols=("ETHUSDT",))


def _command_inputs(bars):
    ptr = np.zeros(bars + 1, dtype=np.int64)
    ptr[2:] = 1
    return dict(command_ptr=ptr,
        command_codes=np.array([[0, 0, 1, 0, 0, 0, 101, -1, -1, -1, -1, 0, 0, 0, 0, 0]], dtype=np.int64),
        command_values=np.array([[1.0, 0.0, 0.0]], dtype=np.float64),
        command_expiry=np.array([-1], dtype=np.int64), output_profile=2)


def test_native_preparation_identity_zero_account(evidence):
    import _quantbt_native
    from quantbt.core.event import EVENT_CONTRACT_V2_NEXT_BAR_CLOSE
    from quantbt.preparation import CachePolicy, NativeExecutionPreparationCache

    binary = dict(path=_quantbt_native.__file__, sha256=_sha(Path(_quantbt_native.__file__).read_bytes()))
    evidence.save("native_binary", binary)
    constructors = _NativeConstructionWitness(_quantbt_native, evidence)
    cache = NativeExecutionPreparationCache(CachePolicy(max_bytes=1_000_000, max_entries=32), module=constructors)
    pairs = {}

    def pair(label, function, inputs):
        values = tuple(evidence.call(label + "_%d" % ordinal, function,
            dict(arguments=inputs, diagnostics_before=cache.diagnostics), describe=_handle) for ordinal in range(2))
        pairs[label] = values
        return values[0]

    source = _market_inputs()
    market = pair("market", partial(cache.prepare_market, **source), source)
    suffix = {name: value.copy() if isinstance(value, np.ndarray) else value for name, value in source.items()}
    for name in ("opens", "highs", "lows", "closes"):
        suffix[name][4:] += 10.0
    other_market = pair("market_suffix", partial(cache.prepare_market, **suffix), suffix)
    economics = dict(contract_sizes=np.array([1.0]), leverages=np.array([5.0]),
        fee_rates=np.array([0.0002]), initial_capital=10_000.0, maintenance_ratio=0.005,
        slippage_rate=0.0001, use_funding=True, event_contract_code=EVENT_CONTRACT_V2_NEXT_BAR_CLOSE)
    template = pair("template", partial(cache.prepare_template, market, **economics),
                    dict(market=_handle(market), economics=economics))
    fee_economics = dict(economics, fee_rates=np.array([0.0003]))
    fee_template = pair("template_fee", partial(cache.prepare_template, market, **fee_economics),
                        dict(market=_handle(market), economics=fee_economics))
    suffix_template = pair("template_suffix", partial(cache.prepare_template, other_market, **economics),
                           dict(market=_handle(other_market), economics=economics))
    windows = {}
    for label, parent, end in (("prefix4", template, 4), ("prefix3", template, 3),
                               ("suffix_prefix4", suffix_template, 4)):
        windows[label] = pair(label, partial(cache.window_template, parent, start=0, end=end),
                              dict(template=_handle(parent), start=0, end=end))
    tape = _command_inputs(8)
    mutations = {}
    for label, field, index, value in (
        ("quantity", "command_values", (0, 0), 2.0),
        ("order_id", "command_codes", (0, 6), 102),
        ("expiry", "command_expiry", 0, 6),
    ):
        changed = {key: item.copy() if isinstance(item, np.ndarray) else item for key, item in tape.items()}
        changed[field][index] = value
        mutations[label] = changed
    moved = dict(tape, command_ptr=np.array([0, 0, 0, 1, 1, 1, 1, 1, 1], dtype=np.int64))
    requests = {}
    roster = [("base", template, tape), ("fee", fee_template, tape),
              ("suffix", suffix_template, tape),
              *((label, template, changed) for label, changed in mutations.items()),
              ("clock", template, moved), ("profile", template, dict(tape, output_profile=0)),
              ("prefix4", windows["prefix4"], _command_inputs(4)),
              ("prefix3", windows["prefix3"], _command_inputs(3)),
              ("suffix_prefix4", windows["suffix_prefix4"], _command_inputs(4))]
    for label, parent, inputs in roster:
        requests[label] = pair("request_" + label,
            partial(cache.command_request, parent, **inputs),
            dict(template=_handle(parent), tape=inputs))
    diagnostics = cache.diagnostics
    window_count = len({id(w.core) for w in windows.values()})
    evidence.seal(constructors=dict(constructors.counts), native_window_constructors=window_count,
        diagnostics=diagnostics, pairs={name: [_handle(value) for value in values] for name, values in pairs.items()},
        native_module=binary,
        financial_invocations=0, fits=0)
    assert dict(constructors.counts) == dict(market=2, template=3, request=10)
    assert window_count == 3
    assert all(left is right and left.core is right.core for left, right in pairs.values())
    assert market.signature != other_market.signature and market.core is not other_market.core
    assert len({template.signature, fee_template.signature, suffix_template.signature}) == 3
    assert windows["prefix4"].signature == windows["suffix_prefix4"].signature
    assert windows["prefix4"].core is not windows["suffix_prefix4"].core
    assert windows["prefix3"].signature != windows["prefix4"].signature
    assert windows["prefix3"].core.bars == 3 and windows["prefix4"].core.bars == 4
    assert requests["prefix4"] is requests["suffix_prefix4"]
    assert requests["prefix4"].template is windows["prefix4"]
    assert requests["prefix4"].market_signature == market.signature
    assert len({value.signature for label, value in requests.items() if label != "suffix_prefix4"}) == 10
    assert len({id(value.core) for value in requests.values()}) == 10
    assert all(type(value.core) is _quantbt_native.NativeExecutionRequestCore for value in requests.values())
    assert all(value.signature == value.core.fingerprint for value in requests.values())
    assert all(value.core.template_fingerprint == value.template.signature for value in requests.values())
    assert requests["base"].core.output_profile == "audit" and requests["profile"].core.output_profile == "score"
    assert diagnostics["cache_miss"] == 18 and diagnostics["cache_hit"] == 20
    assert diagnostics["entry_count"] == 18 and diagnostics["eviction_count"] == 0
    assert diagnostics["resident_bytes"] <= cache.policy.max_bytes
    assert {name: (tier["cache_miss"], tier["cache_hit"]) for name, tier in diagnostics["tiers"].items()} == {
        "market": (2, 2), "template": (6, 6), "request": (10, 12)}


def test_literal_source_gap_boundaries(evidence):
    source = (ROOT / "src/quantbt/preparation/native_execution.py").read_text()
    tree = ast.parse(source)
    owner = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                 and node.name == "NativeExecutionPreparationCache")
    methods = {node.name: node for node in owner.body if isinstance(node, ast.FunctionDef)}
    parameters = {name: [arg.arg for arg in (*methods[name].args.posonlyargs,
        *methods[name].args.args, *methods[name].args.kwonlyargs)]
        for name in ("prepare_market", "prepare_template", "window_template", "command_request", "strategy_ir_request")}
    record_tree = ast.parse((ROOT / "src/quantbt/core/financial_replay.py").read_text())
    request = next(node for node in record_tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "FinancialReplayRequest")
    request_fields = [node.target.id for node in request.body if isinstance(node, ast.AnnAssign)]
    calls = [ast.unparse(node.func) for node in ast.walk(methods["command_request"]) if isinstance(node, ast.Call)]
    evidence.seal(parameters=parameters, financial_request_fields=request_fields,
                  command_owner_calls=calls, findings=json.loads((FIXTURES / "causal_findings.json").read_text()))
    assert parameters["command_request"] == ["self", "template", "command_ptr", "command_codes",
        "command_values", "command_expiry", "output_profile", "native_order_ambiguity_capture_limit"]
    assert parameters["window_template"] == ["self", "template", "start", "end"]
    assert "native.NativeExecutionRequestCore.from_template_command_tape" in calls
    assert "self._request_cache.get" in calls and "self._request_cache.put" in calls
    assert {"profile_revision", "retention", "as_of", "operations"} <= set(request_fields)
    missing = {"strategy_state", "strategy_state_fingerprint", "information_as_of", "decision_sealed_at",
               "producer_economics_id", "permitted_prefix", "selection_cutoff"}
    assert missing.isdisjoint(request_fields)
    assert all(missing.isdisjoint(args) for args in parameters.values())
