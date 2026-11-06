"""APF evidence identity and normalization plans, not execution/account state.

Record is the existing shared immutable JSON owner. Frames and mappings are
copied into that owner at admission; no caller-owned mutable buffers are cached.
"""
from dataclasses import asdict, dataclass
from math import isfinite
from hashlib import sha256

from quantbt.mode5.dossier.records import Record
from quantbt.mode5.diagnostics.identity import digest

from .errors import EvidenceError

MANIFEST_SCHEMA = "quantbt.run_evidence.v1"
BUNDLE_SCHEMA = "quantbt.apf_evidence_bundle.v1"
ROLES = {"IS", "strict_OOS", "holdout", "full_sample_calibration", "retrospective", "observed"}
STAGES = {"research", "paper", "sandbox", "live"}
TABLES = {"economic_path", "cashflows", "fx", "exposure", "capital", "parameter_activations"}


def text(value, name="identity"):
    if type(value) is not str or not value.strip():
        raise EvidenceError("explicit nonempty " + name + " required")
    return value


def integer(value, name="clock", *, minimum=None):
    if type(value) is not int or (minimum is not None and value < minimum):
        raise EvidenceError("exact integer " + name + " required")
    return value


def number(value, name="amount", *, nullable=False):
    if value is None and nullable:
        return None
    if type(value) not in (int, float) or not isfinite(value):
        raise EvidenceError("finite " + name + " required")
    return value


def sha(value):
    text(value, "SHA256")
    if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise EvidenceError("lowercase SHA256 required")
    return value


@dataclass(frozen=True, order=True)
class RunKey:
    source_namespace: str
    producer_id: str
    run_id: str
    revision: str

    def __post_init__(self):
        for value in asdict(self).values():
            text(value, "RunKey component")

    @property
    def identity(self):
        return digest(asdict(self))


