"""Cold full-oracle regressions for real immutable observation histories."""
from collections.abc import Mapping
from copy import deepcopy
from hashlib import sha256
import pickle
import sys
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.backends.financial_observations import FinancialObservationHistory
from tools.q121_runtime import campaign164_packet as packet
from tools.q121_runtime.stage3164_native_oracle import audit
from tools.q121_runtime.stage3164_packet import hand_result

from test_stage3164_calendar_actual import witness


def _restore(result, mode):
    if mode == "deepcopy":
        return deepcopy(result)
    if mode == "pickle":
        return pickle.loads(pickle.dumps(result, protocol=pickle.HIGHEST_PROTOCOL))
    assert mode == "live"
    return result


def _seal(result):
    source = result.observation_history
    result.observation_history = FinancialObservationHistory(
        buffers=source.buffers, header=source.header)
    return source


def _array_fingerprints(result):
    order = result.native.order_execution
    groups = {"history": result.observation_history.buffers,
              "native": vars(result.native), "orders": vars(order)}
    packages = getattr(order, "packages", None)
    if packages is not None:
        groups["packages"] = vars(packages)
    return {
        (group, name): (array.dtype.str, array.shape,
                        sha256(array.tobytes(order="A")).hexdigest())
        for group, fields in groups.items()
        for name, array in fields.items() if isinstance(array, np.ndarray)
    }


def _assert_sealed(history):
    assert isinstance(history, FinancialObservationHistory)
    assert isinstance(history.buffers, Mapping) and not isinstance(history.buffers, dict)
    assert isinstance(history.header, Mapping) and not isinstance(history.header, dict)
    with pytest.raises(TypeError):
        history.buffers["nav"] = history.buffers["nav"]
    with pytest.raises(TypeError):
        history.header["complete"] = False
    for array in history.buffers.values():
        assert not array.flags.writeable
        with pytest.raises(ValueError):
            array.setflags(write=True)
        if array.size:
            with pytest.raises(ValueError):
                array.flat[0] = 0


@pytest.mark.parametrize("mode", ["live", "deepcopy", "pickle"])
@pytest.mark.parametrize("options,lots,cash,fees,nav", [
    ({}, [750, -750], 2_000_114_150_000, 10_850_000, 20_004.8915),
    ({"full_exit": True}, [0, 0], 2_000_481_800_000, 18_200_000, 20_004.818),
    ({"traded": False}, [0, 0], 2_000_000_000_000, 0, 20_000.),
    ({"stale_terminal": True}, [750, -750], 2_000_114_150_000, 10_850_000, None),
], ids=["partial", "flat", "no-trades", "stale-terminal"])
def test_full_calendar_audit_accepts_immutable_live_and_restored_history(
        mode, options, lots, cash, fees, nav):
    original, request = witness(**options)
    source = _seal(original)
    before = _array_fingerprints(original)
    header = dict(original.observation_history.header)
    result = _restore(original, mode)
    history = result.observation_history
    assert _array_fingerprints(result) == before
    _assert_sealed(history)
    for name, array in history.buffers.items():
        assert not np.shares_memory(array, source.buffers[name])

    answer = audit(result, request, "calendar_spread")

    assert answer["status"] == "RECONCILED_STAGE3_CALENDAR_PRE_EXPIRY_ACTUAL_OUTPUTS"
    assert answer["terminal_position_lots"] == lots
    assert answer["terminal_cash_economic_count"] == cash
    assert answer["fees_quote_count"] == fees
    assert answer["terminal_wallet_counts"] == {"0/USDC": [cash, 0, 0, 0, 0, 0, 0]}
    assert answer["original_fills"] == (0 if options.get("traded") is False else 4)
    assert answer["original_sources_checked"] == 9
    assert answer["observations_checked"] == len(history.buffers["nav"])
    assert answer["valid_observations"] == np.count_nonzero(history.buffers["valid"])
    assert answer["invalid_observations"] == np.count_nonzero(~history.buffers["valid"])
    if nav is None:
        assert answer["terminal_nav"] is None
        assert answer["invalid_observations"] > 0
    else:
        assert answer["terminal_nav"] == pytest.approx(nav, rel=0, abs=1e-8)
    if lots == [750, -750]:
        assert answer["position_basis"] == {"0": "100", "1": "110"}
        assert answer["position_realized_counts"] == {"0": 500_000_000, "1": -375_000_000}
    if not options:
        assert answer["invalid_observations"] == 2
        assert answer["reasons"] == {
            "StaleMark(InstrumentId(0))": 1, "StaleMark(InstrumentId(1))": 2}
    assert _array_fingerprints(result) == _array_fingerprints(original) == before
    assert dict(history.header) == dict(original.observation_history.header) == header
    _assert_sealed(history)
    _assert_sealed(original.observation_history)


