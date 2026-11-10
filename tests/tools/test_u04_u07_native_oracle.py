"""Positive hand controls and fail-closed mutations; zero native imports/calls."""
import numpy as np
import pytest

from tools.q121_runtime.pilot164.oracle import audit, KEYS
from tools.q121_runtime.pilot164.packet import write_packet, read_packet
from tools.q121_runtime.pilot164.diagnosis import premium_control
from u04_u07_literal import literal


@pytest.mark.parametrize("key", KEYS)
def test_full_oracle_on_hand_expected_controls_and_packet_roundtrip(key, tmp_path):
    case, result=literal(key)
    assert audit(case, result)["status"] == "PASS"
    write_packet(tmp_path / "out", result, store_root=tmp_path / "blobs", binding={"case": key})
    cold=read_packet(tmp_path / "out", store_root=tmp_path / "blobs", binding={"case": key})
    assert audit(case, cold) == audit(case, result)


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("field", ["balance_counts", "position_posting_lots", "posting_counts", "risk_unit_valid"])
def test_changed_counts_continuity_and_masks_cannot_pass(key, field):
    case, result=literal(key); target=getattr(result.native, field)
    if target.size:
        target.flat[-1] = not bool(target.flat[-1]) if target.dtype.kind == "b" else target.flat[-1]+1
    else:
        setattr(result.native, field, np.array([1], dtype=target.dtype))
    with pytest.raises(ValueError):
        audit(case, result)


@pytest.mark.parametrize("field", ["clocks", "wallet_counts", "position_lots", "price_clocks", "valid", "nav"])
def test_intermediate_history_errors_do_not_hide_behind_correct_terminal(field):
    case, result=literal("U07-main-cancel-remainder")
    target=result.observation_history.buffers[field]
    target.flat[-1] = False if target.dtype.kind == "b" else target.flat[-1]+1
    with pytest.raises(ValueError):
        audit(case, result)


@pytest.mark.parametrize("field", ["report_times", "report_fee_counts", "report_fill_delta_lots", "order_quantities", "reserve_counts"])
def test_partial_order_mutations_and_fee_corruption_fail(field):
    case, result=literal("U05-partial-one-lot")
    target=getattr(result.native.order_execution, field);target.flat[-1]+=1
    with pytest.raises(ValueError):
        audit(case, result)


def test_rejection_reason_and_undefined_carry_do_not_become_zero_or_pass():
    case, result=literal("U04-cash-19")
    result.native.order_execution.report_reasons[0]="other error"
    with pytest.raises(ValueError):
        audit(case, result)
    case, result=literal("U06-quota-grace-daily")
    result.native.carry_trace[-3]=0
    with pytest.raises(ValueError):
        audit(case, result)


@pytest.mark.parametrize("cash,price,nav,shortfall", [(19, 10, "19", "1"),
    (19, 1000, "1009", "0"), (20, 10, "20", "0")])
def test_exact_price_reproducer_does_not_hide_optimistic_sell_premium(cash, price, nav, shortfall):
    row=premium_control(cash, price)
    assert row["nav"] == nav and row["im_shortfall"] == shortfall
    assert row["im"] == "20" and row["mm"] == "10"


def test_accepted_then_canceled_does_not_equal_the_registered_rejected_control():
    case, result=literal("U04-cash-19")
    o=result.native.order_execution
    o.report_ids=np.array([1,10000,10000,10000,1,0,2,10000,10000,10000,1,0], dtype="uint64")
    o.report_ids_valid=np.ones(12, dtype="bool")
    o.report_times=np.array([1,1,1,2,2,2], dtype="int64")
    o.report_codes=np.array([1,0,7,0], dtype="uint8")
    o.report_codes_valid=np.ones(4, dtype="bool")
    o.report_quantities=np.zeros(10, dtype="int64");o.report_quantities_valid=np.ones(10, dtype="bool")
    o.report_fill_delta_lots=np.zeros(2, dtype="int64")
    o.report_fill_price_ticks=np.array([10,10], dtype="int64")
    o.report_fill_price_valid=np.zeros(2, dtype="bool");o.report_sides=np.array([-1,-1], dtype="int8")
    o.report_reasons=[None, "order risk initial deficit requires a nonreversing risk reduction"]
    o.report_count=2;o.rejected_count=0
    with pytest.raises(ValueError, match="actual short-option rejection"):
        audit(case, result)


def test_opening_product_without_mark_does_not_allow_missing_post_definition_mark():
    case, result=literal("U04-cash-19")
    b=result.observation_history.buffers
    assert b["price_offsets"][1] == 1
    b["price_keys"][2]=[0,0]
    with pytest.raises(ValueError, match="FX/mark keys"):
        audit(case, result)
