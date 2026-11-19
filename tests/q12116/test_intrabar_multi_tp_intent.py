"""Pure intent admission and pre-account refusal; no financial execution."""
from __future__ import annotations

from dataclasses import FrozenInstanceError, fields
from inspect import signature
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core import intrabar_kernel as kernels
from quantbt.core import intrabar_reference as reference
from quantbt.core import portfolio_validation
from quantbt.core.intrabar_reference import IntrabarIntentTape, IntrabarLevelMode


_OMITTED = object()
_FACTORIES = ("direct", "arrays", "frame")
_LEGACY_FIELDS = (
    "entry_side", "entry_size", "stop_value", "take_profit_value",
    "trailing_value", "technical_exit", "exit_long", "exit_short", "level_mode",
)
_RUNNERS = (
    pytest.param(reference.run_intrabar_reference, False, None, id="reference"),
    pytest.param(reference.run_intrabar_reference, True, None, id="reference-session"),
    *(
        pytest.param(runner, session, report, id=f"{name}-{report}")
        for runner, session, name in (
            (kernels.run_intrabar_kernel, False, "numba"),
            (kernels.run_intrabar_session_kernel, True, "numba-session"),
        )
        for report in ("minimal", "standard", "audit")
    ),
)


def _targets(offset=0):
    return tuple(
        MultiTpTargetV1(
            LevelSpecV1("distance_ticks", offset + 10 * (target + 1)),
            QuantitySpecV1("share", 1, 5),
            RoundingMode.EXACT,
        )
        for target in range(4)
    )


def _plan(bars=3):
    return IntrabarMultiTpPlanV1.for_bars(_targets(), bars)


def _intent(factory, *, multi_tp=_OMITTED, take_profit_value=None):
    values = {
        "entry_side": np.array([1, 0, -1], dtype=np.int8),
        "entry_size": np.array([10.0, 0.0, 8.0]),
    }
    if take_profit_value is not None:
        values["take_profit_value"] = np.asarray(take_profit_value, dtype=np.float64)
    options = {} if multi_tp is _OMITTED else {"multi_tp": multi_tp}
    if factory == "direct":
        return IntrabarIntentTape(**values, **options)
    if factory == "arrays":
        return IntrabarIntentTape.from_arrays(**values, **options)
    assert factory == "frame"
    return IntrabarIntentTape.from_frame(pd.DataFrame(values), **options)


def _forbidden(*args, **kwargs):
    raise AssertionError("pure multi-TP intent tests must not execute an account or kernel")


class _Untouched:
    def __getattribute__(self, name):
        raise AssertionError(f"execution input accessed before multi-TP refusal: {name}")


@pytest.fixture(autouse=True)
def no_financial_execution(monkeypatch):
    monkeypatch.setattr(portfolio_validation, "validate_gross_cross_account", _forbidden)
    monkeypatch.setattr(kernels, "_run_intrabar_pass", _forbidden)
    monkeypatch.setattr(kernels, "_run_intrabar_session_pass", _forbidden)


def test_multi_tp_is_optional_last_field_and_last_factory_keyword():
    assert tuple(field.name for field in fields(IntrabarIntentTape)) == (*_LEGACY_FIELDS, "multi_tp")
    for constructor in (IntrabarIntentTape, IntrabarIntentTape.from_arrays, IntrabarIntentTape.from_frame):
        parameters = signature(constructor).parameters
        assert tuple(parameters)[-1] == "multi_tp"
        assert parameters["multi_tp"].default is None


def test_legacy_positional_constructor_retains_level_mode_and_adds_plan_last():
    sides = np.array([1, 0, -1], dtype=np.int8)
    sizes = np.array([10.0, 0.0, 8.0])
    args = (sides, sizes, None, None, None, None, None, None, IntrabarLevelMode.ABSOLUTE_PRICE)
    legacy = IntrabarIntentTape(*args)
    plan = _plan()
    enabled = IntrabarIntentTape(*args, plan)
    assert legacy.multi_tp is None
    assert legacy.level_mode is enabled.level_mode is IntrabarLevelMode.ABSOLUTE_PRICE
    assert legacy.entry_side is enabled.entry_side is sides
    assert legacy.entry_size is enabled.entry_size is sizes
    assert enabled.multi_tp is plan


