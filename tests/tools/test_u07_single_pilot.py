"""Pure controls for the single U07 successor; never stage or run an account."""
from base64 import urlsafe_b64encode
from contextlib import nullcontext
from copy import deepcopy
import csv
from hashlib import sha256
import io
import json
import sys
from types import SimpleNamespace as NS
from zipfile import ZipFile

import pytest

from tools.q121_runtime.pilot164 import u07 as c
from tools.q121_runtime.pilot164 import u07_guards as guards
from tools.q121_runtime.pilot164.artifact import verified_members
from tools.q121_runtime.pilot164.forecast import forecast


def grant():
    return dict(schema=c.ENTRY_SCHEMA, owner_approved=True, maximum_calls=1,
        selected=list(c.SELECTED), financial_selected=list(c.SELECTED),
        intent_count_before=62, manifest_sha256=c.MANIFEST_SHA,
        request_sha256=c.REQUEST_SHA, expected_sha256=c.EXPECTED_SHA,
        wheel_sha256=c.WHEEL_SHA, candidate_sha256=c.CANDIDATE_SHA,
        native_builds_authorized=0, prior_charged_seconds=c.PRIOR_CHARGE)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True))


def authored_wheel_owner(tmp_path, monkeypatch):
    """A complete local artifact seal for negative identity tests."""
    monkeypatch.setattr(c.legacy, "ROOT", tmp_path)
    source = tmp_path / "source.rs"
    source.write_bytes(b"// identity fixture\n")
    pins = tmp_path / "rust-pins.json"
    write_json(pins, {source.name: c.digest(source)})

    dist = "quantbt_native-0.4.4.dist-info"
    selected = {
        "_quantbt_native/__init__.py": b"# identity fixture\n",
        "_quantbt_native/_quantbt_native.so": b"not loaded",
    }
    members = selected | {f"{dist}/METADATA": b"Name: quantbt-native\nVersion: 0.4.4\n"}
    checksums = io.StringIO()
    writer = csv.writer(checksums)
    for name, raw in members.items():
        digest = urlsafe_b64encode(sha256(raw).digest()).decode().rstrip("=")
        writer.writerow((name, f"sha256={digest}", len(raw)))
    writer.writerow((f"{dist}/RECORD", "", ""))
    wheel = tmp_path / "authored.whl"
    with ZipFile(wheel, "x") as archive:
        for name, raw in members.items():
            archive.writestr(name, raw)
        archive.writestr(f"{dist}/RECORD", checksums.getvalue())

    wheel_sha = c.digest(wheel)
    build = tmp_path / "build.json"
    write_json(build, dict(status="PASS", source_unchanged=True, rust_pins_sha256=c.digest(pins),
        command=["maturin", "build", "--offline", "--locked", "--release"],
        output_wheels={wheel.name: wheel_sha}))
    candidate = tmp_path / "candidate.json"
    write_json(candidate, dict(build_receipt=build.name, wheel=wheel.name, wheel_sha256=wheel_sha,
        files={name: sha256(raw).hexdigest() for name, raw in selected.items()}))
    owner = NS(ROOT=tmp_path, PARENT=tmp_path, TARGET=tmp_path / "never-extracted",
        CANDIDATE=candidate, CANDIDATE_SHA=c.digest(candidate), WHEEL_SHA=wheel_sha,
        BUILD_SHA=c.digest(build), RUST_PINS_SHA=c.digest(pins), RUST_PIN_COUNT=1,
        REQUIRE_OUTPUT_SEAL=True, digest=c.digest, verify=c.verify)
    assert verified_members(owner=owner)[1:] == (selected, len(members) + 1, 1)
    return owner


def assert_wrong_wheel_identity(owner, field):
    before = {path.name: owner.digest(path) for path in owner.ROOT.iterdir()}
    setattr(owner, field, "0" * 64)
    message = {
        "CANDIDATE_SHA": "retained candidate receipt changed",
        "WHEEL_SHA": "exact retained wheel required",
        "BUILD_SHA": "successor output seal/build/source identity differs",
        "RUST_PINS_SHA": "successor output seal/build/source identity differs",
    }[field]
    with pytest.raises(ValueError, match=message):
        verified_members(owner=owner)
    assert not owner.TARGET.exists()
    assert {path.name: owner.digest(path) for path in owner.ROOT.iterdir()} == before


