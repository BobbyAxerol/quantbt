"""Pure synthetic CAU-06/07 controls, authored without test execution.

No account, native execution, fit, optimizer, provider or authentication claim.
The main owner runs these controls under the information source admission.
"""

from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal, localcontext
from itertools import permutations
import pickle

import pytest

from quantbt.contracts import (
    BoundInformationViewV1,
    ContractError,
    InformationKeyV1,
    InformationRevisionV1,
    InformationSelectionV1,
    InformationViewV1,
)


_KEY_SEMANTICS = {
    "funding_rate": ("funding", "estimate", "fraction_per_event", "settlement"),
    "fx": ("spot", "conversion", "quote_per_base", "direct_pair"),
    "greek": ("delta", "sensitivity", "quote_per_underlying", "model_delta"),
    "borrow_rate": ("borrow", "rate", "fraction_per_year", "act365"),
    "borrow_capacity": ("borrow", "capacity", "base_qty", "available_capacity"),
    "haircut": ("collateral", "haircut", "fraction", "gross_collateral"),
    "ratio": ("signal", "feature", "ratio", "model_ratio"),
    "bar_close": ("close", "parent_signal", "quote_per_base", "eth-synthetic-quote"),
}


def _key(kind="funding_rate", **changes):
    component, role, unit, basis = _KEY_SEMANTICS[kind]
    fields = dict(
        instrument_id="synthetic-perp", kind=kind, component=component,
        role=role, unit=unit, source_id="source-a", basis_ref=basis,
        max_staleness_ns=1000,
    )
    fields.update(changes)
    return InformationKeyV1(**fields)


def _row(key, **changes):
    fields = dict(
        key=key, observation_id="observation-a", revision_id="revision-a0",
        revision=0, value="0.001000000000000001", economic_ns=10,
        effective_from_ns=10, effective_to_ns=1000, known_ns=20,
        available_ns=30, received_ns=40, observation="synthetic",
    )
    fields.update(changes)
    return InformationRevisionV1(**fields)


def _view(key, *rows, source_binding="source-snapshot-a"):
    return InformationViewV1((key,), rows, source_binding)


def _select(view, key, effective=50, knowledge=None, actor="client"):
    return view.as_of(
        key, actor=actor, effective_at_ns=effective,
        knowledge_at_ns=effective if knowledge is None else knowledge,
    )


def _assert_unavailable(selection, status="MISSING"):
    assert selection.status == status
    assert selection.selected is None
    assert selection.value is None
    assert selection.to_dict()["selected"] is None


def test_funding_estimate_and_final_are_distinct_no_substitution_streams():
    estimate, final = _key(), _key(role="final")
    estimate_row = _row(estimate, value="-0.00012500")
    final_row = _row(
        final, observation_id="funding-final", revision_id="funding-final-r0",
        value="0.00025000", known_ns=45, available_ns=50, received_ns=60,
    )
    view = InformationViewV1((estimate, final), (final_row, estimate_row), "funding-source")
    assert _select(view, estimate).value.as_tuple() == Decimal("-0.00012500").as_tuple()
    _assert_unavailable(_select(view, final))
    assert _select(view, final, effective=60).selected == final_row
    assert _select(view, estimate, effective=60).selected == estimate_row
    only_estimate = InformationViewV1((estimate, final), (estimate_row,), "estimate-only")
    _assert_unavailable(_select(only_estimate, final, effective=100))
    assert estimate.fingerprint != final.fingerprint


@pytest.mark.parametrize("kind,value,changes", [
    ("funding_rate", "0.00000000", {}),
    ("funding_rate", "-0.00000000", {}),
    ("funding_rate", "-0.00012500", {}),
    ("fx", "1.000000000000000001", {}),
    ("greek", "-0.250000000000000001", {}),
    ("greek", "0.0000", {}),
    ("borrow_rate", "0.000000", {}),
    ("borrow_rate", "0.012500", {}),
    ("borrow_rate", "-0.012500", {"allow_negative_borrow_rate": True}),
    ("borrow_capacity", "0.000000", {}),
    ("borrow_capacity", "12345678901234567890.123456789", {}),
    ("haircut", "0.0000", {}),
    ("haircut", "1.0000", {}),
    ("ratio", "-3.000000000000000001", {}),
    ("ratio", "0.0000", {}),
])
def test_exact_values_keep_declared_units_scale_and_sign(kind, value, changes):
    key = _key(kind, **changes)
    row = _row(key, value=value)
    selection = _select(_view(key, row), key)
    assert selection.status == "VALID"
    assert isinstance(selection.value, Decimal)
    assert selection.value.as_tuple() == Decimal(value).as_tuple()
    assert selection.to_dict()["selected"]["value"] == value
    assert selection.key.unit == key.unit
    assert selection.key.basis_ref == key.basis_ref
    assert selection.selected.observation == "synthetic"


