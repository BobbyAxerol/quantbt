"""Pinned U08 archive inputs; callers own the same-source pure gate and transport."""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from . import campaign164_store as store

BASE = ".maturin/q121-16-4/attempt-001"
OLD = BASE + "/u08-checkpoints-01"
SAVED = OLD + "/commands/saved-02"
FINAL = BASE + "/final-acceptance-01"
RECOVERY = FINAL + "/commands/tests-u02-cold-10"
REVIEW = ".maturin/q121-16-3/attempt-001/market-facts-review-v3.json"
MARKET = ".maturin/q121-16-3/attempt-001/market-pack/history-202001-202403"
AUTHORITY = "tools/q121_runtime/pilot164_request.py"
START, ENTRY, EXIT = 1641168000000000000, 1641171600000000000, 1641776400000000000
END, DAY, BOUNDARY = EXIT + 2, 86_400_000_000_000, 1641196800013000000
GRID = tuple(sorted(set(range(START + DAY, EXIT, DAY)) | {END, ENTRY, BOUNDARY - 1, BOUNDARY, BOUNDARY + 1}))
ENTRY_SHA = "59f3c202d12420b7864c89d602d7b243040a58f5cf5786ab67a77db2499a3f8f"
WHEEL = "b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b"
MANIFESTS = dict(zip(("039", "040", "041"), (
    "203d3c09dc086914b2da8918ecf63d88e8dcb14e6242b7734117a9153ebb393c",
    "d8a764f2550395bad0f8d5c52e36189a4e478f20036eddf5b78334705579dfc6",
    "c6c81302bb84c621f2fb59ad3d37367308e96d69fe0bda5ed9cf043577454123")))
REQUESTS = dict(zip(MANIFESTS, (
    "ab3aba60f7e38d546808cb2fdd67331fda7f93c13a4274ec9087c0121f9926d9",
    "3a16bdc092ee29efcec51738d4686fc8f47882c628109abd979360513e17d1f5",
    "504d606e7e59e56c622384cc7d0b28c9c95ed5e9c033d33ab25c7fde12d72e77")))
INTENTS = dict(zip(MANIFESTS, (
    "f1aa2e528c9d9834ffdfea56897fd5f70716785fbd01dd58e5e7df3726f4ed0c",
    "2ec7595718ba0826402a447f8ccc34c7bb206383af118452a4b74110389bd8e3",
    "c92a97493d544be6058f28c91e1b9eceb41e6adeb8f82adc9ffce65de742dec4")))
SAVED_HASHES = {
    "calendar-bundle.json": "29b9a24ba5fcca3961ed0ae84e52ca7518892f0aa9c0f12e5a51ab74f081d35a",
    "calendar-projection.json": "5498cb60f9591f0237e9854e520e418cbe4cf8779e7635ee06525e4bd59b1f9f",
    "calendar-panel.json": "0d371ee93a27d4a0478e85fa1af9b0283d03e98831c8d5c0e01b039cfaf36554",
    "shared-bundle.json": "46016b0871cafee455c352f2fc43acff93d1d279309ac258b91d218df83d3649",
    "shared-projection.json": "06c9b8c0037be11874a612f710494d9376a2ea734682e23a065c01c44f8cf956",
    "shared-panel.json": "1700e591ea0b616d6ac07649a4a698c10e466f5bd1c6542baaee40cf91c178b0",
    "receipt.json": "f3396354083a739a65af631c5467d76e2890686ca8f14de785d15a9e21f3896e",
    "readback.json": "bbd236ad8615d2228781f7bc44141145eae864225f381e6bdb63d36c2bc43f67"}