@dataclass(frozen=True)
class EvidenceManifest:
    record: Record

    def __post_init__(self):
        if not isinstance(self.record, Record):
            raise EvidenceError("immutable manifest Record required")
        d = self.record.data
        required = {"schema", "key", "alpha", "scope", "clock", "stage", "execution_environment",
                    "promotion_stage", "evidence_role", "observation_status", "status", "economics",
                    "reconciliation", "source_revisions", "supersedes", "worker_attempt", "research_attempt"}
        if set(d) - {"data_role_intervals", "runtime", "table_digest"} != required or d["schema"] != MANIFEST_SCHEMA:
            raise EvidenceError("exact run_evidence.v1 manifest required")
        RunKey(**d["key"])
        a = d["alpha"]
        if set(a) != {"family_id", "version_id", "lineage_id", "code_digest", "parameter_binding"}:
            raise EvidenceError("explicit alpha identity/parameter schedule required")
        for name in ("family_id", "version_id", "lineage_id"):
            text(a[name], name)
        sha(a["code_digest"])
        binding = a["parameter_binding"]
        if set(binding) != {"kind", "digest"} or binding["kind"] not in {"STATIC", "SCHEDULE"}:
            raise EvidenceError("static parameter digest or activation schedule digest required")
        sha(binding["digest"])
        s = d["scope"]
        if set(s) != {"scope_id", "kind", "members", "attribution"} or s["kind"] not in {"ACCOUNT", "AGGREGATE", "SLEEVE"}:
            raise EvidenceError("explicit physical/attribution scope required")
        text(s["scope_id"])
        if type(s["members"]) is not list or len(set(s["members"])) != len(s["members"]):
            raise EvidenceError("distinct scope members required")
        for item in s["members"]:
            text(item)
        if s["attribution"] not in {"ACCOUNT_ONLY", "RECONCILED_SLEEVE", "UNAVAILABLE"}:
            raise EvidenceError("explicit attribution status required")
        c = d["clock"]
        if set(c) != {"start_ns", "end_ns", "available_at_ns", "watermark_ns", "calendar", "frequency_ns"}:
            raise EvidenceError("explicit interval/knowledge/commit clock required")
        for name in ("start_ns", "end_ns", "available_at_ns", "watermark_ns"):
            integer(c[name], name)
        if not c["start_ns"] < c["end_ns"] or not c["start_ns"] <= c["watermark_ns"] <= c["end_ns"]:
            raise EvidenceError("invalid coverage/watermark")
        if c["available_at_ns"] < c["watermark_ns"]:
            raise EvidenceError("commit availability precedes observations")
        text(c["calendar"])
        if c["frequency_ns"] is not None:
            integer(c["frequency_ns"], "frequency", minimum=1)
        if d["stage"] not in STAGES or d["evidence_role"] not in ROLES | {"mixed"}:
            raise EvidenceError("known explicit stage and data role required")
        intervals = d.get("data_role_intervals", [])
        if d["evidence_role"] == "mixed" and not intervals:
            raise EvidenceError("mixed evidence needs explicit data-role intervals")
        previous_end = c["start_ns"]
        for interval in intervals:
            if set(interval) != {"start_ns", "end_ns", "role"} or interval["role"] not in ROLES:
                raise EvidenceError("versioned data-role interval required")
            if integer(interval["start_ns"]) != previous_end or integer(interval["end_ns"]) <= previous_end:
                raise EvidenceError("contiguous non-overlapping role intervals required")
            if d["evidence_role"] != "mixed" and interval["role"] != d["evidence_role"]:
                raise EvidenceError("role interval conflicts with uniform evidence role")
            previous_end = interval["end_ns"]
        if intervals and previous_end != c["watermark_ns"]:
            raise EvidenceError("role intervals must cover committed watermark")
        for name in ("execution_environment", "promotion_stage", "worker_attempt", "research_attempt"):
            text(d[name], name)
        if d["status"] not in {"COMMITTED", "SEALED_PREFIX"}:
            raise EvidenceError("incomplete artifacts are not certified evidence")
        if d["observation_status"] not in {"original", "reconciled_revision", "reconstructed", "modeled"}:
            raise EvidenceError("explicit observation vintage required")
        if d["supersedes"] is not None:
            prior = RunKey(**d["supersedes"])
            if asdict(prior) == d["key"] or asdict(prior) | {"revision": d["key"]["revision"]} != d["key"]:
                raise EvidenceError("revision must supersede same run, not itself")
        e = d["economics"]
        fields = {"native_currency", "risk_numeraire", "capital_basis", "valuation_basis", "flow_contract",
                  "flow_attestation", "execution_profile", "account_profile", "fee_profile", "funding_profile"}
        if set(e) != fields:
            raise EvidenceError("explicit economic/capital/flow conventions required")
        for name in fields - {"flow_attestation"}:
            text(e[name], name)
        if e["flow_contract"] not in {"ATTESTED_NONE", "EXPLICIT_EVENTS", "UNKNOWN"}:
            raise EvidenceError("unknown flow contract")
        if e["flow_attestation"] is not None:
            sha(e["flow_attestation"])
        if e["flow_contract"] == "ATTESTED_NONE" and e["flow_attestation"] is None:
            raise EvidenceError("no-flow claim needs a source attestation")
        if d["reconciliation"] not in {"RECONCILED", "UNRECONCILED", "UNKNOWN"}:
            raise EvidenceError("explicit reconciliation status required")
        _revisions(d["source_revisions"])
        if "table_digest" in d:
            sha(d["table_digest"])
        if "runtime" in d:
            r = d["runtime"]
            if type(r) is not dict or set(r) != {"engine_version", "native_version", "source_digest", "data_snapshot_digest", "instrument_profile"}:
                raise EvidenceError("exact optional runtime/data/instrument provenance required")
            for name,value in r.items():
                if value is not None:
                    sha(value) if name.endswith("digest") else text(value, name)

    @classmethod
    def from_dict(cls, value):
        return cls(Record.of(value))

    @property
    def key(self):
        return RunKey(**self.record.data["key"])

    @property
    def identity(self):
        return sha256(self.record.payload.encode()).hexdigest()


def _revisions(rows):
    if type(rows) is not list or not rows:
        raise EvidenceError("source revision dependency records required")
    seen = set()
    for row in rows:
        if set(row) != {"source_id", "revision", "kind", "depends_on", "independent"}:
            raise EvidenceError("exact source revision dependency row required")
        text(row["source_id"])
        text(row["revision"])
        if row["source_id"] in seen or type(row["independent"]) is not bool:
            raise EvidenceError("distinct sources and explicit independent provenance required")
        seen.add(row["source_id"])
        if row["kind"] not in {"valuation", "fill", "fee", "carry", "settlement", "reward", "flow", "fx", "capital"}:
            raise EvidenceError("unknown economic source kind")
        if type(row["depends_on"]) is not list:
            raise EvidenceError("explicit revision dependencies required")
        for dep in row["depends_on"]:
            if set(dep) != {"source_id", "revision"}:
                raise EvidenceError("exact dependency source and revision required")
            text(dep["source_id"])
            text(dep["revision"])


