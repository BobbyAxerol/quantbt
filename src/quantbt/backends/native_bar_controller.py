"""Transactional input projection for the existing native callback owner.

This module prepares immutable inputs and retention buffers. FullSession alone
admits input and executes financial steps. It does not serialize caller alpha.
"""
from dataclasses import dataclass
import hashlib

import numpy as np
import pandas as pd

from ..core.bar_input_stream import BarInputPolicyV1, _uint
from ..core.close_ingress import CloseIngressOHLCV1
from ..core.event_chronology_contract import ChronologicalOHLCV1
from ..core.preprocessor import PreparedMarketArrays
from ..preparation.models import PreparedMarket
from .native_bar_input import decode_status, require_support
from .native_event_chronology_wire import wire_binding
from .native_reactive_window import ReactiveWindowV1

_PATHS = ("equity_path", "pos_path", "fee_path", "turnover_path", "funding_path",
          "initial_margin_path", "maintenance_margin_path", "rejected_bar", "canceled_bar")
_PRICES = ("opens", "highs", "lows", "closes", "volumes", "funding_rates")


def _immutable(value, dtype):
    array = np.asarray(value, dtype=dtype)
    # Bytes backing also prevents a caller from re-enabling NumPy WRITEABLE.
    return np.frombuffer(array.tobytes(order="C"), dtype=dtype).reshape(array.shape)


def configuration_identity(owner):
    """Pin constructor economics/retention, including signed f64 zero bits."""
    digest = hashlib.sha256()
    for vector in (owner.contract_sizes, owner.leverages, owner.fee_rates,
                   owner.constraints.qty_step, owner.constraints.min_qty, owner.constraints.min_notional):
        digest.update(np.asarray(vector, dtype="<f8").tobytes())
    digest.update(np.asarray((owner.initial_capital, owner.maintenance_ratio, owner.slippage), dtype="<f8").tobytes())
    flags = (owner.use_funding, owner.retain_terminal_orders, owner.scalar_score,
             owner.retain_fill_ledger, owner.retain_event_ledger, owner.emit_context_fills,
             owner.emit_context_events, owner.emit_context_active_orders,
             owner.emit_context_positions, owner.emit_context_margin)
    digest.update(bytes(flags))
    digest.update(repr((tuple(owner.symbols), tuple(owner.constraints.symbols),
                        owner.event_contract.contract_code, owner.liquidation_execution)).encode())
    if getattr(owner, "_bar_input_uses_native_window", False):
        digest.update(b"quantbt.native_event.source_window.v1")
        digest.update(owner.window.start.to_bytes(8, "little"))
    return digest.hexdigest()


def _live(owner):
    if owner.closed or owner.poisoned:
        raise RuntimeError("bar input controller requires an open, unpoisoned callback owner")


@dataclass(frozen=True, slots=True)
class _Inputs:
    market: PreparedMarket
    chronology: object
    index: pd.DatetimeIndex
    arrays: PreparedMarketArrays
    window: ReactiveWindowV1
    paths: dict