def test_exact_value_admission_does_not_round_to_decimal_context():
    value = "-0.123456789012345678901234567890123456"
    with localcontext() as context:
        context.prec = 2
        key = _key("ratio")
        selection = _select(_view(key, _row(key, value=value)), key)
        assert selection.value.as_tuple() == Decimal(value).as_tuple()
        assert selection.to_dict()["selected"]["value"] == value


@pytest.mark.parametrize("kind,value,code", [
    ("fx", "0", "INVALID_NUMBER"),
    ("fx", "-0", "INVALID_NUMBER"),
    ("fx", "-0.01", "INVALID_NUMBER"),
    ("borrow_capacity", "-0.000001", "INVALID_NUMBER"),
    ("haircut", "-0.000001", "INVALID_NUMBER"),
    ("haircut", "1.000001", "INVALID_NUMBER"),
    ("borrow_rate", "-0.000001", "NEGATIVE_BORROW_RATE"),
])
def test_kind_specific_value_domains_fail_closed(kind, value, code):
    with pytest.raises(ContractError, match=code):
        _row(_key(kind), value=value)


def test_negative_borrow_consent_is_part_of_the_exact_key_not_inherited():
    key = _key("borrow_rate", allow_negative_borrow_rate=True)
    view = _view(key, _row(key, value="-0.001"))
    assert _select(view, key).value == Decimal("-0.001")
    _assert_unavailable(_select(view, replace(key, allow_negative_borrow_rate=False)),
                        "NOT_AUTHORIZED")


@pytest.mark.parametrize("value", [
    True, False, 0.1, None, "NaN", "sNaN", "Infinity", "-Infinity",
    "1e37", "1e-37", "9" * 65, "0" * 129,
])
def test_nonexact_nonfinite_and_unbounded_decimals_are_rejected(value):
    with pytest.raises(ContractError, match="INVALID_NUMBER"):
        _row(_key(), value=value)


@pytest.mark.parametrize("known,available,received", [
    (50, 50, 50), (20, 50, 50), (20, 30, 50),
])
def test_each_client_knowledge_frontier_is_inclusive(known, available, received):
    key = _key()
    row = _row(key, known_ns=known, available_ns=available, received_ns=received)
    view = _view(key, row)
    _assert_unavailable(_select(view, key, effective=49))
    assert _select(view, key).selected == row


def test_exchange_availability_is_not_client_receipt():
    key = _key()
    row = _row(key)
    view = _view(key, row)
    _assert_unavailable(_select(view, key, effective=29, actor="exchange_native"))
    assert _select(view, key, effective=30, actor="exchange_native").selected == row
    _assert_unavailable(_select(view, key, effective=39))
    assert _select(view, key, effective=40).selected == row


def test_absent_receipt_is_never_inferred_from_exchange_or_query_clock():
    key = _key()
    row = _row(key, received_ns=None)
    view = _view(key, row)
    _assert_unavailable(_select(view, key, effective=500))
    assert _select(view, key, effective=500, actor="exchange_native").selected == row
    _assert_unavailable(view.bind_client(received_at_ns=500, decision_id=1, event_id=2).information(key))


def test_bar_close_uses_own_basis_and_is_visible_from_the_client_receipt():
    key = _key("bar_close", actors=("client",))
    row = _row(key, value="110.000000000000001")
    view = _view(key, row)
    expected = Decimal("110.000000000000001")

    _assert_unavailable(_select(view, key, effective=9, knowledge=40))
    _assert_unavailable(view.bind_client(received_at_ns=39, decision_id=7, event_id=8).information(key))
    received = view.bind_client(received_at_ns=40, decision_id=9, event_id=10).information(key)
    assert received.value == expected
    assert received.selected == row
    assert (received.effective_at_ns, received.decision_id, received.event_id) == (40, 9, 10)

    _assert_unavailable(_select(view, key, actor="exchange_native"), "NOT_AUTHORIZED")
    _assert_unavailable(_select(view, replace(key, basis_ref="eth-other-quote")), "NOT_AUTHORIZED")
    trigger = replace(key, kind="trigger_price", component="price", role="last", unit="price_ticks")
    _assert_unavailable(_select(view, trigger), "NOT_AUTHORIZED")
    _assert_unavailable(_select(_view(key, replace(row, received_ns=None)), key))


@pytest.mark.parametrize("field,value,code", [
    ("component", "open", "INVALID_INFORMATION_ROLE"),
    ("role", "mark", "INVALID_INFORMATION_ROLE"),
    ("unit", "price_ticks", "INVALID_INFORMATION_UNIT"),
    ("clock_role", "financial_assessment", "INVALID_CLOCK_ROLE"),
    ("actors", ("exchange_native",), "INVALID_INFORMATION_ACTOR"),
    ("actors", ("client", "exchange_native"), "INVALID_INFORMATION_ACTOR"),
])
def test_bar_close_rejects_other_roles_units_and_audiences(field, value, code):
    key = _key("bar_close", actors=("client",))
    with pytest.raises(ContractError) as error:
        replace(key, **{field: value})
    assert (error.value.code, error.value.field) == (code, field)