@pytest.fixture
def local_owner(tmp_path, monkeypatch):
    parent = tmp_path / "phase"
    lane = parent / "u07-fee-baseline-native-01"
    scratch = parent / "scratch" / lane.name
    for name, value in dict(ROOT=tmp_path, PARENT=parent, LANE=lane,
            SCRATCH=scratch, TARGET=scratch / "native", ENTRY=lane / "entry.json",
            PREPARATION=parent / "admission", PURE=parent / "pure").items():
        monkeypatch.setattr(c, name, value)
    monkeypatch.setattr(c.legacy, "ROOT", tmp_path)
    monkeypatch.delenv("Q121_FOUR_PILOT_COMMAND", raising=False)
    return c


def gate(role):
    child = c.LANE / "commands" / (role + "-01") / "receipt.json"
    parent = c.LANE / "guards" / (role + "-01") / "receipt.json"
    receipt = dict(status="PASS", role=role, entry_sha256=c.digest(c.ENTRY),
        boundary=dict(status="PASS_CONTRACT_ONLY_BOUNDARY") if role in {"pure", "cold"} else None)
    write_json(child, receipt)
    write_json(parent, dict(status="PASS", entry_sha256=c.digest(c.ENTRY),
        exit_code=0, stop_reason=None, child_receipt_sha256=c.digest(child)))
    return child, parent


def intent():
    return dict(native_calls=1,
        output=str((c.LANE / "commands/case-01").relative_to(c.ROOT)),
        binding=dict(key=c.SELECTED[0], request_sha256=c.REQUEST_SHA,
            expected_sha256=c.EXPECTED_SHA, native_wheel_sha256=c.WHEEL_SHA,
            entry_sha256=c.digest(c.ENTRY)))


def test_exact_singleton_grant_rebuilds_typed_sealed_successor():
    from tools.q121_runtime import u07164
    from tools.q121_runtime.campaign164_store import BlobStore
    from tools.q121_runtime.request164.preflight import validate_case

    c.validate_entry(grant())
    assert c.owner() is c
    assert c.SELECTED == c.FINANCIAL_SELECTED == ("U07-main-cancel-remainder",)
    assert c.MAX_CALLS == 1 and c.INTENT_COUNT_BEFORE == 62
    assert c.COLD_SELECTED == ("U04-cash-20", "U05-partial-one-lot",
        "U06-quota-grace-daily", "U07-main-cancel-remainder")
    indexed = c.cases()
    assert tuple(indexed) == c.SELECTED
    case, envelope, row = indexed[c.SELECTED[0]]
    original = next(x for x in u07164.original_cases() if x.key == case.key)
    rebuilt, _ = u07164.validate_successor(original, case)
    raw = c.archived_request_bytes(envelope)
    assert raw == c.archived_request_bytes(rebuilt)
    assert raw == BlobStore(c.MANIFEST.parent / "blobs").get(row["request_ref"])
    assert sha256(raw).hexdigest() == row["request_sha256"] == c.REQUEST_SHA
    assert raw != c.archived_request_bytes(validate_case(original))
    assert row["original_number"] == 28
    assert case.expected_json == original.expected_json
    expected = BlobStore(c.ROOT / row["expected_store"]).get(row["expected_ref"])
    assert expected == case.expected_json.encode()
    assert sha256(expected).hexdigest() == row["expected_sha256"] == c.EXPECTED_SHA
    assert len(envelope.handshake.required_capabilities) == 7


@pytest.mark.parametrize("field,value", [
    ("schema", "q121164.u04_u07.recovery_entry.v1"),
    ("owner_approved", False), ("maximum_calls", 2),
    ("selected", ["U04-cash-20"]),
    ("financial_selected", ["U07-main-cancel-remainder"] * 2),
    ("intent_count_before", 61), ("manifest_sha256", "0" * 64),
    ("request_sha256", "0" * 64), ("expected_sha256", "0" * 64),
    ("wheel_sha256", "0" * 64), ("candidate_sha256", "0" * 64),
    ("native_builds_authorized", 1), ("prior_charged_seconds", 0.0),
])
def test_grant_requires_every_exact_field_and_type(field, value):
    entry = grant()
    for bad in (entry | {field: value}, {k: v for k, v in entry.items() if k != field}):
        with pytest.raises(ValueError, match="exact one-case"):
            c.validate_entry(bad)
    aliases = dict(owner_approved=1, maximum_calls=True, intent_count_before=62.0,
        native_builds_authorized=False, selected=tuple(c.SELECTED),
        financial_selected=tuple(c.SELECTED))
    if field in aliases:
        with pytest.raises(ValueError, match="exact one-case"):
            c.validate_entry(entry | {field: aliases[field]})


