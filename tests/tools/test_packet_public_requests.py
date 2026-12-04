from dataclasses import replace
import copy
import pickle

import pytest

from tools.q121_runtime.packet_public import requests
from tools.q121_runtime.packet_public.ownership import input_prefix


@pytest.mark.parametrize("case", requests.CASES)
@pytest.mark.parametrize("variant", ("literal", "future", "default"))
@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_request_is_exact_immutable_serializable_and_construct_only(case, variant, retention):
    value = requests.build(case, variant=variant, retention=retention)
    assert value.financial.as_of == 100
    assert value.financial.opening_balances[0][2][0] == 2000
    assert requests.identity(value) == requests.identity(copy.deepcopy(value))
    assert requests.identity(value) == requests.identity(pickle.loads(pickle.dumps(value)))
    value.validate_components()


@pytest.mark.parametrize("case", requests.CASES)
def test_future_variants_change_only_suffix_after_named_frontier(case):
    a, b = requests.build(case), requests.build(case, variant="future")
    cutoff = 6 if case == "G03" else 5
    assert requests.identity(a) != requests.identity(b)
    assert input_prefix(a, cutoff) == input_prefix(b, cutoff)
    assert a.financial.order_bundle.algorithm_bundle.tasks == b.financial.order_bundle.algorithm_bundle.tasks


@pytest.mark.parametrize("case", requests.CASES)
def test_named_clocks_ids_and_protection_units_are_not_d01n(case):
    value = requests.build(case).financial
    task = value.order_bundle.algorithm_bundle.tasks[0]
    assert task.maximum_actions == 16 and task.deadline_at == 100
    assert value.order_bundle.instruments[0].lower_price_ticks == 1
    assert task.policy.stop_expires_at == (5 if case == "G02" else None)
    assert task.policy.take_profits[0].lots == 4
    rows = value.order_bundle.business_response_plan.responses
    assert [(x.command_id, x.order_id, x.outcome, x.available_at) for x in rows] == (
        [(10002, 10002, "place_rejected", 5)] if case == "G01" else [] if case == "G02" else
        [(10003, 10001, "cancel_rejected", 6), (10004, 10002, "cancel_accepted", 8)])
    assert value.order_bundle.opportunities[0].lots == 10


def test_registered_matrix_has_no_optimizer_or_authorized_finance():
    rows = requests.manifest()
    assert len(rows) == 15 and len({r["request_sha256"] for r in rows}) == 15
    assert all(r["native_execution_authorized"] is False for r in rows)
    with pytest.raises(ValueError, match="unregistered"):
        requests.build("D01N")