@pytest.mark.parametrize("factory", _FACTORIES)
def test_omitted_and_explicit_none_preserve_scalar_intent(factory):
    scalar = [0.1, np.inf, -np.inf]
    omitted = _intent(factory, take_profit_value=scalar)
    explicit = _intent(factory, take_profit_value=scalar, multi_tp=None)
    assert omitted.multi_tp is explicit.multi_tp is None
    for name in _LEGACY_FIELDS:
        left, right = getattr(omitted, name), getattr(explicit, name)
        if isinstance(left, np.ndarray):
            np.testing.assert_array_equal(left, right)
        else:
            assert left == right
    np.testing.assert_array_equal(omitted.take_profit_value, scalar)


@pytest.mark.parametrize("factory", _FACTORIES)
@pytest.mark.parametrize("scalar", [None, [np.nan, np.nan, np.nan]], ids=["absent", "all-nan"])
def test_explicit_plan_is_preserved_without_resolving_or_slicing(factory, scalar):
    plan = IntrabarMultiTpPlanV1(tuple(_targets(offset) for offset in (0, 1, 2)))
    before = plan.as_native().copy()
    intent = _intent(factory, multi_tp=plan, take_profit_value=scalar)
    assert intent.multi_tp is plan
    assert plan.bars == len(intent.entry_side) == 3
    assert plan.target_count == 4
    native = intent.multi_tp.as_native()
    assert native.dtype == np.dtype(np.int64)
    assert native.shape == (3, 4, 7)
    assert native.flags.writeable is False
    np.testing.assert_array_equal(native, before)
    np.testing.assert_array_equal(intent.entry_side, [1, 0, -1])
    np.testing.assert_array_equal(intent.entry_size, [10.0, 0.0, 8.0])
    with pytest.raises(FrozenInstanceError):
        intent.multi_tp = None


@pytest.mark.parametrize("factory", _FACTORIES)
@pytest.mark.parametrize("bars", [1, 2, 4])
def test_plan_bar_mismatch_is_rejected_instead_of_sliced_or_broadcast(factory, bars):
    with pytest.raises(ValueError, match="multi_tp bars must match"):
        _intent(factory, multi_tp=_plan(bars))


@pytest.mark.parametrize("factory", _FACTORIES)
@pytest.mark.parametrize("value", [0.0, 0.1, -0.1, np.inf, -np.inf])
@pytest.mark.parametrize("bar", [0, 1, 2])
def test_plan_rejects_every_non_nan_scalar_tp_even_on_inactive_rows(factory, value, bar):
    scalar = np.full(3, np.nan)
    scalar[bar] = value
    with pytest.raises(ValueError, match="take_profit_value must be absent or all NaN"):
        _intent(factory, multi_tp=_plan(), take_profit_value=scalar)


@pytest.mark.parametrize("factory", _FACTORIES)
@pytest.mark.parametrize("invalid", [
    False, 1, "multi_tp", {"bars": 3}, _targets(),
    np.zeros((3, 4, 7), dtype=np.int64),
    SimpleNamespace(bars=3, target_count=4, as_native=lambda: np.zeros((3, 4, 7), dtype=np.int64)),
], ids=["bool", "integer", "string", "mapping", "target-tuple", "raw-native", "duck-plan"])
def test_only_exact_plan_type_is_admitted(factory, invalid):
    with pytest.raises(TypeError, match="multi_tp must be an IntrabarMultiTpPlanV1 or None"):
        _intent(factory, multi_tp=invalid)


@pytest.mark.parametrize("factory", _FACTORIES)
def test_plan_subclasses_are_not_an_implicit_contract_version(factory):
    class DerivedPlan(IntrabarMultiTpPlanV1):
        pass

    derived = DerivedPlan((_targets(),) * 3)
    with pytest.raises(TypeError, match="multi_tp must be an IntrabarMultiTpPlanV1 or None"):
        _intent(factory, multi_tp=derived)