@pytest.mark.parametrize("kind", ["request_ref", "expected_ref"])
def test_sealed_blob_byte_tamper_is_rejected(kind, monkeypatch):
    from tools.q121_runtime.campaign164_store import BlobStore

    row = next(r for r in json.loads(c.MANIFEST.read_text())["cases"] if r["key"] == c.SELECTED[0])
    original = BlobStore.get
    touched = []

    def changed(store, ref):
        raw = original(store, ref)
        if ref == row[kind]:
            touched.append(store.root)
            return raw + b" "
        return raw

    monkeypatch.setattr(BlobStore, "get", changed)
    with pytest.raises(ValueError, match="exact successor request/expectation"):
        c.cases()
    assert touched


@pytest.mark.parametrize("field", [None, "WHEEL_SHA", "CANDIDATE_SHA", "BUILD_SHA", "RUST_PINS_SHA"])
def test_exact_artifact_identity_is_checked_without_extraction(field, tmp_path, monkeypatch):
    if field is not None:
        assert_wrong_wheel_identity(authored_wheel_owner(tmp_path, monkeypatch), field)
        return

    owner = NS(**vars(c))
    owner.TARGET = tmp_path / "never-extracted"
    candidate, selected, members, pins = verified_members(owner=owner)
    assert candidate["wheel_sha256"] == c.WHEEL_SHA
    assert members == 6 and pins == 303
    assert len(selected) == 2
    assert c.EXTENSION_SHA in candidate["files"].values()
    assert {n: sha256(raw).hexdigest() for n, raw in selected.items()} == candidate["files"]
    assert not owner.TARGET.exists()
    assert list(tmp_path.iterdir()) == []


def test_single_graph_forecast_retains_full_output_and_metadata():
    from tools.q121_runtime import u07164

    original, = (case for case in u07164.original_cases() if case.key == c.SELECTED[0])
    case = u07164.successor(original)
    envelope, _ = u07164.validate_successor(original, case)
    observed = []
    report = forecast({case.key: (case, envelope, None)}, owner=NS(SELECTED=c.SELECTED,
        resources=lambda **kwargs: observed.append(kwargs)))
    row, = report["cases"]
    assert (row["key"], row["padded_snapshot_estimate"], row["commands"], row["opportunities"]) == (
        c.SELECTED[0], 137, 3, 2)
    assert row["requested_history"] is True
    assert report["output_forecast_bytes"] == row["complete_numeric_and_header_forecast_bytes"] == 256 * 1024
    assert report["command_failure_and_closing_metadata_forecast_bytes"] == 512 * 1024
    assert report["forecast_incremental_bytes"] == 768 * 1024
    assert observed == [{"forecast": 768 * 1024}]
    assert report["full_output_required"] is True
    assert report["status"] == "PASS_FORECAST_FITS_NOT_OBSERVED_OUTPUT"
    assert report["unexpected_growth"] == "STOP_PRESERVE_FULL_OUTPUT_REQUEST_SUCCESSOR_NOT_TRUNCATE"


@pytest.mark.parametrize("mutation", ["missing-child", "missing-parent", "child-entry",
    "parent-entry", "child-digest", "child-role", "status", "parent-result", "boundary"])
def test_gate_requires_current_role_bound_child_and_monitor(mutation, local_owner):
    write_json(c.ENTRY, grant())
    for role in ("pure", "cold"):
        child, parent = gate(role)
        c.require_gate(role)
        a, b = json.loads(child.read_text()), json.loads(parent.read_text())
        variants = [("child", {})]
        if mutation == "parent-result":
            variants = [("parent", {"exit_code": 1}), ("parent", {"exit_code": None}),
                ("parent", {"stop_reason": "guard stopped"})]
        elif mutation == "status":
            variants = [(side, {"status": "FAIL_RETAINED"}) for side in ("child", "parent")]
        elif mutation == "boundary":
            variants = [("child", {"boundary": value}) for value in (
                {}, {"status": "FAIL_RETAINED"})]
        for side, updates in variants:
            write_json(child, a)
            write_json(parent, b)
            if mutation == "missing-child":
                child.unlink()
            elif mutation == "missing-parent":
                parent.unlink()
            elif mutation in {"child-entry", "parent-entry"}:
                path, receipt = (child, a) if mutation == "child-entry" else (parent, b)
                write_json(path, receipt | {"entry_sha256": "0" * 64})
            elif mutation == "child-digest":
                child.write_text(child.read_text() + " ")
            elif mutation == "child-role":
                write_json(child, a | {"role": "probe"})
            else:
                write_json(child if side == "child" else parent, (a if side == "child" else b) | updates)
            # Isolate semantic failures from the independent byte-custody check.
            if child.exists() and parent.exists() and mutation != "child-digest":
                current = json.loads(parent.read_text())
                write_json(parent, current | {"child_receipt_sha256": c.digest(child)})
            with pytest.raises(ValueError, match="current-entry child and guard"):
                c.require_gate(role)


