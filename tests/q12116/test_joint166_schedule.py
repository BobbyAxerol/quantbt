"""Synthetic schedule-source witnesses, not accounts or retained data reads."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
import hashlib
import json

import pandas as pd
import pytest

from quantbt.core.financial_wfo import FinancialWfoPeriodV1, FinancialWfoPolicyV1
from tools.q121_runtime.joint166_schedule import (
    ARCHIVE_STATUS, HOUR_NS, MAXIMUM_BYTES, RETAINED_SHA256, RIGHTS, SELECTION, SOURCE_RIGHTS,
    bind_schedules,
)

DAY = 24 * HOUR_NS
START, STOP = 1640995200000000000, 1704067200000000000
JAN3, JAN10 = START + 2 * DAY, START + 9 * DAY
SOURCE_ROOT = ".maturin/q121-16-3/attempt-001/"
STUDIES = {"CARRY": "public-study-carry-mode4-v3", "TA": "public-study-ta-mode4-v2"}


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _digest(value):
    return hashlib.sha256(value if type(value) is bytes else str(value).encode()).hexdigest()


def _fixture():
    document = dict(schema="quantbt.q121166.native_schedule.v1", status="RETAINED_PROJECTION_EXTRACTED",
        rights=SOURCE_RIGHTS, selection=SELECTION, outcomes_exposed=False,
        archive_payloads_decoded=0, optimizer_runs=0, schedule_rows=48,
        full_archive_task_crosscheck=ARCHIVE_STATUS, source_witnesses={}, schedules={})
    for label, study in STUDIES.items():
        rows = []
        document["source_witnesses"][SOURCE_ROOT + study + "/decision-report.json"] = _digest(label + ":report")
        for index in range(24):
            cutoff = pd.Timestamp("2022-01-01", tz="UTC") + pd.DateOffset(months=index)
            end, first = cutoff + pd.DateOffset(months=1), cutoff + pd.Timedelta(hours=1)
            params = (dict(funding_lookback=3 + 3 * (index % 20), entry_bps=0.30000000000000004)
                      if label == "CARRY" else
                      dict(channel_bars=24 + 12 * (index % 19), stop_atr_mult=1. + .25 * (index % 13)))
            identity = lambda role: _digest(f"{label}:{index}:{role}")
            rows.append(dict(fold_id=str(index), task_id=identity("task"), revision_id=identity("revision"),
                candidate_id=identity("candidate"), evaluation_id=identity("evaluation"),
                params=params, params_identity=_digest(_json(params)), origin=cutoff.isoformat(),
                is_start=(cutoff - pd.Timedelta(days=730) + pd.Timedelta(hours=1)).isoformat(),
                is_end=cutoff.isoformat(), forward_start=first.isoformat(), forward_end=end.isoformat(),
                decision_clock=dict(clock_mode="historical_replay", cutoff=cutoff.isoformat(),
                    sealed=(cutoff + pd.Timedelta(minutes=5, nanoseconds=123456789)).isoformat(),
                    first_forward_action=first.isoformat())))
            document["source_witnesses"][SOURCE_ROOT + study + f"/origin-{index:02d}.json"] = identity("origin")
        document["schedules"][label] = rows
    return document


def _bind(document, opening=START, closing=STOP):
    raw = _json(document)
    return bind_schedules(raw, expected_sha256=_digest(raw), opening_at_ns=opening, closing_at_ns=closing)


def test_long_projection_uses_consecutive_cutoff_periods_and_existing_wfo_types():
    result = _bind(_fixture())
    assert type(result.period) is FinancialWfoPeriodV1
    assert result.period == FinancialWfoPeriodV1(opening_at_ns=START, closing_at_ns=STOP,
        interval_ns=HOUR_NS, first_action_at_ns=START + HOUR_NS)
    assert len(result.period.daily_grid) == 730
    assert len(result.carry_policies) == len(result.ta_policies) == 24
    assert len(result.rows) == 48
    for policies in (result.carry_policies, result.ta_policies):
        assert all(type(policy) is FinancialWfoPolicyV1 for policy in policies)
        assert policies[0].period.opening_at_ns == START
        assert policies[-1].period.closing_at_ns == STOP
        assert all(left.period.closing_at_ns == right.period.opening_at_ns
                   for left, right in zip(policies, policies[1:]))
        assert all(policy.period.first_action_at_ns == policy.period.opening_at_ns + HOUR_NS
                   for policy in policies)


def test_seven_day_pilot_retains_original_january_anchor_and_nanosecond_seal():
    document = _fixture()
    result = _bind(document, JAN3, JAN10)
    assert len(result.carry_policies) == len(result.ta_policies) == 1
    assert len(result.period.daily_grid) == 7
    for row in result.rows:
        original = document["schedules"][row.label][0]
        assert row.fold_id == 0
        assert row.original_cutoff_ns == START
        assert row.original_first_action_ns == START + HOUR_NS
        assert row.original_sealed_ns == START + 5 * 60 * 10**9 + 123456789
        assert row.original_sealed_ns < JAN3
        assert row.clipped_period.opening_at_ns == JAN3
        assert row.clipped_period.first_action_at_ns == JAN3 + HOUR_NS
        assert row.clipped_period.closing_at_ns == JAN10
        for field in ("task_id", "revision_id", "candidate_id", "evaluation_id", "params_identity"):
            assert getattr(row, field) == original[field]


def test_at_is_an_entry_gate_not_permission_to_clear_old_position_protection():
    result = _bind(_fixture())
    february = pd.Timestamp("2022-02-01", tz="UTC").value
    for label, policies in (("CARRY", result.carry_policies), ("TA", result.ta_policies)):
        assert result.at(label, START) is None
        assert result.at(label, START + HOUR_NS - 1) is None
        assert result.at(label, START + HOUR_NS) is policies[0]
        assert result.at(label, february - 1) is policies[0]
        assert result.at(label, february) is None
        assert result.at(label, february + HOUR_NS - 1) is None
        assert result.at(label, february + HOUR_NS) is policies[1]
        assert result.at(label, STOP) is None
    # The projector produces records only; None has no cancel/reset semantics.
    assert result.carry_policies[0].period.closing_at_ns == february


def test_cross_month_clipping_keeps_coverage_and_first_action_gap():
    opening = pd.Timestamp("2022-01-31", tz="UTC").value
    closing = pd.Timestamp("2022-02-02", tz="UTC").value
    boundary = pd.Timestamp("2022-02-01", tz="UTC").value
    result = _bind(_fixture(), opening, closing)
    assert len(result.ta_policies) == 2
    assert result.ta_policies[0].period.opening_at_ns == opening
    assert result.ta_policies[0].period.closing_at_ns == boundary
    assert result.ta_policies[1].period.opening_at_ns == boundary
    assert result.ta_policies[1].period.closing_at_ns == closing
    assert result.at("TA", boundary) is None


def test_original_tolerated_float_representation_is_not_rounded_or_rehashed():
    document = _fixture()
    params = document["schedules"]["CARRY"][0]["params"]
    expected = document["schedules"]["CARRY"][0]["params_identity"]
    result = _bind(document, JAN3, JAN10)
    actual = result.carry_policies[0].params["entry_bps"]
    assert actual.hex() == params["entry_bps"].hex()
    assert actual == 0.30000000000000004 and actual != .3
    row = next(row for row in result.rows if row.label == "CARRY")
    assert row.params_identity == expected
    assert row.params_json == _json(params).decode()


def test_outputs_are_deep_owned_and_immutable():
    document = _fixture()
    result, other = _bind(document, JAN3, JAN10), _bind(document, JAN3, JAN10)
    original = result.carry_policies[0].params["entry_bps"]
    document["schedules"]["CARRY"][0]["params"]["entry_bps"] = .4
    assert result.carry_policies[0].params["entry_bps"] == original
    assert other.carry_policies[0].params is not result.carry_policies[0].params
    with pytest.raises(TypeError):
        result.carry_policies[0].params["entry_bps"] = .4
    with pytest.raises(FrozenInstanceError):
        result.period = other.period
    with pytest.raises(FrozenInstanceError):
        result.rows[0].original_cutoff_ns = JAN3
    with pytest.raises(TypeError):
        result.provenance.source_witnesses[0] = ("different", "0" * 64)


def test_valid_future_changes_leave_prefix_rows_policies_and_window_identity_unchanged():
    before = _fixture()
    after = deepcopy(before)
    for label, study in STUDIES.items():
        row = after["schedules"][label][23]
        row["params"]["entry_bps" if label == "CARRY" else "stop_atr_mult"] = .4 if label == "CARRY" else 2.
        row["params_identity"] = _digest(_json(row["params"]))
        row["candidate_id"], row["evaluation_id"] = _digest(label + ":newcandidate"), _digest(label + ":newevaluation")
        after["source_witnesses"][SOURCE_ROOT + study + "/origin-23.json"] = _digest(label + ":neworigin")
        after["source_witnesses"][SOURCE_ROOT + study + "/decision-report.json"] = _digest(label + ":newreport")
    one, two = _bind(before, JAN3, JAN10), _bind(after, JAN3, JAN10)
    assert one.rows == two.rows
    assert one.carry_policies == two.carry_policies and one.ta_policies == two.ta_policies
    assert one.window_identity == two.window_identity
    assert one.provenance.source_sha256 != two.provenance.source_sha256
    assert one.provenance.source_witnesses != two.provenance.source_witnesses


def test_selected_row_change_invalidates_window_identity():
    before = _fixture()
    after = deepcopy(before)
    row = after["schedules"]["CARRY"][0]
    row["params"]["entry_bps"] = .4
    row["params_identity"] = _digest(_json(row["params"]))
    assert _bind(before, JAN3, JAN10).window_identity != _bind(after, JAN3, JAN10).window_identity


@pytest.mark.parametrize("changes", (dict(rights="ASOF_DEPLOYMENT"), dict(selection="APPLIED_META"),
    dict(outcomes_exposed=True), dict(optimizer_runs=1), dict(schedule_rows=47),
    dict(archive_payloads_decoded=False), dict(forward_outcomes={})))
def test_rights_selection_outcome_and_exact_header_mismatches_reject(changes):
    document = _fixture()
    document.update(changes)
    with pytest.raises(ValueError):
        _bind(document)


@pytest.mark.parametrize("change", ("missing_row", "reordered", "wrong_end", "late_seal", "early_seal",
    "first_at_cutoff", "wrong_origin", "wrong_is_end", "naive", "subnanosecond", "bad_digest", "param_hash", "outcome_field",
    "duplicate_task", "wrong_fold"))
def test_row_identity_clock_coverage_and_no_outcomes_guards(change):
    document = _fixture()
    rows = document["schedules"]["CARRY"]
    row = rows[0]
    if change == "missing_row":
        rows.pop()
    elif change == "reordered":
        rows[0], rows[1] = rows[1], rows[0]
    elif change == "wrong_end":
        row["forward_end"] = "2022-02-02T00:00:00Z"
    elif change in ("late_seal", "early_seal"):
        row["decision_clock"]["sealed"] = "2022-01-01T02:00:00Z" if change == "late_seal" else "2021-12-31T23:00:00Z"
    elif change == "first_at_cutoff":
        row["decision_clock"]["first_forward_action"] = row["decision_clock"]["cutoff"]
    elif change == "wrong_origin":
        row["origin"] = "2022-01-02T00:00:00Z"
    elif change == "wrong_is_end":
        row["is_end"] = "2021-12-31T00:00:00Z"
    elif change == "naive":
        row["decision_clock"]["sealed"] = "2022-01-01T00:05:00"
    elif change == "subnanosecond":
        row["decision_clock"]["sealed"] = "2022-01-01T00:05:00.1234567891Z"
    elif change == "bad_digest":
        row["candidate_id"] = "not-a-digest"
    elif change == "param_hash":
        row["params_identity"] = "0" * 64
    elif change == "outcome_field":
        row["forward_sharpe"] = 1.
    elif change == "duplicate_task":
        rows[1]["task_id"] = row["task_id"]
    else:
        row["fold_id"] = True
    with pytest.raises(ValueError):
        _bind(document)


@pytest.mark.parametrize("label,changes", (("CARRY", dict(entry_bps=".3")),
    ("CARRY", dict(funding_lookback=True)), ("CARRY", dict(funding_lookback=4)),
    ("TA", dict(channel_bars=True)), ("TA", dict(channel_bars=25)),
    ("TA", dict(stop_atr_mult=1.1)), ("TA", dict(stop_atr_mult=4.25)),
    ("TA", dict(stop_atr_mult="1.5")), ("TA", dict(extra_kernel=1))))
def test_params_use_typed_declared_grids_without_strategy_import(label, changes):
    document = _fixture()
    row = document["schedules"][label][0]
    row["params"].update(changes)
    row["params_identity"] = _digest(_json(row["params"]))
    with pytest.raises(ValueError):
        _bind(document)


@pytest.mark.parametrize("change", ("missing", "extra", "bad_hash"))
def test_source_witness_roster_is_exact_without_reading_external_files(change):
    document = _fixture()
    pins = document["source_witnesses"]
    path = SOURCE_ROOT + STUDIES["CARRY"] + "/origin-00.json"
    if change == "missing":
        del pins[path]
    elif change == "extra":
        pins["../external.json"] = "a" * 64
    else:
        pins[path] = "unknown"
    with pytest.raises(ValueError):
        _bind(document)


@pytest.mark.parametrize("opening,closing", ((START - DAY, STOP), (START, STOP + DAY),
    (START + 1, STOP), (START, STOP - 1), (START, START), (True, STOP)))
def test_requested_horizon_must_be_complete_utc_days_fully_covered(opening, closing):
    with pytest.raises(ValueError):
        _bind(_fixture(), opening, closing)


@pytest.mark.parametrize("raw", (b'{"a":1,"a":2}', b'{"a":NaN}', b"\xff", b" " * (MAXIMUM_BYTES + 1)))
def test_bounded_json_and_duplicate_nonfinite_rejection(raw):
    with pytest.raises(ValueError):
        bind_schedules(raw, expected_sha256=_digest(raw), opening_at_ns=START, closing_at_ns=STOP)


def test_exact_raw_sha_and_immutable_bytes_are_required():
    raw = _json(_fixture())
    for supplied, digest in ((raw, "0" * 64), (raw, "bad"), (bytearray(raw), _digest(raw))):
        with pytest.raises(ValueError):
            bind_schedules(supplied, expected_sha256=digest, opening_at_ns=START, closing_at_ns=STOP)


def test_provenance_keeps_scope_limits_and_exact_retained_pin():
    raw = _json(_fixture())
    result = bind_schedules(raw, expected_sha256=_digest(raw), opening_at_ns=JAN3, closing_at_ns=JAN10)
    assert RETAINED_SHA256 == "bed8f41cead8755f912c14cf81a580603010a187175668bceb68a9b2d0b363d9"
    assert result.provenance.rights == "RETROSPECTIVE_NOT_DEPLOYMENT"
    assert result.provenance.source_rights == SOURCE_RIGHTS
    assert result.provenance.source_rows == 48 and len(result.provenance.source_witnesses) == 50
    assert result.provenance.full_archive_task_crosscheck == ARCHIVE_STATUS
    assert result.provenance.outcomes_exposed is False


@pytest.mark.parametrize("label,at", (("carry", START), ("UNKNOWN", START), ("TA", True), ("TA", 2**63)))
def test_at_rejects_implicit_labels_and_invalid_clocks(label, at):
    result = _bind(_fixture(), JAN3, JAN10)
    with pytest.raises(ValueError):
        result.at(label, at)
