"""Hand-built histories only; actual archives are reserved for the cold lane."""
from types import SimpleNamespace

import numpy as np
import pytest

from tools.q121_runtime import u08_consumer166_inputs as u


def fixture():
    times = sorted([u.START, *u.GRID, u.END, u.BOUNDARY - 2])
    n = len(times)
    kinds = [0 if t == u.START else 1 if t == u.BOUNDARY - 2 else 4 for t in times]
    kinds[-1] = 5
    h = dict(clocks=np.repeat(np.array(times, dtype="int64")[:, None], 4, axis=1),
        identities=np.zeros((n, 3), dtype="uint64"), kinds=np.array(kinds, dtype="uint8"),
        nav=np.full(n, 100.), valid=np.ones(n, dtype="bool"), flow_counts=np.zeros(n, dtype="uint64"),
        account_offsets=np.arange(n + 1, dtype="int64"), account_ids=np.zeros(n, dtype="uint32"),
        account_nav=np.full(n, 100.), account_valid=np.ones(n, dtype="bool"),
        wallet_offsets=np.arange(n + 1, dtype="int64"), wallet_keys=np.zeros((n, 2), dtype="uint32"),
        wallet_counts=np.tile([10000, 0, 10, 20, 1, 0, 0], (n, 1)).astype("int64"),
        position_offsets=np.arange(n + 1, dtype="int64"), position_keys=np.zeros((n, 2), dtype="uint32"),
        position_lots=np.ones(n, dtype="int64"), position_basis=np.ones(n),
        position_value=np.ones(n), position_valid=np.ones(n, dtype="bool"),
        price_offsets=np.arange(n + 1, dtype="int64") * 2,
        price_keys=np.tile([[0, 0], [0, 1]], (n, 1)).astype("uint32"),
        price_clocks=np.array([[t, t, 10] for t in times for _ in range(2)], dtype="int64"),
        price_revisions=np.zeros(2 * n, dtype="uint64"), price_values=np.ones(2 * n))
    invalid = times.index(u.BOUNDARY - 2)
    h["nav"][invalid] = np.nan
    h["valid"][invalid] = False
    h["account_nav"][invalid] = np.nan
    h["account_valid"][invalid] = False
    issues = [[] for _ in times]
    issues[invalid] = ["StaleMark(InstrumentId(1))"]
    history = SimpleNamespace(buffers=h, header=dict(schema_version=1, complete=True, issues=issues))
    native = SimpleNamespace(capital_flow_count=0, capital_flows=np.empty(0, dtype="int64"),
        status="COMPLETE", nav=100., carry_outstanding=[], carry_trace=np.empty(0, dtype="int64"),
        order_execution=SimpleNamespace(report_fee_counts=np.array([2, 3], dtype="int64")))
    return SimpleNamespace(observation_history=history, native=native)


def project(result=None, **kwargs):
    return u._project(result or fixture(), "040", u.END + 100,
                      **(dict(currency="USDT", source_operations=()) | kwargs))


def test_original_grid_forecast_is_checked_with_full_invalid_event_sidecar():
    result = fixture()
    p, owned = project(result)
    assert len(p["points"]) == 13
    assert [r["time_ns"] for r in p["points"]] == sorted({u.START, *u.GRID})
    assert p["points"][-1]["event_refs"] == ["history:13", "history:14"]
    assert p["sidecar"]["nonselected_event_rows"] == [2]
    assert p["sidecar"]["invalid_indices"] == [2]
    assert p["sidecar"]["history_header"]["issues"][2] == ["StaleMark(InstrumentId(1))"]
    assert p["sidecar"]["source_request_binding_scope"] == u.REQUEST_SCOPE
    assert not p["sidecar"]["full_request_restored"]
    assert not p["sidecar"]["declaration_reserialized_as_original_request"]
    assert p["sidecar"]["capital_flows_dtype"] == "int64"
    assert p["points"][0]["equity"] == 100.  # Full retained NAV, not wallet cash.
    result.observation_history.buffers["nav"][0] = 0
    assert owned.buffers["nav"][0] == 100.
    with pytest.raises(ValueError):
        owned.buffers["nav"].setflags(write=True)