def _prepare(owner, market, chronology, policy, *, end=None):
    if type(market) is not PreparedMarket:
        raise TypeError("bar continuation requires an existing PreparedMarket")
    if type(chronology) not in (ChronologicalOHLCV1, CloseIngressOHLCV1):
        raise TypeError("bar continuation requires an exact V4 or V5 profile")
    if tuple(market.symbols) != tuple(owner.symbols):
        raise ValueError("bar continuation cannot change symbol order")
    window = ReactiveWindowV1.resolve(market.n_bars, start_bar=owner.window.start, end_bar=end)
    if window.size > policy.maximum_bars or market.n_bars * market.n_symbols > policy.maximum_market_cells:
        raise ValueError("bar continuation exceeds its admitted input bounds")
    if type(chronology) is not type(owner.chronology) or chronology.path != owner.chronology.path:
        raise ValueError("bar continuation cannot change chronology contract/path")
    # All allocations precede native mutation. Use the shared prepared model.
    columns = {name: _immutable(getattr(market, name), np.float64) for name in _PRICES}
    frozen = PreparedMarket(
        _immutable(market.timestamps_ns, np.int64), tuple(market.symbols), **columns,
        funding_event_mask=_immutable(market.funding_event_mask, np.bool_), fingerprint=market.fingerprint)
    idx = pd.to_datetime(frozen.timestamps_ns, utc=True).as_unit("ns")
    if not idx.is_unique or not idx.is_monotonic_increasing:
        raise ValueError("bar continuation requires strictly increasing closing clocks")
    arrays = PreparedMarketArrays(idx=idx, symbols=frozen.symbols, closes=frozen.closes,
        highs=frozen.highs, lows=frozen.lows, funding=frozen.funding_rates,
        is_funding_bar=frozen.funding_event_mask, signature=frozen.fingerprint)
    chronology.validate_market(idx, arrays, frozen.opens)
    if not np.isfinite(frozen.volumes).all() or np.any(frozen.volumes < 0):
        raise ValueError("bar continuation requires finite nonnegative volume")
    paths = {}
    for name in _PATHS:
        old = getattr(owner, name)
        if old is None:
            paths[name] = None
        else:
            shape = (window.size, *old.shape[1:])
            if window.size < old.shape[0]:
                raise ValueError("bar continuation cannot shrink retained paths")
            value = np.zeros(shape, dtype=old.dtype)
            value[:old.shape[0]] = old
            paths[name] = value
    return _Inputs(frozen, chronology, idx, arrays, window, paths)


def _from_owner(owner):
    arrays = owner.market_arrays
    return PreparedMarket(owner.idx.as_unit("ns").asi8, tuple(owner.symbols), owner.opens_arr,
        arrays.highs, arrays.lows, arrays.closes, owner.volumes_arr, arrays.funding,
        arrays.is_funding_bar, arrays.signature)


def _same_bits(left, right):
    return left.shape == right.shape and left.dtype == right.dtype and left.tobytes() == right.tobytes()


def _verify_columns(owner, inputs, policy):
    raw = owner._core.bar_input_columns_v1()
    market, window = inputs.market, inputs.window
    if (raw["schema"] != "quantbt.native_event.bar_input_columns.v1"
            or tuple(raw["market_range"]) != (window.start, window.end)
            or raw["source_bars"] != market.n_bars or raw["source_symbols"] != market.n_symbols
            or raw["maximum_bars"] != policy.maximum_bars
            or raw["maximum_market_cells"] != policy.maximum_market_cells
            or raw["path"] != inputs.chronology.path
            or raw["contract_code"] != wire_binding(inputs.chronology)[1]):
        raise RuntimeError("native admitted input descriptor differs from callback projection")
    columns = {"timestamps_ns": market.timestamps_ns, "funding": market.funding_rates,
        "funding_mask": market.funding_event_mask,
        "opening_ns": np.asarray(inputs.chronology.opening_ns[window.slice], dtype=np.int64)}
    columns.update({name: getattr(market, name) for name in _PRICES if name != "funding_rates"})
    for name, values in columns.items():
        if not _same_bits(np.asarray(raw[name]).reshape(values.shape), values):
            raise RuntimeError("native admitted input bits differ for " + name)
    capacity = inputs.chronology.fill_capacity
    if capacity is None:
        if raw["capacity"] is not None:
            raise RuntimeError("native admitted unexpected capacity")
    elif raw["capacity"] is None or not _same_bits(np.asarray(raw["capacity"]).reshape(
            window.size, market.n_symbols), np.asarray(capacity.quantities[window.slice], dtype=np.float64)):
        raise RuntimeError("native admitted capacity differs from callback projection")