ANCHORS = {
    OLD + "/execution-entry-03.json": "4285c5c963df61013ceacca204492c1765edd6b273430808038c7c05ab8198e1",
    FINAL + "/entry-10.json": "e34c49bdc3652ff5a92f7bcb571b8a87d32305f9c61662645f358dc9f957efb5",
    RECOVERY + "/receipt.json": "4bba301a4904aba6c28ddc2712a913bfe64051890878843b66f5e20522cfb99a",
    RECOVERY + "/command.log": "8061d30d23b5c5346a7b785068c9bedd8da31ad3104c9aeec5cf56815e6451a1",
    RECOVERY + "/node-results.json": "8f5cdcc4ed6eca3e6e199cfcfd183269647d748d6d1a0bebf786e0ba5c6489ad",
    RECOVERY + "/junit.xml": "a25e6d1b4a7aaf84819ea1a72e3c79affb53616e45e17466b3a3c50f970e2456",
    REVIEW: "d3e23e4f0a7a8135fe1c4e3980ca92d6b664aa390191f0d2bced821b5bf9ad78"}
SOURCES = (AUTHORITY, "tools/q121_runtime/pilot164_policy.py", "tools/q121_runtime/pilot164_inputs.py",
           "tools/q121_runtime/final164/u02_successor.py", "tools/q121_runtime/wfo163_data.py",
           "tests/final_q121164/test_public_causality.py", "tests/final_q121164/test_saved_u02_recovery.py")
REQUEST_SCOPE = "OPAQUE_SEALED_FULL_REQUEST_HASH_NOT_DECLARATION_SUBSET_JSON_HASH"


def _read(root, name, expected=None, limit=4 * 1024**2):
    path = Path(name)
    store.require(not path.is_absolute() and ".." not in path.parts, "relative bounded input required")
    raw = store.read_file(Path(root) / path.parent, path.name, limit)
    store.require(expected is None or sha256(raw).hexdigest() == expected, "U08 input hash differs: " + name)
    return raw


def _json(root, name, expected=None):
    return store.json_object(_read(root, name, expected))


def input_pins(root):
    """Authenticate metadata and encoded bytes only, before any numeric decode."""
    root, pins = Path(root).absolute(), {}
    def take(name, expected=None, limit=4 * 1024**2):
        raw = _read(root, name, expected, limit)
        pins[name] = sha256(raw).hexdigest()
        return raw
    def blobs(manifest, folder):
        total = 0
        for role, ref in manifest["blobs"].items():
            store.validate_ref(ref, role)
            total += ref["raw_bytes"]
            store.require(ref["encoded_bytes"] <= 4 * 1024**2, "encoded packet budget exceeded")
            raw = take(folder + "/" + ref["encoded_sha256"] + ".blob", ref["encoded_sha256"], ref["encoded_bytes"])
            store.require(len(raw) == ref["encoded_bytes"], "encoded packet length differs")
        store.require(total <= 4 * 1024**2, "raw packet budget exceeded")
    for name, digest in ANCHORS.items():
        take(name, digest)
    for name, digest in SAVED_HASHES.items():
        take(SAVED + "/" + name, digest)
    old = _json(root, OLD + "/execution-entry-03.json", pins[OLD + "/execution-entry-03.json"])
    final = _json(root, FINAL + "/entry-10.json", pins[FINAL + "/entry-10.json"])
    for name in SOURCES:
        take(name, final["source_pins"][name])
    for row in old["packets"]:
        for name in (row["currency_authority"], "tools/q121_runtime/stage3164_native_inputs.py"):
            take(name, old["source_pins"][name])
        take(row["root"] + "/oracle.json", row["oracle_sha256"])
        for filename, digest in (("packet-manifest.json", row["manifest_sha256"]),
                                 ("stage3-native-extra.json", row["extra_sha256"])):
            m = store.json_object(take(row["root"] + "/" + filename, digest))
            folder = Path(m["store"]).relative_to(root).as_posix()
            store.require(folder.startswith(BASE + "/") and ".." not in Path(folder).parts, "unapproved original blob store")
            blobs(m, folder)
    for arm, digest in MANIFESTS.items():
        m = store.json_object(take(FINAL + "/accounts/" + arm + "/full-output.json", digest))
        intent = store.json_object(take(FINAL + "/native-session-intents/" + arm + ".json", INTENTS[arm]))
        binding = m["binding"]
        store.require(intent["binding"] == binding and binding["request_sha256"] == REQUESTS[arm]
                      and binding["entry_sha256"] == ENTRY_SHA and binding["native_wheel_sha256"] == WHEEL
                      and intent["output"] == FINAL + "/accounts/" + arm, "original producer/request binding differs")
        store.require(set(m["blobs"]) == {"arrays", "header"}, "closed funding blob roster required")
        blobs(m, FINAL + "/blobs")
    review = _json(root, REVIEW, pins[REVIEW])
    for kind in ("spot", "perpetual", "funding"):
        rows = [r for r in review["per_object"] if (r["kind"], r["month"]) == (kind, "2022-01")]
        store.require(len(rows) == 1, "exact reviewed January source required")
        filename = "ETHUSDT-" + ("fundingRate" if kind == "funding" else "1h") + "-2022-01.zip"
        name = MARKET + "/" + kind + "/" + filename
        take(name, rows[0]["archive_sha256"])
        checksum = take(name + ".CHECKSUM", limit=512).decode("ascii").split()
        store.require(checksum == [rows[0]["archive_sha256"], filename], "reviewed source checksum differs")
    return pins


