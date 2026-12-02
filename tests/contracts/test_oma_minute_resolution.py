from hashlib import sha256
import json

import pandas as pd
import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.bundle import QualifiedMiniBundle
from quantbt.contracts.data import (DataCapabilityManifestV1, DataCapabilityRequestV1, DataIntervalV1,
                                    DataLayerV1, DataRequirementV1, OpeningStateV1)
from quantbt.contracts.minute_resolution import resolve_minute_data


MINUTE = 60_000_000_000
START = pd.Timestamp("2026-11-01T01:15:00-04:00").value


def row(key, opening, closing, effective_end, *, index=0, price="10", volume="2",
        clock_role="execution_observation", kind="ohlcv", role="trade_price", unit="quote_per_base;volume=base"):
    bar = dict(open=price, high=price, low=price, close=price, volume=volume,
               open_ns=opening, close_ns=closing, label_convention="close", confirm=True)
    return dict(record_id=f"{key}-{index}", instrument_id="ETH", kind=kind, role=role, unit=unit,
        representation="bar" if kind == "ohlcv" else "point", clock_role=clock_role,
        observation="synthetic", event_ns=closing, effective_from_ns=closing, effective_to_ns=effective_end,
        known_ns=closing, available_ns=None if clock_role == "financial_assessment" else closing,
        payload=bar if kind == "ohlcv" else {"value": price})


def bundle(dataset_id, groups, *, requested=None, raw_edit=None, assets=None):
    layers, needs, rows = [], [], []
    for group in groups:
        first, last = group[0], group[-1]
        common = {k: first[k] for k in ("instrument_id", "kind", "role", "unit", "representation", "clock_role")}
        if assets is not None:
            common.update(base_asset_id=assets[0], quote_asset_id=assets[1])
        limit = max(value["effective_to_ns"] - value["event_ns"] - 1 for value in group)
        layers.append(DataLayerV1(**common, intervals=(DataIntervalV1(first["effective_from_ns"], last["effective_to_ns"]),),
            record_count=len(group), max_staleness_ns=limit, observation="synthetic"))
        needs.append(DataRequirementV1(**common, max_staleness_ns=limit, allowed_observations=("synthetic",)))
        rows.extend(group)
    request = DataCapabilityRequestV1(requested or layers[0].intervals[0], tuple(needs), "START_FLAT_BY_DESIGN")
    if raw_edit is not None:
        raw_edit(rows)
    payload = json.dumps(dict(schema="quantbt.mini_data_rows.v1", dataset_id=dataset_id, rows=rows)).encode()
    manifest = DataCapabilityManifestV1(dataset_id, tuple(layers), OpeningStateV1("START_FLAT_BY_DESIGN"),
        sha256(payload).hexdigest(), len(rows))
    return QualifiedMiniBundle(json.dumps(manifest.to_dict()).encode(), payload, request)


def tapes(count, *, different=True, volume_unit="base", change_last=False, parent_role="trade_price"):
    end = START + count * MINUTE
    parent = row("signal", START, end, end + 1, volume=str(count * 2), price="11" if different else "10",
                 clock_role="strategy_information", role=parent_role)
    low = [row("trade", t, t + MINUTE, t + 2 * MINUTE if t + MINUTE < end else end + 1, index=i,
               unit=f"quote_per_base;volume={volume_unit}", price="12" if change_last and i == count - 1 else "10")
           for i, t in enumerate(range(START, end, MINUTE))]
    return parent, low, DataIntervalV1(START, end)


def resolve(parent, execution, span, **kwargs):
    return resolve_minute_data(parent, execution, instrument_id="ETH", parent=span,
        signal_role=kwargs.pop("signal_role", "trade_price"), known_at_ns=kwargs.pop("known_at_ns", span.end_ns), **kwargs)


def test_supplied_hour_signal_survives_minute_mismatch_at_dst_fold():
    parent, low, span = tapes(60)
    resolution = resolve(bundle("parent", ([parent],)), bundle("minutes", (low,)), span)
    assert resolution.parent_signal.record_id == "signal-0" and resolution.parent_signal.payload["close"] == "11"
    assert resolution.signal_consistency == "DIFFERS_FROM_EXECUTION_AGGREGATE"
    assert resolution.mismatched_fields == ("open", "high", "low", "close")
    assert len(resolution.execution_rows) == 60
    assert [r.event_ns for r in resolution.execution_rows] == list(range(START + MINUTE, span.end_ns + 1, MINUTE))
    local = pd.to_datetime([span.start_ns, span.end_ns], utc=True).tz_convert("America/New_York")
    assert local.strftime("%H:%M %z").tolist() == ["01:15 -0400", "01:15 -0500"]


@pytest.mark.parametrize("mutation,code", [("duplicate", "ROW_ORDER"), ("unfinished", "UNCONFIRMED_BAR"),
    ("out_of_order", "ROW_ORDER")])
def test_sixty_records_need_exact_unique_final_membership(mutation, code):
    _, low, _ = tapes(60)
    def edit(rows):
        if mutation == "duplicate":
            rows[-1] = dict(rows[-2], record_id="duplicate")
        elif mutation == "unfinished":
            rows[-1]["payload"]["confirm"] = False
        else:
            rows[-2], rows[-1] = rows[-1], rows[-2]
    with pytest.raises(ContractError, match=code):
        bundle("minutes", (low,), raw_edit=edit)