@pytest.mark.parametrize("field,value,code", [
    ("value", "0", "INVALID_NUMBER"),
    ("value", "-1", "INVALID_NUMBER"),
    ("value", 110.0, "INVALID_NUMBER"),
    ("effective_from_ns", 9, "INVALID_INFORMATION_CLOCK"),
])
def test_bar_close_rejects_invalid_price_and_pre_close_effective_clock(field, value, code):
    key = _key("bar_close", actors=("client",))
    with pytest.raises(ContractError) as error:
        _row(key, **{field: value})
    assert (error.value.code, error.value.field) == (code, field)


@pytest.mark.parametrize("authorized,denied", [
    ("client", "exchange_native"), ("exchange_native", "client"),
])
def test_actor_audience_is_not_an_alternate_data_fallback(authorized, denied):
    key = _key(actors=(authorized,))
    row = _row(key)
    view = _view(key, row)
    assert _select(view, key, actor=authorized).selected == row
    result = _select(view, key, actor=denied)
    _assert_unavailable(result, "NOT_AUTHORIZED")
    assert result.reason == "KEY_OR_ACTOR_NOT_AUTHORIZED"


@pytest.mark.parametrize("actor", ["client", "exchange_native"])
def test_financial_assessment_is_not_strategy_information(actor):
    key = _key(clock_role="financial_assessment")
    view = _view(key, _row(key))
    _assert_unavailable(_select(view, key, actor=actor), "NOT_AUTHORIZED")
    _assert_unavailable(view.bind_client(received_at_ns=50, decision_id=0, event_id=0).information(key),
                        "NOT_AUTHORIZED")


@pytest.mark.parametrize("changes", [
    {"instrument_id": "other-instrument"}, {"kind": "ratio"},
    {"component": "other-component"}, {"role": "final"},
    {"unit": "percent_per_event"}, {"source_id": "other-source"},
    {"basis_ref": "annualized"}, {"max_staleness_ns": 999},
    {"actors": ("client",)}, {"clock_role": "financial_assessment"},
])
def test_query_requires_exact_declared_key_without_source_unit_or_basis_fallback(changes):
    key = _key()
    view = _view(key, _row(key))
    query = replace(key, **changes)
    _assert_unavailable(_select(view, query), "NOT_AUTHORIZED")
    assert _select(view, key).status == "VALID"


def test_empty_authorized_stream_has_missing_status_and_no_hidden_counts():
    key = _key()
    empty = _select(_view(key), key)
    hidden = _row(key, observation_id="hidden-future", revision_id="hidden-future-r0",
                  known_ns=100, available_ns=110, received_ns=120)
    hidden_result = _select(_view(key, hidden, source_binding="different-source"), key)
    _assert_unavailable(empty)
    assert empty.reason == "NO_ELIGIBLE_OBSERVATION"
    assert hidden_result.to_dict() == empty.to_dict()
    assert hidden_result.fingerprint == empty.fingerprint
    assert "hidden-future" not in repr(hidden_result.to_dict())


def test_correction_changes_only_after_its_actor_specific_visibility_frontier():
    key = _key()
    original = _row(key, value="0.001")
    corrected = replace(
        original, revision=1, revision_id="revision-a1", supersedes=original.revision_id,
        value=Decimal("-0.002"), known_ns=70, available_ns=80, received_ns=90,
    )
    view = _view(key, corrected, original)
    assert _select(view, key, effective=50, knowledge=79, actor="exchange_native").selected == original
    assert _select(view, key, effective=50, knowledge=80, actor="exchange_native").selected == corrected
    before = _select(view, key, effective=50, knowledge=89)
    after = _select(view, key, effective=50, knowledge=90)
    assert before.selected == original
    assert after.selected == corrected
    assert before.fingerprint != after.fingerprint
    assert after.selected.economic_ns == original.economic_ns
    assert after.selected.supersedes == original.revision_id


def test_latest_observation_precedes_latest_revision_not_file_or_identifier_order():
    key = _key()
    original = _row(key, observation_id="z-old", revision_id="z-old-r0")
    correction = replace(
        original, revision=1, revision_id="zz-last-correction", supersedes=original.revision_id,
        value=Decimal("9"), known_ns=80, available_ns=85, received_ns=90,
    )
    newer = _row(
        key, observation_id="a-new", revision_id="a-new-r0", economic_ns=60,
        effective_from_ns=60, known_ns=65, available_ns=70, received_ns=75, value="2",
    )
    reference = None
    for rows in permutations((original, correction, newer)):
        result = _select(_view(key, *rows), key, effective=95)
        assert result.selected == newer
        if reference is None:
            reference = result.fingerprint
        assert result.fingerprint == reference