def _plain(value):
    return json.loads(json.dumps(value, default=lambda v: dict(v), allow_nan=False))


def _project(result, arm, available_at_ns, *, currency, source_operations):
    import numpy as np
    from quantbt.backends.financial_observations import FinancialObservationHistory
    from .cold164.archives import ArchiveDeclaration, Revision
    from .cold164.checkpoints import CONVENTION, project_checkpoints
    from .cold164.packets import ColdPacket, freeze

    store.require(arm in MANIFESTS and currency == "USDT", "narrow source-bound funding currency required")
    store.require(type(available_at_ns) is int and available_at_ns >= END, "explicit retrospective availability required")
    native, history = result.native, result.observation_history
    owned = FinancialObservationHistory(buffers=history.buffers, header=history.header)
    owned.validate_native_schema()
    h = owned.buffers
    scalar_flow_count = getattr(native, "capital_flow_count", None)
    store.require((scalar_flow_count is None or type(scalar_flow_count) is int and scalar_flow_count == 0)
                  and isinstance(native.capital_flows, np.ndarray) and not np.ma.isMaskedArray(native.capital_flows)
                  and native.capital_flows.dtype == np.dtype("int64") and native.capital_flows.shape == (0,)
                  and type(source_operations) is tuple and not source_operations and not np.any(h["flow_counts"]),
                  "explicit native/buffer/source no-flow reconciliation required")
    request = dict(operations=[], carry_bundle=dict(events=[]), currencies=[0, 1], reporting_currency=0,
                   accounts=[0], as_of=END, observation_plan=dict(schema_version=1, capture_events=True,
                   opening_at=START, grid_times=list(GRID)))
    packet = ColdPacket(FINAL + "/accounts/" + arm, MANIFESTS[arm], None,
        {**{"history__" + k: v for k, v in h.items()}, "native__capital_flows": native.capital_flows},
        freeze(dict(history_header=dict(owned.header), native=dict(status=native.status,
                    carry_outstanding=native.carry_outstanding))), {}, freeze(request),
        freeze(dict(request_sha256=REQUESTS[arm], native_wheel_sha256=WHEEL)), {}, freeze(dict(request=REQUESTS[arm])))
    invalid = tuple(int(i) for i in np.flatnonzero(~h["valid"]))
    declaration = ArchiveDeclaration("q121166-u08-funding-retrospective", "funding" + arm,
        available_at_ns, (Revision("request", 0), Revision("native_nav", 0, (("request", 0),))),
        invalid, external_flows="ATTESTED_NONE")
    projection = project_checkpoints(packet, declaration, convention=CONVENTION)
    record = _plain(projection.record)
    store.require(h["valid"][-1] and float(native.nav) == float(h["nav"][-1]),
                  "retained native and closing full NAV differ")
    store.require(len(record["points"]) == len(set((START, *GRID))) == 13,
                  "actual checkpoint census differs from original-grid forecast13")
    record["sidecar"].update(history_header=_plain(owned.header), original_grid_times=list(GRID),
        original_operations=[], source_operations_authority=AUTHORITY,
        source_request_sha256=REQUESTS[arm], original_horizon=[START, END],
        source_packet_root=packet.root, packet_transport="quantbt.q121164.u04_u07.full_output.v1",
        projection_request_scope="SOURCE_QUALIFIED_DECLARATION_SUBSET_FROM_PINNED_FIXTURE_AND_SEALED_INTENT",
        source_request_binding_scope=REQUEST_SCOPE, projection_request_declaration=request,
        full_request_restored=False, declaration_reserialized_as_original_request=False,
        capital_flows_dtype="int64", capital_flows_shape=list(native.capital_flows.shape),
        native_capital_flow_rows=int(native.capital_flows.size // 6), native_scalar_flow_count=scalar_flow_count,
        capital_flow_count_authority="RETAINED_NATIVE_SIX_COLUMN_BUFFER_ROWS_AND_HISTORY_FLOW_COUNTS",
        capital_flows_dtype_authority="rust/native_event/src/financial_output.rs::capital_flows -> PyArray1<i64>")
    return record, owned


def _bundle(projection, arm, template, manifest, pins):
    from quantbt.diagnostics.apf.contracts import EvidenceBundle

    m, s = deepcopy(template["manifest"]), projection["sidecar"]
    m.pop("table_digest", None)
    m["key"] = dict(source_namespace=s["namespace"], producer_id="q121166-u08-funding-archive",
                    run_id="funding" + arm, revision=s["event_tape_sha256"])
    m["alpha"].update(family_id="funding", lineage_id="u02-fixed-lots-modeled-sensitivity",
        version_id=REQUESTS[arm], code_digest=pins["tests/final_q121164/test_public_causality.py"],
        parameter_binding=dict(kind="SCHEDULE", digest=REQUESTS[arm]))
    m["clock"].update(start_ns=START, end_ns=END, watermark_ns=END, available_at_ns=s["artifact_available_at_ns"])
    m["economics"].update(native_currency="USDT", risk_numeraire="USDT", flow_attestation=s["event_tape_sha256"])
    # Every economic dependency binds the actual numeric payload as well as its source.
    numeric = manifest["blobs"]["arrays"]["raw_sha256"]
    revisions = [dict(source_id="saved_" + role, revision=sha256(store.json_bytes([numeric, digest])).hexdigest(),
                     kind=role, depends_on=[], independent=True)
        for role, digest in (("fill", numeric), ("fee", manifest["blobs"]["header"]["raw_sha256"]),
                            ("carry", REQUESTS[arm]), ("fx", pins[REVIEW]))]
    revisions.append(dict(source_id="saved_nav", revision=s["event_tape_sha256"], kind="valuation",
        depends_on=[dict(source_id=r["source_id"], revision=r["revision"]) for r in revisions], independent=False))
    m.update(source_revisions=revisions, supersedes=None, worker_attempt="u08-consumer-166",
             research_attempt="q121166-cold-archive")
    m["runtime"].update(source_digest=pins[AUTHORITY], instrument_profile=AUTHORITY,
                           data_snapshot_digest=pins[REVIEW])
    return EvidenceBundle.from_frames(m, economic_path=projection["points"], cashflows=[]).record.data


def _prefix(history, cutoff):
    h, digest, selected = history.buffers, sha256(), []
    for i, clocks in enumerate(h["clocks"]):
        if int(clocks[0]) >= cutoff:
            continue
        selected.append(i)
        digest.update(store.json_bytes(list(history.header["issues"][i])))
        for name in sorted(h):
            if name.endswith("_offsets"):
                continue
            offset = name.split("_", 1)[0] + "_offsets"
            a = h[name][slice(*map(int, h[offset][i:i + 2]))] if offset in h else h[name][i:i + 1]
            digest.update(store.json_bytes(dict(name=name, dtype=a.dtype.str, shape=list(a.shape))))
            digest.update(a.tobytes())
    return dict(source_rows=selected, state_sha256=digest.hexdigest(), cutoff_exclusive_ns=cutoff)


def _correction(results, histories):
    import numpy as np
    a, b = results["040"].native, results["041"].native
    left, right = _prefix(histories["040"], BOUNDARY + 1), _prefix(histories["041"], BOUNDARY + 1)
    store.require(left == right and left["source_rows"], "original full recorded prefix differs before correction")
    original = _prefix(histories["039"], BOUNDARY)
    rate_prefix = _prefix(histories["040"], BOUNDARY)
    store.require(original == rate_prefix and original["source_rows"], "source-rate pre-payment prefix differs")
    trace = []
    for arm in MANIFESTS:
        v = results[arm].native.carry_trace
        store.require(isinstance(v, np.ndarray) and v.dtype == np.dtype("int64") and v.ndim == 1
                      and v.size % 9 == 0, "typed complete native carry trace required")
        rows = v.reshape(-1, 9)
        found = rows[rows[:, 0] == 900164].tolist()
        store.require(len(found) == (1 if arm == "041" else 0), "correction event presence differs")
        if found:
            trace = found[0]
    store.require(trace == [900164, BOUNDARY + 1, BOUNDARY + 1, 0, 0, -5256, 20_009_434, 0, 0],
                  "literal correction trace/count differs")
    ha, hb = histories["040"].buffers, histories["041"].buffers
    wa = slice(*map(int, ha["wallet_offsets"][-2:])); wb = slice(*map(int, hb["wallet_offsets"][-2:]))
    store.require(np.array_equal(ha["wallet_keys"][wa], hb["wallet_keys"][wb]), "terminal wallet identities differ")
    keys, delta = hb["wallet_keys"][wb], hb["wallet_counts"][wb] - ha["wallet_counts"][wa]
    expected = np.zeros_like(delta)
    quote = np.flatnonzero(np.all(keys == (0, 0), axis=1))
    store.require(len(quote) == 1, "unique source-bound USDT wallet required")
    expected[int(quote[0]), 0] = 20_009_434
    store.require(np.array_equal(delta, expected), "literal terminal correction wallet delta differs")
    nav_delta = Fraction(str(float(hb["nav"][-1]))) - Fraction(str(float(ha["nav"][-1])))
    store.require(abs(nav_delta - Fraction(20_009_434, 100_000_000)) <= Fraction(1, 100_000_000),
                  "retained full NAV correction difference exceeds original tolerance")
    store.require(np.array_equal(a.order_execution.report_fee_counts, b.order_execution.report_fee_counts),
                  "correction arm paid fees differ")
    carry_prefix = [r.native.carry_trace.reshape(-1, 9) for r in (results["040"], results["041"])]
    carry_prefix = [v[v[:, 2] < BOUNDARY + 1] for v in carry_prefix]
    store.require(np.array_equal(*carry_prefix), "native carry prefix differs before correction")
    return dict(status="QUALIFIED_MODELED_CORRECTION_CONSUMER_NOT_OBSERVED_VINTAGE", arms=["funding040", "funding041"],
        source_boundary_ns=BOUNDARY, correction_available_at_ns=BOUNDARY + 1, event_id=900164,
        correction_trace=trace, delta_counts=20_009_434, quantum="0.00000001", delta_usdt="0.20009434",
        unitCurrency="USDT", prefix=dict(left=left, right=right, comparison="ALL_RECORDED_HISTORY_STATE_EXACT_BYTES"),
        source_rate_prefix=dict(original=original, sensitivity=rate_prefix), native_carry_prefix=carry_prefix[0].tolist(),
        terminal_wallet_keys=keys.tolist(), terminal_wallet_delta_counts=delta.tolist(),
        retained_nav_delta=str(float(nav_delta)), tolerance="0.00000001", fees_unchanged=True,
        nav_recomputed=False, fee_subtracted_again=False, genuine_provider_revision=False,
        clock_status="MODELED_PUBLICATION_AVAILABILITY_PAYMENT_AND_CORRECTION", supersedes=None)


def load(root, *, available_at_ns):
    """Cold load only after the caller's same-source pure gate; never run finance."""
    pins, sources, results, histories = input_pins(root), {}, {}, {}
    store.require(type(available_at_ns) is int and available_at_ns > 0, "current archive availability required")
    receipt = _json(root, RECOVERY + "/receipt.json", pins[RECOVERY + "/receipt.json"])
    store.require(receipt["status"] == "PASS" and receipt["exit_code"] == 0
                  and receipt["entry_sha256"] == pins[FINAL + "/entry-10.json"], "original cold monetary receipt required")
    for role, currency in (("calendar", "USDC"), ("shared", "USDT")):
        bundle = _json(root, SAVED + "/" + role + "-bundle.json", pins[SAVED + "/" + role + "-bundle.json"])
        projection = _json(root, SAVED + "/" + role + "-projection.json", pins[SAVED + "/" + role + "-projection.json"])
        store.require(bundle["tables"]["economic_path"] == projection["points"]
                      and bundle["manifest"]["economics"]["native_currency"] == currency
                      and available_at_ns >= bundle["manifest"]["clock"]["available_at_ns"], "saved original projection/currency differs")
        sources[role] = dict(bundle=bundle, points=deepcopy(projection["points"]), sidecar=projection["sidecar"],
            provenance=dict(unitCurrency=currency, archive_available_at_ns=available_at_ns,
                original_bundle_sha256=pins[SAVED + "/" + role + "-bundle.json"],
                original_projection_sha256=pins[SAVED + "/" + role + "-projection.json"],
                original_panel_sha256=pins[SAVED + "/" + role + "-panel.json"],
                original_bundle_available_at_ns=bundle["manifest"]["clock"]["available_at_ns"],
                original_bundle_preserved=True, evidence_role="retrospective", currency_peg_assumed=False))
    from .pilot164.packet import read_packet
    for arm in MANIFESTS:
        folder = FINAL + "/accounts/" + arm
        m = _json(root, folder + "/full-output.json", MANIFESTS[arm])
        intent = _json(root, FINAL + "/native-session-intents/" + arm + ".json", INTENTS[arm])
        store.require(available_at_ns >= intent["clock_ns"], "archive availability predates original custody")
        result = read_packet(Path(root) / folder, store_root=Path(root) / FINAL / "blobs", binding=m["binding"])
        p, owned = _project(result, arm, available_at_ns, currency="USDT", source_operations=())
        sources["funding" + arm] = dict(bundle=_bundle(p, arm, sources["shared"]["bundle"], m, pins),
            points=p["points"], sidecar=p["sidecar"], provenance=dict(unitCurrency="USDT",
                archive_available_at_ns=available_at_ns, manifest_sha256=MANIFESTS[arm],
                native_session_intent_sha256=INTENTS[arm], original_request_sha256=REQUESTS[arm],
                original_full_request_binding=m["binding"], source_request_binding_scope=REQUEST_SCOPE,
                full_request_restored=False, full_output_blobs=m["blobs"],
                source_authority=AUTHORITY, source_authority_sha256=pins[AUTHORITY], reviewed_source_sha256=pins[REVIEW],
                monetary_recovery_receipt_sha256=pins[RECOVERY + "/receipt.json"], evidence_role="retrospective",
                separate_simulation=True, genuine_provider_revision=False, correction_clock="MODELED", supersedes=None))
        results[arm], histories[arm] = result, owned
    correction = _correction(results, histories)
    store.require(input_pins(root) == pins, "U08 source changed during cold load")
    return dict(sources=sources, correction=correction, input_pins=pins, archive_available_at_ns=available_at_ns,
        census={k: dict(snapshots=v["sidecar"]["snapshots"], checkpoints=len(v["points"]),
            intervals=len(v["points"]) - 1, nonselected_events=len(v["sidecar"]["nonselected_event_rows"]),
            invalid_indices=v["sidecar"]["invalid_indices"]) for k, v in sources.items()},
        account_reexecutions=0, nav_recomputations=0, currency_peg_assumed=False)