def test_market_roles_preserve_sparse_and_unavailable_risk_inputs_per_clock():
    parent, trades, span = tapes(2)
    mark = [row("mark", 0, START + MINUTE, span.end_ns + 1, price="8", kind="mark", role="mark_price",
                unit="quote_per_base", clock_role="financial_assessment")]
    mark[0]["known_ns"] = span.end_ns
    index = [row("index", 0, START + MINUTE, span.end_ns + 1, price="9", kind="index", role="index_price",
                 unit="quote_per_base", clock_role="valuation")]
    fx = [row("fx", 0, START + MINUTE, span.end_ns + 1, price="1.1", kind="fx", role="conversion",
              unit="report_per_quote", clock_role="valuation")]
    market = bundle("minutes", (trades, mark, index, fx))
    _, mark_req, index_req, fx_req = market.request.requirements
    missing = DataRequirementV1("ETH", "debt", "quote", "principal", MINUTE, "point", ("synthetic",),
                                clock_role="financial_assessment")
    result = resolve(bundle("parent", ([parent],)), market, span, required_inputs=(mark_req, index_req, fx_req, missing))
    roles = {entry.requirement.kind: entry for entry in result.role_evidence}
    assert roles["mark"].status == ("UNAVAILABLE", "READY") and roles["mark"].record_ids == (None, "mark-0")
    assert roles["index"].record_ids == ("index-0", "index-0") and roles["fx"].record_ids == ("fx-0", "fx-0")
    assert roles["debt"].status == ("ROLE_NOT_QUALIFIED",) * 2 and roles["debt"].record_ids == (None,) * 2
    assert {r.record_id: r.payload["value"] for r in market.rows if r.kind != "ohlcv"} == {
        "mark-0": "8", "index-0": "9", "fx-0": "1.1"}
    assert [r.payload["close"] for r in result.execution_rows] == ["10", "10"]


def test_explicit_market_windows_preserve_zero_and_reject_bad_scope():
    parent, trades, span = tapes(4, volume_unit="contracts")
    trades[2]["payload"]["volume"] = "0"
    market = bundle("minutes", (trades,))
    signal = bundle("parent", ([parent],))
    assert resolve(signal, market, span).signal_consistency == "INCOMPARABLE_ROLE_OR_UNITS"
    assert resolve(signal, market, span).execution_rows[2].payload["volume"] == "0"
    with pytest.raises(ContractError, match="MINUTE_UNAVAILABLE"):
        resolve(signal, market, span, known_at_ns=span.end_ns - 1)
    with pytest.raises(ContractError, match="UNSUPPORTED_MINUTE_GRID"):
        resolve(signal, market, DataIntervalV1(START, START + 90_000_000_000))
    with pytest.raises(ContractError, match="MINUTE_COVERAGE_GAP"):
        resolve(signal, market, DataIntervalV1(START - MINUTE, span.end_ns))
    with pytest.raises(ContractError, match="PARENT_SIGNAL_MISSING"):
        resolve(signal, market, DataIntervalV1(START + MINUTE, span.end_ns))


@pytest.mark.parametrize("early_source", ("parent", "minute"))
def test_confirmed_bar_cannot_be_known_before_its_close(early_source):
    parent, trades, span = tapes(2)
    early = span.end_ns - 1
    row_group = [parent] if early_source == "parent" else trades
    row_group[-1].update(known_ns=early, available_ns=early)
    with pytest.raises(ContractError, match="BAR_KNOWN_BEFORE_CLOSE"):
        bundle(early_source, (row_group,))


@pytest.mark.parametrize("delayed_source, code", [("parent", "PARENT_SIGNAL_UNAVAILABLE"),
                                                  ("minute", "MINUTE_UNAVAILABLE")])
def test_confirmed_bar_can_be_used_at_close_or_at_later_availability(delayed_source, code):
    parent, trades, span = tapes(2)
    at_close = resolve(bundle("parent", ([parent],)), bundle("minutes", (trades,)), span)
    assert at_close.parent_signal.known_ns == at_close.execution_rows[-1].known_ns == span.end_ns

    later = span.end_ns + 1
    parent_rows = [parent]
    if delayed_source == "parent":
        parent_rows.insert(0, row("previous", START - 2 * MINUTE, START, later,
                                  clock_role="strategy_information"))
        delayed = parent
    else:
        trades[-2]["effective_to_ns"] = later
        delayed = trades[-1]
    delayed.update(effective_from_ns=later, effective_to_ns=later + 1, known_ns=later, available_ns=later)
    signal = bundle("parent", (parent_rows,))
    market = bundle("minutes", (trades,))
    with pytest.raises(ContractError, match=code):
        resolve(signal, market, span)
    resolved = resolve(signal, market, span, known_at_ns=later)
    observed = resolved.parent_signal if delayed_source == "parent" else resolved.execution_rows[-1]
    assert (observed.event_ns, observed.known_ns, observed.available_ns) == (span.end_ns, later, later)


def test_revision_identity_changes_while_known_prefix_and_parent_are_stable():
    parent, old, span = tapes(2, different=False)
    _, revised, _ = tapes(2, different=False, change_last=True)
    signal = bundle("parent", ([parent],))
    before = resolve(signal, bundle("minutes", (old,)), span)
    after = resolve(signal, bundle("minutes", (revised,)), span)
    assert before.signal_consistency == "MATCHES_EXECUTION_AGGREGATE"
    assert after.signal_consistency == "DIFFERS_FROM_EXECUTION_AGGREGATE"
    assert before.execution_rows[0] == after.execution_rows[0] and before.parent_signal == after.parent_signal
    assert before.minute_source_sha256 != after.minute_source_sha256 and before.fingerprint != after.fingerprint
    assert resolve(signal, bundle("minutes", (old,)), span).fingerprint == before.fingerprint
    bad_role = [dict(value, clock_role="strategy_information") for value in old]
    with pytest.raises(ContractError, match="MINUTE_EXECUTION_ROLE"):
        resolve(signal, bundle("minutes", (bad_role,)), span)
