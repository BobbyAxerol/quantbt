"""Pure received-clock plumbing with explicit fake owners, never an account."""

from dataclasses import FrozenInstanceError, replace
from types import SimpleNamespace as NS
import sys

import pytest

from quantbt.backends.financial_order_adapter import FinancialOrderContext, _feedback_execution, run_native_financial_orders
from quantbt.contracts import InformationKeyV1, InformationRevisionV1, InformationViewV1
from tests.q12116.test_venue_attached_route import route
from tests.q12116.test_venue_attached_binding import binding, request


RECORDER = None


def view(final_value="0.002"):
    estimate = InformationKeyV1("perp", "funding_rate", "rate", "estimate", "per_event", "source", "period-20", 100)
    final = replace(estimate, role="final")
    rows = (
        InformationRevisionV1(estimate, "prediction", "prediction-v0", 0, "0.001", 5, 5, 100, 5, 6, 8, observation="synthetic"),
        InformationRevisionV1(final, "settlement", "final-v0", 0, final_value, 20, 20, 100, 20, 21, 22, observation="synthetic"),
    )
    return InformationViewV1((estimate, final), rows, "caller-declared-source"), estimate, final


class FakeOwner:
    """Only callback orchestration: no ledger, matching, funds or native class."""
    def __init__(self):
        self.observations = iter(NS(received_at=t, decision_id=i, event_id=100+i)
                                 for i, t in enumerate((5, 7, 8, 19, 20, 21, 22, 23), 1))
        self.submissions, self.closed = [], False

    def advance_orders(self):
        return next(self.observations, None)

    def submit_orders(self, commands):
        self.submissions.append(commands)

    def financial_result(self):
        return NS(fixture="FAKE_CALLBACK_ORCHESTRATION_NOT_FINANCIAL_RESULT")

    def close(self):
        self.closed = True


def invoke(v):
    owner = FakeOwner(); saved = []
    module = NS(NativeFeedbackSessionCore=NS(from_financial_request=lambda r: owner))
    component = NS(order_bundle=NS(profile=NS(maximum_commands_per_callback=4)))
    def callback(context):
        assert not hasattr(context, "report_frontiers")
        values = tuple(context.information(key).to_dict() for key in v.keys)
        saved.append(dict(received_at=context.received_at, decision_id=context.decision_id, selections=values))
    raw, calls = _feedback_execution(NS(), module, NS(), callback, component, None, None, information_view=v)
    assert raw.fixture == "FAKE_CALLBACK_ORCHESTRATION_NOT_FINANCIAL_RESULT"
    assert owner.closed and calls == len(saved) == 8 and owner.submissions == [()] * 8
    return saved


def test_actual_context_method_uses_only_bound_received_clock_with_fake_owner():
    v, estimate, final = view()
    original, changed = invoke(v), invoke(view("0.9")[0])
    assert original[:6] == changed[:6]
    assert original[6:] != changed[6:]
    assert original[0]["selections"][0]["status"] == "MISSING"
    assert original[2]["selections"][0]["selected"]["value"] == "0.001"
    assert all(row["selections"][1]["status"] == "MISSING" for row in original[:6])
    assert original[6]["selections"][1]["selected"]["value"] == "0.002"
    for row in original:
        for selection in row["selections"]:
            assert selection["knowledge_at_ns"] == selection["effective_at_ns"] == row["received_at"]
            assert selection["decision_id"] == row["decision_id"]
            assert selection["frontier_authority"] == "BOUND_CLIENT_CLOCK"
    if RECORDER is not None:
        RECORDER(dict(kind="PURE_FAKE_OWNER_NOT_NATIVE", input=v.to_dict(), original=original, changed=changed,
                      fake_owners=2, native_owners=0, financial_accounts=0))


def test_default_context_is_unchanged_and_bound_clock_cannot_be_advanced():
    context = FinancialOrderContext(NS(received_at=10, decision_id=2), 4)
    with pytest.raises(ValueError, match="was not supplied"):
        context.information(view()[1])
    v, key, _ = view()
    bound = v.bind_client(received_at_ns=7, decision_id=2, event_id=3)
    assert bound.information(key).status == "MISSING"
    assert not hasattr(bound, "_view") and not hasattr(bound, "revisions")
    assert all(selection.selected is None for selection in bound._selections)
    with pytest.raises(FrozenInstanceError):
        bound.received_at_ns = 30
    with pytest.raises(TypeError):
        bound.information(key, knowledge_at_ns=30)


def test_callback_bound_object_retains_no_future_owner_even_in_its_private_fields():
    from dataclasses import fields, is_dataclass
    v, estimate, final = view()
    bound = v.bind_client(received_at_ns=19, decision_id=2, event_id=3)
    visited = []
    def walk(value):
        visited.append(value)
        assert not isinstance(value, InformationViewV1)
        if is_dataclass(value):
            for item in fields(value):
                walk(getattr(value, item.name))
        elif isinstance(value, (tuple, list)):
            for item in value:
                walk(item)
    walk(bound)
    revisions = [item for item in visited if type(item) is InformationRevisionV1]
    assert len(revisions) == 1 and revisions[0].key == estimate
    assert bound.information(final).selected is None


@pytest.mark.parametrize("mode,metadata", [
    ("orders", {}),
    ("walk_forward", {"event_accounting_backend": "native_currency_v1"}),
    ("orders", {"event_accounting_backend": "native_currency_v1", "financial_order_input_mode": "orders"}),
    ("orders", {"event_accounting_backend": "native_currency_v1", "financial_order_input_mode": "strategy", "financial_family_spec": "family"}),
    ("fill_replay", {"fill_replay_accounting_backend": "native_currency_v1"}),
])
def test_information_keyword_rejects_unsupported_routes_before_backend(mode, metadata):
    endpoint = NS(config=NS(mode=mode, metadata=metadata, native_order_ambiguity_capture_limit=None))
    with pytest.raises(ValueError, match="information_view requires"):
        route()(endpoint, information_view=view()[0])


def test_exact_route_passes_view_only_when_explicit_and_preserves_legacy_call(monkeypatch):
    calls = []
    def registered_stub(r, **kwargs):
        calls.append((r, kwargs)); return "PURE_ROUTE_STUB"
    monkeypatch.setitem(sys.modules, "quantbt.backends.financial_order_adapter", NS(run_native_financial_orders=registered_stub))
    endpoint = NS(config=NS(mode="orders", report_level="score", native_order_ambiguity_capture_limit=None,
        metadata=dict(event_accounting_backend="native_currency_v1", financial_order_input_mode="strategy")), result=None)
    v, _, _ = view(); strategy = NS(on_order_event=lambda c: None); r = request(binding())
    assert route()(endpoint, financial_request=r, strategy=strategy, information_view=v) == "PURE_ROUTE_STUB"
    assert calls[-1][1]["information_view"] is v
    assert route()(endpoint, financial_request=r, strategy=strategy) == "PURE_ROUTE_STUB"
    assert "information_view" not in calls[-1][1]


@pytest.mark.parametrize("invalid", [object(), {}, ()])
def test_adapter_rejects_invalid_information_type_before_native(invalid):
    with pytest.raises(TypeError, match="exact InformationViewV1"):
        run_native_financial_orders(request(binding()), strategy=NS(on_order_event=lambda c: None),
                                    input_mode="strategy", report_level="score", information_view=invalid)


def test_adapter_rejects_view_on_static_orders_before_native():
    with pytest.raises(ValueError, match="requires native-currency strategy"):
        run_native_financial_orders(request(binding()), strategy=None, input_mode="orders",
                                    report_level="score", information_view=view()[0])