@pytest.mark.parametrize("name", ["nav", "wallet_counts", "account_nav", "position_lots",
                                  "position_basis", "position_value", "price_revisions"])
def test_coincident_closing_requires_exact_recorded_state(name):
    result = fixture()
    result.observation_history.buffers[name][-1] += 1
    with pytest.raises(ValueError, match="state differs"):
        project(result)


@pytest.mark.parametrize("mutation", ["mask", "dtype", "shape", "clock", "boundary_identity",
                                      "offset", "missing", "duplicate_key", "future_fx", "incomplete"])
def test_owned_schema_and_clock_fail_closed(mutation):
    result = fixture()
    h = result.observation_history.buffers
    if mutation == "mask": h["nav"][2] = 0.
    elif mutation == "dtype": h["identities"] = h["identities"].astype("int64")
    elif mutation == "shape": h["clocks"] = h["clocks"].reshape(-1)
    elif mutation == "clock": h["clocks"][1, 2] += 1
    elif mutation == "boundary_identity": h["identities"][0, 0] = 1
    elif mutation == "offset": h["wallet_offsets"][-1] += 1
    elif mutation == "missing": del h["flow_counts"]
    elif mutation == "duplicate_key": h["price_keys"][1] = h["price_keys"][0]
    elif mutation == "future_fx": h["price_clocks"][0, 1] = u.END + 1
    elif mutation == "incomplete": result.observation_history.header["complete"] = False
    with pytest.raises((TypeError, ValueError)):
        project(result)


@pytest.mark.parametrize("mutation", ["count", "buffer", "history", "operations", "unknown"])
def test_no_flow_requires_all_three_explicit_authorities(mutation):
    result, kwargs = fixture(), {}
    if mutation == "count": result.native.capital_flow_count = 1
    elif mutation == "buffer": result.native.capital_flows = np.array([1], dtype="int64")
    elif mutation == "history": result.observation_history.buffers["flow_counts"][-1] = 1
    elif mutation == "operations": kwargs["source_operations"] = ("deposit",)
    elif mutation == "unknown": kwargs["source_operations"] = None
    with pytest.raises(ValueError, match="no-flow"):
        project(result, **kwargs)


def test_wrong_currency_and_bool_availability_are_not_admitted():
    with pytest.raises(ValueError, match="currency"):
        project(currency="USDC")
    with pytest.raises(ValueError, match="availability"):
        u._project(fixture(), "040", True, currency="USDT", source_operations=())


def test_native_no_flow_uses_actual_typed_rows_not_an_invented_count_getter():
    result = fixture()
    del result.native.capital_flow_count
    p, _ = project(result)
    assert p["sidecar"]["native_capital_flow_rows"] == 0
    assert p["sidecar"]["native_scalar_flow_count"] is None
    assert p["sidecar"]["external_flow_attestation"] == "SOURCE_BOUND_ATTESTED_NONE"


def test_invalid_selected_stays_null_and_duplicate_issues_do_not_collapse():
    result = fixture()
    h = result.observation_history.buffers
    h["nav"][1], h["valid"][1] = np.nan, False
    result.observation_history.header["issues"][1] = ["Unvalued"]
    p, _ = project(result)
    assert p["points"][1]["equity"] is None and p["points"][1]["status"] == "UNVALUED"
    result.observation_history.header["issues"][-1] = ["extra"]
    with pytest.raises(ValueError, match="state differs"):
        project(result)