def test_flat_native_shaped_getters_adapt_to_immutable_history_and_full_oracle():
    result, request = witness()
    source = result.observation_history
    # The literal witness uses int64 indices; native getters declare these widths.
    native_dtypes = {"kinds": np.uint8, "account_ids": np.uint32,
                     "wallet_keys": np.uint32, "position_keys": np.uint32,
                     "price_keys": np.uint32, "price_revisions": np.uint64,
                     "flow_counts": np.uint64}
    flat = {name: array.astype(native_dtypes.get(name, array.dtype), copy=True).reshape(-1)
            for name, array in source.buffers.items()}
    native_history = NS(**source.header, **flat)
    before = {name: sha256(array.tobytes()).hexdigest() for name, array in flat.items()}
    result.observation_history = FinancialObservationHistory.from_native(native_history)
    sealed_before = _array_fingerprints(result)
    header = dict(result.observation_history.header)

    answer = audit(result, request, "calendar_spread")

    assert answer["terminal_cash_economic_count"] == 2_000_114_150_000
    assert answer["terminal_position_lots"] == [750, -750]
    assert answer["fees_quote_count"] == 10_850_000
    assert answer["terminal_nav"] == pytest.approx(20_004.8915, rel=0, abs=1e-8)
    assert answer["observations_checked"] == len(source.buffers["nav"])
    assert answer["invalid_observations"] == 2
    for name, array in result.observation_history.buffers.items():
        assert array.shape == source.buffers[name].shape
        assert array.dtype == flat[name].dtype
        np.testing.assert_array_equal(array, source.buffers[name])
        assert not np.shares_memory(array, flat[name])
    assert {name: sha256(array.tobytes()).hexdigest() for name, array in flat.items()} == before
    assert _array_fingerprints(result) == sealed_before
    assert dict(result.observation_history.header) == header
    _assert_sealed(result.observation_history)


@pytest.mark.parametrize("mode", ["live", "deepcopy", "pickle"])
@pytest.mark.parametrize("fault,reason", [
    ("wallet-one-count", "independent actual-fill prefix"),
    ("nav", "calendar NAV/account NAV"),
    ("account-nav", "calendar NAV/account NAV"),
    ("source-clock", "original source identity/clocks"),
    ("closing-clock", "opening/grid/closing/flow capture"),
    ("nav-mask", "account roster/NAV validity"),
    ("account-mask", "account roster/NAV validity"),
    ("position-mask", "position UPL validity"),
    ("invalid-nav-zero", "invalid NAV must remain NaN"),
    ("missing-issues", "native issues differ"),
    ("incomplete", "complete observation schema v1"),
])
def test_full_calendar_audit_rejects_corrupt_immutable_history(mode, fault, reason):
    result, request = witness()
    history = result.observation_history
    buffers = history.buffers
    if fault == "wallet-one-count":
        buffers["wallet_counts"][5, 0] += 1
    elif fault == "nav":
        buffers["nav"][5] += 1
    elif fault == "account-nav":
        buffers["account_nav"][5] += 1
    elif fault == "source-clock":
        buffers["clocks"][1, 1] -= 1
    elif fault == "closing-clock":
        buffers["clocks"][-1, 0] -= 1
    elif fault == "nav-mask":
        buffers["valid"][5] = False
    elif fault == "account-mask":
        buffers["account_valid"][5] = False
    elif fault == "position-mask":
        buffers["position_valid"][0] = False
    elif fault == "invalid-nav-zero":
        index = np.flatnonzero(~buffers["valid"])[0]
        buffers["nav"][index] = 0
    elif fault == "missing-issues":
        index = np.flatnonzero(~buffers["valid"])[0]
        issues = list(history.header["issues"])
        issues[index] = ()
        history.header["issues"] = tuple(issues)
    else:
        assert fault == "incomplete"
        history.header["complete"] = False
    _seal(result)
    result = _restore(result, mode)
    before = _array_fingerprints(result)
    header = dict(result.observation_history.header)
    _assert_sealed(result.observation_history)

    with pytest.raises(AssertionError, match=reason):
        audit(result, request, "calendar_spread")

    assert _array_fingerprints(result) == before
    assert dict(result.observation_history.header) == header
    _assert_sealed(result.observation_history)


