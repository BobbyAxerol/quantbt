"""Literal tests for flat shared-account claims and minor-unit allocation."""

from decimal import Context, Decimal, Inexact, localcontext
from hashlib import sha256

import pytest

from quantbt.alpha_portfolio._allocation import StaticAllocation
from quantbt.alpha_portfolio._capital import (
    CapitalController,
    CapitalIntent,
    CapitalResources,
    ExternalCapitalReceipt,
    OrderCapitalReceipt,
)
from quantbt.contracts._shared import ContractError
from quantbt.contracts.numeric import DecimalQuantumV1


@pytest.mark.parametrize(
    "opening, quantum, weights, grants, treasury",
    (
        ("1000000", "0.01", {"A": ".4", "B": ".3", "C": ".2"},
         (("A", 40_000_000), ("B", 30_000_000), ("C", 20_000_000)), 10_000_000),
        ("1.01", "0.01", {"A": ".4", "B": ".3"}, (("A", 40), ("B", 30)), 31),
    ),
    ids=("one-million", "quantum-residual"),
)
def test_static_allocation_conserves_opening_cash_counts(opening, quantum, weights, grants, treasury):
    opening_count = DecimalQuantumV1(quantum).count(opening)
    allocation = StaticAllocation(weights)
    assert allocation.initial_grants(opening_count, tuple(weights)) == grants
    assert opening_count - sum(amount for _, amount in grants) == treasury
    assert allocation.to_metadata()["activation"] == "opening_only"
    assert allocation.to_metadata()["rounding"] == "floor_native_count"


@pytest.mark.parametrize(
    "weights, code",
    (
        ({}, "INVALID_WEIGHTS"),
        ({"A": "-.1"}, "INVALID_WEIGHTS"),
        ({"A": ".8", "B": ".200000000000000001"}, "INVALID_WEIGHTS"),
        ({"A": float("nan")}, "INVALID_DECIMAL"),
        ({"A": float("inf")}, "INVALID_DECIMAL"),
        ({"A": True}, "INVALID_DECIMAL"),
        ({"A": {"$decimal": 1}}, "INVALID_WEIGHTS"),
        ({"A": {"$decimal": "0.4", "unit": "USD"}}, "INVALID_WEIGHTS"),
    ),
)
def test_static_allocation_refuses_invalid_weights(weights, code):
    with pytest.raises(ContractError) as rejected:
        StaticAllocation(weights)
    assert rejected.value.code == code


def test_static_allocation_distinguishes_missing_owner_weight_from_explicit_zero():
    allocation = StaticAllocation({"A": ".40", "B": 0})
    assert allocation.initial_grants(101, ("B", "A")) == (("B", 0), ("A", 40))
    with pytest.raises(ContractError) as rejected:
        allocation.initial_grants(101, ("A", "C"))
    assert rejected.value.code == "WEIGHT_OWNER_MISMATCH"
    assert rejected.value.details == {"missing": ["C"], "unknown": ["B"]}
    with pytest.raises(ContractError, match="DUPLICATE_OWNER"):
        allocation.initial_grants(101, ("A", "A", "B"))


@pytest.mark.parametrize("bad_count", (True, 1., -1, "1"))
def test_static_allocation_requires_exact_integer_count(bad_count):
    with pytest.raises(ContractError, match="INVALID_COUNT"):
        StaticAllocation({"A": 1}).initial_grants(bad_count, ("A",))


def test_static_allocation_precision_is_independent_of_decimal_ambient_context():
    opening_count = (1 << 63) - 1
    weights = {"small": ".000000000000000001", "large": ".999999999999999999"}
    output = []
    for precision in (2, 50):
        with localcontext(Context(prec=precision, traps=[Inexact])):
            allocation = StaticAllocation(weights)
            output.append((allocation.fingerprint, allocation.initial_grants(opening_count, ("large", "small"))))
    assert output[0] == output[1]
    # opening_count / 10**18 lies strictly between 9 and 10. Each grant floors independently.
    grants = output[0][1]
    assert grants == (("large", opening_count - 10), ("small", 9))
    assert opening_count - sum(amount for _, amount in grants) == 1


