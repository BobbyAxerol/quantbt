"""AG-R020: a rejected FX fact keeps exactly the posted cash prefix.

Every expected count is worked out by hand from the inputs, never read back
from the engine. Quote quantum is 0.01 and base quantum is 1:

  opening                          cash 100000            base 0
  op 1, t=5,  buy 1 @ 100, fee 4   100000 -10000 -4 =  89996   base 1
  op 2, t=40, buy 2 @ 90,  fee 3    89996 -18000 -3 =  71993   base 3
  FX fact available t=45 (valid, or defective)
  op 3, t=46, sell 3 @ 110, fee 5   71993 +33000 -5 = 104988   base 0

Op 2 is posted while FX is revoked (t=30..45), so the prefix is not merely
"everything before the revocation". Op 3 is the suffix that must never post.
"""
import json

import pytest

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import ContractError
from quantbt.core.financial_replay import FinancialOperation
from tools.q121_runtime.fxnative165 import capture

from fxnative165_public_fixtures import (
    FX_SEQUENCE, FX_SOURCE, RESTORE_ID, REVOKE_ID, request, restored, revoked, transport,
)

ZERO = (0, 0, 0, 0, 0)
OPENING = 100000
PREFIX_POSTINGS = [
    [100000, 90000], [0, 1], [90000, 89996],
    [89996, 71996], [1, 3], [71996, 71993],
]
# The leg that leaves the account posts first: quote on a buy, base on a sell.
SUFFIX_POSTINGS = [[3, 0], [71993, 104993], [104993, 104988]]
# defect -> the one field that makes the restoring FX fact inadmissible
DEFECTS = {
    "old_quote": dict(economic_at=20),
    "source_changed": dict(source_id=FX_SOURCE + 1),
    "revision_regressed": dict(revision=1),
}


def fill(identity, at, side_lots, price, fee):
    side, lots = side_lots
    return FinancialOperation(
        operation_id=identity, source_event_id=identity, kind="spot_fill",
        payload=(0, 1, 0, side * lots), economic_at=at, available_at=at,
        price=price, fees=((0, fee, 700),),
    )


def story(fact, *, suffix_price="110"):
    operations = (fill(1, 5, (1, 1), "100", 4), fill(2, 40, (1, 2), "90", 3),
                  fill(3, 46, (-1, 3), suffix_price, 5))
    return request(operations=operations, events=(revoked(), fact))


def execute(value, route):
    if route == "public":
        return QuantBTEndpoint.fill_replay(
            accounting_backend="native_currency_v1", report_level="audit",
        ).simulate(financial_request=transport(value, "envelope")).native
    import _quantbt_native as native

    return native.run_financial_account_v1(transport(value, "envelope"))


def cash(native):
    keys = map(tuple, native.balance_keys.reshape(-1, 2).tolist())
    return dict(zip(keys, map(tuple, native.balance_counts.reshape(-1, 7).tolist()), strict=True))


def postings(native):
    return native.posting_counts.reshape(-1, 2).tolist()


def journal_cash(native):
    """Chain the quote rows: each must start where the previous one ended."""
    balance = OPENING
    for meta, (before, after) in zip(native.posting_metadata.reshape(-1, 7).tolist(),
                                     postings(native), strict=True):
        if meta[5] == 0:  # currency column
            assert before == balance
            balance = after
    return balance


@pytest.fixture
def synthetic_root(tmp_path, monkeypatch):
    root = (tmp_path / "fx-calls").resolve()
    monkeypatch.setattr(capture, "CAPTURE_ROOT", root)
    monkeypatch.setenv("Q121_FX_CAPTURE_ROOT", str(root))
    return root


