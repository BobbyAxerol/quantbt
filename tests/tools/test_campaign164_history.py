"""Pure cold shape/budget witnesses, never financial replay or oracle claims."""
from dataclasses import asdict
from fractions import Fraction
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.core.financial_observations import FinancialObservationPlan, FinancialObservationPlanV2
from tools.q121_runtime import family164_oracle as oracle


def _constant(count, value, dtype):
    row = np.asarray(value, dtype=dtype)
    return np.broadcast_to(row, (count,) + row.shape)


def _history(count=3, *, group_rows=None):
    """Broadcast literal values so cap tests need no large account fixture."""
    sizes = dict(account=count, wallet=2 * count, position=count, price=3 * count)
    sizes.update(group_rows or {})
    buffers = dict(
        clocks=np.broadcast_to(np.arange(count, dtype=np.int64)[:, None], (count, 4)),
        identities=_constant(count, (0, 0, 0), np.uint64),
        kinds=np.ones(count, dtype=np.uint8),
        nav=_constant(count, 0, np.float64),
        valid=_constant(count, True, bool),
        flow_counts=_constant(count, 0, np.uint64),
        account_ids=_constant(sizes["account"], 0, np.uint32),
        account_nav=_constant(sizes["account"], 0, np.float64),
        account_valid=_constant(sizes["account"], True, bool),
        wallet_keys=_constant(sizes["wallet"], (0, 0), np.uint32),
        wallet_counts=_constant(sizes["wallet"], (0,) * 7, np.int64),
        position_keys=_constant(sizes["position"], (0, 0), np.uint32),
        position_lots=_constant(sizes["position"], 0, np.int64),
        position_basis=_constant(sizes["position"], 0, np.float64),
        position_value=_constant(sizes["position"], 0, np.float64),
        position_valid=_constant(sizes["position"], True, bool),
        price_keys=_constant(sizes["price"], (0, 0), np.uint32),
        price_clocks=_constant(sizes["price"], (0, 0, 0), np.int64),
        price_revisions=_constant(sizes["price"], 0, np.uint64),
        price_values=_constant(sizes["price"], 1, np.float64),
    )
    for group, size in sizes.items():
        buffers[group + "_offsets"] = np.arange(count + 1, dtype=np.int64) * size // count
    buffers["kinds"][0], buffers["kinds"][-1] = 0, 5
    return NS(buffers=buffers, header=dict(schema_version=1, complete=True, issues=((),) * count))


def _request(plan, count=3):
    return NS(observation_plan=plan, as_of=count - 1)


def _legacy(**changes):
    fields = dict(opening_at=0, grid_times=(), capture_events=True, maximum_snapshots=100_000)
    fields.update(changes)
    return NS(**fields)


@pytest.mark.parametrize("factory", [FinancialObservationPlan, _legacy])
@pytest.mark.parametrize("count", [100_000, 100_001])
def test_v1_default_boundary_stays_100000(factory, count):
    plan = factory(opening_at=0)
    assert plan.maximum_snapshots == 100_000
    history = _history(count)
    if count == 100_000:
        assert len(oracle._history(history, _request(plan, count))["nav"]) == count
    else:
        with pytest.raises(AssertionError, match="observation capacity"):
            oracle._history(history, _request(plan, count))


@pytest.mark.parametrize("count", [100_000, 100_001, 200_000, 200_001])
def test_only_explicit_typed_v2_admits_larger_snapshot_boundary(count):
    plan = FinancialObservationPlanV2(opening_at=0)
    history = _history(count)
    if count <= 200_000:
        assert len(oracle._history(history, _request(plan, count))["nav"]) == count
        assert history.header["schema_version"] == 1
    else:
        with pytest.raises(AssertionError, match="observation capacity"):
            oracle._history(history, _request(plan, count))


@pytest.mark.parametrize("factory,maximum", [
    (FinancialObservationPlan, 3), (_legacy, 3),
    (FinancialObservationPlanV2, 3), (FinancialObservationPlanV2, 100_001),
])
@pytest.mark.parametrize("extra", [0, 1])
def test_each_declared_smaller_snapshot_maximum_is_enforced(factory, maximum, extra):
    count = maximum + extra
    plan = factory(opening_at=0, maximum_snapshots=maximum)
    history = _history(count)
    if extra:
        with pytest.raises(AssertionError, match="observation capacity"):
            oracle._history(history, _request(plan, count))
    else:
        assert len(oracle._history(history, _request(plan, count))["nav"]) == maximum


