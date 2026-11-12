"""Actual compiled/public FX package chains; source-only until parent launch.

N07, N09--N13: 20 attempted account calls in the frozen parametrization below,
no fixture executes an account, no skip or private-helper witness. Every new
execute passes the shared durable capture before any output assertions.

Public financial feedback explicitly rejects legacy checkpoint/reset; it does
not expose the CarrySession checkpoint or internal emission/version maps.
Positive map-fork/reset and internal generated-ID equality therefore remain
BLOCKED here, not implicitly certified by these end-to-end behavioral tests.
"""
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tools.q121_runtime.fxnative165.capture import invoke, snapshot

from .fxnative165_package_fixtures import (
    cross_numeraire, direct_share_tombstone, positive_then_revoke,
    restore_before_old_missing, scheduling_rollback, unchanged_restore,
)


EXECUTE_CALL_BUDGET = 20
BLOCKED_PUBLIC_WITNESSES = {
    "N07_positive_checkpoint_reset": (
        "NativeFeedbackSessionCore.from_financial_request owns a FinancialFeedbackOwner; "
        "checkpoint/reset/restore dispatch through legacy open_ref/open_mut and reject. "
        "No public financial checkpoint/fork/reset API exposes package version maps."
    ),
    "N13_internal_generated_metadata": (
        "FinancialReplayOutputCore exposes committed FX identities, traces and package "
        "state, not clock/economic maps, package_frames, package_frame_versions or "
        "package_client_fx_versions. Behavioral rollback is observable; full map "
        "equality needs the separately registered Rust witnesses."
    ),
}


def execute(label, request):
    endpoint = QuantBTEndpoint.event_driven(
        input_mode="orders", backend="rust", profile="audit",
        accounting_backend="native_currency_v1",
    )
    return invoke(label, endpoint.simulate,
                  financial_request=FinancialExecutionRequestV1(financial=request))


def rows(output, name):
    _, _, width, columns = next(row for row in output.array_schema if row[0] == name)
    return [dict(zip(columns, (value.item() for value in row), strict=True))
            for row in getattr(output, name).reshape(-1, width)]


def package_rows(native):
    output = native.order_execution.packages
    identities = rows(output, "package_ids")
    values = rows(output, "package_risk")
    masks = rows(output, "package_risk_valid")
    clocks = rows(output, "package_values")
    flags = rows(output, "package_flags")
    return {
        identity["package_id"]: (risk, valid, clock, flag)
        for identity, risk, valid, clock, flag in zip(
            identities, values, masks, clocks, flags, strict=True)
    }


def assert_factor(native, package_id, *, physical, known):
    values, valid, _, _ = package_rows(native)[package_id]
    for name, expected in (("actual_residual", physical), ("actor_known_residual", known)):
        assert valid[name] is (expected is not None)
        if expected is not None:
            assert values[name] == pytest.approx(expected, rel=0.0, abs=1e-12)


def assert_actor_time(native, package_id, expected):
    _, _, clock, flags = package_rows(native)[package_id]
    assert flags["actor_at_valid"] is True
    assert clock["actor_at"] == expected


def assert_unchanged_money(native, *, share=False):
    actual = {tuple(key): tuple(value) for key, value in zip(
        native.balance_keys.reshape(-1, 2).tolist(),
        native.balance_counts.reshape(-1, 7).tolist(), strict=True)}
    expected = {(0, 0): (100_000, 0, 0, 0, 0, 0, 0),
                (0, 1): (1, 0, 0, 0, 0, 0, 0)}
    if share:
        expected[(0, 2)] = (1, 0, 0, 0, 0, 0, 0)
    assert actual == expected
    assert native.accepted_operations == 0
    assert native.audit_posting_rows == 0
    assert native.capital_flows.size == 0
    assert native.order_execution.command_count == 0
    assert native.order_execution.original_fill_count == 0
    assert native.position_lots.size == 0


def assert_validity(native, identity, clocks):
    assert native.fx_validity_ids.reshape(-1, 4).tolist() == [identity]
    assert native.fx_validity_metadata.reshape(-1, 5).tolist() == [clocks]