def test_full_prefix_includes_nonselected_state_and_original_issues():
    a, b = fixture(), fixture()
    _, ha = project(a)
    _, hb = project(b)
    assert u._prefix(ha, u.BOUNDARY + 1) == u._prefix(hb, u.BOUNDARY + 1)
    b.observation_history.buffers["wallet_counts"][2, 3] += 1
    _, changed = project(b)
    assert u._prefix(ha, u.BOUNDARY + 1) != u._prefix(changed, u.BOUNDARY + 1)


@pytest.mark.parametrize("mutation", ["missing_grid", "repeated_kind", "unknown_kind", "horizon"])
def test_original_boundary_roster_cannot_be_repaired(mutation):
    result = fixture()
    h = result.observation_history.buffers
    if mutation == "missing_grid": h["kinds"][1] = 1
    elif mutation == "repeated_kind": h["kinds"][1] = 0
    elif mutation == "unknown_kind": h["kinds"][2] = 9
    elif mutation == "horizon": h["clocks"][0] -= 1
    with pytest.raises(ValueError):
        project(result)


def correction_fixture():
    results = {arm: fixture() for arm in u.MANIFESTS}
    changed = results["041"]
    h = changed.observation_history.buffers
    after = h["clocks"][:, 0] >= u.BOUNDARY + 1
    h["nav"][after] += .20009434
    h["account_nav"][after] += .20009434
    h["wallet_counts"][after, 0] += 20_009_434
    changed.native.nav = float(h["nav"][-1])
    changed.native.carry_trace = np.array([900164, u.BOUNDARY + 1, u.BOUNDARY + 1,
                                          0, 0, -5256, 20_009_434, 0, 0], dtype="int64")
    histories = {arm: u._project(r, arm, u.END + 100, currency="USDT", source_operations=())[1]
                 for arm, r in results.items()}
    return results, histories


def test_literal_correction_proof_is_not_a_provider_revision_or_nav_recalculation():
    results, histories = correction_fixture()
    proof = u._correction(results, histories)
    assert proof["delta_counts"] == 20_009_434 and proof["delta_usdt"] == "0.20009434"
    assert proof["prefix"]["left"] == proof["prefix"]["right"]
    assert not proof["genuine_provider_revision"] and not proof["nav_recomputed"]
    assert not proof["fee_subtracted_again"] and proof["supersedes"] is None


@pytest.mark.parametrize("mutation", ["trace", "prefix", "wallet", "nav", "fee"])
def test_correction_proof_rejects_recorded_evidence_mismatch(mutation):
    results, histories = correction_fixture()
    if mutation == "trace": results["041"].native.carry_trace[6] += 1
    elif mutation == "fee": results["041"].native.order_execution.report_fee_counts[0] += 1
    else:
        changed = results["041"]
        h = changed.observation_history.buffers
        if mutation == "prefix": h["wallet_counts"][2, 3] += 1
        elif mutation == "wallet": h["wallet_counts"][-2:, 0] += 1
        elif mutation == "nav":
            h["nav"][-2:] += 1
            changed.native.nav = float(h["nav"][-1])
        histories["041"] = u._project(changed, "041", u.END + 100, currency="USDT", source_operations=())[1]
    with pytest.raises(ValueError):
        u._correction(results, histories)


def test_bounded_hash_read_rejects_mutation_symlink_and_traversal(tmp_path):
    path = tmp_path / "tiny.json"
    path.write_bytes(b"{}")
    digest = u.sha256(b"{}").hexdigest()
    assert u._read(tmp_path, "tiny.json", digest, 2) == b"{}"
    path.write_bytes(b"[]")
    with pytest.raises(ValueError, match="hash differs"):
        u._read(tmp_path, "tiny.json", digest, 2)
    with pytest.raises(ValueError):
        u._read(tmp_path, "tiny.json", limit=1)
    (tmp_path / "alias.json").symlink_to(path)
    for name in ("alias.json", "../tiny.json", str(path)):
        with pytest.raises(ValueError):
            u._read(tmp_path, name)
