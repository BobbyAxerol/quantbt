"""N02..N08/N14 actual public FX controls, frozen at 24 attempted calls.

PLANNED_NOT_RUN: no mocks, skip-to-green, archive decode or market data.
N01/N15/N16 and queued package obligations are owned by the parent roster.
The financial Python owner deliberately has no positive checkpoint/reset API;
the control below tests that prohibition, not an invented fork/restore promise.
"""
from copy import deepcopy

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import ContractError
from tools.q121_runtime.fxnative165.capture import invoke, invoke_owner, snapshot

from fxnative165_public_fixtures import (
    COMPILED_OWNER_CASES, FX_SEQUENCE, FX_SOURCE, GOLDEN_BALANCES, GOLDEN_CASES, MALFORMED_CASES,
    PROVENANCE_CASES, PUBLIC_CALL_LIMIT, RESTORE_ID, REVOKE_ID,
    malformed, owner_request, rejected_provenance, request, revoked,
    share_request, transport, zero_and_debt_request,
)


BLOCKED_PUBLIC_WITNESSES = {
    "N07_positive_checkpoint_fork_reset": (
        "FinancialFeedbackOwner has no public checkpoint/fork/reset operation; "
        "NativeFeedbackSessionCore legacy checkpoint/reset reject financial owners. "
        "The negative control does not certify positive checkpoint map isolation."
    ),
    "N14_full_uint64_carry_ingress": (
        "CarryEvent IDs enter through int_attr/i64 before unsigned lowering. "
        "These controls preserve exact identities above 2**53 in uint64 getters; "
        "they do not claim CarryEvent accepts identities above signed-int64."
    ),
}


def endpoint(retention="audit"):
    return QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1", report_level=retention,
    )


def balances(native):
    return dict(zip(
        map(tuple, native.balance_keys.reshape(-1, 2).tolist()),
        map(tuple, native.balance_counts.reshape(-1, 7).tolist()), strict=True,
    ))


def validity(native):
    return dict(zip(
        map(tuple, native.fx_validity_ids.reshape(-1, 4).tolist()),
        map(tuple, native.fx_validity_metadata.reshape(-1, 5).tolist()), strict=True,
    ))


def assert_owned_readonly(native):
    for name, dtype in (("fx_validity_ids", "uint64"), ("fx_validity_metadata", "int64"),
                        ("balance_counts", "int64")):
        first, second = getattr(native, name), getattr(native, name)
        snapshot("N14-getter-" + name, (first, second))
        assert first.dtype == np.dtype(dtype)
        assert not first.flags.writeable and not second.flags.writeable
        assert not np.shares_memory(first, second)
        np.testing.assert_array_equal(first, second)
        with pytest.raises(ValueError):
            first.setflags(write=True)
        if first.size:
            with pytest.raises(ValueError):
                first[0] = 0
        np.testing.assert_array_equal(getattr(native, name), second)


def grid(history, at):
    b = history.buffers
    indices = np.flatnonzero((b["kinds"] == 4) & (b["clocks"][:, 0] == at))
    assert indices.size == 1, (at, indices.tolist())
    return int(indices[0])


@pytest.mark.parametrize("case", MALFORMED_CASES, ids=lambda case: case[0])
def test_n02_direct_compiled_malformed_rejects_before_dispatch(case):
    import _quantbt_native as native

    value = malformed(case)
    execute = (native.NativeFeedbackSessionCore.from_financial_request
               if case[0] in COMPILED_OWNER_CASES else native.run_financial_account_v1)
    with pytest.raises((ContractError, ValueError, TypeError)) as caught:
        invoke("N02-compiled-" + case[0], execute, value)
    assert not hasattr(caught.value, "quantbt_financial_partial")


def test_n02_public_bare_unused_law_rejects_before_dispatch():
    value = request(events=(revoked(law="nominal_apr"),), observations=False)
    with pytest.raises(ContractError) as caught:
        invoke("N02-public-unused-law", endpoint().simulate, financial_request=value)
    assert not hasattr(caught.value, "quantbt_financial_partial")


