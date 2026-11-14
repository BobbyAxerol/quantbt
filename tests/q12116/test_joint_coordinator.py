from types import SimpleNamespace

import pytest

from tools.q121_runtime.apf166_coordinator import JointCoordinator, PolicyBinding, PolicyContext, STRIDE
from tools.q121_runtime.apf166_funding import FundingQuote, JointCase, funding_events
from quantbt.core.order_execution import OrderExecutionCommand


def command(**changes):
    return OrderExecutionCommand(**(dict(command_id=1, action="place", order_id=2, task_id=3,
        revision_id=1, account=0, symbol=0, side=1, style="limit", price_ticks=10000,
        tif="ioc", demand_unit="quote_fee_inclusive", demand_count=2000 * 10**8,
        reduce_only=False, post_only=False) | changes))


def case(name="Pnew5"):
    return JointCase(name, 0, FundingQuote(".99", -10**9, -999000000, "a" * 64))


def test_actual_typed_commands_are_disjoint_and_cap_never_increases():
    binding = PolicyBinding("carry", (0, 1), 1, 0, 1900 * 10**8)
    result = binding.lower(command())
    assert (result.command_id, result.order_id, result.task_id) == (STRIDE + 1, STRIDE + 2, STRIDE + 3)
    assert result.demand_count == 1900 * 10**8
    assert binding.lower(command(demand_count=100)).demand_count == 100
    ta = PolicyBinding("ta", (2,), 2, 2, 100 * 10**8)
    assert ta.lower(command(symbol=2, demand_unit="lots", demand_count=5)).order_id == 2 * STRIDE + 2


@pytest.mark.parametrize("changes", [dict(account=1), dict(symbol=2),
    dict(command_id=STRIDE), dict(task_id=0), dict(symbol=1), dict(side=-1),
    dict(demand_unit="quote_notional")])
def test_wrong_policy_ownership_or_namespace_is_rejected(changes):
    with pytest.raises(ValueError):
        PolicyBinding("carry", (0, 1), 1, 0, 1900 * 10**8).lower(command(**changes))


def test_cancel_and_amend_keep_order_and_task_identity():
    binding = PolicyBinding("carry", (0, 1), 1, 0, 1900 * 10**8)
    place = binding.lower(command())
    cancel = binding.lower(OrderExecutionCommand(command_id=4, action="cancel", order_id=2))
    assert cancel.order_id == place.order_id
    assert cancel.task_id is None
    amend = binding.lower(OrderExecutionCommand(command_id=5, action="amend", order_id=2,
        revision_id=2, demand_unit="lots", demand_count=5, price_ticks=10001))
    assert amend.order_id == place.order_id
    assert amend.revision_id == 2
    assert cancel.command_id != place.command_id


class NativeContext:
    received_at = 1
    observations = SimpleNamespace(known="received only")

    def __init__(self):
        self.commands, self.lookups = [], []

    def known_balance_count(self, *keys):
        self.lookups.append(keys)
        return None

    def known_position_count(self, *keys):
        self.lookups.append(keys)
        return -3

    def submit(self, command):
        if len(self.commands) == 1:
            raise ValueError("shared callback capacity exceeded")
        self.commands.append(command)


def test_received_missing_is_not_replaced_by_zero_or_shadow_inventory():
    native = NativeContext()
    context = PolicyContext(native, PolicyBinding("carry", (0, 1), 1, 0, 1900 * 10**8))
    assert context.known_balance_count(0, 1, 0) is None
    assert context.known_position_count(0, 0) == -3
    assert native.lookups == [(0, 1, 0), (0, 0)]
    assert context.observations is native.observations


def test_priority_and_cap_are_shared_without_extra_callback_or_account():
    calls = []
    class Policy:
        def __init__(self, name):
            self.name = name

        def on_order_event(self, context):
            calls.append(self.name)
            context.submit(command() if self.name == "carry" else command(
                symbol=2, demand_unit="lots", demand_count=5))
    coordinator = JointCoordinator(case(), carry_factory=lambda: Policy("carry"), ta_factory=lambda: Policy("ta"))
    native = NativeContext()
    with pytest.raises(ValueError, match="shared callback"):
        coordinator.on_order_event(native)
    assert calls == ["carry", "ta"]
    assert len(native.commands) == 1
    # Outer native adapter discards staged commands on callback failure. The
    # coordinator never submits to a session, reserves money or books a fill.


