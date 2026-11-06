"""Descriptor-relative new-root exports, shared by reports and legacy sidecars."""
from hashlib import sha256
import os
from pathlib import Path

from quantbt.mode5.dossier.records import Record

from .contracts import EvidenceBundle, integer
from .errors import ArchiveSecurityError, EvidenceConflict, ResourceLimit
from .safe_io import open_root


def write_new_directory(output_root, files, *, marker, protected_roots=(), max_bytes=64*1024**2):
    target = Path(output_root).absolute()
    integer(max_bytes, "export byte limit", minimum=1)
    if target.name in {"", ".", ".."} or any(Path(name).name != name for name in files):
        raise ArchiveSecurityError("flat named files in an explicit new output directory required")
    if any(target.is_relative_to(Path(root).absolute()) or Path(root).absolute().is_relative_to(target)
           for root in protected_roots):
        raise ArchiveSecurityError("report/sidecar output must be outside source archive roots")
    if sum(map(len, files.values())) + len(marker) > max_bytes:
        raise ResourceLimit("complete export exceeds byte limit; use explicit result pages")
    with open_root(target.parent) as parent:
        os.mkdir(target.name, mode=0o700, dir_fd=parent._descriptor)
        with parent.directory(target.name) as directory:
            identity = directory.identity
            try:
                for name, value in (*files.items(), ("COMMITTED", marker)):
                    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                 0o600, dir_fd=directory._descriptor)
                    with os.fdopen(fd, "wb") as stream:
                        stream.write(value)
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