@dataclass(frozen=True)
class EvidenceBundle:
    record: Record

    def __post_init__(self):
        if not isinstance(self.record, Record):
            raise EvidenceError("immutable evidence Record required")
        d = self.record.data
        if set(d) != {"schema", "manifest", "tables"} or d["schema"] != BUNDLE_SCHEMA:
            raise EvidenceError("exact evidence bundle required")
        EvidenceManifest.from_dict(d["manifest"])
        if type(d["tables"]) is not dict or not set(d["tables"]) <= TABLES or "economic_path" not in d["tables"]:
            raise EvidenceError("known tables including economic_path required")
        for rows in d["tables"].values():
            if type(rows) is not list or any(type(row) is not dict for row in rows):
                raise EvidenceError("complete structured table rows required")
        if d["manifest"].get("table_digest") != digest(d["tables"]):
            raise EvidenceError("semantic table digest missing or differs from manifest")

    @classmethod
    def from_frames(cls, manifest, **tables):
        manifest = manifest if isinstance(manifest, EvidenceManifest) else EvidenceManifest.from_dict(manifest)
        rows = {}
        for name, value in tables.items():
            # Dataframe conversion is an input adapter only, not numerical authority.
            rows[name] = value.to_dict(orient="records") if hasattr(value, "columns") else value
        bound = manifest.record.data
        actual = digest(rows)
        if "table_digest" in bound and bound["table_digest"] != actual:
            raise EvidenceError("manifest table digest conflicts with supplied frames; use an explicit new revision/template")
        bound["table_digest"] = actual
        return cls(Record.of(dict(schema=BUNDLE_SCHEMA, manifest=bound, tables=rows)))

    @property
    def manifest(self):
        return EvidenceManifest.from_dict(self.record.data["manifest"])

    @property
    def identity(self):
        return sha256(self.record.payload.encode()).hexdigest()


@dataclass(frozen=True)
class APFPlan:
    asof_ns: int
    reporting_currency: str
    risk_numeraire: str
    calendar: str
    frequency_ns: int | None
    purpose: str = "POSITIONING"
    allowed_roles: tuple[str, ...] = ("strict_OOS", "observed")
    allowed_stages: tuple[str, ...] = ("research", "paper", "sandbox", "live")
    selection_mode: str = "pinned_run_set"
    min_overlap: int = 2
    year_days: int = 365
    normalization: str = "net_mtm_twr_v1"

    def __post_init__(self):
        integer(self.asof_ns)
        for value in (self.reporting_currency, self.risk_numeraire, self.calendar):
            text(value)
        if self.frequency_ns is not None:
            integer(self.frequency_ns, "frequency", minimum=1)
        if self.purpose not in {"POSITIONING", "CONTRIBUTION", "REPLICATION", "EXECUTION_BRIDGE"}:
            raise EvidenceError("known APF purpose required")
        for values, allowed in ((self.allowed_roles, ROLES), (self.allowed_stages, STAGES)):
            if type(values) is not tuple or not values or not set(values) <= allowed or len(set(values)) != len(values):
                raise EvidenceError("distinct immutable eligibility values required")
        if self.selection_mode != "pinned_run_set":
            raise EvidenceError("Q121-13 requires pinned_run_set; automatic representative selection is not activated")
        integer(self.min_overlap, "overlap", minimum=1)
        integer(self.year_days, "year days", minimum=1)
        if self.normalization != "net_mtm_twr_v1":
            raise EvidenceError("unsupported normalization; no approximation fallback")

    @property
    def identity(self):
        return digest(asdict(self))


@dataclass(frozen=True)
class EvidenceBudget:
    max_runs: int = 256
    max_manifest_bytes: int = 1024**2
    max_artifact_bytes: int = 16*1024**2
    max_total_bytes: int = 64*1024**2
    max_rows: int = 100000
    max_scan_entries: int = 4096
    cache_bytes: int = 16*1024**2

    def __post_init__(self):
        for name, value in asdict(self).items():
            integer(value, name, minimum=1)