@pytest.mark.parametrize("route", ("compiled", "public"))
def test_valid_fact_posts_the_whole_story(route):
    native = execute(story(restored()), route)
    assert native.accepted_operations == native.last_committed_operation == 3
    assert postings(native) == PREFIX_POSTINGS + SUFFIX_POSTINGS
    assert journal_cash(native) == 104988
    assert cash(native)[(0, 0)] == (104988, 0, *ZERO)
    assert cash(native).get((0, 1), (0, 0, *ZERO)) == (0, 0, *ZERO)
    assert native.nav == pytest.approx(1049.88, rel=0, abs=1e-12)
    assert native.fx_validity_ids.reshape(-1, 4).tolist() == [
        [1, RESTORE_ID, FX_SOURCE, FX_SEQUENCE + 1]]


@pytest.mark.parametrize("route", ("compiled", "public"))
@pytest.mark.parametrize("case", DEFECTS)
def test_rejected_fact_keeps_exact_prefix_and_no_suffix_cash(case, route):
    seen = []
    for suffix_price in ("110", "55"):
        with pytest.raises(ValueError) as caught:
            execute(story(restored(**DEFECTS[case]), suffix_price=suffix_price), route)
        message = str(caught.value)
        assert "FX witness" in message and f"failed_operation=Some({RESTORE_ID})" in message
        partial = caught.value.quantbt_financial_partial
        assert partial.status == "INCOMPLETE"
        assert partial.lifecycle_status == "CARRY_INCOMPLETE"
        assert partial.accepted_operations == partial.last_committed_operation == 2
        assert partial.posting_count == partial.audit_posting_rows == 6
        assert postings(partial) == PREFIX_POSTINGS
        assert journal_cash(partial) == 71993
        assert cash(partial) == {(0, 0): (71993, 0, *ZERO), (0, 1): (3, 0, *ZERO)}
        assert partial.capital_flows.size == 0
        # The last good FX authority is still the revocation, not the bad fact.
        assert partial.fx_validity_ids.reshape(-1, 4).tolist() == [
            [1, REVOKE_ID, FX_SOURCE, FX_SEQUENCE]]
        assert not partial.observation_history.complete
        seen.append((str(caught.value), partial.posting_metadata.tolist(), cash(partial)))
    # The unexecuted suffix cannot influence the partial account.
    assert seen[0] == seen[1]


def test_bad_capture_root_fails_before_the_engine(synthetic_root, monkeypatch, tmp_path):
    calls = []

    def engine(value):
        calls.append(value)
        return execute(value, "compiled")

    monkeypatch.setenv("Q121_FX_CAPTURE_ROOT", str(tmp_path / "wrong"))
    with pytest.raises(ValueError, match="explicit immutable synthetic capture root required") as setup:
        capture.invoke("setup", engine, story(restored(revision=1)))
    assert calls == []
    assert not hasattr(setup.value, "quantbt_financial_partial")
    assert not synthetic_root.exists() and not (tmp_path / "wrong").exists()

    monkeypatch.setenv("Q121_FX_CAPTURE_ROOT", str(synthetic_root))
    with pytest.raises(ValueError) as provenance:
        capture.invoke("provenance", engine, story(restored(revision=1)))
    assert len(calls) == 1
    assert "capture root" not in str(provenance.value)
    assert cash(provenance.value.quantbt_financial_partial)[(0, 0)] == (71993, 0, *ZERO)
    record = json.loads((synthetic_root / "call-000-result.json").read_text())
    assert record["status"] == "RAISED" and record["message"] == str(provenance.value)
    assert record["partial"]["fields"]["accepted_operations"] == 2


@pytest.mark.parametrize("fact", (restored(source_sequence=FX_SEQUENCE), revoked(payload=(1, 4))),
                         ids=("sequence_reused", "event_conflict"))
def test_contradictory_bundle_is_refused_with_no_account(fact):
    """Refused while reading the request: no engine account, so no partial."""
    with pytest.raises((ContractError, ValueError)) as caught:
        execute(story(fact), "compiled")
    assert "capture root" not in str(caught.value)
    assert not hasattr(caught.value, "quantbt_financial_partial")
