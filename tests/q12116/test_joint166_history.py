"""Authored structural histories, not source-priced or executed accounts."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.backends.financial_observations import FinancialObservationHistory, _NATIVE_DTYPES
from quantbt.core.financial_observations import FinancialObservationPlanV2
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tools.q121_runtime.joint166_history import validate_history
from tools.q121_runtime.controller_actual_ownership import native_getters

DAY = 86_400_000_000_000


def fixture():
    times, count = [0, DAY, 2*DAY, 2*DAY], 4
    raw = NS(**{name:np.array([], dtype=dtype) for name,dtype in _NATIVE_DTYPES.items()},
             schema_version=1, complete=True, issues=[[] for _ in times])
    raw.clocks = np.repeat(np.asarray(times, dtype="int64"), 4)
    raw.identities = np.zeros(count*3, dtype="uint64")
    raw.kinds = np.asarray([0, 4, 4, 5], dtype="uint8")
    raw.nav = raw.account_nav = np.full(count, 20_000., dtype="float64")
    raw.valid = raw.account_valid = np.ones(count, dtype="bool")
    raw.account_offsets = raw.wallet_offsets = np.arange(count+1, dtype="int64")
    raw.position_offsets = raw.price_offsets = np.zeros(count+1, dtype="int64")
    raw.account_ids = np.zeros(count, dtype="uint32")
    raw.wallet_keys = np.zeros(count*2, dtype="uint32")
    raw.wallet_counts = np.tile(np.array([20_000*10**8, 0, 0, 0, 0, 0, 0], dtype="int64"), count)
    raw.flow_counts = np.zeros(count, dtype="uint64")
    history = FinancialObservationHistory.from_native(raw)
    native = NS(status="COMPLETE", nav=20000., observation_history=raw,
        account_ids=np.array([0], dtype="uint32"), account_nav=np.array([20000.]),
        account_nav_valid=np.array([True]), balance_keys=np.array([0, 0], dtype="uint32"),
        balance_counts=raw.wallet_counts[-7:].copy(), position_keys=np.array([], dtype="uint32"),
        position_lots=np.array([], dtype="int64"), position_basis=np.array([], dtype="float64"))
    request = FinancialExecutionRequestV1(financial=FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("1e-8"),), operations=(), as_of=2*DAY, reporting_currency=0,
        fx=(FinancialPrice(1., 0, 0, maximum_age_ns=3*DAY),),
        opening_balances=((0, 0, (20000*10**8, 0, 0, 0, 0, 0, 0)),),
        observation_plan=FinancialObservationPlanV2(opening_at=0, grid_times=(DAY, 2*DAY), capture_events=True)))
    return NS(native=native, observation_history=history), request


def test_complete_v2_history_and_terminal_state_are_not_a_financial_valuation_claim():
    value, request = fixture()
    history, proof = validate_history(value, request)
    assert history.complete and proof["snapshots"] == 4 and proof["cells"] == 8
    assert proof["financial_valuation_oracle"] == "SEPARATE_REQUIRED"


@pytest.mark.parametrize("part", ["incomplete", "grid", "terminal", "public", "cells"])
def test_incomplete_mismatched_or_overbudget_history_rejects(part):
    value, request = fixture()
    if part == "incomplete": value.native.observation_history.complete = False
    if part == "grid":
        request = replace(request, financial=replace(request.financial,
            observation_plan=replace(request.financial.observation_plan, grid_times=(2*DAY,))))
    if part == "terminal": value.native.balance_counts = value.native.balance_counts.copy()+1
    if part == "public": value.observation_history = NS(header={}, buffers={})
    if part == "cells":
        request = replace(request, financial=replace(request.financial,
            observation_plan=replace(request.financial.observation_plan, maximum_cells=1)))
    with pytest.raises(ValueError):
        validate_history(value, request)


def test_flat_control_can_have_no_controller_without_skipping_array_ownership():
    class Native:
        bar_controller = None
        @property
        def buffer(self):
            value = np.array([1], dtype="uint8")
            value.setflags(write=False)
            return value
    proof = native_getters(Native(), fields=("buffer",), controller_required=False)
    assert proof["controller_not_configured"] is True and proof["nonempty_array_checks"] == 1
    with pytest.raises(ValueError, match="missing"):
        native_getters(Native(), fields=("buffer",))