def test_control_cases_have_no_ta_and_factories_are_fresh_per_run():
    factory = lambda: SimpleNamespace(on_order_event=lambda context: None)
    first = JointCoordinator(case("Pcash5"), carry_factory=factory)
    second = JointCoordinator(case("Pcash5"), carry_factory=factory)
    assert first.policies[0][1] is not second.policies[0][1]
    with pytest.raises(ValueError, match="must not stage"):
        JointCoordinator(case("Pcash5"), carry_factory=factory, ta_factory=factory)
    with pytest.raises(ValueError, match="must be provided"):
        JointCoordinator(case(), carry_factory=factory)


def test_same_mutable_policy_cannot_serve_both_legs():
    policy = SimpleNamespace(on_order_event=lambda context: None)
    with pytest.raises(ValueError, match="mutable state"):
        JointCoordinator(case(), carry_factory=lambda: policy, ta_factory=lambda: policy)


@pytest.mark.parametrize("changes", [dict(namespace=True), dict(symbols=(False, True)),
    dict(symbols=[0, 1]), dict(budget_currency=False), dict(budget_count=True)])
def test_binding_rejects_boolean_ids_and_mutable_or_implicit_units(changes):
    values = dict(name="carry", symbols=(0, 1), namespace=1, budget_currency=0, budget_count=1900 * 10**8)
    with pytest.raises(ValueError):
        PolicyBinding(**(values | changes))


@pytest.mark.parametrize("name,cap", [("P0", 2000), ("Pcash5", 1900), ("Pcash10", 1800)])
def test_original_carry_policy_is_reused_without_changing_global_budget(name, cap):
    from examples._q121_carry_policy import CarryPolicy, ENTRY_BUDGET_COUNTS, HOUR
    params = {"funding_lookback": 3, "entry_bps": 0.1}
    facts = SimpleNamespace(funding=((-3, ".001"), (-2, ".001"), (-1, ".001")),
        spot=((HOUR, "2000.00", "2001.00"),), perpetual=((HOUR, "2000.00", "2001.00"),))
    period = SimpleNamespace(opening_at_ns=0, first_action_at_ns=HOUR, closing_at_ns=2 * HOUR)
    policy = SimpleNamespace(period=period, params=params)
    coordinator = JointCoordinator(case(name), carry_factory=lambda: CarryPolicy(facts, (policy,)))
    native = NativeContext()
    native.received_at = HOUR
    native.known_balance_count = lambda *args: 0
    native.known_position_count = lambda *args: 0
    coordinator.on_order_event(native)
    assert len(native.commands) == 1
    assert native.commands[0].demand_count == cap * 10**8
    assert native.commands[0].command_id == STRIDE + 1
    assert ENTRY_BUDGET_COUNTS == 2000 * 10**8


def test_native_controller_request_removes_python_ta_dispatch_and_matches_cap():
    from dataclasses import replace
    from tests.q12116.test_ta_controller_contract import request
    from quantbt.core.carry import CarryBundle
    native_request = replace(request(), reporting_currency=0,
        opening_balances=((0, 0, (20_000 * 10**8, 0, 0, 0, 0, 0, 0)),),
        carry_bundle=CarryBundle((*funding_events(case()), *request().carry_bundle.events)))
    factory = lambda: SimpleNamespace(on_order_event=lambda context: None)
    coordinator = JointCoordinator(case(), carry_factory=factory, native_ta_request=native_request)
    assert len(coordinator.policies) == 1
    assert coordinator.policies[0][0].name == "carry"
    with pytest.raises(ValueError, match="cap differ"):
        JointCoordinator(case("Pnew10"), carry_factory=factory, native_ta_request=native_request)
    with pytest.raises(ValueError, match="one authority"):
        JointCoordinator(case(), carry_factory=factory, ta_factory=factory, native_ta_request=native_request)
    with pytest.raises(ValueError, match="opening account"):
        JointCoordinator(case(), carry_factory=factory, native_ta_request=replace(native_request,
            opening_balances=((0, 2, (20_000 * 10**8, 0, 0, 0, 0, 0, 0)),)))
    with pytest.raises(ValueError, match="finite reserve"):
        JointCoordinator(case(), carry_factory=factory, native_ta_request=replace(native_request,
            carry_bundle=request().carry_bundle))