@pytest.mark.parametrize("actor", ["client", "exchange_native"])
def test_effective_gaps_are_missing_without_backfill_or_interpolation(actor):
    key = _key()
    old = _row(key, effective_to_ns=40, known_ns=10, available_ns=10, received_ns=10)
    newer = _row(
        key, observation_id="next", revision_id="next-r0", economic_ns=60,
        effective_from_ns=60, effective_to_ns=100, known_ns=60,
        available_ns=60, received_ns=60, value="9",
    )
    view = _view(key, newer, old)
    assert _select(view, key, effective=39, actor=actor).selected == old
    for instant in (40, 50, 59, 100):
        _assert_unavailable(_select(view, key, effective=instant, actor=actor))
    assert _select(view, key, effective=60, actor=actor).selected == newer


@pytest.mark.parametrize("actor", ["client", "exchange_native"])
def test_expired_newer_short_interval_never_resurrects_overlapping_old_long_interval(actor):
    key = _key()
    older = _row(key, effective_to_ns=900, known_ns=10, available_ns=10, received_ns=10)
    newer = _row(
        key, observation_id="short-new", revision_id="short-new-r0", value="8",
        economic_ns=60, effective_from_ns=60, effective_to_ns=80,
        known_ns=60, available_ns=60, received_ns=60,
    )
    for rows in ((older, newer), (newer, older)):
        view = _view(key, *rows)
        assert _select(view, key, effective=59, actor=actor).selected == older
        assert _select(view, key, effective=60, actor=actor).selected == newer
        assert _select(view, key, effective=79, actor=actor).selected == newer
        for instant in (80, 81, 899):
            result = _select(view, key, effective=instant, actor=actor)
            _assert_unavailable(result)
            assert result.reason == "NO_ELIGIBLE_OBSERVATION"


def test_expired_newer_observation_does_not_leak_to_client_before_receipt():
    key = _key()
    older = _row(key, effective_to_ns=900, known_ns=10, available_ns=10, received_ns=10)
    newer = _row(
        key, observation_id="short-late", revision_id="short-late-r0",
        economic_ns=60, effective_from_ns=60, effective_to_ns=80,
        known_ns=60, available_ns=60, received_ns=100,
    )
    view = _view(key, older, newer)
    assert _select(view, key, effective=99).selected == older
    _assert_unavailable(_select(view, key, effective=99, actor="exchange_native"))
    _assert_unavailable(_select(view, key, effective=100))
    _assert_unavailable(view.bind_client(received_at_ns=100, decision_id=1, event_id=2).information(key))


def test_staleness_is_strictly_greater_than_max_age_and_never_exposes_value():
    key = _key(max_staleness_ns=10)
    row = _row(key, known_ns=10, available_ns=10, received_ns=10)
    view = _view(key, row)
    assert _select(view, key, effective=20).status == "VALID"
    stale = _select(view, key, effective=21)
    assert stale.status == "STALE"
    assert stale.reason == "OBSERVATION_TOO_OLD"
    assert stale.selected == row
    assert stale.value is None
    assert stale.to_dict()["selected"]["revision_id"] == row.revision_id
    _assert_unavailable(_select(view, key, effective=1000))


def test_stale_latest_observation_is_not_replaced_by_an_older_row():
    key = _key(max_staleness_ns=5)
    old = _row(key, known_ns=10, available_ns=10, received_ns=10)
    newer = _row(
        key, observation_id="newer", revision_id="newer-r0", economic_ns=30,
        effective_from_ns=30, known_ns=30, available_ns=30, received_ns=30, value="7",
    )
    stale = _select(_view(key, old, newer), key)
    assert stale.status == "STALE"
    assert stale.selected == newer
    assert stale.value is None


@pytest.mark.parametrize("actor", ["client", "exchange_native"])
def test_future_effective_start_and_activation_do_not_hide_current_observation(actor):
    key = _key()
    old = _row(key)
    newer = _row(
        key, observation_id="future-active", revision_id="future-active-r0",
        economic_ns=45, effective_from_ns=70, activation_ns=90,
        known_ns=45, available_ns=45, received_ns=45,
    )
    view = _view(key, old, newer)
    assert _select(view, key, effective=69, actor=actor).selected == old
    assert _select(view, key, effective=70, actor=actor).selected == old
    assert _select(view, key, effective=89, actor=actor).selected == old
    assert _select(view, key, effective=90, actor=actor).selected == newer
    _assert_unavailable(_select(_view(key, newer), key, effective=89, actor=actor))


@pytest.mark.parametrize("actor", ["client", "exchange_native"])
def test_fit_cutoff_does_not_substitute_for_fit_readiness(actor):
    key = _key("ratio")
    row = _row(key, fit_cutoff_ns=25, fit_ready_ns=80)
    view = _view(key, row)
    _assert_unavailable(_select(view, key, effective=50, knowledge=79, actor=actor))
    assert _select(view, key, effective=50, knowledge=80, actor=actor).selected == row
    assert _select(view, key, effective=80, actor=actor).selected == row


