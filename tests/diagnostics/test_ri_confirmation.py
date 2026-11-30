"""Fixed-look RI engineering controls on synthetic evidence only."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from threading import Event

import numpy as np
import pandas as pd
import pytest

from quantbt.diagnostics.access import AccessPolicy, AccessWitness
from quantbt.diagnostics.decisions.confirmation import DAY_NS, ConfirmationLedger, ConfirmationPlan, ConfirmationRights
from quantbt.diagnostics.decisions.confirmation import ConfirmationSource, FrozenConfirmationHistory
from quantbt.diagnostics.decisions.confirmation_results import (
    PROTOCOL, ConfirmationArm, MissingConfirmationArm, analyze_pair,
)
from quantbt.diagnostics.decisions.contracts import FoldSlot
from quantbt.mode5.dossier.records import Record
from quantbt.optimization.meta_selection.regime_gate import Mode4EfficiencyGateV1


def utc(text):
    return pd.Timestamp(text, tz="UTC").value


def freeze(archive, payload=b"registered synthetic archive", *, role="synthetic"):
    archive.mkdir()
    (archive / "market.csv").write_bytes(payload)
    end, ready = utc("2022-07-31") + 1, utc("2022-08-03")
    slots = tuple(FoldSlot(str(i), utc(start), utc(stop) + 1) for i,(start, stop) in enumerate((
        ("2022-05-01", "2022-05-31"), ("2022-06-01", "2022-06-30"), ("2022-07-01", "2022-07-31"))))
    witness = AccessWitness("ri-synthetic-confirmation-fixture", role, utc("2020-01-01"), end, ready)
    plan = ConfirmationPlan(PROTOCOL, ConfirmationSource(witness, "synthetic-test-v1", sha256(payload).hexdigest(),
        "market.csv", len(payload)), ready-DAY_NS, ready, "fixture data owner", "fixture researcher",
        "rehearsal monitor", "X", slots)
    access = AccessPolicy("ri-fixture-grant", (role,), (witness.manifest_id,), ready,
                          "diagnostic" if plan.synthetic else "independent_validation")
    return plan, ConfirmationRights(access, ready-DAY_NS, ready+DAY_NS)


def retain(name, record):
    directory = os.environ.get("QUANTBT_RI_REHEARSAL_RECEIPTS")
    if directory:
        with (Path(directory) / f"{name}.json").open("x") as output:
            output.write(record.payload + "\n")


def never_read(*_):
    pytest.fail("blocked authority reached the outcome reader")


@pytest.fixture(scope="module")
def public_pair(tmp_path_factory):
    from quantbt.backends._native_event_rust import probe_native_event_rust_extension
    from tests.meta_selection import pre_e06_02_support as fixture

    if not probe_native_event_rust_extension().executable:
        pytest.skip("the explicit Rust order owner requires a compatible native wheel")
    source = fixture.tape("order_commands", end="2022-07-31")
    payload = source.to_csv(index_label="timestamp").encode()
    space = tmp_path_factory.mktemp("ri-confirmation-public")
    archive = space / "archive"
    plan, rights = freeze(archive, payload)
    ledger = ConfirmationLedger(space)
    retain("synthetic-registration", Record.of(dict(plan=plan.identity, rights=rights.identity,
        protocol=plan.protocol.identity, source=plan.source.identity, source_sha256=plan.source.source_sha256,
        cutoff_ns=plan.cutoff_ns, origins=[s.__dict__ for s in plan.origins], synthetic=True)))
    originals = {}

    def run(arm, raw, history):
        assert raw == payload
        data = pd.read_csv(BytesIO(raw), index_col="timestamp", parse_dates=["timestamp"], float_precision="round_trip")
        owner = fixture.endpoint("order_commands", data, "active", start="2022-05-01")
        config = owner.config
        financial = config.wfo_execution_config
        facade = dict(financial.metadata["event_driven_facade"], backend="rust")
        owner = type(owner)(replace(config, wfo_execution_config=replace(financial, native_backend="rust",
            metadata=dict(financial.metadata, event_driven_facade=facade))))
        gate = Mode4EfficiencyGateV1(plan.identity) if arm == "C1" else None
        ctx = fixture.MetaHistoryContext(history, plan.source.witness.manifest_id, plan.instrument, "1D",
                                         "ri-confirmation-rehearsal", clock=fixture.replay_clock, regime_gate=gate)
        result = owner.backtest(data=data, param_ranges=fixture.RANGES, meta_history=ctx)
        # May's evaluation revision is already mature by the July decision.
        # The original observer still returns it while the fit snapshot excludes it.
        meta = result.metadata["walk_forward"]["meta_selection"]
        assert len(meta["observed_revisions"]) == 3
        assert meta["observed_revisions"][0].revision_available_at < pd.Timestamp("2022-06-30", tz="UTC")
        assert all(not row["training_revision_ids"] for row in meta["records"])
        assert all(not snapshot.revisions for snapshot in meta["snapshots"])
        originals[arm] = ConfirmationArm(result, f"ri-test-original/{arm}")
        return originals[arm]

    looked = ledger.run(plan, rights, now_ns=plan.cutoff_ns, archive=archive, execute_arm=run)
    retain("synthetic-complete-pair", looked)
    return plan, rights, archive, ledger, looked, originals


def test_public_native_pair_retains_exact_paths_and_confirmatory_support(public_pair):
    plan, rights, _, ledger, looked, originals = public_pair
    result = looked.data["result"]
    assert looked.data["synthetic"] and result["paired_groups"] == 3
    assert result["verdict"] == "INCONCLUSIVE"
    assert result["reason"] == "INSUFFICIENT_PREDECLARED_GROUP_SUPPORT", result["arms"]
    assert result["interval_usd"] is None and result["net_terminal_delta_usd"] == 0.0
    for arm, original in originals.items():
        retained = result["arms"][arm]
        assert retained["status"] == "OBSERVED"
        assert retained["decisions"]["observer_attempts"] > 0
        assert len(retained["decisions"]["trials"]) == 24
        assert len(retained["account"]["original_fills"]) == len(original.result.fills) > 0
        assert retained["account"]["fee_total"] == pytest.approx(original.result.fees.sum())
        assert retained["account"]["funding_total"] == pytest.approx(original.result.funding.sum())
        np.testing.assert_array_equal(retained["account"]["equity"], original.result.equity)
    assert ledger.read(plan, rights, now_ns=plan.cutoff_ns) == looked
    with pytest.raises(PermissionError, match="ineligible"):
        ledger.seal_review(plan, rights, None, now_ns=plan.cutoff_ns, authenticate=None)


@pytest.mark.parametrize("failed", [False, True])
def test_missing_or_failed_arm_preserves_the_other_original(public_pair, tmp_path, failed):
    plan, rights, archive, _, _, originals = public_pair

    def run(arm, *_):
        if arm == "C0":
            return originals[arm]
        if failed:
            raise RuntimeError("synthetic worker failure")
        raise MissingConfirmationArm("synthetic source has no C1 outcome")

    ledger = ConfirmationLedger(tmp_path)
    looked = ledger.run(plan, rights, now_ns=plan.cutoff_ns, archive=archive, execute_arm=run)
    retain("synthetic-failed-arm" if failed else "synthetic-missing-arm", looked)
    result = looked.data["result"]
    assert result["paired_groups"] == 0 and result["arms"]["C0"]["account"]["original_fills"]
    assert result["net_terminal_delta_usd"] is None and result["interval_usd"] is None
    assert result["arms"]["C1"]["status"] == ("FAILED" if failed else "MISSING")
    assert len(result["groups"]) == 3 and all(row["delta_usd"] is None for row in result["groups"])


def test_terminal_loss_is_measured_economics(public_pair, tmp_path):
    plan, rights, archive, _, _, originals = public_pair
    # Inject a known terminal account mark into an explicitly synthetic
    # reader fixture. Leave the separate existing Rust rehearsal untouched.
    original = originals["C1"].result
    equity, returns = original.equity.copy(), original.returns.copy()
    equity.iloc[-1] = 0.0
    returns.iloc[-1] = -1.0
    terminal = replace(original, equity=equity, returns=returns, liquidated=True, liquidation_bar=len(equity)-1)
    ledger = ConfirmationLedger(tmp_path)
    looked = ledger.run(plan, rights, now_ns=plan.cutoff_ns, archive=archive,
        execute_arm=lambda arm,*_: originals[arm] if arm == "C0" else ConfirmationArm(terminal, "synthetic/adverse"))
    retain("synthetic-terminal-loss", looked)
    result = looked.data["result"]
    assert result["groups"][-1]["arms"]["C1"]["account"]["closing"] == 0.0
    assert result["net_terminal_delta_usd"] == -float(original.equity.iloc[-1])
    assert result["paired_groups"] == 3 and result["verdict"] == "DETRIMENTAL_WITHIN_SCOPE"


def test_second_look_rename_changed_plan_and_stale_read_are_refused(public_pair):
    plan, rights, archive, ledger, looked, _ = public_pair
    with pytest.raises(PermissionError, match="already spent"):
        ledger.run(plan, rights, now_ns=plan.cutoff_ns, archive=archive, execute_arm=never_read)
    changed = replace(plan, researcher="renamed research run")
    with pytest.raises(PermissionError, match="already spent"):
        ledger.run(changed, rights, now_ns=plan.cutoff_ns, archive=archive, execute_arm=never_read)
    with pytest.raises(PermissionError, match="another plan"):
        ledger.read(changed, rights, now_ns=plan.cutoff_ns)
    with pytest.raises(PermissionError, match="expired"):
        ledger.read(plan, rights, now_ns=rights.expires_ns)
    with pytest.raises(ValueError, match="one look"):
        replace(plan, look=2)
    altered = Record.of(plan.protocol.data | {"materiality_usd": 1})
    with pytest.raises(PermissionError, match="changed thresholds"):
        ledger.read(replace(plan, protocol=altered), rights, now_ns=plan.cutoff_ns)
    assert ledger.read(plan, rights, now_ns=plan.cutoff_ns) == looked


def test_uncovered_or_premature_access_does_not_book(tmp_path):
    archive = tmp_path / "archive"
    plan, rights = freeze(archive)
    ledger = ConfirmationLedger(tmp_path)
    for access in (replace(rights.access, manifests=("other",)), replace(rights.access, roles=("development",)),
                   replace(rights.access, cutoff_ns=plan.cutoff_ns+1)):
        with pytest.raises(PermissionError, match="exact manifest"):
            ledger.run(plan, replace(rights, access=access), now_ns=plan.cutoff_ns, archive=archive, execute_arm=never_read)
    with pytest.raises(PermissionError, match="premature"):
        ledger.run(plan, rights, now_ns=plan.cutoff_ns-1, archive=archive, execute_arm=never_read)
    changed_grant_time = replace(rights, issued_ns=plan.registered_ns-1)
    with pytest.raises(PermissionError, match="grant"):
        ledger.run(plan, changed_grant_time, now_ns=plan.cutoff_ns, archive=archive, execute_arm=never_read)
    assert not list(tmp_path.glob("*.start.json"))


def test_overlap_split_identity_and_development_role_are_refused(tmp_path):
    plan, _ = freeze(tmp_path / "archive")
    with pytest.raises(ValueError, match="overlapping"):
        replace(plan, origins=(plan.origins[0], replace(plan.origins[0], fold_id="1")))
    with pytest.raises(ValueError, match="distinct"):
        replace(plan, origins=(plan.origins[0], plan.origins[0]))
    source = AccessWitness("other", "development", utc("2019-01-01"), utc("2020-01-02"), utc("2020-02-01"))
    with pytest.raises(PermissionError, match="overlap"):
        replace(plan, development=(source,), selection_revision_ids=("a"*64,))
    source = AccessWitness("other", "independent_holdout", utc("2018-01-01"), utc("2018-12-31"), utc("2019-01-01"))
    with pytest.raises(PermissionError, match="development role"):
        replace(plan, development=(source,), selection_revision_ids=("a"*64,))
    valid_dev = replace(source, role="development")
    planned = replace(plan, development=(valid_dev,), selection_revision_ids=("a"*64,))
    with pytest.raises(PermissionError, match="training revision roster"):
        FrozenConfirmationHistory(planned, ())


def test_tampered_archive_spends_attempt_and_receipt_detects_tamper(tmp_path):
    archive = tmp_path / "archive"
    plan, rights = freeze(archive)
    (archive / "market.csv").write_bytes(b"a different synthetic file!")
    ledger = ConfirmationLedger(tmp_path)
    with pytest.raises(ValueError, match="byte count|length|SHA|hash|digest|size"):
        ledger.run(plan, rights, now_ns=plan.cutoff_ns, archive=archive, execute_arm=never_read)
    failed = ledger.read(plan, rights, now_ns=plan.cutoff_ns)
    assert failed.data["status"] == "FAILED"
    retain("synthetic-archive-integrity-failure", failed)
    with pytest.raises(PermissionError, match="already spent"):
        ledger.run(plan, rights, now_ns=plan.cutoff_ns, archive=archive, execute_arm=never_read)
    end, = tmp_path.glob("*.end.json")
    end.write_bytes(end.read_bytes().replace(b'"FAILED"', b'"SEALED"'))
    with pytest.raises(ValueError, match="integrity"):
        ledger.read(plan, rights, now_ns=plan.cutoff_ns)


def _independent_fixture_grant(plan, rights):
    owner = Record.of(dict(schema="quantbt.ri.untouched_attestation.v1", signer=plan.owner,
        plan_id=plan.identity, source_id=plan.source.identity, untouched=True, prior_outcome_looks=0,
        no_development_selection=True))
    reviewer = Record.of(dict(schema="quantbt.ri.independent_admission.v1", signer=plan.reviewer,
        plan_id=plan.identity, source_id=plan.source.identity, grant_id=rights.access.identity,
        issued_ns=rights.issued_ns, expires_ns=rights.expires_ns, owner_receipt_id=owner.identity,
        independent_of_policy_selection_and_outcomes=True))
    return replace(rights, owner_receipt=owner, reviewer_receipt=reviewer)


def _seal_fixture_terminal(ledger, plan, rights):
    # Seed fixture metadata directly. No archive or evaluator is involved.
    name, booking = ledger._booking(plan, rights)
    with ledger._store() as descriptor:
        ledger._seal(descriptor, name + ".start.json", booking)
        terminal = ledger._seal(descriptor, name + ".end.json", booking | {
            "status": "SEALED", "scope": "INDEPENDENT_REVIEW_REQUIRED", "result": {"verdict": "INCONCLUSIVE"},
        })
    reviewed = Record.of(dict(schema="quantbt.ri.independent_confirmation_review.v1", signer=plan.reviewer,
        plan_id=plan.identity, look_receipt_id=terminal.identity, verdict="INCONCLUSIVE"))
    return name, terminal, reviewed


def test_independent_requires_authenticated_external_owner_and_reviewer(tmp_path):
    archive = tmp_path / "archive"
    plan, rights = freeze(archive, role="independent_holdout")
    ledger = ConfirmationLedger(tmp_path)
    now = plan.cutoff_ns
    with pytest.raises(PermissionError, match="authenticated"):
        ledger.run(plan, rights, now_ns=now, archive=archive, execute_arm=never_read)
    exact = _independent_fixture_grant(plan, rights)
    owner, reviewer = exact.owner_receipt, exact.reviewer_receipt
    with pytest.raises(PermissionError, match="authenticated"):
        ledger.run(plan, exact, now_ns=now, archive=archive, execute_arm=never_read)
    trusted_fixture = {owner.identity: plan.owner, reviewer.identity: plan.reviewer}

    def authenticate(receipt):
        return trusted_fixture.get(receipt.identity)

    prior_look = Record.of(owner.data | {"prior_outcome_looks": 1})
    amended = replace(exact, owner_receipt=prior_look)
    with pytest.raises(PermissionError, match="authenticated"):
        amended.require(plan, now, authenticate)
    exact.require(plan, now, authenticate)
    with pytest.raises(ValueError, match="independently"):
        replace(plan, reviewer=plan.researcher)
    assert not list(tmp_path.glob("*.start.json"))

    # Simulate an already-sealed metadata receipt to check signer binding.
    # This test leaves the fixture archive unopened.
    _, terminal, reviewed = _seal_fixture_terminal(ledger, plan, exact)
    altered = Record.of(reviewed.data | {"look_receipt_id": "b"*64})
    trusted_fixture[reviewed.identity] = plan.reviewer
    with pytest.raises(PermissionError, match="exact evaluation"):
        ledger.seal_review(plan, exact, altered, now_ns=now, authenticate=authenticate)
    seal = ledger.seal_review(plan, exact, reviewed, now_ns=now, authenticate=authenticate)
    assert seal.data["review_receipt_id"] == reviewed.identity
    assert seal.data["look_receipt_id"] == terminal.identity
    with pytest.raises(PermissionError, match="expired"):
        ledger.seal_review(plan, exact, reviewed, now_ns=exact.expires_ns, authenticate=authenticate)
    replacement = replace(exact, expires_ns=exact.expires_ns + DAY_NS)
    with pytest.raises(PermissionError, match="exact authenticated"):
        ledger.seal_review(plan, replacement, reviewed, now_ns=exact.expires_ns, authenticate=authenticate)
    renewed_admission = Record.of(reviewer.data | {"expires_ns": replacement.expires_ns})
    trusted_fixture[renewed_admission.identity] = plan.reviewer
    renewed = replace(replacement, reviewer_receipt=renewed_admission)
    renewed.require(plan, exact.expires_ns, authenticate)
    with pytest.raises(PermissionError, match="bound to another plan, source or grant"):
        ledger.seal_review(plan, renewed, reviewed, now_ns=exact.expires_ns, authenticate=authenticate)


def test_booking_refuses_ledger_replacement_during_authentication(tmp_path, monkeypatch):
    from quantbt.diagnostics.decisions import confirmation

    monkeypatch.setattr(confirmation, "open_root", never_read)
    archive = tmp_path / "archive"
    plan, grant = freeze(archive, role="independent_holdout")
    rights = _independent_fixture_grant(plan, grant)
    directory, detached = tmp_path / "ledger", tmp_path / "detached"
    directory.mkdir()
    ledger = ConfirmationLedger(directory)
    _seal_fixture_terminal(ledger, plan, rights)
    original = {path.name: path.read_bytes() for path in directory.iterdir()}

    def authenticate_and_replace(receipt):
        if receipt == rights.owner_receipt:
            directory.rename(detached)
            directory.mkdir()
            return plan.owner
        assert receipt == rights.reviewer_receipt
        return plan.reviewer

    with pytest.raises(PermissionError, match="ledger directory changed during booking"):
        ledger.run(plan, rights, now_ns=plan.cutoff_ns, archive=archive, execute_arm=never_read,
                   authenticate=authenticate_and_replace)
    assert not list(directory.iterdir())
    assert {path.name: path.read_bytes() for path in detached.iterdir()} == original


def test_booking_preserves_spent_claim_when_ledger_replaced_before_source_read(tmp_path, monkeypatch):
    from quantbt.diagnostics.decisions import confirmation

    monkeypatch.setattr(confirmation, "open_root", never_read)
    archive = tmp_path / "archive"
    plan, rights = freeze(archive)
    directory, detached = tmp_path / "ledger", tmp_path / "detached"
    directory.mkdir()
    ledger = ConfirmationLedger(directory)
    seal = ledger._seal

    def seal_and_replace(descriptor, name, data):
        result = seal(descriptor, name, data)
        if name.endswith(".start.json"):
            directory.rename(detached)
            directory.mkdir()
        return result

    monkeypatch.setattr(ledger, "_seal", seal_and_replace)
    with pytest.raises(PermissionError, match="ledger directory changed before confirmation source read"):
        ledger.run(plan, rights, now_ns=plan.cutoff_ns, archive=archive, execute_arm=never_read)
    assert not list(directory.iterdir())
    assert len(list(detached.glob("*.start.json"))) == 1
    assert len(list(detached.glob("*.end.json"))) == 1

    directory.rmdir()
    detached.rename(directory)
    assert ledger.read(plan, rights, now_ns=plan.cutoff_ns).data["status"] == "FAILED"
    with pytest.raises(PermissionError, match="already spent"):
        ledger.run(plan, rights, now_ns=plan.cutoff_ns, archive=archive, execute_arm=never_read)


@pytest.mark.parametrize("replacement", ("directory", "symlink", "absent"))
def test_review_refuses_replaced_ledger_and_can_use_exact_restore(tmp_path, monkeypatch, replacement):
    from quantbt.diagnostics.decisions import confirmation

    monkeypatch.setattr(confirmation, "open_root", never_read)
    archive = tmp_path / "archive"
    plan, grant = freeze(archive, role="independent_holdout")
    rights = _independent_fixture_grant(plan, grant)
    directory, detached, alternate = (tmp_path / name for name in ("ledger", "detached", "alternate"))
    directory.mkdir()
    alternate.mkdir()
    ledger = ConfirmationLedger(directory)
    name, terminal, reviewed = _seal_fixture_terminal(ledger, plan, rights)
    original = {path.name: path.read_bytes() for path in directory.iterdir()}
    review_path = name + ".review.json"
    trusted = {rights.owner_receipt.identity: plan.owner, rights.reviewer_receipt.identity: plan.reviewer,
               reviewed.identity: plan.reviewer}

    def authenticate_and_replace(receipt):
        if receipt == reviewed:
            directory.rename(detached)
            if replacement == "directory":
                directory.mkdir()
            elif replacement == "symlink":
                directory.symlink_to(alternate, target_is_directory=True)
        return trusted.get(receipt.identity)

    with pytest.raises(PermissionError, match="ledger directory changed during review"):
        ledger.seal_review(plan, rights, reviewed, now_ns=plan.cutoff_ns, authenticate=authenticate_and_replace)
    assert not (directory / review_path).exists() and not (alternate / review_path).exists()
    assert {path.name: path.read_bytes() for path in detached.iterdir()} == original

    if replacement == "directory":
        directory.rmdir()
    elif replacement == "symlink":
        directory.unlink()
    detached.rename(directory)
    def authenticate(receipt):
        return trusted.get(receipt.identity)

    assert ledger.read(plan, rights, now_ns=plan.cutoff_ns, authenticate=authenticate) == terminal
    with pytest.raises(PermissionError, match="already spent"):
        ledger.run(plan, rights, now_ns=plan.cutoff_ns, archive=archive, execute_arm=never_read,
                   authenticate=authenticate)
    saved = ledger.seal_review(plan, rights, reviewed, now_ns=plan.cutoff_ns, authenticate=authenticate)
    assert saved.data["look_receipt_id"] == terminal.identity and (directory / review_path).is_file()
    with pytest.raises(FileExistsError):
        ledger.seal_review(plan, rights, reviewed, now_ns=plan.cutoff_ns, authenticate=authenticate)


def test_registered_net_uncertainty_uses_all_origin_groups(tmp_path):
    plan, _ = freeze(tmp_path / "archive")
    start = pd.Timestamp("2022-05-01", tz="UTC")
    slots = tuple(FoldSlot(str(i), (start+pd.offsets.MonthBegin(i)).value,
                           (start+pd.offsets.MonthBegin(i+1)).value-DAY_NS+1) for i in range(12))
    end = slots[-1].stop_ns
    witness = replace(plan.source.witness, end_ns=end, ready_ns=end)
    plan = replace(plan, source=replace(plan.source,witness=witness), cutoff_ns=end)
    plan = replace(plan, origins=slots)
    decisions = {"trials": [], "dossier": {"payload": {"family_id": "test"}}, "complete": True}

    def arm(increment, dd):
        return {"status": "OBSERVED", "decisions": decisions, "account": {
            "initial_capital": 20000., "times_ns": [1], "closes": [[100.]], "max_drawdown": dd,
            "terminal_equity": 20000.+12*increment, "terminal_loss": False,
            "groups": [{"net_usd": increment} for _ in slots],
        }}

    passes = analyze_pair(plan, {"C0": arm(0., 0.01), "C1": arm(3., 0.015)})
    assert passes["net_terminal_delta_usd"] == 36. and passes["interval_usd"] == [36., 36.]
    assert passes["verdict"] == "SUPPORTS_WITHIN_SCOPE"
    fails = analyze_pair(plan, {"C0": arm(0., 0.01), "C1": arm(3., 0.05)})
    assert fails["verdict"] == "INCONCLUSIVE"
    immaterial = analyze_pair(plan, {"C0": arm(0., 0.01), "C1": arm(1., 0.015)})
    assert immaterial["verdict"] == "NO_MATERIAL_GAIN_WITHIN_SCOPE"
    negative = analyze_pair(plan, {"C0": arm(0., 0.01), "C1": arm(-3., 0.015)})
    assert negative["verdict"] == "DETRIMENTAL_WITHIN_SCOPE"


def test_inflight_contender_cannot_open_the_same_look(tmp_path):
    archive = tmp_path / "archive"
    plan, rights = freeze(archive)
    ledger = ConfirmationLedger(tmp_path)
    arms = []

    def run(arm, *_):
        arms.append(arm)
        with pytest.raises(PermissionError, match="already spent"):
            ledger.run(plan, rights, now_ns=plan.cutoff_ns, archive=archive, execute_arm=never_read)
        raise MissingConfirmationArm("fixture deliberately absent")

    result = ledger.run(plan, rights, now_ns=plan.cutoff_ns, archive=archive, execute_arm=run)
    assert arms == ["C0", "C1"]
    assert result.data["result"]["verdict"] == "NOT_EVALUABLE"


def test_interrupted_booking_survives_another_ledger_handle(tmp_path):
    archive = tmp_path / "archive"
    plan, rights = freeze(archive)
    ledger = ConfirmationLedger(tmp_path)
    contender = ConfirmationLedger(tmp_path)
    now = plan.cutoff_ns
    running, interrupt = Event(), Event()

    def fail_after_booking(arm, payload, history):
        assert arm == "C0" and payload == b"registered synthetic archive"
        assert len(tuple(tmp_path.glob("*.start.json"))) == 1
        running.set()
        assert interrupt.wait(timeout=10)
        raise KeyboardInterrupt("simulated interruption before terminal receipt")

    with ThreadPoolExecutor(max_workers=1) as pool:
        work = pool.submit(ledger.run, plan, rights, now_ns=now, archive=archive, execute_arm=fail_after_booking)
        try:
            assert running.wait(timeout=10)
            with pytest.raises(PermissionError, match="already spent"):
                contender.run(plan, rights, now_ns=now, archive=archive, execute_arm=never_read)
        finally:
            interrupt.set()
        with pytest.raises(KeyboardInterrupt, match="simulated interruption"):
            work.result(timeout=10)

    with pytest.raises(PermissionError, match="already spent"):
        contender.run(plan, rights, now_ns=now, archive=archive, execute_arm=never_read)
    with pytest.raises(FileNotFoundError):
        contender.read(plan, rights, now_ns=now)
    claim, = tmp_path.glob("*.start.json")
    retain("synthetic-spent-without-terminal", Record.of(dict(booking=json.loads(claim.read_bytes()),
           terminal=None, same_directory_retry_refused=True)))


def test_outcome_budget_failure_leaves_a_terminal_receipt(tmp_path, monkeypatch):
    from quantbt.diagnostics.decisions import confirmation

    archive = tmp_path / "archive"
    plan, rights = freeze(archive)
    now = plan.cutoff_ns
    ledger = ConfirmationLedger(tmp_path)
    monkeypatch.setattr(confirmation, "MAX_RECORD_BYTES", 2000)

    def oversized(*_):
        raise MissingConfirmationArm("oversized synthetic disposition " * 100)

    with pytest.raises(ValueError, match="receipt byte limit"):
        ledger.run(plan, rights, now_ns=now, archive=archive, execute_arm=oversized)
    assert ledger.read(plan, rights, now_ns=now).data["status"] == "FAILED"
    with pytest.raises(PermissionError, match="already spent"):
        ledger.run(plan, rights, now_ns=now, archive=archive, execute_arm=never_read)