@pytest.mark.parametrize("state", ["intent", "uncertain"])
def test_old_rosters_and_second_or_uncertain_financial_slot_are_denied(state, local_owner):
    c.require_case(c.SELECTED[0], current="case-01")
    for key in (*c.COLD_SELECTED[:3], "U04-cash-19", "U07-future-update-not-active"):
        with pytest.raises(ValueError, match="roster/spent"):
            c.require_case(key, current="case-01")
    if state == "intent":
        write_json(c.LANE / "native-session-intents/01.json", {"uncertain": True})
    else:
        (c.LANE / "guards/case-01").mkdir(parents=True)
    with pytest.raises(ValueError, match="spent slot|uncertain prior"):
        c.require_case(c.SELECTED[0], current="case-02")


@pytest.mark.parametrize("field", ["key", "request_sha256", "expected_sha256",
    "native_wheel_sha256", "entry_sha256"])
def test_successor_intent_binds_every_identity(field, local_owner):
    write_json(c.ENTRY, grant())
    path = c.LANE / "native-session-intents/01.json"
    record = intent()
    write_json(path, record)
    guards.verify_intents(c, {"original_intent_pins": {}})
    changed = deepcopy(record)
    changed["binding"][field] = "U04-cash-20" if field == "key" else "0" * 64
    write_json(path, changed)
    with pytest.raises(ValueError, match="exact successor intent binding"):
        guards.verify_intents(c, {"original_intent_pins": {}})


def test_real_intents_are_immutable_but_registered_test_scratch_is_excluded(local_owner):
    write_json(c.ENTRY, grant())
    real = c.PARENT / "old/native-session-intents/01.json"
    fake = c.PARENT / "scratch/pytest/case/native-session-intents/01.json"
    write_json(real, {"spent": True})
    entry = {"original_intent_pins": guards.intent_pins(c)}
    write_json(fake, {"fake": True})
    assert guards.intent_pins(c) == entry["original_intent_pins"]
    guards.verify_intents(c, entry)
    write_json(fake, {"fake": "changed"})
    guards.verify_intents(c, entry)
    raw = real.read_bytes()
    real.write_bytes(raw + b" ")
    with pytest.raises(ValueError, match="spent original financial intent changed"):
        guards.verify_intents(c, entry)
    real.unlink()
    with pytest.raises(ValueError, match="spent original financial intent changed"):
        guards.verify_intents(c, entry)
    real.write_bytes(raw)
    path = c.LANE / "native-session-intents/01.json"
    write_json(path, intent())
    guards.verify_intents(c, entry)
    for patch in ({"native_calls": 2}, {"output": "phase/old/commands/case-01"}):
        write_json(path, intent() | patch)
        with pytest.raises(ValueError, match="exact successor intent binding"):
            guards.verify_intents(c, entry)
    write_json(path, intent())
    write_json(path.with_name("02.json"), intent())
    with pytest.raises(ValueError, match="unexpected/second"):
        guards.verify_intents(c, entry)
    path.with_name("02.json").unlink()
    path.rename(path.with_name("02.json"))
    with pytest.raises(ValueError, match="exact successor intent binding"):
        guards.verify_intents(c, entry)