def test_future_effective_queries_are_rejected_even_for_unauthorized_keys():
    key = _key()
    view = _view(key, _row(key))
    for query in (key, replace(key, source_id="undeclared")):
        with pytest.raises(ContractError, match="FUTURE_EFFECTIVE_QUERY"):
            _select(view, query, effective=51, knowledge=50)


@pytest.mark.parametrize("status", ["VALID", "MISSING", "STALE", "NOT_AUTHORIZED"])
def test_future_append_value_and_full_source_hash_do_not_change_past_selection_identity(status):
    key = _key(
        max_staleness_ns=5 if status == "STALE" else 1000,
        clock_role="financial_assessment" if status == "NOT_AUTHORIZED" else "strategy_information",
    )
    original = _row(key, received_ns=80 if status == "MISSING" else 40)
    future = _row(
        key, observation_id="future-observation", revision_id="future-r0",
        economic_ns=150, effective_from_ns=150, known_ns=160,
        available_ns=170, received_ns=180, value="0.002",
    )
    correction = replace(
        original, revision=1, revision_id="future-correction", supersedes=original.revision_id,
        known_ns=160, available_ns=170, received_ns=180, value=Decimal("-0.003"),
    )
    baseline = _view(key, original, source_binding="a" * 64)
    variants = (
        _view(key, original, future, source_binding="a" * 64),
        _view(key, original, future, correction, source_binding="a" * 64),
        _view(key, original, replace(future, value=Decimal("-999")), correction,
              source_binding="b" * 64),
        _view(key, original, source_binding="c" * 64),
    )
    reference = _select(baseline, key)
    assert reference.status == status
    for view in variants:
        assert view.fingerprint != baseline.fingerprint
        result = _select(view, key)
        assert result == reference
        assert result.to_dict() == reference.to_dict()
        assert result.fingerprint == reference.fingerprint
        assert "future-observation" not in repr(result.to_dict())
        assert "future-correction" not in repr(result.to_dict())
        bound = view.bind_client(received_at_ns=50, decision_id=7, event_id=8).information(key)
        reference_bound = baseline.bind_client(received_at_ns=50, decision_id=7, event_id=8).information(key)
        assert bound.fingerprint == reference_bound.fingerprint


def test_visible_value_and_provenance_changes_do_change_selection_identity():
    key = _key()
    row = _row(key)
    reference = _select(_view(key, row), key)
    for changed in (replace(row, value=Decimal("0.009")), replace(row, observation="modeled")):
        assert _select(_view(key, changed), key).fingerprint != reference.fingerprint
    assert _select(_view(key, row), key, actor="exchange_native").fingerprint != reference.fingerprint
    assert _select(_view(key, row), key, knowledge=51).fingerprint != reference.fingerprint


def test_bound_client_frontier_and_decision_event_identity_are_fixed_per_query():
    key = _key()
    old = _row(key)
    newer = _row(
        key, observation_id="later", revision_id="later-r0", economic_ns=60,
        effective_from_ns=60, known_ns=60, available_ns=70, received_ns=80,
    )
    view = _view(key, old, newer)
    bound = view.bind_client(received_at_ns=50, decision_id=7, event_id=8)
    assert type(bound) is BoundInformationViewV1
    result = bound.information(key)
    assert type(result) is InformationSelectionV1
    assert result.selected == old
    assert result.actor == "client"
    assert result.effective_at_ns == result.knowledge_at_ns == 50
    assert result.frontier_authority == "BOUND_CLIENT_CLOCK"
    assert (result.decision_id, result.event_id) == (7, 8)
    assert result.fingerprint != _select(view, key).fingerprint
    assert view.bind_client(received_at_ns=80, decision_id=9, event_id=10).information(key).selected == newer
    assert bound.information(key) == result
    for field in ("decision_id", "event_id"):
        arguments = dict(received_at_ns=50, decision_id=7, event_id=8)
        arguments[field] = 99
        other = view.bind_client(**arguments).information(key)
        assert other.fingerprint != result.fingerprint
    for overrides in (
        {"actor": "exchange_native"}, {"effective_at_ns": 100},
        {"knowledge_at_ns": 100}, {"received_at_ns": 100},
    ):
        with pytest.raises(TypeError):
            bound.information(key, **overrides)


def test_mutable_constructor_inputs_and_serialized_outputs_are_detached():
    actors = ["exchange_native", "client"]
    key = _key(actors=actors)
    row = _row(key)
    keys, rows = [key], [row]
    view = InformationViewV1(keys, rows, "owned-snapshot")
    before = view.fingerprint
    selected_before = _select(view, key).fingerprint
    actors.clear()
    keys.clear()
    rows.clear()
    assert key.actors == ("client", "exchange_native")
    assert view.keys == (key,) and view.revisions == (row,)
    document = view.to_dict()
    document["keys"][0]["actors"].clear()
    document["revisions"][0]["value"] = "999"
    document["revisions"].clear()
    selection_document = _select(view, key).to_dict()
    selection_document["selected"]["key"]["unit"] = "forged-unit"
    assert view.fingerprint == before
    assert _select(view, key).fingerprint == selected_before