@pytest.mark.parametrize("factory", [FinancialObservationPlan, FinancialObservationPlanV2, _legacy])
def test_history_requires_at_least_opening_and_closing(factory):
    with pytest.raises(AssertionError, match="observation capacity"):
        oracle._history(_history(1), _request(factory(opening_at=0), 1))


@pytest.mark.parametrize("maximum_cells", [16, 15])
def test_v2_cells_use_actual_ragged_group_rows_not_snapshot_or_scalar_count(maximum_cells):
    history = _history(group_rows=dict(account=3, wallet=5, position=1, price=7))
    plan = FinancialObservationPlanV2(opening_at=0, maximum_cells=maximum_cells)
    if maximum_cells == 16:
        assert len(oracle._history(history, _request(plan))["wallet_counts"]) == 5
    else:
        with pytest.raises(AssertionError, match="conceptual-cell capacity"):
            oracle._history(history, _request(plan))


@pytest.mark.parametrize("group", ["account", "wallet", "position", "price"])
def test_every_group_counts_toward_v2_declared_cell_limit(group):
    sizes = dict(account=0, wallet=0, position=0, price=0)
    sizes[group] = 3
    plan = FinancialObservationPlanV2(opening_at=0, maximum_cells=2)
    with pytest.raises(AssertionError, match="conceptual-cell capacity"):
        oracle._history(_history(group_rows=sizes), _request(plan))


@pytest.mark.parametrize("factory,maximum", [
    (FinancialObservationPlan, 1_000_000), (_legacy, 1_000_000),
    (FinancialObservationPlanV2, 2_000_000),
])
@pytest.mark.parametrize("extra", [0, 1])
def test_versioned_global_cell_boundaries(factory, maximum, extra):
    plan = factory(opening_at=0)
    history = _history(2, group_rows=dict(account=2, wallet=0, position=0, price=maximum - 2 + extra))
    if extra:
        with pytest.raises(AssertionError, match="conceptual-cell capacity"):
            oracle._history(history, _request(plan, 2))
    else:
        assert len(oracle._history(history, _request(plan, 2))["price_values"]) == maximum - 2


def test_v1_v2_return_identical_complete_buffers_without_mutation():
    history = _history()
    original = {name: array.copy() for name, array in history.buffers.items()}
    header = history.header.copy()
    for plan in (FinancialObservationPlan(opening_at=0), FinancialObservationPlanV2(opening_at=0), _legacy()):
        result = oracle._history(history, _request(plan))
        assert result.keys() == original.keys()
        for name, array in result.items():
            np.testing.assert_array_equal(array, original[name])
            assert array.dtype == original[name].dtype
            assert array.shape == original[name].shape
            assert np.shares_memory(array, history.buffers[name])
    assert history.header == header


def test_schema_less_legacy_fixture_does_not_import_quantbt(monkeypatch):
    import builtins

    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name == "quantbt" or name.startswith("quantbt."):
            raise AssertionError("legacy fixtures must not import quantbt")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    assert len(oracle._history(_history(), _request(_legacy()))["nav"]) == 3


class _DerivedV2(FinancialObservationPlanV2):
    def validate_horizon(self, as_of):
        raise AssertionError("untrusted subclass validator must not run")


class _NamedV2:
    schema_version = 2
    opening_at = 0
    grid_times = ()
    capture_events = True
    maximum_snapshots = 200_000
    maximum_cells = 2_000_000


@pytest.mark.parametrize("factory", [
    lambda: NS(**asdict(FinancialObservationPlanV2(opening_at=0))),
    lambda: asdict(FinancialObservationPlanV2(opening_at=0)),
    lambda: _legacy(maximum_snapshots=200_000),
    lambda: _legacy(schema_version=2),
    lambda: _legacy(schema_version=1),
    lambda: _legacy(maximum_cells=2_000_000),
    lambda: _DerivedV2(opening_at=0),
    _NamedV2,
    lambda: None,
])
def test_fake_or_subclassed_v2_cannot_use_legacy_compatibility(factory):
    with pytest.raises((TypeError, ValueError)):
        oracle._history(_history(), _request(factory()))


