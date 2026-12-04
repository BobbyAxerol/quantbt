"""Detached RI Research dossier over sealed outputs from the diagnostic owners."""

from dataclasses import dataclass, field
from hashlib import sha256

from quantbt import __version__
from quantbt.mode5.dossier.records import Record

from .errors import EvidenceError, ResourceLimit
from .exports import read_dossier_export, require_dossier_plot_destination, write_new_directory
from .regime_dossier import _text
from .safe_io import ByteBudget, open_root, strict_json
from ..regime_catalog import _is_sha256


_SCHEMA = "quantbt.ri.research_dossier.v1"
_EXPORT_SCHEMA = "quantbt.ri.research_dossier_export.v1"
_REQUEST = "quantbt.ri.research_dossier_request.v1"
_SCOPE = "INDEPENDENT_DECLARED_RESEARCH_COHORTS"
_SCHEMAS = {
    "mechanism": "quantbt.ri.regime_mechanism.v1",
    "parameter_panel": "quantbt.ri.regime_panel_preflight.v1",
    "forward": "quantbt.ri.retained_forward_comparison.v1",
}
_FILENAMES = {name: name + ".json" for name in _SCHEMAS}


def _summary_fields(mechanism, panel, forward):
    actual = panel["panel"]
    if (actual.get("schema") != "quantbt.ri.regime_parameter_panel.v1"
            or actual.get("usage") != "DESCRIPTIVE_DEVELOPMENT_ONLY"
            or forward.get("scope") != "MATCHED_RETAINED_DEVELOPMENT_LABELS"):
        raise EvidenceError("qualified bounded Research panel and Forward records required")
    components = mechanism["components"]
    if components.keys() != {"PARTICIPATION", "REALIZED_EXPOSURE_TIME", "COST_ATTRIBUTION"}:
        raise EvidenceError("unsupported mechanism component fields")
    if (type(mechanism["interpretation"]["hypotheses"]) is not list or type(actual["states"]) is not list
            or type(forward["origins"]) is not list or type(forward["blockers"]) is not list
            or type(mechanism["cutoff_ns"]) is not int or type(panel["cutoff_ns"]) is not int
            or type(forward["cutoff_ns"]) is not int):
        raise EvidenceError("exact Research evidence clocks and row populations required")
    return {
        "mechanism": dict(cohort=mechanism["binding"], cutoff_ns=mechanism["cutoff_ns"],
                          usage_id=mechanism["usage_id"],
                          refs=dict(qualification=mechanism["qualification_id"], source=mechanism["source_ref"],
                                    source_witness=mechanism["source_witness_id"], panel=mechanism["canonical_panel_id"])),
        "parameter_panel": dict(cohort=dict(bank_id=panel["bank_id"], window=panel["window"],
                                          axis=actual["axis_id"], role=panel["role"]),
                                cutoff_ns=panel["cutoff_ns"], usage_id=panel["access_id"],
                                refs=dict(panel["refs"], partition=actual["partition_ref"], paths=actual["paths_ref"])),
        "forward": dict(cohort=dict(roster=forward["cohort_id"], contract=forward["contract"]),
                        cutoff_ns=forward["cutoff_ns"], cutoff_order=forward["cutoff_order"],
                        usage_id=forward["access_id"], refs=dict(roster=forward["roster_ref"])),
    }


def _metadata(sections):
    if type(sections) is not dict or sections.keys() != _SCHEMAS.keys():
        raise EvidenceError("exact mechanism, parameter panel and Forward records required")
    for name, schema in _SCHEMAS.items():
        section = sections[name]
        if type(section) is not dict or section.get("schema") != schema:
            raise EvidenceError("unsupported Research evidence section: " + name)
    try:
        return _summary_fields(sections["mechanism"], sections["parameter_panel"], sections["forward"])
    except (KeyError, AttributeError, TypeError) as error:
        raise EvidenceError("Research evidence is missing required clock, cohort or source provenance") from error


def _sha(raw):
    return sha256(raw).hexdigest()


def _members(files):
    return {name: dict(bytes=len(raw), sha256=_sha(raw)) for name, raw in files.items()}


def _publish(output_root, files, manifest_name, metadata, *, protected_roots, max_bytes, chunk_bytes=64 * 1024,
             expected_parent_identity=None):
    manifest = Record.of(dict(metadata, members=_members(files))).payload.encode("utf-8")
    files[manifest_name] = manifest
    marker = _sha(manifest)
    path = write_new_directory(output_root, files, marker=marker.encode("ascii"),
                               protected_roots=protected_roots, max_bytes=max_bytes, chunk_bytes=chunk_bytes,
                               expected_parent_identity=expected_parent_identity)
    return path, marker