@pytest.mark.parametrize("clone", [copy, deepcopy, pytest.param(
    lambda value: pickle.loads(pickle.dumps(value)), id="pickle-roundtrip",
)])
def test_copy_deepcopy_pickle_keep_all_public_objects_immutable(clone):
    key = _key()
    row = _row(key, value="-0.00000000")
    view = _view(key, row)
    selection = _select(view, key)
    bound = view.bind_client(received_at_ns=50, decision_id=0, event_id=2**64 - 1)
    for original, field, replacement in (
        (key, "source_id", "forged"), (row, "value", Decimal(999)),
        (view, "source_binding", "forged"), (selection, "status", "MISSING"),
        (bound, "received_at_ns", 999),
    ):
        snapshot = clone(original)
        assert snapshot == original
        with pytest.raises(FrozenInstanceError):
            setattr(snapshot, field, replacement)
        with pytest.raises(FrozenInstanceError):
            delattr(snapshot, field)
        if isinstance(snapshot, BoundInformationViewV1):
            assert snapshot.information(key).fingerprint == bound.information(key).fingerprint
        else:
            assert snapshot.fingerprint == original.fingerprint
    copied_view = clone(view)
    assert copied_view.revisions[0].value.as_tuple() == Decimal("-0.00000000").as_tuple()
    with pytest.raises(TypeError):
        copied_view.revisions[0] = row
    with pytest.raises(FrozenInstanceError):
        copied_view.revisions[0].value = Decimal(1)


@pytest.mark.parametrize("changes,code", [
    ({"kind": "fee"}, "UNSUPPORTED_INFORMATION_KIND"),
    ({"role": "settlement"}, "INVALID_INFORMATION_ROLE"),
    ({"clock_role": "valuation"}, "INVALID_CLOCK_ROLE"),
    ({"max_staleness_ns": -1}, "INVALID_BOUND"),
    ({"max_staleness_ns": True}, "INVALID_BOUND"),
    ({"max_staleness_ns": 1.0}, "INVALID_BOUND"),
    ({"max_staleness_ns": 2**63}, "INVALID_BOUND"),
    ({"actors": ()}, "INVALID_INFORMATION_ACTOR"),
    ({"actors": ("client", "client")}, "INVALID_INFORMATION_ACTOR"),
    ({"actors": ("strategy",)}, "INVALID_INFORMATION_ACTOR"),
    ({"actors": ("client", "exchange_native", "client")}, "INVALID_BOUND"),
    ({"actors": "client"}, "INVALID_BOUND"),
    ({"allow_negative_borrow_rate": True}, "INVALID_RATE_POLICY"),
    ({"allow_negative_borrow_rate": 1}, "INVALID_RATE_POLICY"),
])
def test_invalid_key_declarations_are_not_normalized(changes, code):
    with pytest.raises(ContractError, match=code):
        replace(_key(), **changes)


@pytest.mark.parametrize("field", [
    "instrument_id", "component", "role", "unit", "source_id", "basis_ref",
])
@pytest.mark.parametrize("value", ["", " bad", "bad ", "bad\nname", "x" * 513])
def test_key_identifiers_are_explicit_nonempty_and_bounded(field, value):
    with pytest.raises(ContractError, match="INVALID_IDENTITY"):
        replace(_key(), **{field: value})


@pytest.mark.parametrize("field", [
    "economic_ns", "effective_from_ns", "effective_to_ns", "known_ns", "available_ns",
    "received_ns", "fit_cutoff_ns", "fit_ready_ns", "activation_ns",
])
@pytest.mark.parametrize("value", [True, 50.0, "50"])
def test_revision_clocks_require_explicit_integer_nanoseconds(field, value):
    with pytest.raises(ContractError, match="INVALID_TIMESTAMP"):
        _row(_key(), **{field: value})


@pytest.mark.parametrize("field", ["economic_ns", "known_ns", "received_ns", "activation_ns"])
@pytest.mark.parametrize("value", [-(2**63), 2**63])
def test_revision_clock_overflow_is_rejected(field, value):
    with pytest.raises(ContractError, match="TIMESTAMP_OVERFLOW"):
        _row(_key(), **{field: value})


@pytest.mark.parametrize("changes", [
    {"economic_ns": 21}, {"known_ns": 31}, {"available_ns": 41},
    {"effective_to_ns": 10}, {"effective_to_ns": 9},
    {"fit_cutoff_ns": 50}, {"fit_ready_ns": 60},
    {"fit_cutoff_ns": 61, "fit_ready_ns": 60},
])
def test_invalid_revision_clock_relationships_are_rejected(changes):
    with pytest.raises(ContractError, match="INVALID_INFORMATION_CLOCK"):
        _row(_key(), **changes)