@pytest.mark.parametrize("field,value", [
    ("schema_version", True), ("schema_version", False), ("schema_version", 1),
    ("schema_version", 2.0), ("schema_version", "2"), ("schema_version", 3),
    ("maximum_snapshots", True), ("maximum_snapshots", False),
    ("maximum_snapshots", 3.0), ("maximum_snapshots", np.int64(3)),
    ("maximum_snapshots", "3"), ("maximum_snapshots", None),
    ("maximum_snapshots", 1), ("maximum_snapshots", 200_001), ("maximum_snapshots", 1 << 63),
    ("maximum_cells", True), ("maximum_cells", False),
    ("maximum_cells", 21.0), ("maximum_cells", np.int64(21)),
    ("maximum_cells", "21"), ("maximum_cells", None),
    ("maximum_cells", 0), ("maximum_cells", 2_000_001), ("maximum_cells", 1 << 63),
    ("opening_at", True), ("opening_at", 0.0), ("opening_at", 3), ("opening_at", 1 << 63),
    ("grid_times", [1]), ("grid_times", (True,)), ("grid_times", (-1,)),
    ("grid_times", (2, 1)), ("grid_times", (1, 1)), ("grid_times", (3,)),
    ("capture_events", 1), ("capture_events", None), ("capture_events", False),
])
def test_forged_v2_is_revalidated_at_consumption(field, value):
    plan = FinancialObservationPlanV2(opening_at=0)
    object.__setattr__(plan, field, value)
    with pytest.raises((TypeError, ValueError)):
        oracle._history(_history(), _request(plan))


def test_v2_grid_lower_bound_is_revalidated_even_when_rows_fit_snapshot_maximum():
    plan = FinancialObservationPlanV2(opening_at=0, maximum_snapshots=3)
    object.__setattr__(plan, "grid_times", (0, 1))
    with pytest.raises(ValueError, match="grid_times plus opening and closing"):
        oracle._history(_history(), _request(plan))


@pytest.mark.parametrize("field,value", [
    ("schema_version", 2), ("schema_version", True),
    ("maximum_snapshots", 100_001), ("maximum_snapshots", True),
])
def test_forged_typed_v1_cannot_be_promoted_to_v2(field, value):
    plan = FinancialObservationPlan(opening_at=0)
    object.__setattr__(plan, field, value)
    with pytest.raises((TypeError, ValueError)):
        oracle._history(_history(), _request(plan))


@pytest.mark.parametrize("maximum", [True, False, 3.0, np.int64(3), None, 1, 100_001])
def test_legacy_v1_budget_is_strict_and_bounded(maximum):
    with pytest.raises((TypeError, ValueError)):
        oracle._history(_history(), _request(_legacy(maximum_snapshots=maximum)))


@pytest.mark.parametrize("as_of", [True, 2.0, 1 << 63, -1])
def test_v2_request_horizon_is_revalidated(as_of):
    request = _request(FinancialObservationPlanV2(opening_at=0))
    request.as_of = as_of
    with pytest.raises((TypeError, ValueError)):
        oracle._history(_history(), request)


@pytest.mark.parametrize("field,value", [
    ("schema_version", 2), ("schema_version", True), ("schema_version", 1.0),
    ("schema_version", "1"), ("schema_version", None),
    ("complete", False), ("complete", 1), ("complete", "true"), ("complete", None),
])
def test_v2_input_still_requires_complete_output_schema1(field, value):
    history = _history()
    history.header[field] = value
    with pytest.raises(oracle.UnsupportedOraclePath, match="complete native observation schema v1"):
        oracle._history(history, _request(FinancialObservationPlanV2(opening_at=0)))