@pytest.mark.parametrize("retention,kind", GOLDEN_CASES, ids=["score-bare", "compact-envelope", "audit-mapping"])
def test_n04_money_golden_retention_and_legacy_no_history(retention, kind):
    value = request(retention=retention, events=(revoked(),), as_of=10, observations=False)
    result = invoke("N04-" + retention + "-" + kind, endpoint(retention).simulate,
                    financial_request=transport(value, kind))
    native = result.native
    assert balances(native) == GOLDEN_BALANCES
    assert result.nav == pytest.approx(999.96, rel=0, abs=1e-12)
    assert native.accepted_operations == 1 and native.posting_count == 3
    assert native.last_committed_operation == 1 and native.capital_flows.size == 0
    assert native.carry_pending_events == 1 and native.fx_validity_ids.size == 0
    assert result.observation_history is None and native.observation_history is None
    assert native.audit_posting_rows == (3 if retention == "audit" else 0)
    if retention == "audit":
        metadata = native.posting_metadata.reshape(-1, 7)
        assert metadata[:, :6].tolist() == [[1, 1, 5, 5, 0, 0], [1, 1, 5, 5, 0, 1], [1, 1, 5, 5, 0, 0]]
        assert native.posting_counts.reshape(-1, 2).tolist() == [[100000, 90000], [0, 1], [90000, 89996]]
    assert_owned_readonly(native)


def test_n03_n06_n14_constructor_activation_history_and_fresh_restore():
    value = request()
    result = invoke("N03-N06-N14-history-restore", endpoint().simulate,
                    financial_request=transport(value, "envelope"))
    native, history = result.native, result.observation_history
    snapshot("N14-schema", native.fx_validity_schema)
    assert history is not None and history.complete
    assert balances(native) == GOLDEN_BALANCES
    assert result.nav == pytest.approx(1000.96, rel=0, abs=1e-12)
    assert native.posting_count == 3 and native.accepted_operations == 1
    assert native.carry_observations == 2 and native.carry_pending_events == 0
    assert validity(native) == {(1, RESTORE_ID, FX_SOURCE, FX_SEQUENCE + 1): (40, 45, 48, 3, 0)}
    assert native.fx_validity_schema == [
        ("fx_validity_ids", "uint64", ["asset", "event_id", "source_id", "source_sequence"]),
        ("fx_validity_metadata", "int64", ["economic_at", "available_at", "received_at", "revision", "invalid_reason"]),
    ]
    b = history.buffers
    for at, expected in ((4, 1000.0), (5, 999.96), (29, 999.96), (45, 1000.96), (50, 1000.96)):
        row = grid(history, at)
        assert b["valid"][row]
        assert b["nav"][row] == pytest.approx(expected, rel=0, abs=1e-12)
    for at in (30, 44):
        row = grid(history, at)
        assert not b["valid"][row] and np.isnan(b["nav"][row])
        assert any("MissingFx" in issue for issue in history.issues[row])
        lo, hi = map(int, b["wallet_offsets"][row:row + 2])
        assert dict(zip(map(tuple, b["wallet_keys"][lo:hi].tolist()),
                        map(tuple, b["wallet_counts"][lo:hi].tolist()), strict=True)) == GOLDEN_BALANCES
    for identity, clocks, valid in ((REVOKE_ID, (30, 20, 30, 35), False),
                                    (RESTORE_ID, (45, 40, 45, 48), True)):
        rows = np.flatnonzero((b["kinds"] == 1) & (b["identities"][:, 0] == identity))
        assert rows.size == 1
        row = int(rows[0])
        assert tuple(b["clocks"][row]) == clocks
        assert tuple(b["identities"][row]) == (identity, FX_SOURCE, FX_SEQUENCE + int(valid))
        assert bool(b["valid"][row]) is valid
    for snapshot_history in (history, deepcopy(history)):
        for name, array in snapshot_history.buffers.items():
            np.testing.assert_array_equal(array, b[name])
            assert not array.flags.writeable
            with pytest.raises(ValueError):
                array.setflags(write=True)
    assert_owned_readonly(native)


def test_n05_zero_buckets_and_offsetting_debt_use_account_masks():
    value = zero_and_debt_request()
    result = invoke("N05-zero-versus-debt", endpoint().simulate, financial_request=value)
    native, history = result.native, result.observation_history
    expected = {(account, currency): counts for account, currency, counts in value.opening_balances}
    assert balances(native) == expected
    assert result.nav is None and native.status == "UNPRICEABLE"
    assert native.accepted_operations == native.posting_count == 0
    assert native.account_ids.tolist() == [0, 1, 2]
    assert native.account_nav_valid.tolist() == [True, False, False]
    assert native.account_nav[0] == 1000
    assert any("MissingFx" in issue for issue in native.valuation_issues)
    assert validity(native) == {(1, REVOKE_ID, FX_SOURCE, FX_SEQUENCE): (20, 30, 35, 2, 5)}
    assert history is not None and history.complete
    b = history.buffers
    before = grid(history, 29)
    assert b["valid"][before] and b["nav"][before] == 3100
    for at in (30, 35):
        row = grid(history, at)
        assert not b["valid"][row] and np.isnan(b["nav"][row])
        lo, hi = map(int, b["account_offsets"][row:row + 2])
        assert b["account_ids"][lo:hi].tolist() == [0, 1, 2]
        assert b["account_valid"][lo:hi].tolist() == [True, False, False]
        assert b["account_nav"][lo] == 1000
        assert np.isnan(b["account_nav"][lo + 1:hi]).all()
    assert_owned_readonly(native)