@dataclass(frozen=True, slots=True)
class ResearchDossier:
    record: Record
    protected_roots: tuple[str, ...] = field(default=(), compare=False, repr=False)

    def __post_init__(self):
        if type(self.record) is not Record or type(self.protected_roots) is not tuple:
            raise TypeError("immutable Research dossier and protected roots required")
        data = self.record.data
        if (data.keys() != {"schema", "scope", "section_ids", "provenance", "sections"} or data["schema"] != _SCHEMA
                or data["scope"] != _SCOPE or data["provenance"] != _metadata(data["sections"])
                or data["section_ids"] != {name: Record.of(row).identity for name, row in data["sections"].items()}):
            raise EvidenceError("exact immutable Research dossier and evidence bindings required")

    @classmethod
    def assemble(cls, *, mechanism, parameter_panel, forward, protected_roots=()):
        records = dict(mechanism=mechanism, parameter_panel=parameter_panel, forward=forward)
        if any(type(record) is not Record for record in records.values()):
            raise TypeError("three immutable Research evidence records required")
        sections = {name: record.data for name, record in records.items()}
        data = dict(schema=_SCHEMA, scope=_SCOPE, section_ids={name: record.identity for name, record in records.items()},
                    provenance=_metadata(sections), sections=sections)
        return cls(Record.of(data), protected_roots)

    @property
    def identity(self):
        return self.record.identity

    @property
    def data(self):
        return self.record.data

    def to_json(self):
        return self.record.payload

    @classmethod
    def read_export(cls, output_root, *, expected_id=None, max_bytes=64 * 1024**2, expected_manifest_sha256=None):
        """Reopen a caller-authorized Research dossier with its original sections."""
        record, manifest, root = read_dossier_export(output_root, export_schema=_EXPORT_SCHEMA,
            dossier_schema=_SCHEMA, max_bytes=max_bytes, expected_id=expected_id,
            expected_manifest_sha256=expected_manifest_sha256)
        dossier = cls(record, (root,))
        if dossier.data["section_ids"] != manifest.get("section_ids"):
            raise EvidenceError("Research sections differ from the committed export")
        return dossier

    def review_forward_origin(self, fold_id, *, catalog, access):
        """Follow the retained failure or abstention to its registered sources."""
        from .dossier_review import review_forward_origin

        return review_forward_origin(self, fold_id, catalog=catalog, access=access)

    def plot_exposure(self, *, theme="dark", figsize=(14, 9), export=None):
        """Return headless pages of the realized exposure-time section."""
        require_dossier_plot_destination(export, self.protected_roots)
        if (len(figsize) != 2 or any(type(value) not in (int, float) for value in figsize)
                or not 6 <= figsize[0] <= 20 or not 5 <= figsize[1] <= 16):
            raise ResourceLimit("exposure figure requires width 6–20 and height 5–16 inches")
        from quantbt.viz.domain_renderer import render_domain_view
        from quantbt.viz.domain_ri_research import exposure_view

        return render_domain_view(exposure_view(self), theme=theme, figsize=figsize, export=export)

    def markdown(self):
        data = self.data
        sections, sources = data["sections"], data["provenance"]
        mechanism, parameters, forward = (sections[name] for name in _SCHEMAS)
        panel, summary = parameters["panel"], forward["summary"]
        lines = ["# Regime Intelligence Research dossier", "",
                 f"Dossier `{self.identity}`", "",
                 "The three sections preserve their independently declared cohorts and cutoffs.", "",
                 "## Mechanism", "",
                 f"Status **{_text(mechanism['status'])}** · account {_text(mechanism['binding']['account_scope_id'])} · "
                 f"axis {_text(mechanism['binding']['axis_id'])} · cutoff {_text(mechanism['cutoff_ns'])} ns.", ""]
        for field, component in mechanism["components"].items():
            lines.append(f"- {_text(field)} · {_text(component['status'])} · {_text(component.get('reason'))}")
        costs = mechanism["components"]["COST_ATTRIBUTION"]
        observed = costs.get("account", {}).get("observed_components")
        if observed is not None:
            lines += ["", f"Reconciled period net PnL {_text(observed['net_pnl'])} {_text(costs['currency'])} · "
                          f"fee {_text(observed['fee'])} · carry {_text(observed['carry'])}."]
        interpretation = mechanism["interpretation"]
        lines.extend(["", f"Interpretation **{_text(interpretation['status'])}**.",
                      *(f"- {_text(item['id'])} · {_text(item['label'])} · {_text(item['control'])}"
                        for item in interpretation["hypotheses"]),
                      "", "## Parameter by regime", "",
                      f"Status **{_text(panel['status'])}** · axis {_text(panel['axis_id'])} · "
                      f"metric {_text(panel['metric']['metric_id'])} · cutoff {_text(parameters['cutoff_ns'])} ns.",
                      "", "| State | Comparable candidates | Adverse values |",
                      "| --- | ---: | ---: |"])
        for state in panel["states"]:
            values = (state["state"], state["comparable_candidates"], state["adverse_values"])
            lines.append("| " + " | ".join(map(_text, values)) + " |")
        lines.extend(["", "## Retained Forward development labels", "",
                      f"Coverage **{_text(forward['coverage'])}** · {_text(summary['matched_origins'])} matched "
                      f"of {_text(summary['planned_origins'])} planned · cutoff {_text(forward['cutoff_ns'])} ns.",
                      f"Observed mean difference {_text(summary['mean_difference'])} {_text(summary['unit'])}.", "",
                      *(f"- {_text(blocker)}" for blocker in forward["blockers"]), "",
                      "## Evidence references", "",
                      "| Section | Record ID | Cutoff (ns) |", "| --- | --- | ---: |",
                      *(f"| {_text(name)} | `{data['section_ids'][name]}` | {_text(sources[name]['cutoff_ns'])} |"
                        for name in _SCHEMAS), "",
                      "The JSON retains numeric values, per-row support, dispositions and source references.", ""])
        return "\n".join(lines)

    def export(self, output_root, *, max_bytes=64 * 1024**2, chunk_bytes=64 * 1024):
        return self._export(output_root, max_bytes=max_bytes, chunk_bytes=chunk_bytes)

    def _export(self, output_root, *, max_bytes, chunk_bytes, expected_parent_identity=None):
        payload = dict(schema=_EXPORT_SCHEMA, dossier_id=self.identity,
                       dossier_schema=_SCHEMA, core_version=__version__, section_ids=self.data["section_ids"])
        files = {"dossier.json": self.to_json().encode("utf-8"), "report.md": self.markdown().encode("utf-8")}
        path, _ = _publish(output_root, files, "ri_manifest.json", payload,
                           protected_roots=self.protected_roots, max_bytes=max_bytes, chunk_bytes=chunk_bytes,
                           expected_parent_identity=expected_parent_identity)
        return path

    def write_request(self, output_root, *, max_bytes=64 * 1024**2):
        """Write a detached transport and return its independently reviewable request ID."""
        files = {_FILENAMES[name]: Record.of(value).payload.encode("utf-8")
                 for name, value in self.data["sections"].items()}
        _, request_id = _publish(output_root, files, "request.json", dict(schema=_REQUEST),
                                 protected_roots=self.protected_roots, max_bytes=max_bytes)
        return request_id


