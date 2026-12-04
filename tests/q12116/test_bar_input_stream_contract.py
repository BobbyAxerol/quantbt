"""Transport/authority guards only: no account, matching or native execution."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
from types import SimpleNamespace

import pytest

from quantbt.core.bar_input_stream import BarInputPolicyV1, BarStreamWorkV1
from quantbt.backends.native_bar_input import CAPABILITY, DESCRIPTOR, METHODS, decode_status, require_support


def work(bars, scored, fills, commands):
    return dict(committed_bars=bars, scored_bars=scored, original_nonzero_fills=fills,
                committed_batch_submitted_commands=commands)


def payload(*, restored=False):
    out = dict(schema="quantbt.native_event.bar_input_status.v1", root_identity="a" * 64,
        input_identity="b" * 64, generation=0, market_range=(5, 7), source_bars=7,
        source_symbols=2, committed_through=None, finalized=False, cumulative_work=work(0, 0, 0, 0),
        physical_suffix_work=work(0, 0, 0, 0), inherited_work=None, last_admission=None)
    if restored:
        out.update(generation=1, market_range=(5, 10), source_bars=10, committed_through=3,
            cumulative_work=work(4, 3, 2, 1), inherited_work=work(2, 1, 1, 1),
            physical_suffix_work=work(2, 2, 1, 0), last_admission=dict(generation=1,
                previous_range=(5, 7), market_range=(5, 10), source_bars_added=3,
                admitted_bars_added=3, committed_through=1, input_identity="b" * 64))
    return out


@pytest.mark.parametrize("value", [True, False, 0, -1, 1.5, "20", None, 1 << 64])
@pytest.mark.parametrize("name", ["maximum_bars", "maximum_market_cells"])
def test_policy_refuses_ambiguous_or_unbounded_limits(value, name):
    kw = dict(maximum_bars=32, maximum_market_cells=256)
    kw[name] = value
    with pytest.raises((TypeError, ValueError)):
        BarInputPolicyV1(**kw)


def test_policy_and_native_receipt_are_immutable():
    policy = BarInputPolicyV1(32, 256)
    with pytest.raises(FrozenInstanceError):
        policy.maximum_bars = 40
    value = decode_status(payload(restored=True))
    assert value.market_range == (5, 10)
    assert value.inherited_work.original_nonzero_fills == 1
    assert value.physical_suffix_work.original_nonzero_fills == 1
    with pytest.raises(FrozenInstanceError):
        value.generation = 5


def test_returned_receipt_cannot_mutate_when_raw_mapping_changes():
    raw = payload(restored=True)
    raw["market_range"] = [5, 10]
    decoded = decode_status(raw)
    raw["market_range"][1] = 30
    raw["last_admission"]["source_bars_added"] = 30
    assert decoded.market_range == (5, 10)
    assert decoded.last_admission.source_bars_added == 3


@pytest.mark.parametrize("name", list(payload()))
def test_status_requires_every_native_field(name):
    raw = payload()
    raw.pop(name)
    with pytest.raises(ValueError):
        decode_status(raw)


@pytest.mark.parametrize("name", list(payload(restored=True)["last_admission"]))
def test_admission_requires_every_native_field(name):
    raw = payload(restored=True)
    raw["last_admission"].pop(name)
    with pytest.raises(ValueError):
        decode_status(raw)


@pytest.mark.parametrize("changes", [
    dict(schema="v0"), dict(extra=0), dict(root_identity="A" * 64), dict(input_identity="f" * 63),
    dict(generation=True), dict(source_bars=9), dict(source_symbols=False), dict(finalized=1),
    dict(finalized=True), dict(committed_through=5), dict(committed_through=None),
    dict(market_range=(4, 10)), dict(generation=0), dict(last_admission=None),
    dict(cumulative_work=work(4, 2, 2, 1)), dict(physical_suffix_work=work(3, 2, 1, 0)),
    dict(inherited_work=None), dict(cumulative_work=None), dict(physical_suffix_work=None),
])
def test_status_refuses_inconsistent_frontiers_and_inherited_work(changes):
    raw = payload(restored=True)
    raw.update(changes)
    with pytest.raises((ValueError, TypeError)):
        decode_status(raw)


@pytest.mark.parametrize("changes", [dict(generation=2), dict(previous_range=(4, 7)),
    dict(previous_range=(5, 11)), dict(admitted_bars_added=4), dict(source_bars_added=11),
    dict(committed_through=2), dict(input_identity="c" * 64), dict(market_range=(5, 9)),
    dict(extra=0)])
def test_status_refuses_admission_substitution(changes):
    raw = payload(restored=True)
    raw["last_admission"].update(changes)
    with pytest.raises((ValueError, TypeError)):
        decode_status(raw)


def test_work_overflow_remains_unknown_instead_of_becoming_zero():
    raw = payload(restored=True)
    raw["inherited_work"]["original_nonzero_fills"] = (1 << 64) - 1
    raw["cumulative_work"]["original_nonzero_fills"] = None
    assert decode_status(raw).cumulative_work.original_nonzero_fills is None
    raw["cumulative_work"]["original_nonzero_fills"] = 0
    with pytest.raises(ValueError):
        decode_status(raw)


@pytest.mark.parametrize("name", list(work(0, 0, 0, 0)))
def test_work_counts_never_accept_bool(name):
    raw = work(0, 0, 0, 0)
    raw[name] = False
    with pytest.raises(TypeError):
        BarStreamWorkV1.from_payload(raw)


def supported_module():
    core = SimpleNamespace(**{name: lambda: None for name in METHODS})
    return SimpleNamespace(capabilities=lambda: {CAPABILITY: True},
        event_bar_input_descriptor_v1=lambda: deepcopy(DESCRIPTOR), FullReactiveSessionCore=core,
        inspect_bar_input_checkpoint_v1=lambda: None)


def test_exact_capability_check_constructs_no_account():
    require_support(supported_module())


@pytest.mark.parametrize("name", METHODS)
def test_missing_native_method_refuses_before_owner_construction(name):
    module = supported_module()
    delattr(module.FullReactiveSessionCore, name)
    with pytest.raises(NotImplementedError):
        require_support(module)


@pytest.mark.parametrize("name", DESCRIPTOR)
def test_wrong_native_descriptor_refuses_before_owner_construction(name):
    module = supported_module()
    wrong = dict(DESCRIPTOR)
    wrong[name] = None
    module.event_bar_input_descriptor_v1 = lambda: wrong
    with pytest.raises(NotImplementedError):
        require_support(module)


def test_missing_capability_cannot_succeed_from_methods_alone():
    module = supported_module()
    module.capabilities = lambda: {CAPABILITY: False}
    with pytest.raises(NotImplementedError):
        require_support(module)


@pytest.mark.parametrize("name", ["scoped_cancel", "chunk_finalizes_outcomes", "default_promotion"])
def test_integer_descriptor_flags_are_not_native_booleans(name):
    module = supported_module()
    wrong = dict(DESCRIPTOR)
    wrong[name] = int(wrong[name])
    module.event_bar_input_descriptor_v1 = lambda: wrong
    with pytest.raises(NotImplementedError):
        require_support(module)