def _publish(owner, inputs, prepared_core):
    owner.idx = inputs.index
    owner.window = inputs.window
    owner.result_idx = owner.window.result_index(owner.idx)
    owner.market_arrays = inputs.arrays
    owner.opens_arr = inputs.market.opens
    owner.volumes_arr = inputs.market.volumes
    owner.chronology = inputs.chronology
    owner.prepared_market_core = prepared_core
    for name, value in inputs.paths.items():
        setattr(owner, name, value)
    owner._chronology_execution_fingerprint = inputs.chronology.fingerprint
    projection = owner._chronology_projection
    if projection.capacity_policy:
        projection.calendar_ns = tuple(map(int, owner.result_idx.asi8))


class BarInputControllerV1:
    """One input lifetime bound to an existing callback/native financial owner."""
    def __init__(self, policy, configuration):
        self.policy = policy
        self.configuration = configuration
        self.inputs = None
        self.receipts = ()
        self.root_identity = None

    def check(self, owner):
        _live(owner)
        if configuration_identity(owner) != self.configuration:
            raise ValueError("bar callback economics/retention changed after native construction")

    def status(self, owner):
        self.check(owner)
        status = decode_status(owner._core.bar_input_status_v1())
        expected_at = None if owner.processed_bar < owner.window.start else owner.window.local(owner.processed_bar)
        if (status.root_identity != self.root_identity
                or status.market_range != (owner.window.start, owner.window.end)
                or status.source_bars != len(owner.idx) or status.source_symbols != len(owner.symbols)
                or status.committed_through != expected_at):
            raise RuntimeError("native and callback input/committed frontiers disagree")
        return status

    def append(self, owner, market, chronology, expected_generation):
        self.check(owner)
        generation = _uint(expected_generation, "expected_generation")
        capture = getattr(owner, "_executed_outcome_capture", False)
        if capture:
            from .native_event_outcomes import rebind_capture_inputs, validate_capture_binding
            validate_capture_binding(owner)
        staged = _prepare(owner, market, chronology, self.policy)
        previous = self.inputs.chronology
        old_bars = self.inputs.market.n_bars
        if chronology.opening_ns[:old_bars] != previous.opening_ns:
            raise ValueError("bar continuation changed an admitted opening clock")
        old_capacity, new_capacity = previous.fill_capacity, chronology.fill_capacity
        if (old_capacity is None) != (new_capacity is None) or (
            old_capacity is not None and not _same_bits(
                np.asarray(old_capacity.quantities, dtype=np.float64),
                np.asarray(new_capacity.quantities[:old_bars], dtype=np.float64)
            )
        ):
            raise ValueError("bar continuation changed an admitted capacity")
        window = staged.window
        native = owner._module.FullPreparedMarketCore(staged.market.timestamps_ns,
            staged.market.opens, staged.market.highs, staged.market.lows, staged.market.closes,
            staged.market.volumes, staged.market.funding_rates, staged.market.funding_event_mask)
        _, _, bundle = wire_binding(chronology)
        capacity = None if chronology.fill_capacity is None else np.asarray(
            chronology.fill_capacity.quantities[window.slice], dtype=np.float64).ravel()
        # Native validation is atomic; pre-admission failures keep Python unchanged.
        owner._core.append_bar_inputs_v1(native, np.asarray(chronology.opening_ns[window.slice], dtype=np.int64),
            chronology.path, owner.constraints.min_notional, bundle, window.end, capacity, generation)
        raw = None
        try:
            raw = owner._core.bar_input_status_v1()
            status = decode_status(raw)
            if status.root_identity != self.root_identity or status.market_range != (window.start, window.end):
                raise RuntimeError("native append returned a foreign input receipt")
            _verify_columns(owner, staged, self.policy)
            _publish(owner, staged, native)
            if capture:
                rebind_capture_inputs(owner)
            self.inputs = staged
            if status.last_admission is not None and (not self.receipts or self.receipts[-1] != status.last_admission):
                self.receipts = (*self.receipts, status.last_admission)
            self.status(owner)
            return status
        except BaseException as error:
            owner.poisoned = True
            error.quantbt_partial_owner = owner
            error.quantbt_committed_input_receipt = raw
            raise

    def finalize(self, owner):
        self.check(owner)
        owner._core.finalize_bar_inputs_v1()
        raw = None
        try:
            raw = owner._core.bar_input_status_v1()
            status = self.status(owner)
            if not status.finalized or decode_status(raw) != status:
                raise RuntimeError("native input finalization receipt differs")
            return status
        except BaseException as error:
            owner.poisoned = True
            error.quantbt_partial_owner = owner
            error.quantbt_committed_input_receipt = raw
            raise

    def metadata(self, owner):
        from dataclasses import asdict
        status = self.status(owner)
        return dict(schema="quantbt.native_event.bar_controller.v1", native=asdict(status),
            admissions=tuple(asdict(row) for row in self.receipts),
            input_finalized=status.finalized, financial_or_action_completion_inferred=False,
            durable_callback_restore=getattr(self, "restored_parent_sha256", None) is not None,
            automatic_closed_outcomes_certified=False,
            native_authority="FullSession",
            source_window=("prepared_source_window_fresh_flat" if getattr(owner, "_bar_input_uses_native_window", False)
                           else "full_prepared_source_start_zero"))