@pytest.mark.parametrize("at,physical,client,client_at", [
    (19, 1.0, 1.0, 2),
    (29, None, 1.0, 2),
    (30, None, None, 30),
    (50, None, None, 50),
])
def test_n09_actual_queued_positive_cannot_restore_revoked_client_fx(
        at, physical, client, client_at):
    result = execute(f"N09.packages.at-{at}", positive_then_revoke(at))
    native = result.native
    assert_factor(native, 1, physical=physical, known=physical)
    assert_factor(native, 2, physical=physical, known=client)
    assert_actor_time(native, 2, client_at)
    assert_unchanged_money(native)
    assert native.nav == (1100.0 if at == 19 else None)
    if at >= 20:
        assert_validity(native, [1, 10_020, 7_001, 2], [20, 20, 30, 0, 5])
    public = {row["package_id"]: row for row in result.summary()["packages"]["packages"]}
    assert public[2]["risk"]["actor_known_residual"] == client
    assert public[2]["locus"] == "client"
    assert public[1]["locus"] == "native_modeled"


@pytest.mark.parametrize("at,physical,client,client_at", [
    (29, None, 1.0, 2), (35, 1.0, 1.0, 35), (50, 1.0, 1.0, 50),
])
def test_n10_newer_restore_survives_old_missing_receive(
        at, physical, client, client_at):
    result = execute(f"N10.restore.at-{at}", restore_before_old_missing(at))
    assert_factor(result.native, 1, physical=physical, known=physical)
    assert_factor(result.native, 2, physical=physical, known=client)
    assert_actor_time(result.native, 2, client_at)
    assert_unchanged_money(result.native)
    assert result.nav == (None if at == 29 else 1101.0)
    if at >= 30:
        assert_validity(result.native, [1, 10_030, 7_001, 2], [30, 30, 35, 0, 0])


@pytest.mark.parametrize("at", [20, 40])
def test_n10_noop_quote_emits_direct_and_derived_authority(at):
    result = execute(f"N10.noop-share.at-{at}", unchanged_restore(at))
    native = result.native
    for package_id in (1, 2, 3, 4):
        assert_factor(native, package_id, physical=1.0, known=1.0)
    assert_actor_time(native, 2, at)
    assert_actor_time(native, 4, at)
    assert_unchanged_money(native, share=True)
    assert result.nav == 1225.0  # USD1000 + BASE100 + SHARE(100 * 1.25).
    assert_validity(native, [1, 10_011, 7_001, 3], [10, 10, 20, 0, 0])
    trace = native.carry_trace.reshape(-1, 9).tolist()
    source_rows = [row for row in trace if row[0] in (9_001, 10_009, 10_010, 10_011)]
    assert [row[0] for row in source_rows] == [9_001, 10_009, 10_010, 10_011]
    assert all(row[6] == 0 for row in source_rows)


@pytest.mark.parametrize("received,at,physical,client,client_at", [
    (30, 26, None, 1.0, 2),
    (30, 40, None, None, 40),
    (50, 30, None, 1.0, 30),
    (50, 51, None, None, 50),
])
def test_n11_full_risk_packet_respects_native_and_received_authorities(
        received, at, physical, client, client_at):
    request = positive_then_revoke(at, revoke_received=received, packet_received=30
                                  if received == 50 else 40)
    result = execute(f"N11.full-packet.revoke-{received}.at-{at}", request)
    assert_factor(result.native, 1, physical=physical, known=physical)
    assert_factor(result.native, 2, physical=physical, known=client)
    assert_actor_time(result.native, 1, 25)
    assert_actor_time(result.native, 2, client_at)
    assert_unchanged_money(result.native)
    assert result.nav is None
    assert_validity(result.native, [1, 10_020, 7_001, 2], [20, 20, received, 0, 5])


