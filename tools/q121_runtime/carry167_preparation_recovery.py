"""Authenticated cold preparation prefix only, never account/checkpoint recovery."""
import math
import os
import re

from . import campaign164_store as store
from .carry167_study_archive import Objects

HEADER = 256 * 1024
SCHEMA = "quantbt.q121167.full_preparation.v1"
PROOF_SHA256 = "c9afd1aac7bbe4fdaa325f430c4aea2c885c2a9655cc415875b4e9fb04a85f42"
PREFIX = tuple(f"is-{fold:02d}-{label}" for fold in range(8) for label in ("low", "high")) + ("is-08-low",)
COMPLETION_PROOF_SHA256 = "0b0044a04adab6c70167d506abd94c9d0ad3abc785cec8288b6b07c8616fddc8"
COMPLETION_PREFIX = (tuple(f"is-{fold:02d}-{label}" for fold in range(28) for label in ("low", "high"))
    + tuple(f"forward-{fold:02d}-{retention}" for fold in range(27) for retention in ("score", "audit")))
AUTHORITY = "AUTHENTICATED_ORIGINAL_TYPED_PROJECTION_UNCHANGED_BUILDER_AND_INPUTS"


def registration(kind):
    _need(type(kind) is str and kind in {"original17", "completion110"}, "registered prefix kind required")
    if kind == "original17":
        return (PREFIX, "prefix-readback.json", "cold-prefix-readback.py",
            "PASS_RETAINED_PREPARATION_PREFIX_NOT_FULL114", PROOF_SHA256, 8)
    return (COMPLETION_PREFIX, "completion-prefix-readback.json", "cold-completion-prefix.py",
        "PASS_RETAINED_110_PREPARATION_PREFIX_NOT_FULL114", COMPLETION_PROOF_SHA256, 28)


def _need(condition, reason):
    store.require(condition, "Carry preparation recovery: " + reason)


