"""Descriptor-relative new-root exports, shared by reports and legacy sidecars."""
from hashlib import sha256
import os
from pathlib import Path

from quantbt.mode5.dossier.records import Record

from .contracts import EvidenceBundle, integer
from .errors import ArchiveSecurityError, EvidenceConflict, EvidenceError, ResourceLimit
from .safe_io import ByteBudget, open_root, root_path, strict_json


def read_dossier_export(output_root, *, export_schema, dossier_schema, max_bytes, expected_id=None,
                        expected_manifest_sha256=None):
    """Verify the committed dossier and report from a caller-authorized root."""
    integer(max_bytes, "read byte limit", minimum=1)
    root = root_path(output_root)
    budget = ByteBudget(max_bytes)
    with open_root(root) as directory:
        marker = directory.read_bytes("COMMITTED", max_bytes=64, budget=budget, expected_bytes=64)
        if expected_manifest_sha256 is not None and marker != expected_manifest_sha256.encode("ascii"):
            raise EvidenceError("dossier manifest differs from the expected publication hash")
        envelope = directory.read_bytes("ri_manifest.json", max_bytes=max_bytes, budget=budget)
        if sha256(envelope).hexdigest().encode() != marker:
            raise EvidenceError("dossier export manifest differs from the commit marker")
        manifest = strict_json(envelope)
        if (type(manifest) is not dict or manifest.get("schema") != export_schema
                or manifest.get("dossier_schema") != dossier_schema):
            raise EvidenceError("versioned dossier export manifest required")
        members = manifest.get("members")
        if type(members) is not dict or set(members) != {"dossier.json", "report.md"}:
            raise EvidenceError("export must bind the dossier and report")
        for name, member in members.items():
            if (type(member) is not dict or type(member.get("bytes")) is not int
                    or type(member.get("sha256")) is not str):
                raise EvidenceError("export member requires exact length and SHA256")
            limits = dict(max_bytes=max_bytes, budget=budget, expected_bytes=member["bytes"],
                          expected_sha256=member["sha256"])
            if name == "dossier.json":
                payload = directory.read_bytes(name, **limits)
            else:
                directory.verify_bytes(name, **limits)
    data = strict_json(payload)
    if type(data) is not dict or data.get("schema") != dossier_schema:
        raise EvidenceError("versioned dossier record required")
    record = Record.of(data)
    if (record.payload.encode() != payload or record.identity != manifest.get("dossier_id")
            or (expected_id is not None and record.identity != expected_id)):
        raise EvidenceError("dossier identity differs from the committed or expected identity")
    return record, manifest, root


def require_dossier_plot_destination(export, protected_roots):
    if export is not None:
        target = Path(export).resolve()
        if any(target.is_relative_to(Path(root).resolve()) for root in protected_roots):
            raise ArchiveSecurityError("plot export must be outside protected dossier and evidence roots")


def _write_export_member(stream, value, chunk_bytes):
    view = memoryview(value)
    for start in range(0, len(view), chunk_bytes):
        block = view[start:start + chunk_bytes]
        if stream.write(block) != len(block):
            raise OSError("incomplete dossier member write")


def write_new_directory(output_root, files, *, marker, protected_roots=(), max_bytes=64*1024**2,
                        chunk_bytes=64*1024, expected_parent_identity=None):
    target = Path(output_root).absolute()
    integer(max_bytes, "export byte limit", minimum=1)
    integer(chunk_bytes, "export chunk size", minimum=1024)
    if chunk_bytes > 1024**2:
        raise ResourceLimit("export chunk size exceeds 1 MiB")
    if target.name in {"", ".", ".."} or any(Path(name).name != name for name in files):
        raise ArchiveSecurityError("flat named files in an explicit new output directory required")
    if any(target.is_relative_to(Path(root).absolute()) or Path(root).absolute().is_relative_to(target)
           for root in protected_roots):
        raise ArchiveSecurityError("report/sidecar output must be outside source archive roots")
    if sum(map(len, files.values())) + len(marker) > max_bytes:
        raise ResourceLimit("complete export exceeds byte limit; use explicit result pages")
    with open_root(target.parent) as parent:
        if expected_parent_identity is not None and parent.identity != expected_parent_identity:
            raise EvidenceConflict("export parent directory changed before write")
        os.mkdir(target.name, mode=0o700, dir_fd=parent._descriptor)
        with parent.directory(target.name) as directory:
            identity = directory.identity
            try:
                for name, value in (*files.items(), ("COMMITTED", marker)):
                    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                 0o600, dir_fd=directory._descriptor)
                    with os.fdopen(fd, "wb") as stream:
                        _write_export_member(stream, value, chunk_bytes)
                        stream.flush()
                        os.fsync(stream.fileno())
                os.fsync(directory._descriptor)
                os.fsync(parent._descriptor)
                with open_root(target) as current:
                    if current.identity != identity:
                        raise EvidenceConflict("export directory changed during commit")
            except BaseException:
                try:
                    os.unlink("COMMITTED", dir_fd=directory._descriptor)
                except FileNotFoundError:
                    pass
                raise
    return target


def export_evidence(bundle, output_root, *, protected_roots=(), max_bytes=64*1024**2):
    """Explicit canonical sidecar export; originals are never modified."""
    if not isinstance(bundle, EvidenceBundle):
        raise TypeError("immutable evidence bundle required")
    files, descriptors = {}, {}
    data = bundle.record.data
    for name, rows in data["tables"].items():
        import json
        payload = json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        filename = name + ".json"
        files[filename] = payload
        columns = sorted(rows[0]) if rows else []
        descriptors[name] = dict(path=filename, format="json", sha256=sha256(payload).hexdigest(),
                                 bytes=len(payload), rows=len(rows), columns=columns)
    envelope = Record.of(dict(schema="quantbt.apf_directory.v1", manifest=data["manifest"], tables=descriptors)).payload.encode()
    files["manifest.json"] = envelope
    return write_new_directory(output_root, files, marker=sha256(envelope).hexdigest().encode(),
                               protected_roots=protected_roots, max_bytes=max_bytes)