def test_static_allocation_is_immutable_and_grants_use_the_declared_owner_order():
    inputs = {"B": {"$decimal": ".3000"}, "A": Decimal(".40")}
    allocation = StaticAllocation(inputs)
    equivalent = StaticAllocation.from_params({"weights": {"A": ".4", "B": ".3"}})
    assert allocation.fingerprint == equivalent.fingerprint
    assert allocation.to_params() == {"weights": {"A": {"$decimal": "0.4"}, "B": {"$decimal": "0.3"}}}
    assert allocation.initial_grants(101, ("A", "B")) == (("A", 40), ("B", 30))
    assert allocation.initial_grants(101, ("B", "A")) == (("B", 30), ("A", 40))

    inputs["B"]["$decimal"] = "1"
    copied = allocation.to_params()
    copied["weights"]["A"]["$decimal"] = "0"
    with pytest.raises(TypeError):
        allocation.weights["A"] = Decimal(0)
    assert allocation.fingerprint == equivalent.fingerprint
    assert allocation.initial_grants(101, ("A", "B")) == (("A", 40), ("B", 30))


def _resources(frontier=1, *, available=1000, headroom=1000, margins=(), pending=()):
    return CapitalResources(frontier, available, headroom, margins, pending_owner=pending)


def _apply(controller, intent, *, resources=None, version=None):
    if version is None:
        version = controller.view().version
    decision, = controller.apply(
        (intent,),
        expected_version=version,
        resources=_resources() if resources is None else resources,
    )
    return decision


def test_contested_grants_require_current_version_and_exact_retry_is_idempotent():
    owner = CapitalController(("A", "B"), 100)
    first = CapitalIntent("grant-A", "grant", "A", count=80)
    second = CapitalIntent("grant-B", "grant", "B", count=80, allow_partial=True)
    snapshot = _resources(available=100, headroom=100)
    version = owner.view().version
    granted = _apply(owner, first, resources=snapshot, version=version)
    assert (granted.status, granted.accepted_count) == ("ACCEPTED", 80)
    before_conflict = owner.checkpoint()
    assert _apply(owner, first, resources=snapshot, version=version) == granted
    with pytest.raises(ContractError, match="DUPLICATE_INTENT_CONFLICT"):
        _apply(
            owner, CapitalIntent("grant-A", "grant", "A", count=79),
            resources=snapshot, version=version,
        )
    with pytest.raises(ContractError, match="STALE_STATE_VERSION"):
        _apply(owner, second, resources=snapshot, version=version)
    assert owner.checkpoint() == before_conflict

    remainder = _apply(owner, second, resources=snapshot)
    assert (remainder.status, remainder.accepted_count) == ("PARTIAL", 20)
    view = owner.view()
    assert dict(view.claims) == {"A": 80, "B": 20}
    assert view.treasury == 0


def test_partial_receipt_keeps_only_working_hold_and_cold_cancel_preserves_other_owner():
    owner = CapitalController(("A", "B"), 400)
    assert _apply(owner, CapitalIntent("grant-A", "grant", "A", count=340)).accepted_count == 340
    assert _apply(owner, CapitalIntent("grant-B", "grant", "B", count=20)).accepted_count == 20
    empty = _resources(2, margins=(("A", 0), ("B", 0)))
    reserve_a = CapitalIntent("reserve-A", "reserve", "A", count=320, order_id=91)
    reserve_b = CapitalIntent("reserve-B", "reserve", "B", count=10, order_id=92)
    assert _apply(owner, reserve_a, resources=empty).accepted_count == 320
    assert _apply(owner, reserve_b, resources=empty).accepted_count == 10
    accepted = OrderCapitalReceipt(1, "A", 91, "accepted", 320, 0)
    owner.observe_order_receipt(accepted)
    owner.observe_order_receipt(OrderCapitalReceipt(2, "B", 92, "accepted", 10, 0))
    report_id = (1 << 53) + 1
    partial = OrderCapitalReceipt(report_id, "A", 91, "partial", 120, 180)
    owner.observe_order_receipt(partial)
    assert dict(owner.view().holds) == {("A", 91): 120, ("B", 92): 10}
    # Claim 340 minus actual margin 180 minus remaining order hold 120 leaves 40.
    # The already filled margin must not be subtracted a second time as a hold.
    actual = _resources(3, margins=(("A", 180), ("B", 0)))
    assert owner.allows_increase("A", 40, resources=actual)
    assert not owner.allows_increase("A", 41, resources=actual)

    packet = owner.checkpoint()
    cold = CapitalController.restore(packet, expected_sha256=sha256(packet).hexdigest())
    assert cold.checkpoint() == packet
    for current in (owner, cold):
        current.observe_order_receipt(partial)
        assert current.checkpoint() == packet
        with pytest.raises(ContractError, match="DUPLICATE_RECEIPT_CONFLICT"):
            current.observe_order_receipt(OrderCapitalReceipt(report_id, "A", 91, "partial", 119, 181))
        assert current.checkpoint() == packet
        current.observe_order_receipt(OrderCapitalReceipt(report_id + 1, "A", 91, "canceled", 0, 180))
        after_cancel = current.checkpoint()
        current.observe_order_receipt(accepted)
        with pytest.raises(ContractError, match="INVALID_CAPITAL_RECEIPT"):
            current.observe_order_receipt(OrderCapitalReceipt(report_id + 2, "A", 91, "working", 1, 180))
        assert current.checkpoint() == after_cancel
        assert dict(current.view().holds) == {("B", 92): 10}
        assert current.allows_increase("A", 160, resources=actual)
        assert not current.allows_increase("A", 161, resources=actual)
        assert dict(current.view().claims) == {"A": 340, "B": 20}
        assert current.view().treasury == 40
    assert cold.checkpoint() == owner.checkpoint()


