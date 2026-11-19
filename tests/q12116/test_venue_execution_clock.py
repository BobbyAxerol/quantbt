"""Pure venue clock admission witnesses; no account or exchange execution."""

from dataclasses import replace

import pandas as pd
import pytest

from quantbt.adapters.binance_usdm_execution import BinanceUsdMExecutionAdapter
from quantbt.adapters.okx_swap_execution import OKXSwapExecutionAdapter
from quantbt.adapters.venue_execution import VenueOrderSpecV1
from tests.q12116.venue_profile_fixtures import (
    context,
    execution_config,
    execution_index,
)


OPENING = pd.Timestamp("2026-11-19T00:00:00Z")
CLOSING_LABEL = pd.Timestamp("2026-11-19T01:00:00Z")
BINDING_KEY = "venue_modeled_execution_binding_v2"


@pytest.fixture(params=("binance_usdm", "okx_swap"))
def venue(request):
    return request.param


def _mapped(venue="binance_usdm", *, decision="2026-11-19T00:00:00Z", expiry=None):
    decision_ns = pd.Timestamp(decision).value
    ctx = context(venue, decision_ns=decision_ns, known_at_ns=decision_ns)
    order = VenueOrderSpecV1(
        1, "limit", 10, limit_ticks=1000,
        tif="gtc" if expiry is None else "gtd",
        expires_at_ns=None if expiry is None else pd.Timestamp(expiry).value,
    )
    adapter = (
        BinanceUsdMExecutionAdapter if venue == "binance_usdm"
        else OKXSwapExecutionAdapter
    )
    return adapter(ctx).translate(order)


def test_execution_index_is_mandatory(venue):
    mapped = _mapped(venue)
    with pytest.raises(TypeError, match="execution_index"):
        mapped.to_order_command(
            CLOSING_LABEL, execution_config=execution_config(mapped.context),
            allow_modeled_execution=True,
        )


@pytest.mark.parametrize("decision", (
    "2026-11-19T00:30:00Z",
    "2026-11-19T00:00:00.001Z",
    "2026-11-19T00:00:00.000000001Z",
))
def test_decision_after_actual_opening_cannot_use_later_close_label(venue, decision):
    mapped = _mapped(venue, decision=decision)
    with pytest.raises(ValueError, match="actual opening"):
        mapped.to_order_command(
            CLOSING_LABEL, execution_config=execution_config(mapped.context),
            execution_index=execution_index(), allow_modeled_execution=True,
        )


def test_decision_at_actual_opening_preserves_close_label_and_v2_binding(venue):
    mapped = _mapped(venue)
    config = execution_config(mapped.context)
    command = mapped.to_order_command(
        CLOSING_LABEL, execution_config=config, execution_index=execution_index(),
        allow_modeled_execution=True,
    )
    assert command.timestamp == pd.Timestamp("2026-11-19T01:00:00Z")
    binding = command.metadata[BINDING_KEY]
    assert binding["schema"] == "quantbt.venue-modeled-execution-binding.v2"
    assert binding["command_timestamp_semantics"] == "effective_bar_close_label"
    assert binding["effective_opening_ns"] == OPENING.value
    assert binding["closing_label_ns"] == CLOSING_LABEL.value
    assert binding["bar_index"] == 1
    assert binding["execution_policy_fingerprint"] == config.execution_contract.fingerprint
    assert len(binding["calendar_fingerprint"]) == 64
    assert set(binding["calendar_fingerprint"]) <= set("0123456789abcdef")
    assert "venue_modeled_execution_binding_v1" not in command.metadata
    assert command.metadata["venue_execution_mapping_v1"]["decision_ns"] == OPENING.value
    assert command.metadata["venue_execution_mapping_v1"]["venue_execution_equivalence"] is False


def test_actual_opening_comes_from_matched_profile_row_not_previous_label(venue):
    mapped = _mapped(venue, decision="2026-11-19T00:15:00Z")
    config = execution_config(mapped.context)
    config = replace(config, execution_contract=replace(
        config.execution_contract,
        opening_ns=(
            pd.Timestamp("2026-11-18T23:00:00Z").value,
            pd.Timestamp("2026-11-19T00:15:00Z").value,
            pd.Timestamp("2026-11-19T01:00:00Z").value,
        ),
    ))
    command = mapped.to_order_command(
        CLOSING_LABEL, execution_config=config, execution_index=execution_index(),
        allow_modeled_execution=True,
    )
    assert command.timestamp == CLOSING_LABEL
    assert command.metadata[BINDING_KEY]["effective_opening_ns"] == (
        pd.Timestamp("2026-11-19T00:15:00Z").value
    )
    assert command.metadata[BINDING_KEY]["bar_index"] == 1


