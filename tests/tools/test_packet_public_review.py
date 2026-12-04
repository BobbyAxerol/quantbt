from copy import deepcopy
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime.packet_public import requests, codec
from tools.q121_runtime.packet_public.frontiers import check
from tools.q121_runtime.packet_public.synthetic import frontier, codec_result
from tools.q121_runtime.packet_public.oracle import received_prefixes


@pytest.mark.parametrize("case", requests.CASES)
def test_actual_cold_list_transport_is_accepted_not_only_authored_tuples(tmp_path, case):
    packet = codec.write(tmp_path/"packet", codec_result(case), case=case,
                         request=requests.build(case), proof_kind="synthetic_test")
    result = check(case, packet.result.native.order_execution.report_frontiers[0])
    assert result["status"] == "PASS_LITERAL_FRONTIER"


def test_native_expiry_and_received_reserve_release_are_different_frontiers():
    row = frontier("G02")
    assert row.balances[1][2][:2] == [6, 4]
    assert row.known_balances[1][2][:2] == [0, 10]
    assert check("G02", row)["pending_stop_lots"] == 10
    row.known_balances[1][2][0] = 1
    with pytest.raises(ValueError, match="received principal"):
        check("G02", row)


def test_corrective_dispatch_does_not_fabricate_a_report_id():
    row = frontier("G03")
    assert row.report_id is None
    assert check("G03", row)["allocatable_lots"] == 0


@pytest.mark.parametrize("case", requests.CASES)
@pytest.mark.parametrize("field", ("children", "order_terminals"))
def test_omitted_child_terminal_obligations_do_not_pass(case, field):
    row = frontier(case)
    setattr(row, field, [])
    with pytest.raises((ValueError, KeyError)):
        check(case, row)


@pytest.mark.parametrize("case", requests.CASES)
@pytest.mark.parametrize("index,value", ((0, 2), (2, "Entry"), (3, 999), (4, 999), (5, 999), (6, "submit"), (7, True)))
def test_wrong_child_ownership_role_quantity_or_pending_is_rejected(case, index, value):
    row = frontier(case)
    child = list(row.children[1])
    child[index] = value
    row.children[1] = child
    with pytest.raises(ValueError, match="child"):
        check(case, row)


@pytest.mark.parametrize("case", requests.CASES)
def test_frontier_reservation_amount_cannot_be_changed(case):
    row = frontier(case)
    record = list(row.orders[1])
    record[8] = [(1, 999)]
    row.orders[1] = record
    with pytest.raises(ValueError, match="actual reserve"):
        check(case, row)


def test_received_prefix_can_lag_same_clock_but_not_past_or_future_commits():
    opening = {0: (2000, 0, 0, 0, 0, 0, 0), 1: (0,)*7}
    before = {0: (1000, 0, 0, 0, 0, 0, 0), 1: (0, 10, 0, 0, 0, 0, 0)}
    after = {0: (1000, 0, 0, 0, 0, 0, 0), 1: (6, 4, 0, 0, 0, 0, 0)}
    journal = dict(operations={7: before, 8: after}, operation_clocks={7: (4, 4), 8: (5, 5)})
    row = frontier("G02")
    assert received_prefixes([row], journal, opening)["frontiers"] == 1
    delayed = deepcopy(row)
    delayed.at = 6
    with pytest.raises(ValueError, match="stale/future"):
        received_prefixes([delayed], journal, opening)
    future = deepcopy(row)
    future.at = 4
    future.committed_operation_id = 7
    future.balances = deepcopy(row.known_balances)
    future.known_balances = deepcopy(row.balances)
    with pytest.raises(ValueError, match="stale/future"):
        received_prefixes([future], journal, opening)


@pytest.mark.parametrize("case", requests.CASES)
def test_requested_frontiers_cannot_be_silently_omitted_after_capture(tmp_path, case):
    value = codec_result(case)
    value.native.order_execution.report_frontiers = None
    with pytest.raises(ValueError, match="omitted requested"):
        codec.write(tmp_path/"packet", value, case=case, request=requests.build(case), proof_kind="synthetic_test")
    assert (tmp_path/"packet"/"limited-output.json").is_file()


@pytest.mark.parametrize("index,value", ((0, 999), (3, 999), (4, 999), (6, [4, 5, 5, 5]),
    (8, "cancel_accepted"), (9, 1), (10, False)))
def test_response_join_and_disposition_are_not_a_label_only(tmp_path, index, value):
    result = codec_result()
    row = list(result.native.order_execution.business_responses[0])
    row[index] = value
    if index == 10:
        row[9] = True
        row[10] = True
    result.native.order_execution.business_responses[0] = row
    with pytest.raises(ValueError, match="response identity"):
        codec.write(tmp_path/"packet", result, case="G01", request=requests.build("G01"), proof_kind="synthetic_test")
