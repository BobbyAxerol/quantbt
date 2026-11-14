"""Full V1/V2 observation parity and declared boundaries, never valuation replay."""
import numpy as np

from quantbt.backends.financial_observations import FinancialObservationHistory
from quantbt.core.financial_transport import financial_component
from .controller_actual_history import _same, _snapshot, OPENING, EVENT, GRID, CLOSING


def _need(value, reason):
    if not value:
        raise ValueError("joint history: "+reason)


def validate_history(result, request):
    """Validate complete histories including invalid masks; money audit is separate."""
    financial = financial_component(request)
    plan = financial.observation_plan
    _need(plan is not None and plan.capture_events is True, "requested full event history required")
    raw = result.native.observation_history
    history = FinancialObservationHistory.from_native(raw)
    _need(history.complete, "native history incomplete")
    _same(history.header, result.observation_history.header, "joint public history header")
    _same(history.buffers, result.observation_history.buffers, "joint public history buffers")
    buffers = history.buffers
    times, kinds = buffers["clocks"][:, 0], buffers["kinds"]
    _need(2 <= len(times) <= plan.maximum_snapshots, "snapshot budget")
    _need(np.all((times >= plan.opening_at) & (times <= financial.as_of)), "outside declared horizon")
    _need(np.array_equal(np.flatnonzero(kinds == OPENING), [0]) and int(times[0]) == plan.opening_at,
          "unique first opening boundary")
    _need(np.array_equal(np.flatnonzero(kinds == CLOSING), [len(times)-1])
          and int(times[-1]) == financial.as_of, "unique terminal closing boundary")
    _need(tuple(map(int, times[kinds == GRID])) == plan.grid_times, "complete exact grid boundaries")
    _need(np.isin(kinds, (OPENING, EVENT, GRID, CLOSING)).all()
          and not buffers["flow_counts"].any(), "unexpected external flow/kind in joint recipe")
    # Native charges one cell per account, wallet, position and price record.
    cells = sum(int(buffers[name][-1]) for name in (
        "account_offsets", "wallet_offsets", "position_offsets", "price_offsets"))
    if plan.schema_version == 2:
        _need(cells <= plan.maximum_cells, "V2 cell budget")
    terminal = _snapshot(history, len(times)-1)["buffers"]
    native = result.native
    for name in ("account_ids", "account_nav", "account_valid", "wallet_keys", "wallet_counts",
                 "position_keys", "position_lots", "position_basis"):
        target = {"account_valid":"account_nav_valid", "wallet_keys":"balance_keys",
                  "wallet_counts":"balance_counts"}.get(name, name)
        _same(terminal[name].reshape(-1), getattr(native, target), "joint terminal "+name)
    valid = bool(buffers["valid"][-1])
    if valid:
        _need(native.status == "COMPLETE" and native.nav is not None, "valid terminal status/NAV")
        _same(float(buffers["nav"][-1]), native.nav, "joint terminal NAV")
    else:
        _need(native.status == "UNPRICEABLE" and native.nav is None
              and np.isnan(buffers["nav"][-1]), "invalid terminal cannot have fabricated NAV")
    _need(set(map(int, buffers["account_ids"])) == {0}, "single account ownership")
    return history, dict(status="PASS_HISTORY_STRUCTURE_AND_PUBLIC_PARITY",
        snapshots=len(times), cells=cells, invalid_snapshots=int((~buffers["valid"]).sum()),
        terminal_valid=valid, daily_grid_points=len(plan.grid_times),
        financial_valuation_oracle="SEPARATE_REQUIRED")