def test_initial_snapshot_row_cannot_execute_even_with_an_early_decision(venue):
    mapped = _mapped(venue, decision="2026-11-18T22:00:00Z")
    with pytest.raises(ValueError, match="snapshot"):
        mapped.to_order_command(
            pd.Timestamp("2026-11-19T00:00:00Z"),
            execution_config=execution_config(mapped.context),
            execution_index=execution_index(), allow_modeled_execution=True,
        )


@pytest.mark.parametrize("label", (
    "2026-11-19T00:30:00Z",
    "2026-11-19T03:00:00Z",
))
def test_missing_label_is_not_shifted_to_another_row(venue, label):
    mapped = _mapped(venue)
    with pytest.raises(ValueError, match="calendar"):
        mapped.to_order_command(
            pd.Timestamp(label), execution_config=execution_config(mapped.context),
            execution_index=execution_index(), allow_modeled_execution=True,
        )


@pytest.mark.parametrize("calendar", (
    pytest.param(None, id="missing-calendar"),
    pytest.param(pd.DatetimeIndex([
        "2026-11-19T00:00:00", "2026-11-19T01:00:00", "2026-11-19T02:00:00",
    ]), id="naive"),
    pytest.param(pd.DatetimeIndex([
        "2026-11-19T00:00:00Z", "2026-11-19T01:00:00Z", "2026-11-19T01:00:00Z",
    ]), id="duplicate"),
    pytest.param(pd.DatetimeIndex([
        "2026-11-19T00:00:00Z", "2026-11-19T02:00:00Z", "2026-11-19T01:00:00Z",
    ]), id="unordered"),
    pytest.param(pd.DatetimeIndex([
        "2026-11-19T00:00:00Z", pd.NaT, "2026-11-19T02:00:00Z",
    ]), id="nat"),
    pytest.param(pd.DatetimeIndex([
        "2026-11-19T00:00:00Z", "2026-11-19T01:00:00Z",
    ]), id="fewer-labels-than-openings"),
    pytest.param(pd.DatetimeIndex([
        "2026-11-19T00:00:00Z", "2026-11-19T01:00:00Z",
        "2026-11-19T02:00:00Z", "2026-11-19T03:00:00Z",
    ]), id="more-labels-than-openings"),
))
def test_invalid_calendar_is_rejected_without_repair(venue, calendar):
    mapped = _mapped(venue)
    with pytest.raises(ValueError, match="calendar"):
        mapped.to_order_command(
            CLOSING_LABEL, execution_config=execution_config(mapped.context),
            execution_index=calendar, allow_modeled_execution=True,
        )


@pytest.mark.parametrize("opening", (
    "2026-11-18T23:59:59Z",
    "2026-11-19T01:00:00Z",
))
def test_calendar_rejects_overlapping_or_nonpositive_profile_interval(venue, opening):
    mapped = _mapped(venue)
    config = execution_config(mapped.context)
    config = replace(config, execution_contract=replace(
        config.execution_contract,
        opening_ns=(
            pd.Timestamp("2026-11-18T23:00:00Z").value,
            pd.Timestamp(opening).value,
            pd.Timestamp("2026-11-19T01:00:00Z").value,
        ),
    ))
    with pytest.raises(ValueError, match="opening"):
        mapped.to_order_command(
            CLOSING_LABEL, execution_config=config, execution_index=execution_index(),
            allow_modeled_execution=True,
        )


def test_microsecond_calendar_keeps_nanosecond_clock_meaning_and_identity(venue):
    mapped = _mapped(venue)
    config = execution_config(mapped.context)
    calendar = execution_index().as_unit("us")
    assert calendar.unit == "us"
    command = mapped.to_order_command(
        CLOSING_LABEL, execution_config=config, execution_index=calendar,
        allow_modeled_execution=True,
    )
    reference = mapped.to_order_command(
        CLOSING_LABEL, execution_config=config, execution_index=execution_index(),
        allow_modeled_execution=True,
    )
    assert command.timestamp == pd.Timestamp("2026-11-19T01:00:00Z")
    assert command.metadata[BINDING_KEY]["effective_opening_ns"] == OPENING.value
    assert command.metadata[BINDING_KEY]["closing_label_ns"] == CLOSING_LABEL.value
    assert command.metadata[BINDING_KEY] == reference.metadata[BINDING_KEY]


