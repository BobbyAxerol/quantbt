"""Literal common-grid control; no engine, account or economic rerun."""
from decimal import Decimal

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.numeric import DecimalQuantumV1, RoundingMode, common_lot_step


def test_common_grid_capacity_rejects_sequential_point_four():
    steps = ("0.06", "0.10")
    common = DecimalQuantumV1(common_lot_step(steps))
    feasible = common.quantize("0.50", RoundingMode.FLOOR)
    assert feasible == Decimal("0.30")
    assert [DecimalQuantumV1(step).count(feasible) for step in steps] == [5, 3]
    sequential = Decimal("0.40")
    with pytest.raises(ContractError, match="OFF_GRID"):
        DecimalQuantumV1(steps[0]).count(sequential)
    with pytest.raises(ContractError, match="OFF_GRID"):
        common.count(sequential)
    assert sequential == Decimal("0.40")