def begin(owner, policy):
    _live(owner)
    if type(policy) is not BarInputPolicyV1:
        raise TypeError("bar input controller requires BarInputPolicyV1")
    if getattr(owner, "_bar_input_controller", None) is not None:
        raise ValueError("callback bar input controller is already armed")
    native_window = getattr(owner, "_bar_input_uses_native_window", False)
    if (not native_window and not owner.window.is_full) or owner.processed_bar != owner.window.start - 1:
        raise ValueError("callback bar input controller requires a pristine full source window starting at0")
    if owner.chronology is None or owner._chronology_projection is None:
        raise ValueError("callback bar input controller requires chronological V4/V5")
    if owner.native_order_ambiguity_capture_limit is not None:
        raise NotImplementedError("fixed-input ambiguity capture needs a stream-specific provenance contract")
    capture = getattr(owner, "_executed_outcome_capture", False)
    if capture:
        if (getattr(owner, "_executed_outcome_rule_binding", None) is None or owner.liquidation_execution is not None
                or not owner.retain_fill_ledger):
            raise NotImplementedError("bar stream outcome provenance requires owned execution and a retained fill ledger without an explicit closeout policy")
        from .native_event_outcomes import validate_capture_binding
        validate_capture_binding(owner)
    require_support(owner._module)
    controller = BarInputControllerV1(policy, owner._bar_input_configuration_identity)
    controller.check(owner)
    inputs = _prepare(owner, _from_owner(owner), owner.chronology, policy, end=owner.window.end)
    owner._core.begin_bar_inputs_v1(policy.maximum_bars, policy.maximum_market_cells)
    raw = None
    try:
        raw = owner._core.bar_input_status_v1()
        status = decode_status(raw)
        controller.root_identity = status.root_identity
        _verify_columns(owner, inputs, policy)
        _publish(owner, inputs, owner.prepared_market_core)
        controller.inputs = inputs
        owner._bar_input_controller = controller
        controller.status(owner)
        if not capture:
            owner._executed_outcome_reason = "callback input stream did not retain an executed outcome journal"
        return status
    except BaseException as error:
        owner.poisoned = True
        error.quantbt_partial_owner = owner
        error.quantbt_committed_input_receipt = raw
        raise


def require_controller(owner):
    value = getattr(owner, "_bar_input_controller", None)
    if type(value) is not BarInputControllerV1:
        raise ValueError("callback bar input controller is not armed")
    return value


def prepare_result(owner):
    """Common result reduction must not manufacture unprocessed zero NAV rows."""
    controller = require_controller(owner)
    status = controller.status(owner)
    if status.committed_through != owner.window.size - 1:
        raise ValueError("process all admitted callback bars before reducing a stream result")
    return controller.metadata(owner)
