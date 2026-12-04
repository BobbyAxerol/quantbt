"""Detached APF results, bounded table pages and explicit new-root exports."""
from dataclasses import dataclass
from hashlib import sha256
from html import escape

from quantbt.mode5.dossier.records import Record

from .contracts import integer
from .errors import ArchiveSecurityError, EvidenceError
from .exports import write_new_directory


@dataclass(frozen=True)
class APFResult:
    record: Record
    protected_roots: tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.record, Record) or self.record.data.get("schema") != "quantbt.apf_result.v1":
            raise EvidenceError("versioned immutable APF result required")
        if type(self.protected_roots) is not tuple:
            raise EvidenceError("immutable protected source roots required")

    @property
    def identity(self):
        return sha256(self.record.payload.encode()).hexdigest()

    def to_dict(self, *, public=False):
        data = self.record.data
        if public:
            # Disclosure is deliberately reduced, not a disguised reloadable receipt.
            summary = dict(schema="quantbt.apf_public_summary.v1", result_id=self.identity,
                status=data["status"], counts=data["comparability"]["counts"],
                requested_eligibility=dict(purpose=data["plan"]["purpose"],allowed_roles=data["plan"]["allowed_roles"],
                    allowed_stages=data["plan"]["allowed_stages"],
                    comparisons=[dict(status=p["status"],simple_overlap=p["simple_overlap"],
                        eligible_overlap=p["eligible_overlap"],role_eligibility=p["role_eligibility"],
                        warnings=[w.split(":",1)[0] for w in p["warnings"]]) for p in data["comparability"]["pairs"]]),
                panels=[dict(series_id=sha256(Record.of(p["manifest"]).payload.encode()).hexdigest(),
                    stage=p["manifest"]["stage"],data_role=p["manifest"]["evidence_role"],
                    observation_status=p["manifest"]["observation_status"],
                    qualified_intervals=p["panel"]["qualified_intervals"],
                    status=p["panel"]["status"], metrics=p["panel"]["metrics"],
                    reasons=sorted({reason.split(":",1)[0] for reason in p["panel"]["reasons"]})) for p in data["series"]],
                limitations=data["limitations"])
            if "analysis" in data:
                summary["analysis"] = dict(status=data["analysis"]["status"],support=data["analysis"]["support"],
                    contribution=[dict(size=r["size"],status=r["status"],verdicts={k:v["verdict"] for k,v in r.get("contrasts",{}).items()})
                        for r in data["analysis"]["contribution"]["surface"]],
                    scope="RETURN_SCREEN_NOT_EXECUTION_OR_AUTOMATIC_APPROVAL")
                if "research_registration" in data["analysis"]:
                    from .registration import public_registration
                    summary["analysis"]["research_registration"] = public_registration(data["analysis"]["research_registration"])
            if "joint_replay" in data:
                from .replay_views import public_joint_replay
                summary["joint_replay"] = public_joint_replay(data["joint_replay"])
            if "risk_comparison" in data["comparability"]:
                from .risk_views import public_risk
                summary["risk_comparison"] = public_risk(data["comparability"]["risk_comparison"])
            return summary
        return data

    def to_json(self, *, public=False):
        return Record.of(self.to_dict(public=True)).payload if public else self.record.payload

    def page(self, run_key, *, offset=0, limit=1000):
        integer(offset, "page offset", minimum=0)
        integer(limit, "page limit", minimum=1)
        if limit > 1000:
            raise EvidenceError("page limit exceeds 1000; request another explicit page")
        rows = next((s["panel"]["rows"] for s in self.record.data["series"] if s["manifest"]["key"] == run_key), None)
        if rows is None:
            raise EvidenceError("page requires an exact result RunKey")
        return Record.of(dict(rows=rows[offset:offset+limit], total_rows=len(rows), offset=offset,
            next_offset=offset+limit if offset+limit < len(rows) else None,
            result_id=self.identity))

    def sample_coverage(self):
        """Detached pairwise, joint-eligible and retained joint-train samples."""
        from .coverage_views import sample_coverage
        return sample_coverage(self)

    def research_warnings(self):
        """Detached descriptive notices from retained research diagnostics."""
        from .research_views import shared_loss_warnings
        return Record.of(shared_loss_warnings(self.record.data))

    def markdown(self):
        data = self.record.data
        lines = ["# APF Evidence Qualification", "", "Status: " + data["status"], "",
                 "| Run | Return Status | Total TWR | Investment DD | Next Inputs |",
                 "| --- | --- | --- | --- | --- |"]
        for s in data["series"]:
            p = s["panel"]
            def show(key):
                m = p["metrics"][key]
                return f"{m['value']:.6g}" if m["value"] is not None else "UNAVAILABLE: " + str(m["reason"])
            def safe(value):
                return escape(value).replace("|", "\\|").replace("\n", " ").replace("\r", " ")
            name = safe(s["manifest"]["key"]["run_id"])
            lines.append("| " + " | ".join((name, p["status"], show("total_return"),
                show("investment_max_drawdown"), safe(", ".join(p["reasons"])) or "none for Level R")) + " |")
        lines += ["", "Physical funds, unit NAV, exposure and replay eligibility remain distinct.", ""]
        lines += ["- " + value for value in data["limitations"]]
        if any("drawdown_reporting" in item["panel"] for item in data["series"]):
            from .research_views import markdown_unit_reporting
            lines += ["", markdown_unit_reporting(data["series"])]
        if "risk_comparison" in data["comparability"]:
            from .risk_views import markdown_risk
            lines += ["", markdown_risk(data["comparability"]["risk_comparison"])]
        if "analysis" in data:
            from .research_views import markdown_analysis
            lines += ["",markdown_analysis(data["analysis"])]
        if "joint_replay" in data:
            from .replay_views import markdown_joint_replay
            lines += ["", markdown_joint_replay(data["joint_replay"])]
        return "\n".join(lines) + "\n"

    def export(self, output_root, *, public=False, max_bytes=64*1024**2, include_tables=False):
        """Write only an explicit new report directory; commit marker is last."""
        payload = self.to_json(public=public).encode()
        values = {"report.json": payload}
        if not public:
            values["report.md"] = self.markdown().encode()
            if include_tables:
                from .research_views import surface_parquet
                values["marginal_allocation_surface.parquet"] = surface_parquet(self.record.data.get("analysis"))
        elif include_tables:
            raise EvidenceError("public summary cannot export private candidate/baseline tables")
        marker = Record.of({name: sha256(value).hexdigest() for name, value in values.items()}).payload.encode()
        return write_new_directory(output_root, values, marker=marker,
            protected_roots=self.protected_roots, max_bytes=max_bytes)

    def plot(self, *, theme="light", size=None, view="contribution", preset=None, export=None,
             figsize=(14,9)):
        """Legacy research views or an explicit shared canonical domain view."""
        if export is not None:
            from pathlib import Path
            target = Path(export).resolve()
            if any(target.is_relative_to(Path(root).resolve()) for root in self.protected_roots):
                raise ArchiveSecurityError("plot export must not write into a protected evidence source")
        if view == "coverage":
            if size is not None or preset is not None:
                raise EvidenceError("coverage retains all runs; size and canonical presets do not apply")
            from .coverage_views import plot_coverage
            figure = plot_coverage(self.sample_coverage(),theme=theme,figsize=figsize)
        elif view in {"canonical","domain"} or preset is not None:
            if size is not None:
                raise ValueError("canonical APF view retains the full surface; use contribution view for one size")
            from ...viz.domain_api import plot_domain_result
            return plot_domain_result(self,view="canonical",preset=preset or "apf",export=export,
                theme=theme,figsize=figsize)
        else:
            from .research_views import plot_analysis
            figure = plot_analysis(self.record.data.get("analysis"),theme=theme,size=size,view=view)
        if export is not None:
            from ...viz.domain_renderer import export_figure
            export_figure(figure,export)
        return figure