@pytest.mark.parametrize("at,usd,gbp", [(35, None, None), (45, 2.0, 3.0), (50, 2.0, 3.0)])
def test_n12_display_usd_risk_eur_requires_complete_denominator_authority(at, usd, gbp):
    request = cross_numeraire(at)
    result = execute(f"N12.cross-numeraire.at-{at}", request)
    native = result.native
    for package_id, expected in ((1, usd), (2, usd), (3, gbp), (4, gbp)):
        assert_factor(native, package_id, physical=expected, known=expected)
    # USD1000 + GBP1*1.5 + USD10 PnL + GBP10 PnL*1.5. No held EUR:
    # revoking the EUR denominator invalidates risk, not this display account.
    assert result.nav == 1026.5
    assert native.collateral_adjusted_value == pytest.approx(1026.2, rel=0.0, abs=1e-12)
    assert native.balance_keys.reshape(-1, 2).tolist() == [[0, 0], [0, 2]]
    assert native.balance_counts.reshape(-1, 7).tolist() == [
        [100_000, 0, 0, 0, 0, 0, 0], [1, 0, 0, 0, 0, 0, 0]]
    assert native.position_lots.tolist() == [1, 1]
    assert native.accepted_operations == native.audit_posting_rows == 0
    assert native.order_execution.command_count == native.order_execution.original_fill_count == 0
    assert request.haircuts == (1.0, 0.7, 0.8)
    assert tuple(p.value for p in request.marks) == (20.0, 20.0)
    summary = result.summary()["packages"]["packages"]
    assert all(row["hedge_mandate"]["risk_currency"] == 1 for row in summary)
    if at >= 40:
        assert_validity(native, [1, 10_040, 7_001, 3], [40, 40, 45, 0, 0])


@pytest.mark.parametrize("at,expected", [(35, None), (55, 1.0)])
def test_n07_direct_share_tombstone_survives_underlying_refresh(at, expected):
    result = execute(f"N07.direct-share.at-{at}", direct_share_tombstone(at))
    assert_factor(result.native, 1, physical=expected, known=expected)
    assert_factor(result.native, 2, physical=expected, known=expected)
    assert_unchanged_money(result.native, share=True)
    assert result.nav == (None if at == 35 else 1227.25)
    ids = result.native.fx_validity_ids.reshape(-1, 4).tolist()
    clocks = result.native.fx_validity_metadata.reshape(-1, 5).tolist()
    assert ids == [[1, 10_030, 7_001, 1],
                   [2, 12_020, 7_002, 1] if at == 35 else [2, 12_050, 7_002, 2]]
    assert clocks == [[30, 30, 35, 0, 0],
                      [20, 20, 30, 0, 5] if at == 35 else [50, 50, 55, 0, 0]]


def test_n13_actual_package_scheduling_failure_rolls_back_only_current_fx_event():
    before = execute("N13.rollback.committed-prefix", scheduling_rollback(19))
    with pytest.raises(ValueError, match="generated order causal batch") as raised:
        execute("N13.rollback.microstep-exhausted", scheduling_rollback(30))
    partial = raised.value.quantbt_financial_partial
    snapshot("N13.rollback.public-state", dict(
        prefix=before.native, partial=partial,
        failed_operation=raised.value.failed_operation,
    ))
    assert raised.value.failed_operation == 10_020
    assert partial.status == "INCOMPLETE"
    assert partial.accepted_operations == before.native.accepted_operations == 1
    assert partial.balance_counts.reshape(-1, 7).tolist() == [
        [100_700, 0, 0, 0, 0, 0, 0], [1, 0, 0, 0, 0, 0, 0]]
    assert partial.balance_keys.tolist() == before.native.balance_keys.tolist()
    assert partial.balance_counts.tolist() == before.native.balance_counts.tolist()
    assert partial.posting_metadata.tolist() == before.native.posting_metadata.tolist()
    assert partial.posting_counts.tolist() == before.native.posting_counts.tolist()
    assert partial.posting_counts.reshape(-1, 2).tolist() == [[100_000, 100_700]]
    assert partial.capital_flows.tolist() == before.native.capital_flows.tolist()
    assert_validity(partial, [1, 10_010, 7_001, 1], [10, 10, 10, 0, 0])
    assert partial.fx_validity_ids.tolist() == before.native.fx_validity_ids.tolist()
    assert partial.fx_validity_metadata.tolist() == before.native.fx_validity_metadata.tolist()
    assert partial.carry_trace.tolist() == before.native.carry_trace.tolist()
    for identifier in (1, 2):
        assert_factor(partial, identifier, physical=1.0, known=1.0)
    assert partial.order_execution.command_count == partial.order_execution.original_fill_count == 0