def test_n07_share_tombstone_survives_underlying_refresh():
    result = invoke("N07-direct-share-tombstone", endpoint().simulate,
                    financial_request=transport(share_request(), "mapping"))
    native, history = result.native, result.observation_history
    assert balances(native) == {(0, 0): (100000, 0, 0, 0, 0, 0, 0), (0, 2): (1, 0, 0, 0, 0, 0, 0)}
    assert result.nav is None and native.status == "UNPRICEABLE"
    assert native.posting_count == native.accepted_operations == 0
    assert validity(native) == {
        (1, RESTORE_ID, FX_SOURCE, FX_SEQUENCE + 1): (40, 45, 48, 3, 0),
        (2, REVOKE_ID, FX_SOURCE, FX_SEQUENCE): (20, 30, 35, 2, 5),
    }
    assert history is not None and history.complete
    b = history.buffers
    row = grid(history, 29)
    assert b["valid"][row] and b["nav"][row] == 1125
    for at in (30, 44, 45, 50):
        row = grid(history, at)
        assert not b["valid"][row] and np.isnan(b["nav"][row])
    assert_owned_readonly(native)


@pytest.mark.parametrize("case", PROVENANCE_CASES)
def test_n08_rejected_provenance_preserves_committed_prefix(case):
    import _quantbt_native as native

    value = transport(rejected_provenance(case), "envelope")
    with pytest.raises(ValueError) as caught:
        invoke("N08-" + case, native.run_financial_account_v1, value)
    if case in ("sequence_reused", "event_conflict"):
        assert not hasattr(caught.value, "quantbt_financial_partial")
        return
    partial = caught.value.quantbt_financial_partial
    assert partial.status == "INCOMPLETE" and partial.lifecycle_status == "CARRY_INCOMPLETE"
    assert balances(partial) == GOLDEN_BALANCES
    assert partial.accepted_operations == 1 and partial.last_committed_operation == 1
    assert partial.posting_count == 3 and partial.audit_posting_rows == 3
    assert partial.carry_observations == 1
    assert validity(partial) == {(1, REVOKE_ID, FX_SOURCE, FX_SEQUENCE): (20, 30, 35, 2, 5)}
    assert partial.carry_trace.reshape(-1, 9)[:, 0].tolist() == [REVOKE_ID]
    assert partial.observation_history is not None and not partial.observation_history.complete
    assert_owned_readonly(partial)


def test_n07_n14_financial_owner_rejects_legacy_rewind_and_owns_output():
    import _quantbt_native as native

    owner = invoke_owner("N07-N14-financial-owner", native.NativeFeedbackSessionCore.from_financial_request,
                   transport(owner_request(), "envelope"))
    refusals = {}
    try:
        for name, method, args in (("reset", owner.reset, ()),
                                   ("checkpoint", owner.checkpoint, ("fxnative165", b"synthetic"))):
            try:
                method(*args)
            except (ValueError, RuntimeError) as error:
                refusals[name] = str(error)
            else:
                refusals[name] = None
        decisions = []
        for _ in range(16):
            observation = owner.advance_orders()
            if observation is None:
                break
            decisions.append(observation.received_at)
            owner.submit_orders(())
        else:
            snapshot("N07-N14-owner-unfinished", {"rewind_refusals": refusals,
                     "decision_clocks": decisions})
            raise AssertionError("registered tiny owner exceeded 16 decision advances")
        output = owner.financial_result()
        again = owner.financial_result()
        snapshot("N07-N14-owner-terminal", {"native": output, "repeat": again,
                 "rewind_refusals": refusals, "decision_clocks": decisions})
    finally:
        owner.close()
    with pytest.raises(RuntimeError, match="closed"):
        owner.advance_orders()
    assert refusals["reset"] and refusals["checkpoint"]
    assert 4 in decisions and 31 in decisions and 49 in decisions
    assert balances(output) == balances(again) == GOLDEN_BALANCES
    assert output.nav == again.nav == pytest.approx(1000.96, rel=0, abs=1e-12)
    np.testing.assert_array_equal(output.fx_validity_ids, again.fx_validity_ids)
    assert not np.shares_memory(output.fx_validity_ids, again.fx_validity_ids)
    assert_owned_readonly(output)
    # The cap is a frozen roster assertion, not a second runtime debit counter.
    assert PUBLIC_CALL_LIMIT == len(MALFORMED_CASES) + len(GOLDEN_CASES) + len(PROVENANCE_CASES) + 5