def test_gtd_expiry_at_closing_boundary_is_not_expired_at_opening():
    mapped = _mapped(decision="2026-11-18T23:59:00Z", expiry="2026-11-19T01:00:00Z")
    command = mapped.to_order_command(
        CLOSING_LABEL, execution_config=execution_config(mapped.context),
        execution_index=execution_index(), allow_modeled_execution=True,
    )
    assert command.timestamp == pd.Timestamp("2026-11-19T01:00:00Z")
    assert command.expires_at == pd.Timestamp("2026-11-19T01:00:00Z")
    assert command.metadata[BINDING_KEY]["effective_opening_ns"] == OPENING.value
    assert command.metadata[BINDING_KEY]["closing_label_ns"] == CLOSING_LABEL.value


@pytest.mark.parametrize("expiry", (
    "2026-11-18T23:00:00Z",
    "2026-11-19T00:00:00Z",
))
def test_gtd_valid_at_decision_can_be_expired_by_actual_opening(expiry):
    mapped = _mapped(decision="2026-11-18T22:00:00Z", expiry=expiry)
    with pytest.raises(ValueError, match="expired at.*actual opening"):
        mapped.to_order_command(
            CLOSING_LABEL, execution_config=execution_config(mapped.context),
            execution_index=execution_index(), allow_modeled_execution=True,
        )


def test_gtd_expiry_off_explicit_opening_or_closing_boundary_is_rejected():
    mapped = _mapped(decision="2026-11-18T23:59:00Z", expiry="2026-11-19T00:30:00Z")
    with pytest.raises(ValueError, match="explicit opening or closing boundary"):
        mapped.to_order_command(
            CLOSING_LABEL, execution_config=execution_config(mapped.context),
            execution_index=execution_index(), allow_modeled_execution=True,
        )


@pytest.mark.parametrize(("expiry", "admitted"), (
    ("2026-11-19T00:09:59Z", False),
    ("2026-11-19T00:10:00Z", False),
    ("2026-11-19T00:10:01Z", True),
))
def test_binance_gtd_lead_is_rechecked_at_actual_opening(expiry, admitted):
    mapped = _mapped(decision="2026-11-18T22:00:00Z", expiry=expiry)
    calendar = pd.DatetimeIndex([
        "2026-11-19T00:00:00Z", expiry, "2026-11-19T02:00:00Z",
    ])
    config = execution_config(mapped.context)
    if not admitted:
        with pytest.raises(ValueError, match="600 seconds.*actual opening"):
            mapped.to_order_command(
                pd.Timestamp(expiry), execution_config=config, execution_index=calendar,
                allow_modeled_execution=True,
            )
    else:
        command = mapped.to_order_command(
            pd.Timestamp(expiry), execution_config=config, execution_index=calendar,
            allow_modeled_execution=True,
        )
        assert command.timestamp == pd.Timestamp("2026-11-19T00:10:01Z")
        assert command.expires_at == pd.Timestamp("2026-11-19T00:10:01Z")
        assert command.metadata[BINDING_KEY]["effective_opening_ns"] == OPENING.value


@pytest.mark.parametrize(("future_close", "future_opening", "policy_changed"), (
    ("2026-11-19T03:00:00Z", "2026-11-19T01:00:00Z", False),
    ("2026-11-19T02:00:00Z", "2026-11-19T01:30:00Z", True),
))
def test_future_calendar_changes_full_identity_not_earlier_opening(
    venue, future_close, future_opening, policy_changed,
):
    mapped = _mapped(venue)
    config = execution_config(mapped.context)
    original = mapped.to_order_command(
        CLOSING_LABEL, execution_config=config, execution_index=execution_index(),
        allow_modeled_execution=True,
    )
    future_calendar = pd.DatetimeIndex([
        "2026-11-19T00:00:00Z", "2026-11-19T01:00:00Z", future_close,
    ])
    future_config = replace(config, execution_contract=replace(
        config.execution_contract,
        opening_ns=(
            pd.Timestamp("2026-11-18T23:00:00Z").value,
            pd.Timestamp("2026-11-19T00:00:00Z").value,
            pd.Timestamp(future_opening).value,
        ),
    ))
    changed = mapped.to_order_command(
        CLOSING_LABEL, execution_config=future_config, execution_index=future_calendar,
        allow_modeled_execution=True,
    )
    before = original.metadata[BINDING_KEY]
    after = changed.metadata[BINDING_KEY]
    assert before["calendar_fingerprint"] != after["calendar_fingerprint"]
    assert (before["execution_policy_fingerprint"] != after["execution_policy_fingerprint"]) is policy_changed
    assert before["effective_opening_ns"] == after["effective_opening_ns"] == OPENING.value
    assert before["closing_label_ns"] == after["closing_label_ns"] == CLOSING_LABEL.value
    assert before["bar_index"] == after["bar_index"] == 1
    assert original.timestamp == changed.timestamp == CLOSING_LABEL
    assert original.metadata["venue_execution_mapping_v1"] == changed.metadata["venue_execution_mapping_v1"]
