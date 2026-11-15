"""Create-only study custody: shared input bytes, distinct decisions and accounts.

This is an evidence writer, never an account/optimizer checkpoint or result cache.
Native capture is durable before supplemental scoring fields are inspected.
"""
from dataclasses import asdict, dataclass, fields, is_dataclass
from functools import wraps
import os
import re
import stat

from . import campaign164_store as store
from . import carry167_packed_archive as packed
from . import carry167_score_supplement as codec
from . import carry167_native_reference as references
from .wfo163_study_archive import chunk_payload, restore_chunk
from .carry167_transcode import footprint

SCHEMA = "quantbt.q121167.complete_study_archive.v1"
REFERENCE_SCHEMA = "quantbt.q121167.complete_study_archive.native_refs.v1"
HEADER = 256 * 1024
PART = 1024**2
BASE_FIELDS = {"native"}


def _need(ok, message):
    store.require(ok, "study archive: " + message)


def _sha(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _label(value):
    return type(value) is str and 0 < len(value) <= 256 and "\x00" not in value


def _binding(value):
    _need(type(value) is dict, "native binding must be a JSON object")
    packed.base._json_keys(value)
    return store.digest(store.json_bytes(value))


def _roster(value):
    _need(type(value) is dict and all(_label(key) and type(row) is dict
        and set(row) == {"table", "rows"} and _label(row["table"])
        and type(row["rows"]) is int and row["rows"] >= 0 for key, row in value.items()),
        "explicit source chunk roster required, including empty tables")
    return {key: dict(row) for key, row in value.items()}


def _json(root, name, value):
    raw = store.json_bytes(value)
    _need(len(raw) <= HEADER, "metadata cap exceeded; no truncation")
    store.write_file(root, name, raw)
    return dict(bytes=len(raw), sha256=store.digest(raw))


def _write(method):
    @wraps(method)
    def guarded(self, *args, **kwargs):
        self._ready()
        try:
            return method(self, *args, **kwargs)
        except BaseException:
            self.poisoned = True
            raise
    return guarded


@dataclass(frozen=True)
class Limits:
    max_bytes: int = 32 * 1024**2
    max_object_bytes: int = 64 * 1024**2
    max_records: int = 32768
    max_accounts: int = 8192

    def validate(self):
        for name, cap in (("max_bytes", 32 * 1024**3), ("max_object_bytes", store.MAX_DECODED),
                          ("max_records", 1000000), ("max_accounts", 100000)):
            _need(type(getattr(self, name)) is int and 0 < getattr(self, name) <= cap, name + " finite limit")
        return self


class Objects:
    """Bounded content-addressed bytes; sharing has no execution meaning."""

    def __init__(self, root, limits, *, available=None):
        self.root, self.limits = store.absolute(root), limits.validate()
        self.refs, self.used = {}, 0
        self.available = available or (lambda: self.limits.max_bytes)

    def put(self, raw):
        _need(type(raw) is bytes and 0 < len(raw) <= self.limits.max_object_bytes, "object raw budget")
        identity = store.digest(raw)
        if identity in self.refs:
            _need(self.get(self.refs[identity]) == raw, "existing object bytes differ")
            return dict(self.refs[identity])
        parts = []
        for start in range(0, len(raw), PART):
            part = raw[start:start + PART]
            shard = store.digest(part)[:2]
            # Every newly created directory entry must survive the same crash
            # boundary as the blob and its later journal reference.
            with store.directory(self.root.parent) as parent:
                try: os.mkdir(self.root.name, dir_fd=parent)
                except FileExistsError: pass
                os.fsync(parent)
            with store.directory(self.root) as parent:
                try: os.mkdir(shard, dir_fd=parent)
                except FileExistsError: pass
                os.fsync(parent)
            blobs = store.BlobStore(self.root / shard)
            publication = {}
            def admit(refs):
                ref = refs["blob"]
                # Conservative debit: even a repeated physical part is charged.
                _need(self.used + ref["encoded_bytes"] <= self.available(), "object store byte budget")
                publication.update(ref)
            ref = blobs.put_many({"blob": (part, "gzip")}, admit=admit)["blob"]
            _need(ref == publication, "object publication differs")
            self.used += ref["encoded_bytes"]
            parts.append(dict(shard=shard, **ref))
        result = dict(sha256=identity, raw_bytes=len(raw), parts=parts)
        _need(len(store.json_bytes(result)) <= HEADER, "object descriptor budget")
        self.refs[identity] = result
        return dict(result)

    def get(self, ref):
        _need(type(ref) is dict and set(ref) == {"sha256", "raw_bytes", "parts"}
            and _sha(ref["sha256"]) and type(ref["raw_bytes"]) is int
            and 0 < ref["raw_bytes"] <= self.limits.max_object_bytes
            and type(ref["parts"]) is list and len(ref["parts"]) == (ref["raw_bytes"] + PART - 1) // PART,
            "object reference schema/budget")
        parts, used = [], 0
        for index, row in enumerate(ref["parts"]):
            _need(type(row) is dict and set(row) == {"shard", *store._REF_KEYS}
                and type(row["shard"]) is str and re.fullmatch(r"[0-9a-f]{2}", row["shard"]), "object part schema")
            blob = {k: v for k, v in row.items() if k != "shard"}
            store.validate_ref(blob, "request")
            _need(blob["raw_bytes"] == min(PART, ref["raw_bytes"] - index * PART)
                and blob["raw_sha256"][:2] == row["shard"] and blob["encoded_bytes"] <= PART + 1024,
                "object part length/shard")
            used += blob["encoded_bytes"]
            _need(used <= self.limits.max_bytes, "object encoded budget")
            parts.append(store.get_blob(self.root / row["shard"], blob, "request"))
        raw = b"".join(parts)
        _need(len(raw) == ref["raw_bytes"] and store.digest(raw) == ref["sha256"], "object full byte identity")
        return raw


class StudyArchive:
    def __init__(self, root, *, binding, limits=Limits(), supplement_encoding="inline_v1"):
        _need(type(supplement_encoding) is str and supplement_encoding in ("inline_v1", "native_refs_v1"),
            "explicit supported supplement encoding required")
        self.schema = REFERENCE_SCHEMA if supplement_encoding == "native_refs_v1" else SCHEMA
        self.root, self.limits = store.absolute(root), limits.validate()
        raw = codec.encode(binding)
        _need(len(raw) <= HEADER, "study binding budget")
        with store.directory(self.root.parent) as parent:
            os.mkdir(self.root.name, dir_fd=parent)
            os.fsync(parent)
        self.objects = Objects(self.root / "objects", limits,
            available=lambda: self.limits.max_bytes - self.metadata_bytes - self.native_bytes - 2 * HEADER)
        self.head, self.count, self.closed, self.poisoned = None, 0, False, False
        self.accounts, self.requests, self.chunks, self.native_paths = {}, {}, set(), set()
        self.native_bytes = 0
        self.intent = _json(self.root, "intent.json", dict(schema=self.schema + ".intent", limits=asdict(limits),
            binding=store.digest(raw), checkpoint_recovery="NOT_PROVIDED", financial_execution="NONE"))
        self.metadata_bytes = self.intent["bytes"]
        self._append("binding", dict(object=self.objects.put(raw)))

    def _ready(self):
        _need(not self.closed and not self.poisoned, "closed or failed writer cannot retry")

    def admit_capacity(self, reserve_bytes, *, records=12):
        """Pure pre-dispatch headroom check, not an output size certificate."""
        self._ready()
        _need(type(reserve_bytes) is int and reserve_bytes > 0 and type(records) is int and records > 0,
            "exact positive capacity reservation required")
        available = self.limits.max_bytes - self.metadata_bytes - self.objects.used - self.native_bytes
        _need(available >= reserve_bytes and self.count + records <= self.limits.max_records,
            "result capacity before native dispatch")
        return dict(available_bytes=available, reserved_bytes=reserve_bytes, reserved_records=records)

    def _append(self, kind, payload):
        self._ready()
        _need(self.count < self.limits.max_records, "record count budget")
        row = dict(schema=self.schema + ".record", ordinal=self.count, previous_sha256=self.head, kind=kind, payload=payload)
        try:
            _need(self.metadata_bytes + self.objects.used + self.native_bytes + len(store.json_bytes(row)) <= self.limits.max_bytes,
                "study metadata/object byte budget")
            ref = _json(self.root, f"record-{self.count:06d}.json", row)
        except BaseException:
            self.poisoned = True
            raise
        self.head, self.count = ref["sha256"], self.count + 1
        self.metadata_bytes += ref["bytes"]
        return self.count - 1

    @_write
    def register_request(self, raw, *, request_identity):
        self._ready()
        _need(_label(request_identity), "explicit request identity required")
        ref = self.objects.put(raw)
        key = (request_identity, ref["sha256"])
        if key not in self.requests:
            self._append("request", dict(request_identity=request_identity, object=ref))
            self.requests[key] = ref
        return dict(request_identity=request_identity, raw_sha256=ref["sha256"])

    @_write
    def begin_account(self, *, request, binding, native_binding):
        self._ready()
        _need(type(request) is dict and set(request) == {"request_identity", "raw_sha256"}
            and (request["request_identity"], request["raw_sha256"]) in self.requests,
            "registered immutable request required")
        _need(len(self.accounts) < self.limits.max_accounts, "account intent budget")
        number = len(self.accounts)
        native_identity = _binding(native_binding)
        _need(all(row["native_binding_sha256"] != native_identity for row in self.accounts.values()),
            "independent account requires distinct native invocation binding")
        ref = self.objects.put(codec.encode(binding))
        self._append("account_intent", dict(account=number, request=request, binding=ref,
            native_binding_sha256=native_identity,
            native_start_status="NOT_INFERRED_FROM_INTENT"))
        self.accounts[number] = dict(state="INTENT", request=request, native_binding_sha256=native_identity)
        return number

    @_write
    def attach_native(self, number, root, *, manifest_sha256):
        self._ready()
        _need(type(number) is int and number in self.accounts and self.accounts[number]["state"] == "INTENT", "unbound account intent required")
        path = store.absolute(root)
        _need(str(path) not in self.native_paths, "native packet cannot substitute for another account")
        packet = packed.read_output(path, manifest_sha256=manifest_sha256)
        _need(_binding(packet.manifest["binding"]) == self.accounts[number]["native_binding_sha256"],
            "native packet differs from pre-dispatch binding")
        _need(packet.manifest["capture_complete"] and packet.manifest["complete_output"]
            and not packet.result.capture_errors and packet.result.exception is None, "complete native packet required")
        self.native_bytes += footprint(path)["logical_bytes"]
        self._append("native_packet", dict(account=number, path=str(path), manifest_sha256=manifest_sha256,
            schema=packet.manifest["schema"], financial_qualification="NOT_PROVIDED_BY_ARCHIVE"))
        self.accounts[number]["state"] = "NATIVE_RETAINED"
        self.accounts[number]["native_packet"] = dict(path=str(path), manifest_sha256=manifest_sha256)
        self.native_paths.add(str(path))

    @_write
    def publish_native(self, number, result, *, binding, provenance, limits=None):
        self._ready()
        _need(type(number) is int and number in self.accounts and self.accounts[number]["state"] == "INTENT", "unbound account intent required")
        _need(_binding(binding) == self.accounts[number]["native_binding_sha256"], "native publish binding differs")
        available = self.limits.max_bytes - self.objects.used - self.metadata_bytes - self.native_bytes
        _need(available > 5 * HEADER, "native publication budget before mutation")
        limits = packed.Limits(max_encoded_bytes=min(store.MAX_ENCODED, available - 5 * HEADER)) if limits is None else limits.validate()
        _need(limits.max_encoded_bytes + 5 * HEADER <= available, "native publication budget before mutation")
        root = self.root / f"native-{number:06d}"
        manifest = packed.write_output(root, result, binding=binding, provenance=provenance, limits=limits)
        self.attach_native(number, root, manifest_sha256=manifest["manifest_sha256"])
        return manifest

    @_write
    def supplement(self, number, value):
        self._ready()
        _need(type(number) is int and number in self.accounts and self.accounts[number]["state"] == "NATIVE_RETAINED", "native must be durable before supplement")
        try:
            if self.schema == REFERENCE_SCHEMA:
                owner = self.accounts[number]
                packet = packed.read_output(owner["native_packet"]["path"],
                    manifest_sha256=owner["native_packet"]["manifest_sha256"])
                _need(_binding(packet.manifest["binding"]) == owner["native_binding_sha256"],
                    "reference native binding differs")
                raw = references.encode(value, native=packet.result.native, binding=dict(account=number,
                    native_manifest_sha256=owner["native_packet"]["manifest_sha256"],
                    native_binding_sha256=owner["native_binding_sha256"]))
            else:
                raw = codec.encode(value)
            ref = self.objects.put(raw)
            self._append("supplement", dict(account=number, object=ref))
        except BaseException as error:
            # Original native remains referenced even if scoring/serialization fails.
            if not self.poisoned:
                self._append("supplement_failure", dict(account=number,
                    error_type=type(error).__module__ + "." + type(error).__qualname__))
            self.poisoned = True
            raise
        self.accounts[number]["state"] = "SUPPLEMENT_RETAINED"

    @_write
    def finish_account(self, number, result):
        _need(type(number) is int and number in self.accounts and self.accounts[number]["state"] == "NATIVE_RETAINED",
            "native must be durable before supplement")
        _need(is_dataclass(result) and not isinstance(result, type), "declared result dataclass required")
        extra = {f.name: codec._field_value(result, f.name) for f in fields(result) if f.name not in BASE_FIELDS}
        _need("score" in extra, "declared score field required; unavailable stays explicit")
        self.supplement(number, dict(wrapper_type=type(result).__module__ + "." + type(result).__qualname__, fields=extra))

    @_write
    def append_chunk(self, chunk):
        self._ready()
        _need(chunk.chunk_id not in self.chunks, "duplicate research chunk")
        payload = chunk_payload(chunk)
        restored = restore_chunk(payload)
        _need(restored.logical_digest == chunk.logical_digest, "research chunk logical identity")
        ref = self.objects.put(codec.encode(payload))
        self._append("table_chunk", dict(table=chunk.table_name, chunk_id=chunk.chunk_id,
            rows=chunk.row_count, logical_digest=chunk.logical_digest, object=ref))
        self.chunks.add(chunk.chunk_id)

    @_write
    def finalize(self, *, expected_chunks):
        self._ready()
        expected_chunks = _roster(expected_chunks)
        _need(set(expected_chunks) == self.chunks, "source chunk roster incomplete")
        # The expected roster comes from the source artifact, not this writer's
        # observed count; missing chunks must never create a completion seal.
        observed = {}
        for index in range(self.count):
            row = store.json_object(store.read_file(self.root, f"record-{index:06d}.json", HEADER))
            if row["kind"] == "table_chunk":
                item = row["payload"]
                observed[item["chunk_id"]] = dict(table=item["table"], rows=item["rows"])
        _need(observed == expected_chunks, "source table row census differs")
        roster_ref = self.objects.put(codec.encode(expected_chunks))
        self._append("source_chunk_roster", dict(object=roster_ref))
        _need(all(row["state"] == "SUPPLEMENT_RETAINED" for row in self.accounts.values()), "incomplete account remains; no success seal")
        result = dict(schema=self.schema, status="COMPLETE_EVIDENCE_NOT_WFO_CHECKPOINT", record_count=self.count,
            head_sha256=self.head, intent_sha256=self.intent["sha256"], account_intents=len(self.accounts),
            table_chunks=len(self.chunks), checkpoint_recovery="NOT_PROVIDED", financial_execution="NONE")
        _need(self.metadata_bytes + self.objects.used + self.native_bytes + len(store.json_bytes(result)) + 256 <= self.limits.max_bytes,
            "final metadata/object byte budget")
        ref = _json(self.root, "manifest.json", result)
        _json(self.root, "COMMIT", dict(schema=self.schema + ".commit", manifest_sha256=ref["sha256"]))
        self.closed = True
        return dict(result, manifest_sha256=ref["sha256"])


def iter_records(root, *, manifest_sha256, limits=Limits()):
    """Stream pinned evidence; consume to exhaustion to verify the final census."""
    root, limits = store.absolute(root), limits.validate()
    _need(_sha(manifest_sha256), "explicit manifest pin required")
    raw = store.read_file(root, "manifest.json", HEADER)
    _need(store.digest(raw) == manifest_sha256, "manifest hash")
    manifest = store.json_object(raw)
    schema = manifest.get("schema")
    _need(set(manifest) == {"schema", "status", "record_count", "head_sha256", "intent_sha256",
        "account_intents", "table_chunks", "checkpoint_recovery", "financial_execution"}
        and schema in (SCHEMA, REFERENCE_SCHEMA) and manifest["status"] == "COMPLETE_EVIDENCE_NOT_WFO_CHECKPOINT"
        and manifest["checkpoint_recovery"] == "NOT_PROVIDED" and manifest["financial_execution"] == "NONE"
        and type(manifest["record_count"]) is int and 0 < manifest["record_count"] <= limits.max_records
        and type(manifest["account_intents"]) is int and 0 <= manifest["account_intents"] <= limits.max_accounts
        and type(manifest["table_chunks"]) is int and 0 <= manifest["table_chunks"] <= limits.max_records,
        "manifest schema/state/budget")
    commit = store.read_file(root, "COMMIT", HEADER)
    _need(store.json_object(commit) == dict(schema=schema + ".commit",
        manifest_sha256=manifest_sha256), "COMMIT differs")
    intent = store.read_file(root, "intent.json", HEADER)
    _need(store.digest(intent) == manifest["intent_sha256"], "intent hash")
    source = store.json_object(intent)
    _need(set(source) == {"schema", "limits", "binding", "checkpoint_recovery", "financial_execution"}
        and source["schema"] == schema + ".intent" and source["limits"] == asdict(limits)
        and _sha(source["binding"]) and source["checkpoint_recovery"] == "NOT_PROVIDED"
        and source["financial_execution"] == "NONE", "declared limits differ")
    objects, head = Objects(root / "objects", limits), None
    accounts, requests, chunks, native_paths, native_bindings = {}, set(), {}, set(), set()
    expected_chunks = None
    encoded, blobs = len(raw) + len(intent) + len(commit), set()
    for index in range(manifest["record_count"]):
        raw = store.read_file(root, f"record-{index:06d}.json", HEADER)
        encoded += len(raw)
        row = store.json_object(raw)
        _need(set(row) == {"schema", "ordinal", "previous_sha256", "kind", "payload"}
            and row["schema"] == schema + ".record" and type(row["ordinal"]) is int and row["ordinal"] == index
            and row["previous_sha256"] == head and type(row["payload"]) is dict, "record chain/schema")
        head, data, kind = store.digest(raw), row["payload"], row["kind"]
        schemas = {"binding": {"object"}, "request": {"request_identity", "object"},
            "account_intent": {"account", "request", "binding", "native_binding_sha256", "native_start_status"},
            "native_packet": {"account", "path", "manifest_sha256", "schema", "financial_qualification"},
            "supplement": {"account", "object"},
            "table_chunk": {"table", "chunk_id", "rows", "logical_digest", "object"},
            "source_chunk_roster": {"object"}}
        _need(type(kind) is str and kind in schemas and set(data) == schemas[kind] and (index == 0) == (kind == "binding"),
            "exact record payload schema/opening binding required")
        value = None
        for key in ("object", "binding"):
            if key in data:
                ref = data[key]
                body = objects.get(ref)
                for part in ref["parts"]:
                    blob = (part["shard"], part["encoded_sha256"])
                    if blob not in blobs:
                        encoded += part["encoded_bytes"]
                        blobs.add(blob)
                _need(encoded <= limits.max_bytes, "full journal byte budget")
                value = body if kind == "request" or (kind == "supplement" and schema == REFERENCE_SCHEMA) else codec.decode(body)
        if kind == "binding":
            _need(index == 0 and store.digest(body) == source["binding"], "opening binding differs")
        elif kind == "request":
            key = (data["request_identity"], data["object"]["sha256"])
            _need(_label(key[0]) and key not in requests, "duplicate request binding")
            requests.add(key)
        elif kind == "account_intent":
            number, request = data["account"], data["request"]
            _need(type(number) is int and number == len(accounts) and number < limits.max_accounts
                and (request["request_identity"], request["raw_sha256"]) in requests
                and data["native_start_status"] == "NOT_INFERRED_FROM_INTENT"
                and _sha(data["native_binding_sha256"]) and data["native_binding_sha256"] not in native_bindings,
                "account intent binding")
            accounts[number] = dict(state="INTENT", native_binding_sha256=data["native_binding_sha256"])
            native_bindings.add(data["native_binding_sha256"])
        elif kind == "native_packet":
            number = data["account"]
            _need(type(number) is int and number in accounts and accounts[number]["state"] == "INTENT" and _sha(data["manifest_sha256"])
                and data["schema"] == packed.SCHEMA
                and str(store.absolute(data["path"])) == data["path"], "native packet binding")
            _need(data["path"] not in native_paths, "native packet shared by independent accounts")
            native = packed.read_output(data["path"], manifest_sha256=data["manifest_sha256"])
            _need(native.manifest["complete_output"] and native.manifest["capture_complete"]
                and not native.result.capture_errors and native.result.exception is None, "complete native packet required")
            _need(_binding(native.manifest["binding"]) == accounts[number]["native_binding_sha256"],
                "native packet differs from pre-dispatch binding")
            del native
            native_paths.add(data["path"])
            encoded += footprint(data["path"])["logical_bytes"]
            accounts[number]["state"] = "NATIVE_RETAINED"
            accounts[number]["native_packet"] = dict(path=data["path"], manifest_sha256=data["manifest_sha256"])
        elif kind == "supplement":
            number = data["account"]
            _need(type(number) is int and number in accounts and accounts[number]["state"] == "NATIVE_RETAINED", "supplement before native")
            if schema == REFERENCE_SCHEMA:
                owner = accounts[number]
                native = packed.read_output(owner["native_packet"]["path"],
                    manifest_sha256=owner["native_packet"]["manifest_sha256"])
                _need(_binding(native.manifest["binding"]) == owner["native_binding_sha256"],
                    "reference native binding differs")
                value = references.decode(body, native=native.result.native, binding=dict(account=number,
                    native_manifest_sha256=owner["native_packet"]["manifest_sha256"],
                    native_binding_sha256=owner["native_binding_sha256"]))
                del native
            accounts[number]["state"] = "SUPPLEMENT_RETAINED"
        elif kind == "table_chunk":
            chunk = restore_chunk(value)
            _need(chunk.chunk_id == data["chunk_id"] and chunk.table_name == data["table"]
                and chunk.row_count == data["rows"] and chunk.logical_digest == data["logical_digest"]
                and chunk.chunk_id not in chunks, "research chunk binding")
            chunks[chunk.chunk_id] = dict(table=chunk.table_name, rows=chunk.row_count)
        elif kind == "source_chunk_roster":
            _need(index == manifest["record_count"] - 1, "source roster must close the journal")
            expected_chunks = _roster(value)
        else:
            raise ValueError("study archive: unexpected/incomplete record kind")
        _need(encoded <= limits.max_bytes, "full journal byte budget")
        yield dict(row, decoded=value)
    _need(head == manifest["head_sha256"] and len(accounts) == manifest["account_intents"]
        and len(chunks) == manifest["table_chunks"] and expected_chunks == chunks
        and all(v["state"] == "SUPPLEMENT_RETAINED" for v in accounts.values()),
        "complete record census differs")
    expected = {"intent.json", "manifest.json", "COMMIT", "objects"} | {f"record-{i:06d}.json" for i in range(manifest["record_count"])}
    expected |= {f"native-{i:06d}" for i in accounts if str(root / f"native-{i:06d}") in native_paths}
    with store.directory(root) as parent:
        actual = set(os.listdir(parent))
        _need(all(stat.S_ISDIR(os.stat(name, dir_fd=parent, follow_symlinks=False).st_mode)
            if name == "objects" or name.startswith("native-")
            else stat.S_ISREG(os.stat(name, dir_fd=parent, follow_symlinks=False).st_mode) for name in actual),
            "unsafe study root member")
    _need(actual == expected, "unexpected study root member")
    shards = {shard for shard, _ in blobs}
    with store.directory(root / "objects") as parent:
        _need(set(os.listdir(parent)) == shards, "orphan object shard")
    for shard in shards:
        expected = {sha + ".blob" for key, sha in blobs if key == shard} | {store._LOCK}
        with store.directory(root / "objects" / shard) as parent:
            _need(set(os.listdir(parent)) == expected and all(stat.S_ISREG(os.stat(name,
                dir_fd=parent, follow_symlinks=False).st_mode) for name in expected)
                and os.stat(store._LOCK, dir_fd=parent, follow_symlinks=False).st_size == 0,
                "orphan/unsafe object member")


def read_records(root, *, manifest_sha256, limits=Limits()):
    """Small-fixture materialization; full studies use the streaming iterator."""
    return list(iter_records(root, manifest_sha256=manifest_sha256, limits=limits))