def test_fixed_commands_require_all_prerequisites_and_never_retry(local_owner):
    write_json(c.ENTRY, grant())
    prerequisites = dict(pure=(), restore=("pure",), probe=("pure", "restore"),
        case=("pure", "restore", "probe"), cold=("pure", "restore", "probe", "case"))
    for role, required in prerequisites.items():
        name = role + "-01"
        key = c.SELECTED[0] if role == "case" else None
        for bad in (role + "-02", role + "01", "other-01"):
            with pytest.raises(ValueError, match="fixed one-case command"):
                c.before_command(role, bad, key)
        for prior in required:
            child = c.LANE / "commands" / (prior + "-01") / "receipt.json"
            raw = child.read_bytes()
            child.unlink()
            with pytest.raises(ValueError, match="current-entry child and guard"):
                c.before_command(role, name, key)
            child.write_bytes(raw)
        c.before_command(role, name, key)
        if role != "case":
            with pytest.raises(ValueError, match="case argument outside"):
                c.before_command(role, name, c.SELECTED[0])
        gate(role)
        with pytest.raises(ValueError, match="already spent"):
            c.before_command(role, name, key)
    with pytest.raises(ValueError, match="fixed one-case command"):
        c.before_command("recover", "recover-01", None)


@pytest.mark.parametrize("kind", ["command", "additional", "cumulative", "invalid"])
def test_time_budget_keeps_prior_charge_and_terminal_elapsed(kind, monkeypatch):
    c.validate_elapsed(c.PRIOR_CHARGE, 120)
    c.validate_elapsed(c.PRIOR_CHARGE + 480, 120)
    bad = dict(command=[(c.PRIOR_CHARGE, 120.001)],
        additional=[(c.PRIOR_CHARGE + 480, 120.001), (c.PRIOR_CHARGE + 600, 0.001)],
        cumulative=[(1199, 2)],
        invalid=[(0, 0), (c.PRIOR_CHARGE, -1), (float("nan"), 0),
            (float("inf"), 0), (c.PRIOR_CHARGE, float("nan")), (c.PRIOR_CHARGE, float("inf"))])
    if kind == "cumulative":
        monkeypatch.setattr(c, "PRIOR_CHARGE", 700.0)
        c.validate_elapsed(1080, 120)
    for prior, elapsed in bad[kind]:
        with pytest.raises(ValueError, match="time budget exceeded"):
            c.validate_elapsed(prior, elapsed)


def test_nonterminal_command_cannot_reset_ledger_or_hide_parent_duration(local_owner):
    write_json(c.LANE / "entry-timing.json", {"seconds": 2})
    out = c.LANE / "guards/pure-01"
    write_json(out / "entry.json", {})
    assert c.spent(current="pure-01") == c.PRIOR_CHARGE + 2
    with pytest.raises(ValueError, match="nonterminal command"):
        c.spent(current="restore-01")
    write_json(out / "receipt.json", {"seconds": 3})
    write_json(c.LANE / "commands/pure-01/receipt.json", {"seconds": 0.01})
    assert c.spent() == c.PRIOR_CHARGE + 5
    assert c.cleanup_command_seconds(2) == c.PRIOR_CHARGE + 3


@pytest.mark.parametrize("mutation", [None, "missing", "extra", "changed-history", "binding", "manifest-binding"])
def test_saved_packets_are_exact_historical_three_plus_bound_successor(mutation, local_owner, monkeypatch):
    write_json(c.ENTRY, grant())
    history = {}
    packets = []
    for name in ("u04-u07-native-02/commands/case-01", "u04-u07-native-03/commands/case-01",
            "u04-u07-native-03/commands/case-02"):
        path = c.PARENT / name / "full-output.json"
        write_json(path, {"saved": name})
        packets.append(path)
        history[str(path.relative_to(c.ROOT))] = c.digest(path)
    successor = c.LANE / "commands/case-01/full-output.json"
    write_json(successor, {"saved": "successor", "binding": intent()["binding"]})
    write_json(successor.parent/"binding.json", intent()["binding"])
    write_json(c.LANE / "native-session-intents/01.json", intent())
    gate("case")
    monkeypatch.setattr(c, "load_entry", lambda: {"original_intent_pins": {}})
    monkeypatch.setattr(c, "protected_history", lambda: history)
    assert c.saved_packets() == [*packets, successor]
    if mutation == "missing":
        successor.unlink()
    elif mutation == "extra":
        write_json(c.LANE / "commands/case-02/full-output.json", {})
    elif mutation == "changed-history":
        packets[0].write_text('{"changed":true}')
    elif mutation == "binding":
        write_json(successor.parent/"binding.json",intent()["binding"] | {"request_sha256":"0"*64})
    elif mutation == "manifest-binding":
        write_json(successor,{"binding":intent()["binding"] | {"entry_sha256":"0"*64}})
    if mutation is not None:
        with pytest.raises(ValueError, match="unbound or missing|saved account packet changed|not bound to its intent"):
            c.saved_packets()