def test_recall_waits_for_confirmed_cancel_and_partial_requires_explicit_policy():
    owner = CapitalController(("A",), 100)
    _apply(owner, CapitalIntent("grant", "grant", "A", count=100))
    _apply(
        owner, CapitalIntent("reserve", "reserve", "A", count=20, order_id=91),
        resources=_resources(2, margins=(("A", 0),)),
    )
    owner.observe_order_receipt(OrderCapitalReceipt(1, "A", 91, "accepted", 20, 0))

    pending = _resources(3, margins=(("A", 80),), pending=("A",))
    waiting = _apply(
        owner, CapitalIntent("before-cancel", "recall", "A", count=50, allow_partial=True),
        resources=pending,
    )
    assert (waiting.status, waiting.accepted_count) == ("WAIT", 0)
    assert dict(owner.view().claims) == {"A": 100}
    assert owner.view().treasury == 0

    owner.observe_order_receipt(OrderCapitalReceipt(2, "A", 91, "canceled", 0, 0))
    received = _resources(4, margins=(("A", 80),))
    all_or_none = _apply(owner, CapitalIntent("recall-aon", "recall", "A", count=50), resources=received)
    assert (all_or_none.status, all_or_none.accepted_count) == ("WAIT", 0)
    partial = _apply(
        owner, CapitalIntent("recall-partial", "recall", "A", count=50, allow_partial=True),
        resources=received,
    )
    assert (partial.status, partial.accepted_count) == ("PARTIAL", 20)
    assert dict(owner.view().claims) == {"A": 80}
    assert owner.view().treasury == 20


def test_lock_and_mandate_change_permissions_without_moving_claims():
    owner = CapitalController(("A",), 100)
    _apply(owner, CapitalIntent("grant", "grant", "A", count=100))
    native = _resources(2, margins=(("A", 20),))
    assert owner.allows_increase("A", 80, resources=native)

    _apply(owner, CapitalIntent("lower-cap", "set_mandate", "A", count=75), resources=native)
    assert owner.view().mandates["A"] == 75
    assert not owner.allows_increase("A", 56, resources=native)
    assert owner.allows_increase("A", 55, resources=native)

    _apply(owner, CapitalIntent("lock-new-risk", "lock", "A"), resources=native)
    assert not owner.allows_increase("A", 1, resources=native)
    assert owner.allows_increase("A", 1, resources=native, reduce_only=True)
    _apply(owner, CapitalIntent("unlock", "unlock", "A"), resources=native)
    assert owner.allows_increase("A", 55, resources=native)
    assert dict(owner.view().claims) == {"A": 100}
    assert owner.view().treasury == 0


def test_external_receipts_change_treasury_once_and_policy_cannot_create_cash():
    owner = CapitalController(("A",), 100)
    _apply(owner, CapitalIntent("grant", "grant", "A", count=40))
    deposit = ExternalCapitalReceipt("external:9007199254740993", 2, 25)
    owner.observe_external_receipt(deposit)
    assert owner.view().treasury == 85
    packet = owner.checkpoint()
    owner.observe_external_receipt(deposit)
    assert owner.checkpoint() == packet
    with pytest.raises(ContractError, match="DUPLICATE_RECEIPT_CONFLICT"):
        owner.observe_external_receipt(ExternalCapitalReceipt("external:9007199254740993", 2, 24))
    assert owner.checkpoint() == packet

    withdrawal = ExternalCapitalReceipt("external:9007199254740994", 3, -8)
    owner.observe_external_receipt(withdrawal)
    assert owner.view().treasury == 77
    assert dict(owner.view().claims) == {"A": 40}
    with pytest.raises(ContractError, match="INVALID_CAPITAL_INTENT"):
        _apply(owner, CapitalIntent("free-money", "deposit", "A", count=1000))
    assert owner.view().treasury == 77