def _sha(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _refs(value):
    if type(value) is dict:
        if set(value) == {"sha256", "raw_bytes", "parts"}:
            yield value
        else:
            for item in value.values(): yield from _refs(item)
    elif type(value) is list:
        for item in value: yield from _refs(item)


class PrefixRecovery:
    """Read a registered prefix after controller proof of unchanged source/input closure.

    The receipt authenticates original typed projections; orphan parts are not cases.
    """

    def __init__(self, previous_root, *, custody, dependencies, sources, inputs, encode,
                 proof_sha256=None, prefix_kind="original17"):
        self.prefix, proof_file, script, status, _, pair_count = registration(prefix_kind)
        self.prefix_kind = prefix_kind
        self.root, self.custody, self.encode = store.absolute(previous_root), custody, encode
        _need(self.root == self.root.resolve() and self.root != custody.root
            and not self.root.is_relative_to(custody.root) and not custody.root.is_relative_to(self.root),
            "distinct canonical nonnested prefix required")
        self.reader = Objects(self.root / "objects", custody.limits)
        self.reused, self.verified = [], set()
        self.original_lineage = dict(FRESH=0, REUSED_VERIFIED_PREFIX=0)
        with store.directory(self.root) as parent:
            names = os.listdir(parent)
        case_names = {name + ".json" for name in self.prefix}
        _need({"intent.json", "dependencies.json", "objects"} <= set(names)
            and set(names) - {"intent.json", "dependencies.json", "objects", "failure.json"} == case_names,
            f"exact {len(self.prefix)} complete known cases required; unknown/missing case")
        raw = store.read_file(self.root.parent, proof_file, HEADER)
        self.proof_sha256 = store.digest(raw)
        _need(_sha(proof_sha256) and self.proof_sha256 == proof_sha256,
            "authenticated prefix proof hash differs")
        proof = store.json_object(raw)
        _need(proof.get("status") == status
            and type(proof.get("complete_records")) is int and proof["complete_records"] == len(self.prefix)
            and type(proof.get("case_files")) is dict and set(proof["case_files"]) == case_names
            and all(_sha(value) for value in proof["case_files"].values())
            and proof.get("byte_and_typed_equal_pairs") == list(range(pair_count))
            and all(type(proof.get(k)) is int and proof[k] == 0
                for k in ("financial_invocations", "optimizer_proposals")), "complete cold prefix proof required")
        if prefix_kind == "original17":
            _need(proof.get("unmatched_folds") == [8] and proof.get("native_denials") == [],
                "original17 pair/native proof differs")
        else:
            _need(encode(proof.get("original_lineage")) == encode(dict(FRESH=93, REUSED_VERIFIED_PREFIX=17)),
                "completion110 original lineage proof differs")
        _need(proof.get("source_seal_sha256") == store.digest(store.read_file(self.root.parent,
            "seal.json", 16 * 1024**2)), "old source seal differs from prefix proof")
        _need(proof.get("script_sha256") == store.digest(store.read_file(self.root.parent,
            script, HEADER)), "old cold reader source differs")
        self.files = dict(proof["case_files"])
        expected = dict(**dependencies, source_identity=inputs.source_identity,
            market_identity=inputs.market_identity, custody_identity=inputs.custody_identity)
        old = store.json_object(store.read_file(self.root, "dependencies.json", HEADER))
        _need(encode(old) == encode(expected), "full source/facts/frame dependency metadata differs")
        for key, raw in sources.items():
            _need(self.reader.get(old[key]) == raw, "full source dependency body differs")
            self.verified.add(old[key]["sha256"])

    def _document(self, name):
        raw = store.read_file(self.root, name, HEADER)
        _need(store.digest(raw) == self.files[name], "old case file differs from authenticated proof")
        row = store.json_object(raw)
        if row.get("schema") == SCHEMA + ".lossless_document":
            _need(set(row) == {"schema", "object"}, "exact lossless case descriptor required")
            row = store.json_object(self.reader.get(row["object"]))
        return row

    def reuse(self, spec, binding):
        name = spec["case"]
        if name not in self.prefix: return None
        _need(name not in self.reused, "duplicate recovered case")
        row = self._document(name + ".json")
        fields = {"binding", "binding_sha256", "request", "seconds"}
        if self.prefix_kind == "completion110":
            fields |= {"preparation_origin"} | ({"previous"} if name in PREFIX else set())
        _need(set(row) == fields
            and type(row["seconds"]) in (int, float) and math.isfinite(row["seconds"])
            and 0 <= row["seconds"] <= 900, "exact complete original case metadata required")
        if self.prefix_kind == "completion110": self._origin(row, name)
        _need(self.encode(row["binding"]) == self.encode(binding)
            and row["binding_sha256"] == store.digest(self.encode(binding)),
            "new window/source/params/role/prefix binding differs")
        for ref in _refs(row["binding"]):
            if ref["sha256"] not in self.verified:
                _need(self.reader.get(ref) == self.custody.objects.get(ref), "bound calendar/source body differs")
                self.verified.add(ref["sha256"])
        request = row["request"]
        _need(type(request) is dict and set(request) == {"object", "canonical_identity", "projection"},
            "exact original request metadata required")
        raw = self.reader.get(request["object"])
        canonical = dict(sha256=store.digest(raw), canonical_bytes=len(raw))
        _need(self.encode(request["canonical_identity"]) == self.encode(canonical),
            "original canonical body identity differs")
        self._projection(raw, request["projection"], binding)
        copied = self.custody.body(raw)
        _need(copied == request["object"], "full original body copy/encoded identity differs")
        self.reused.append(name)
        provenance = dict(previous_root=str(self.root), case_file_sha256=self.files[name + ".json"],
            prefix_proof_sha256=self.proof_sha256, original_seconds=row["seconds"],
            typed_contract_authority=AUTHORITY)
        if self.prefix_kind == "completion110":
            self.original_lineage[row["preparation_origin"]] += 1
            provenance.update(original_lineage="preparation_02" if name in PREFIX else "preparation_03",
                preparation_origin=row["preparation_origin"])
            if "previous" in row: provenance["previous"] = row["previous"]
        return raw, dict(object=copied, canonical_identity=canonical, projection=request["projection"]), provenance

    def _origin(self, row, name):
        origin = "REUSED_VERIFIED_PREFIX" if name in PREFIX else "FRESH"
        _need(row["preparation_origin"] == origin, "original preparation origin differs")
        if origin == "FRESH": return
        previous = row["previous"]
        _need(type(previous) is dict and set(previous) == {"previous_root", "case_file_sha256",
            "prefix_proof_sha256", "original_seconds", "typed_contract_authority"}
            and previous["previous_root"] == str(self.root.parent.parent / "carry-full-preparation-02/preparation")
            and previous["prefix_proof_sha256"] == PROOF_SHA256 and _sha(previous["case_file_sha256"])
            and previous["typed_contract_authority"] == AUTHORITY
            and type(previous["original_seconds"]) in (int, float) and math.isfinite(previous["original_seconds"])
            and 0 <= previous["original_seconds"] <= 900, "original17 provenance differs")

    def _projection(self, raw, projection, binding):
        value = store.json_object(raw)
        period = binding["period"]
        opening, closing = period["opening_at_ns"], period["closing_at_ns"]
        day, interval = 86_400_000_000_000, binding["interval_ns"]
        daily = list(range(opening + day, closing + 1, day))
        actions = [at for at in range(opening + interval, closing, day) if any(
            p["period"]["first_action_at_ns"] <= at < p["period"]["closing_at_ns"] for p in binding["policies"])]
        plan, orders = value["observation_plan"], value["order_bundle"]
        _need(plan["opening_at"] == opening and value["as_of"] == closing
            and value["retention"] == binding["retention"] and plan["grid_times"] == daily
            and orders["decision_times"] == actions, "original retention/action/observation clocks differ")
        _need(type(projection) is dict and _sha(projection.get("request_contract")),
            "authenticated original typed request contract required")
        expected = dict(request_contract=projection["request_contract"], retention=value["retention"],
            opening_at_ns=opening, closing_at_ns=closing, daily_endpoints=len(daily),
            carry_events=len(value["carry_bundle"]["events"]),
            opportunities=len(orders["opportunities"]), decision_times=len(actions))
        _need(self.encode(projection) == self.encode(expected), "original typed projection/body census differs")

    def complete(self):
        _need(tuple(self.reused) == self.prefix, f"complete validated {len(self.prefix)}-case recovery required")
        if self.prefix_kind == "completion110":
            _need(self.original_lineage == dict(FRESH=93, REUSED_VERIFIED_PREFIX=17),
                "validated original lineage census differs")
        return dict(previous_root=str(self.root), prefix_proof_sha256=self.proof_sha256,
            reused_cases=list(self.reused), reused_preparations=len(self.reused))