@pytest.mark.parametrize("revision", [-1, True, 1.0, 4096])
def test_revision_number_is_a_bounded_exact_integer(revision):
    with pytest.raises(ContractError, match="INVALID_BOUND"):
        _row(_key(), revision=revision)


def test_revision_number_upper_bound_is_admitted_before_chain_validation():
    assert _row(_key(), revision=4095).revision == 4095


@pytest.mark.parametrize("field", ["observation_id", "revision_id", "supersedes"])
def test_revision_identifiers_are_validated(field):
    with pytest.raises(ContractError, match="INVALID_IDENTITY"):
        _row(_key(), **{field: ""})


def test_revision_rejects_mapping_key_and_unknown_observation_fidelity():
    with pytest.raises(ContractError, match="INVALID_SCHEMA"):
        _row(_key().to_dict())
    with pytest.raises(ContractError, match="INVALID_OBSERVATION"):
        _row(_key(), observation="authenticated")


@pytest.mark.parametrize("changes", [
    {"revision": 2}, {"supersedes": None}, {"supersedes": "unrelated-r0"},
    {"observation_id": "another-observation"}, {"economic_ns": 11},
    {"effective_from_ns": 11}, {"effective_to_ns": 999}, {"known_ns": 19},
])
def test_correction_chain_requires_contiguous_lineage_and_same_economic_interval(changes):
    key = _key()
    original = _row(key)
    correction = replace(
        original, revision=1, revision_id="revision-a1", supersedes=original.revision_id,
        known_ns=70, available_ns=80, received_ns=90,
    )
    with pytest.raises(ContractError, match="INVALID_REVISION_CHAIN"):
        _view(key, original, replace(correction, **changes))


@pytest.mark.parametrize("changes", [
    {"revision": 1}, {"supersedes": "orphan-parent"},
])
def test_orphan_initial_revision_is_rejected(changes):
    key = _key()
    with pytest.raises(ContractError, match="INVALID_REVISION_CHAIN"):
        _view(key, _row(key, **changes))


def test_duplicate_chain_revision_numbers_cannot_be_resolved_by_file_order():
    key = _key()
    first = _row(key)
    duplicate = replace(first, revision_id="different-id-same-revision")
    with pytest.raises(ContractError, match="INVALID_REVISION_CHAIN"):
        _view(key, duplicate, first)


@pytest.mark.parametrize("future", [False, True])
def test_same_timestamp_competing_observations_fail_admission_even_if_hidden(future):
    key = _key()
    first = _row(key)
    competing = replace(
        first, observation_id="competing", revision_id="competing-r0",
        known_ns=100 if future else 20, available_ns=110 if future else 30,
        received_ns=120 if future else 40,
    )
    for rows in ((first, competing), (competing, first)):
        with pytest.raises(ContractError, match="AMBIGUOUS_OBSERVATION"):
            _view(key, *rows)


def test_revision_ids_are_unique_across_all_keys_not_just_per_observation():
    estimate, final = _key(), _key(role="final")
    with pytest.raises(ContractError, match="DUPLICATE_IDENTITY"):
        InformationViewV1((estimate, final), (_row(estimate), _row(final)), "source")


@pytest.mark.parametrize("keys,code", [
    ((), "INVALID_INFORMATION_KEYS"),
    ((None,), "INVALID_INFORMATION_KEYS"),
    (({},), "INVALID_INFORMATION_KEYS"),
    ("not-an-array", "INVALID_BOUND"),
])
def test_view_key_schema_is_exact_and_nonempty(keys, code):
    with pytest.raises(ContractError, match=code):
        InformationViewV1(keys, (), "source")


def test_view_rejects_duplicate_keys_mappings_and_undeclared_row_keys():
    key = _key()
    with pytest.raises(ContractError, match="INVALID_INFORMATION_KEYS"):
        InformationViewV1((key, key), (), "source")
    with pytest.raises(ContractError, match="INVALID_INFORMATION_REVISION"):
        InformationViewV1((key,), (_row(key).to_dict(),), "source")
    with pytest.raises(ContractError, match="INVALID_INFORMATION_REVISION"):
        _view(key, _row(replace(key, source_id="other-source")))
    with pytest.raises(ContractError, match="INVALID_BOUND"):
        InformationViewV1((key,), iter(()), "source")
    with pytest.raises(ContractError, match="INVALID_IDENTITY"):
        _view(key, source_binding="")


def test_key_and_row_count_bounds_are_enforced_before_row_admission():
    keys = tuple(_key(source_id=f"source-{index}") for index in range(128))
    assert len(InformationViewV1(keys, (), "source").keys) == 128
    with pytest.raises(ContractError, match="INVALID_BOUND"):
        InformationViewV1((*keys, _key(source_id="source-128")), (), "source")
    row = _row(keys[0])
    with pytest.raises(ContractError, match="INVALID_BOUND"):
        InformationViewV1((keys[0],), (row,) * 4097, "source")