def test_same_frontier_grants_follow_declared_owner_order_and_resource_facts_cannot_change():
    owner = CapitalController(("B", "A"), 100)
    observed = _resources(1, available=100, headroom=100)
    actions = (
        CapitalIntent("grant-A", "grant", "A", count=80, allow_partial=True),
        CapitalIntent("grant-B", "grant", "B", count=80, allow_partial=True),
    )
    result = owner.apply(actions, expected_version=owner.view().version, resources=observed)
    assert [(decision.alpha, decision.status, decision.accepted_count) for decision in result] == [
        ("B", "ACCEPTED", 80), ("A", "PARTIAL", 20),
    ]
    before = owner.checkpoint()
    with pytest.raises(ContractError, match="STALE_RESOURCE_FRONTIER"):
        _apply(
            owner, CapitalIntent("new-action", "lock", "A"),
            resources=_resources(1, available=99, headroom=100),
        )
    assert owner.checkpoint() == before


def test_reallocation_moves_only_the_actual_reclaimable_claim_and_preserves_signed_residual():
    owner = CapitalController(("A", "B"), 1000)
    _apply(owner, CapitalIntent("grant-A", "grant", "A", count=600))
    resources = _resources(2, available=199, headroom=199, margins=(("A", 550), ("B", 0)))
    all_or_none = CapitalIntent("rebalance-aon", "reallocate", "A", count=200, target_alpha="B")
    waiting = _apply(owner, all_or_none, resources=resources)
    assert (waiting.status, waiting.accepted_count) == ("WAIT", 0)
    assert dict(owner.view().claims) == {"A": 600, "B": 0}

    resized = _apply(
        owner, CapitalIntent("rebalance-bounded", "reallocate", "A", count=200,
                             allow_partial=True, target_alpha="B"),
        resources=resources,
    )
    assert (resized.status, resized.accepted_count) == ("PARTIAL", 50)
    view = owner.view(authoritative_root_count=1099)
    assert dict(view.claims) == {"A": 550, "B": 50}
    assert view.treasury == 400
    assert view.root_residual_count == 99
    assert owner.view(authoritative_root_count=970).root_residual_count == -30
    with pytest.raises(TypeError):
        view.claims["A"] = 999


def test_waiting_actions_count_towards_frontier_limit_without_moving_claims():
    owner = CapitalController(("A",), 100)
    blocked = _resources(1, margins=(("A", 0),), pending=("A",))
    actions = tuple(CapitalIntent(f"wait-{i}", "recall", "A", count=1) for i in range(64))
    decisions = owner.apply(actions, expected_version=0, resources=blocked)
    assert len(decisions) == 64
    assert all((decision.status, decision.accepted_count) == ("WAIT", 0) for decision in decisions)
    assert owner.view().version == 0
    assert owner.view().treasury == 100

    packet = owner.checkpoint()
    assert _apply(owner, actions[0], resources=blocked) == decisions[0]
    with pytest.raises(ContractError, match="CAPITAL_ACTION_LIMIT"):
        _apply(owner, CapitalIntent("over-limit", "grant", "A", count=1), resources=blocked)
    assert owner.checkpoint() == packet
    later = _resources(2, margins=(("A", 0),))
    assert _apply(owner, CapitalIntent("over-limit", "grant", "A", count=1), resources=later).accepted_count == 1


def test_native_withdrawal_preserves_funded_claims_and_exposes_treasury_deficit():
    owner = CapitalController(("A",), 1000)
    _apply(owner, CapitalIntent("grant-initial", "grant", "A", count=950))
    withdrawal = ExternalCapitalReceipt("actual-withdrawal", 2, -100)
    owner.observe_external_receipt(withdrawal)
    view = owner.view(authoritative_root_count=900)
    assert (view.treasury, view.claims["A"], view.root_residual_count) == (-50, 950, 0)
    assert view.treasury + sum(view.claims.values()) == 900
    packet = owner.checkpoint()
    cold = CapitalController.restore(packet, expected_sha256=sha256(packet).hexdigest())
    cold.observe_external_receipt(withdrawal)
    assert cold.checkpoint() == packet

    blocked = _apply(cold, CapitalIntent("grant-in-deficit", "grant", "A", count=1, allow_partial=True),
                     resources=_resources(2))
    assert (blocked.status, blocked.accepted_count) == ("REJECTED", 0)
    cold.observe_external_receipt(ExternalCapitalReceipt("actual-cover", 3, 60))
    granted = _apply(cold, CapitalIntent("grant-after-cover", "grant", "A", count=10), resources=_resources(3))
    assert (granted.status, granted.accepted_count) == ("ACCEPTED", 10)
    assert (cold.view().treasury, cold.view().claims["A"]) == (0, 960)