def test_existing_hand_packet_roundtrip_retains_immutable_history(tmp_path):
    # The live witness lacks packet scalar headers; keep this transport-only.
    original = hand_result(True)
    before = _array_fingerprints(original)
    header = dict(original.observation_history.header)
    entry = {"request": ' {"hand_only":true,"amount":1.00}\n'}
    policy = {"hand_only": True, "financial_execution": False}
    output = tmp_path / "hand"
    packet.write_packet(output, original, store_dir=tmp_path / "blobs",
                        entry=entry, policy=policy, max_store_bytes=256 * 1024)
    restored = packet.read_packet(output)

    assert _array_fingerprints(restored) == _array_fingerprints(original) == before
    assert dict(restored.observation_history.header) == header
    assert packet.read_entry(output) == entry
    assert packet.read_policy(output) == policy
    assert restored.native.position_lots.tolist() == [7, -3]
    assert restored.native.position_realized_counts.tolist() == [2**53 + 17, -(2**53 + 19)]
    _assert_sealed(original.observation_history)
    _assert_sealed(restored.observation_history)


def test_saved_original_native_packet_passes_full_calendar_audit_without_execution():
    from tools.q121_runtime import spot164_pure as pure
    from tools.q121_runtime import stage3164_native_guard as guard
    from tools.q121_runtime import stage3164_native_packet as native_packet
    from tools.q121_runtime.stage3164_native_inputs import sources_and_pilot

    # The guarded roster installs this before importing any contract modules.
    boundaries = [finder for finder in sys.meta_path if isinstance(finder, pure.PureBoundary)]
    assert boundaries, "saved-packet integration requires the installed PureBoundary"
    for boundary in boundaries:
        boundary.inspect_loaded(sys.modules)
        assert boundary.report()["status"] == "PASS_PURE_BOUNDARY"

    folder = guard.LANE / "calendar_spread-base-family"
    assert folder.is_dir(), "retained original calendar packet is required; never skip"
    original_files = set(folder.iterdir())
    paths = set(original_files)
    for name in (packet.store.MANIFEST, native_packet.NAME):
        manifest = guard.shared.read_json(folder / name)
        blob_root = guard.shared.safe_path(guard.ROOT / manifest["store"])
        paths.update(blob_root / (ref["encoded_sha256"] + ".blob")
                     for ref in manifest["blobs"].values())
    packet_pins = {path: sha256(path.read_bytes()).hexdigest() for path in paths}

    try:
        market, pilot, encoded = sources_and_pilot("calendar_spread", "base")
        entry = packet.read_entry(folder)
        assert entry["request"].encode() == encoded
        assert entry["market_identity"] == market.identity
        assert entry["family_digest"] == pilot.spec.fingerprint
        result = native_packet.read_packet(folder)
        history = result.observation_history
        _assert_sealed(history)
        assert history.buffers["clocks"].shape == (58, 4)
        assert history.buffers["nav"].shape == (58,)
        assert np.count_nonzero(history.buffers["valid"]) == 57
        assert np.count_nonzero(~history.buffers["valid"]) == 1
        assert len(history.header["issues"]) == 58
        before = _array_fingerprints(result)
        header = dict(history.header)
        try:
            answer = audit(result, pilot.request, "calendar_spread")
            assert answer["status"] == "RECONCILED_STAGE3_CALENDAR_PRE_EXPIRY_ACTUAL_OUTPUTS"
            assert answer["observations_checked"] == 58
            assert answer["valid_observations"] == 57
            assert answer["invalid_observations"] == 1
            assert answer["original_fills"] == 4
            assert answer["terminal_position_lots"] == [0, 0]
        finally:
            assert _array_fingerprints(result) == before
            assert dict(history.header) == header
            _assert_sealed(history)
    finally:
        assert set(folder.iterdir()) == original_files
        assert {path: sha256(path.read_bytes()).hexdigest() for path in paths} == packet_pins
        for boundary in boundaries:
            boundary.inspect_loaded(sys.modules)
            report = boundary.report()
            assert report["status"] == "PASS_PURE_BOUNDARY"
            assert report["violation_count"] == 0
