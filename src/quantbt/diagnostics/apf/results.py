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
            return dict(schema="quantbt.apf_public_summary.v1", result_id=self.identity,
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
        return "\n".join(lines) + "\n"

    def export(self, output_root, *, public=False, max_bytes=64*1024**2):
        """Write only an explicit new report directory; commit marker is last."""
        payload = self.to_json(public=public).encode()
        values = {"report.json": payload}
        if not public:
            values["report.md"] = self.markdown().encode()
        marker = Record.of({name: sha256(value).hexdigest() for name, value in values.items()}).payload.encode()
        return write_new_directory(output_root, values, marker=marker,
            protected_roots=self.protected_roots, max_bytes=max_bytes)