@pytest.mark.parametrize("group,member", [
    ("account", "account_nav"), ("wallet", "wallet_counts"),
    ("position", "position_basis"), ("price", "price_revisions"),
])
@pytest.mark.parametrize("change", ["length", "start", "end", "negative", "retrograde", "overrun", "member"])
def test_v2_does_not_relax_offsets_or_group_lengths(group, member, change):
    history = _history(4)
    key = group + "_offsets"
    offsets = history.buffers[key]
    if change == "length":
        history.buffers[key] = offsets[:-1]
    elif change == "start":
        offsets[0] = 1
    elif change == "end":
        offsets[-1] += 1
    elif change == "negative":
        offsets[1] = -1
    elif change == "retrograde":
        offsets[2] = 0
    elif change == "overrun":
        offsets[1] = offsets[-1] + 1
    else:
        history.buffers[member] = history.buffers[member][:-1]
    with pytest.raises(AssertionError, match=group + " offsets/lengths"):
        oracle._history(history, _request(FinancialObservationPlanV2(opening_at=0), 4))


@pytest.mark.parametrize("name", ["clocks", "identities", "kinds", "valid", "flow_counts"])
def test_v2_does_not_relax_snapshot_lengths(name):
    history = _history()
    history.buffers[name] = history.buffers[name][:-1]
    with pytest.raises(AssertionError, match=name + " snapshot length"):
        oracle._history(history, _request(FinancialObservationPlanV2(opening_at=0)))


@pytest.mark.parametrize("change", ["opening", "closing", "retrograde", "extra_opening", "extra_closing"])
def test_v2_does_not_relax_opening_closing_or_monotone_clocks(change):
    history = _history(4)
    clocks = history.buffers["clocks"] = history.buffers["clocks"].copy()
    if change == "opening":
        clocks[0, 0] = 1
    elif change == "closing":
        clocks[-1, 0] = 2
    elif change == "retrograde":
        clocks[2, 0] = 0
    elif change == "extra_opening":
        history.buffers["kinds"][1] = 0
    else:
        history.buffers["kinds"][1] = 5
    with pytest.raises(AssertionError, match="opening/closing observation clocks"):
        oracle._history(history, _request(FinancialObservationPlanV2(opening_at=0), 4))


@pytest.mark.parametrize("change", [None, "missing", "duplicate", "unexpected"])
def test_v2_keeps_every_requested_grid_exactly_once(change):
    history = _history(4)
    history.buffers["kinds"][1:3] = 4
    plan = FinancialObservationPlanV2(opening_at=0, grid_times=(1, 2))
    if change == "missing":
        history.buffers["kinds"][1] = 1
    elif change == "duplicate":
        history.buffers["clocks"] = history.buffers["clocks"].copy()
        history.buffers["clocks"][2] = 1
    elif change == "unexpected":
        plan = FinancialObservationPlanV2(opening_at=0)
    if change is None:
        assert tuple(oracle._history(history, _request(plan, 4))["kinds"]) == (0, 4, 4, 5)
    else:
        with pytest.raises(AssertionError, match="requested observation grids"):
            oracle._history(history, _request(plan, 4))


@pytest.mark.parametrize("issues", [None, (), ((), ()), ((), ("invalid valuation",), ())])
def test_v2_does_not_relax_valuation_issues_or_issue_row_count(issues):
    history = _history()
    history.header["issues"] = issues
    with pytest.raises(AssertionError, match="valuation issues"):
        oracle._history(history, _request(FinancialObservationPlanV2(opening_at=0)))


def test_v2_does_not_admit_external_flows():
    history = _history()
    history.buffers["flow_counts"] = history.buffers["flow_counts"].copy()
    history.buffers["flow_counts"][1] = 1
    with pytest.raises(AssertionError, match="unexpected external flow"):
        oracle._history(history, _request(FinancialObservationPlanV2(opening_at=0)))


def test_report_capacity_remains_independent_of_v2_history_budget():
    assert oracle._MAX_ROWS == 100_000
    count = 100_001
    order = NS(
        reports_available=True, correction_count=0,
        report_codes=_constant(count, (3, 1), np.uint8),
        report_ids=_constant(count, (0,) * 6, np.uint64),
        report_keys=_constant(count, (0, 0), np.uint32),
        report_times=_constant(count, (0, 0, 0), np.int64),
        report_sides=_constant(count, 1, np.int64),
        report_fill_delta_lots=_constant(count, 1, np.int64),
        report_fill_price_ticks=_constant(count, 1, np.int64),
    )
    with pytest.raises(AssertionError, match="report lengths/capacity"):
        oracle._fills(NS(order_execution=order), Fraction(0))