def read_research_request(root, expected_request_id, budget):
    if not _is_sha256(expected_request_id):
        raise EvidenceError("exact externally reviewed Research request SHA-256 required")
    total = ByteBudget(budget.max_total_bytes)
    with open_root(root) as directory:
        marker = directory.read_bytes("COMMITTED", max_bytes=64, budget=total, expected_bytes=64)
        if marker != expected_request_id.encode("ascii"):
            raise EvidenceError("Research request commit differs from the reviewed identity")
        raw = directory.read_bytes("request.json", max_bytes=budget.max_manifest_bytes, budget=total,
                                   expected_sha256=expected_request_id)
        manifest = strict_json(raw)
        if (type(manifest) is not dict or manifest.keys() != {"schema", "members"} or manifest["schema"] != _REQUEST
                or type(manifest["members"]) is not dict or set(manifest["members"]) != set(_FILENAMES.values())):
            raise EvidenceError("unsupported Research request fields or members")
        result = {}
        for name, filename in _FILENAMES.items():
            meta = manifest["members"][filename]
            if (type(meta) is not dict or meta.keys() != {"bytes", "sha256"}
                    or not _is_sha256(meta["sha256"]) or type(meta["bytes"]) is not int or meta["bytes"] < 1):
                raise EvidenceError("exact Research section byte count and SHA-256 required")
            payload = directory.read_bytes(filename, max_bytes=budget.max_artifact_bytes, budget=total,
                                           expected_bytes=meta["bytes"], expected_sha256=meta["sha256"])
            record = Record.of(strict_json(payload))
            if record.identity != meta["sha256"]:
                raise EvidenceError("canonical immutable Research section required")
            result[name] = record
    return result