def test_cleanup_counts_terminal_time_and_closing_allowance(local_owner):
    write_json(c.LANE/"entry-timing.json",{"seconds":2})
    c.validate_cleanup(c.PRIOR_CHARGE+600)
    for total in (c.PRIOR_CHARGE+605,c.PRIOR_CHARGE+601,float("nan"),float("inf"),1201):
        with pytest.raises(ValueError,match="cleanup aggregate budget"):
            c.validate_cleanup(total)
    write_json(c.LANE/"cleanup.json",{"aggregate_charged_seconds":c.PRIOR_CHARGE+35})
    assert c.spent()==c.PRIOR_CHARGE+35
    write_json(c.LANE/"cleanup.json",{"aggregate_charged_seconds":c.PRIOR_CHARGE+601})
    with pytest.raises(ValueError,match="cleanup aggregate budget"):
        c.spent()


def test_packet_store_is_a_whitelist_not_a_legacy_fallback(local_owner):
    for lane, command, store in (
        ("u04-u07-native-02", "case-01", "u04-u07-native-02"),
        ("u04-u07-native-03", "case-01", "u04-u07-native-03"),
        ("u04-u07-native-03", "case-02", "u04-u07-native-03"),
        (c.LANE.name, "case-01", c.LANE.name),
    ):
        packet = c.PARENT / lane / "commands" / command / "full-output.json"
        assert c.packet_store(packet) == c.PARENT / store / "blobs"
    for packet in (c.PARENT / "u04-u07-native-01/commands/case-01/full-output.json",
            c.PARENT / "u04-u07-native-03/commands/case-03/full-output.json",
            c.LANE / "commands/case-02/full-output.json", c.ROOT / "other/full-output.json"):
        with pytest.raises(ValueError, match="unadmitted saved packet"):
            c.packet_store(packet)


def test_new_entry_checks_source_history_coverage_and_sealed_inputs(local_owner, monkeypatch):
    source = c.ROOT / "tools/q121_runtime/pilot164/u07.py"
    source.parent.mkdir(parents=True)
    source.write_text("# synthetic one-case source pin\n")
    historical = c.PARENT / "old/receipt.json"
    write_json(historical, {"retained": True})
    base = c.PREPARATION / "historical-pins.json"
    delta = c.LANE / "historical-pins.json"
    write_json(base, {str(historical.relative_to(c.ROOT)): c.digest(historical)})
    write_json(delta, {})
    for name in ("MANIFEST", "CANDIDATE"):
        path = c.PARENT / (name.lower() + ".json")
        write_json(path, {"sealed": name})
        monkeypatch.setattr(c, name, path)
        monkeypatch.setattr(c, name + "_SHA", c.digest(path))
    entry = grant() | dict(source_pins={str(source.relative_to(c.ROOT)): c.digest(source)},
        original_intent_pins={}, historical_base_sha256=c.digest(base),
        historical_pins_sha256=c.digest(delta), historical_files=1)
    write_json(c.ENTRY, entry)
    assert c.load_entry() == entry
    for path in (source, historical, c.MANIFEST, c.CANDIDATE, base, delta):
        raw = path.read_bytes()
        path.write_bytes(raw + b" ")
        with pytest.raises(ValueError, match="pin differs|sealed request/candidate|historical .*changed"):
            c.load_entry()
        path.write_bytes(raw)
    write_json(c.ENTRY, entry | {"historical_files": 0})
    with pytest.raises(ValueError, match="historical coverage"):
        c.load_entry()