def test_frame_plan_is_explicit_and_rows_are_not_sorted_or_dropped():
    frame = pd.DataFrame({
        "entry_side": [1.0, np.nan, -1.0],
        "entry_size": [10.0, np.nan, 8.0],
        "take_profit_value": [np.nan, np.nan, np.nan],
    }, index=[20, 10, 10])
    frame.attrs["multi_tp"] = _plan(2)
    assert IntrabarIntentTape.from_frame(frame).multi_tp is None
    assert IntrabarIntentTape.from_frame(frame, multi_tp=None).multi_tp is None
    plan = IntrabarMultiTpPlanV1(tuple(_targets(offset) for offset in (0, 1, 2)))
    before = plan.as_native().copy()
    intent = IntrabarIntentTape.from_frame(frame, multi_tp=plan)
    assert intent.multi_tp is plan
    np.testing.assert_array_equal(intent.entry_side, [1, 0, -1])
    np.testing.assert_array_equal(intent.entry_size, [10.0, 0.0, 8.0])
    np.testing.assert_array_equal(intent.multi_tp.as_native(), before)
    assert frame.index.tolist() == [20, 10, 10]
    assert frame.attrs["multi_tp"].bars == 2
    assert pd.isna(frame.iloc[1]["entry_side"])


def test_frame_custom_columns_forward_plan_and_keep_legacy_exit_aliases():
    frame = pd.DataFrame({
        "signal": [2.0, np.nan, -3.0], "qty": [-10.0, np.nan, -8.0],
        "sl": [5.0, np.nan, 4.0], "tp": [np.nan] * 3,
        "trail": [1.0, np.nan, 2.0], "exit": [False, True, False],
    })
    plan = _plan()
    intent = IntrabarIntentTape.from_frame(
        frame, signal_col="signal", entry_size_col="qty", stop_col="sl",
        take_profit_col="tp", trailing_col="trail", technical_exit_col="exit",
        level_mode=IntrabarLevelMode.PRICE_DISTANCE, multi_tp=plan,
    )
    assert intent.multi_tp is plan
    assert intent.level_mode is IntrabarLevelMode.PRICE_DISTANCE
    np.testing.assert_array_equal(intent.entry_side, [1, 0, -1])
    np.testing.assert_array_equal(intent.entry_size, [10.0, 0.0, 8.0])
    np.testing.assert_array_equal(intent.stop_value, [5.0, np.nan, 4.0])
    np.testing.assert_array_equal(intent.trailing_value, [1.0, np.nan, 2.0])
    assert intent.technical_exit is intent.exit_long is intent.exit_short
    np.testing.assert_array_equal(intent.technical_exit, [False, True, False])


@pytest.mark.parametrize("runner,session,report_level", _RUNNERS)
def test_unsupported_backends_refuse_multi_tp_before_account_or_execution_inputs(runner, session, report_level):
    untouched = _Untouched()
    kwargs = {"tape": untouched, "account": untouched, "contract": untouched}
    if session:
        kwargs.update(session_policy=untouched, session_tape=untouched)
    if report_level is not None:
        kwargs["report_level"] = report_level
    with pytest.raises(NotImplementedError, match="multi_tp financial execution is not implemented"):
        runner(intent=_intent("arrays", multi_tp=_plan()), **kwargs)


@pytest.mark.parametrize("runner,session,report_level", _RUNNERS)
@pytest.mark.parametrize("multi_tp", [_OMITTED, None], ids=["omitted", "explicit-none"])
def test_disabled_multi_tp_reaches_legacy_account_validation_without_execution(
    monkeypatch, runner, session, report_level, multi_tp,
):
    class ValidationReached(Exception):
        pass

    calls = []
    account = _Untouched()

    def stop_at_validation(value, *, allow_margin_buffer):
        calls.append((value, allow_margin_buffer))
        raise ValidationReached

    monkeypatch.setattr(portfolio_validation, "validate_gross_cross_account", stop_at_validation)
    kwargs = {"tape": _Untouched(), "account": account}
    if session:
        kwargs.update(session_policy=_Untouched(), session_tape=_Untouched())
    if report_level is not None:
        kwargs["report_level"] = report_level
    with pytest.raises(ValidationReached):
        runner(intent=_intent("arrays", multi_tp=multi_tp), **kwargs)
    assert calls == [(account, True)]