def test_canonical_byte_bound_is_independent_of_key_and_row_count_bounds():
    key = _key(
        instrument_id="i" * 512, component="c" * 512, unit="u" * 512,
        source_id="s" * 512, basis_ref="b" * 512,
    )
    rows = tuple(
        _row(
            key, observation_id=f"observation-{index}", revision_id=f"revision-{index}",
            economic_ns=index, effective_from_ns=0, effective_to_ns=10000,
            known_ns=index, available_ns=index, received_ns=index,
        )
        for index in range(512)
    )
    with pytest.raises(ContractError, match="BYTE_LIMIT"):
        _view(key, *rows)


@pytest.mark.parametrize("actor", ["strategy", "exchange", None])
def test_unknown_query_actor_is_not_coerced(actor):
    key = _key()
    with pytest.raises(ContractError, match="INVALID_SCHEMA"):
        _select(_view(key, _row(key)), key, actor=actor)


@pytest.mark.parametrize("field", ["effective_at_ns", "knowledge_at_ns"])
@pytest.mark.parametrize("value", [True, 50.0, "50", None])
def test_query_clock_schema_is_strict(field, value):
    key = _key()
    arguments = dict(actor="client", effective_at_ns=50, knowledge_at_ns=50)
    arguments[field] = value
    with pytest.raises(ContractError, match="INVALID_TIMESTAMP"):
        _view(key, _row(key)).as_of(key, **arguments)


@pytest.mark.parametrize("changes,code", [
    ({"status": "UNKNOWN"}, "INVALID_STATUS"),
    ({"reason": ""}, "INVALID_IDENTITY"),
    ({"actor": "strategy"}, "INVALID_SCHEMA"),
    ({"key": {}}, "INVALID_SCHEMA"),
    ({"frontier_authority": "NATIVE_CERTIFIED"}, "INVALID_SCOPE"),
    ({"effective_at_ns": 51}, "FUTURE_EFFECTIVE_QUERY"),
    ({"selected": None}, "INVALID_INFORMATION_SELECTION"),
    ({"status": "MISSING"}, "INVALID_INFORMATION_SELECTION"),
    ({"status": "NOT_AUTHORIZED"}, "INVALID_INFORMATION_SELECTION"),
    ({"status": "STALE"}, "INVALID_INFORMATION_SELECTION"),
])
def test_selection_schema_cannot_claim_inconsistent_visible_results(changes, code):
    key = _key()
    selection = _select(_view(key, _row(key)), key)
    with pytest.raises(ContractError, match=code):
        replace(selection, **changes)


def test_selection_rejects_hidden_mismatched_or_stale_row_claimed_valid():
    key = _key()
    row = _row(key)
    selection = _select(_view(key, row), key)
    for invalid in (
        replace(row, known_ns=100, available_ns=100, received_ns=100),
        replace(row, key=replace(key, unit="different-unit")),
    ):
        with pytest.raises(ContractError, match="INVALID_INFORMATION_SELECTION"):
            replace(selection, selected=invalid)
    stale_key = replace(key, max_staleness_ns=0)
    stale = _select(_view(stale_key, replace(row, key=stale_key)), stale_key)
    assert stale.status == "STALE"
    with pytest.raises(ContractError, match="INVALID_INFORMATION_SELECTION"):
        replace(stale, status="VALID")


@pytest.mark.parametrize("field", ["decision_id", "event_id"])
@pytest.mark.parametrize("value", [-1, True, 1.0, 2**64])
def test_bound_and_selection_identity_numbers_are_exact_unsigned_64_bit(field, value):
    key = _key()
    view = _view(key, _row(key))
    arguments = dict(received_at_ns=50, decision_id=0, event_id=0)
    arguments[field] = value
    with pytest.raises(ContractError, match="INVALID_BOUND"):
        view.bind_client(**arguments)
    with pytest.raises(ContractError, match="INVALID_BOUND"):
        replace(_select(view, key), **{field: value})


def test_bound_query_schema_and_extreme_valid_identity_values():
    key = _key()
    view = _view(key, _row(key))
    with pytest.raises(ContractError, match="INVALID_TIMESTAMP"):
        view.bind_client(received_at_ns=True, decision_id=0, event_id=0)
    bound = view.bind_client(received_at_ns=50, decision_id=0, event_id=2**64 - 1)
    with pytest.raises(ContractError, match="INVALID_SCHEMA"):
        bound.information(key.to_dict())
    result = bound.information(key)
    assert (result.decision_id, result.event_id) == (0, 2**64 - 1)
    _assert_unavailable(bound.information(replace(key, source_id="undeclared")), "NOT_AUTHORIZED")


def test_negative_epoch_nanoseconds_are_not_confused_with_invalid_bounds():
    key = _key(max_staleness_ns=0)
    row = _row(
        key, economic_ns=-100, effective_from_ns=-100, effective_to_ns=-50,
        known_ns=-100, available_ns=-100, received_ns=-100,
    )
    assert _select(_view(key, row), key, effective=-100).selected == row