def test_init_anchors_inventory_history_and_original_intents_before_admission(local_owner, monkeypatch):
    source_pins = {}
    for name in c.HARNESS_DELTAS:
        path = c.ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# synthetic reviewed harness delta\n")
        source_pins[name] = "0" * 64
    for number in range(62):
        write_json(c.PARENT / "old/native-session-intents" / f"{number + 1:02}.json", {"spent": number})
    write_json(c.PURE / "entry.json", dict(source_pins=source_pins, intent_pins=guards.intent_pins(c)))
    monkeypatch.setattr(c, "PURE_ENTRY_SHA", c.digest(c.PURE / "entry.json"))
    base = c.PREPARATION / "historical-pins.json"
    inventory = c.PREPARATION / "inventory.json"
    write_json(base, {})
    write_json(inventory, {"historical_pins_sha256": c.digest(base)})
    write_json(c.PREPARATION / "cleanup.json", {"inventory_sha256": c.digest(inventory)})
    monkeypatch.setattr(c, "PREPARATION_CLEANUP_SHA", c.digest(c.PREPARATION / "cleanup.json"))
    monkeypatch.setattr(c, "resources", lambda **kwargs: pytest.fail("custody must fail before admission"))
    original_intent = c.PARENT / "old/native-session-intents/01.json"
    for path, message in ((inventory, "admission inventory changed"),
            (base, "admission historical base changed"), (original_intent, "exact62spent intents")):
        raw = path.read_bytes()
        path.write_bytes(raw + b" ")
        with pytest.raises(ValueError, match=message):
            c.init()
        path.write_bytes(raw)
        assert not c.LANE.exists() and not c.SCRATCH.exists()


def test_one_case_dispatch_and_cold_hooks_keep_explicit_owner(monkeypatch):
    from tools.q121_runtime.pilot164 import successor_run, u07_run, worker

    calls = []
    monkeypatch.setattr(worker, "main", lambda **kwargs: calls.append(("child", kwargs)) or 17)
    monkeypatch.setattr(successor_run, "main", lambda **kwargs: calls.append(("monitor", kwargs)) or 19)
    monkeypatch.setattr(sys, "argv", ["u07_run", "--child", "pure", "--name", "pure-01"])
    assert u07_run.main() == 17
    assert sys.argv[1:] == ["pure", "--name", "pure-01"]
    monkeypatch.setattr(sys, "argv", ["u07_run", "pure", "--name", "pure-01"])
    assert u07_run.main() == 19
    assert calls == [("child", {"owner": c, "tests": u07_run.TESTS}),
        ("monitor", {"owner": c, "child_module": "tools.q121_runtime.pilot164.u07_run"})]
    assert "tests/tools/test_u07_single_pilot.py" in u07_run.TESTS
    assert "tests/tools/test_u04_u07_successor.py" not in u07_run.TESTS
    assert c.CHILD_ENV["Q121_U07_SUCCESSOR_CONTEXT"] == c.CONTEXT_KEY
    old = {key: object() for key in c.COLD_SELECTED[:3]}
    new = {c.SELECTED[0]: object()}
    selected = []
    monkeypatch.setattr(c.legacy, "cases", lambda **kwargs: selected.append(kwargs) or old)
    monkeypatch.setattr(c, "cases", lambda: new)
    assert c.cold_cases() == old | new
    assert selected == [{"selected": c.COLD_SELECTED[:3]}]


def test_monitor_stops_on_retained_failure_before_starting_child(local_owner, monkeypatch):
    from tools.q121_runtime.pilot164 import successor_run

    write_json(c.ENTRY, grant())
    write_json(c.LANE / "guards/probe-01/receipt.json", {"status": "FAIL_RETAINED"})
    monkeypatch.setattr(c, "load_entry", lambda: grant())
    monkeypatch.setattr(c, "resources", lambda **kwargs: {"charged_command_seconds": c.PRIOR_CHARGE})
    monkeypatch.setattr(successor_run, "runtime_owner", lambda *args, **kwargs: nullcontext({"lock_fd": -1}))
    monkeypatch.setattr(successor_run.subprocess, "Popen", lambda *args, **kwargs: pytest.fail("child launch forbidden"))
    monkeypatch.setattr(sys, "argv", ["u07_run", "pure", "--name", "pure-01"])
    with pytest.raises(ValueError, match="prior failed command"):
        successor_run.main(owner=c, child_module="tools.q121_runtime.pilot164.u07_run")
    assert not (c.LANE / "guards/pure-01").exists()


def test_resource_paths_reject_symlink_and_parent_alias_before_sampling(local_owner, monkeypatch):
    real = c.ROOT / "real"
    real.mkdir()
    alias = c.ROOT / "alias"
    alias.symlink_to(real, target_is_directory=True)
    monkeypatch.setattr(guards.os, "statvfs", lambda *args: pytest.fail("sampling before path validation"))
    for field in ("LANE", "SCRATCH", "TARGET"):
        original = getattr(c, field)
        for path in (alias, alias / "nested"):
            monkeypatch.setattr(c, field, path)
            with pytest.raises(ValueError, match="unreviewed execution/staging path"):
                c.resources()
        monkeypatch.setattr(c, field, original)
