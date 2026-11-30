"""Explicit publication of immutable Quick and Research report generations."""

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
import os
import stat

from quantbt.mode5.dossier.records import Record, require_text

from ..access import AccessPolicy, AccessWitness, DEVELOPMENT_ROLES
from ..regime_catalog import _is_sha256
from .errors import ArchiveSecurityError, EvidenceConflict, EvidenceError
from .safe_io import ByteBudget, open_root, root_path, strict_json


_SCHEMA = "quantbt.ri.dossier_publication.v1"
_MAX_METADATA = 8192


def _dossier_types():
    from ..quick_dossier import QuickDossier
    from .research_dossier import ResearchDossier

    return {"quantbt.ri.quick_dossier.v1": QuickDossier,
            "quantbt.ri.research_dossier.v1": ResearchDossier}


@dataclass(frozen=True, slots=True)
class DossierPublicationV1:
    stream_id: str
    dossier_id: str
    dossier_schema: str
    role: str
    start_ns: int
    source_watermark_ns: int
    ready_ns: int

    def __post_init__(self):
        require_text(self.stream_id)
        if (len(self.stream_id) > 256 or not _is_sha256(self.dossier_id)
                or self.dossier_schema not in _dossier_types() or self.role not in DEVELOPMENT_ROLES):
            raise EvidenceError("exact supported development dossier and publication stream required")
        self.witness

    @property
    def witness(self):
        identity = Record.of(dict(schema=_SCHEMA, **asdict(self))).identity
        return AccessWitness(identity, self.role, self.start_ns, self.source_watermark_ns, self.ready_ns)

    def require(self, access):
        if type(access) is not AccessPolicy or access.purpose != "diagnostic":
            raise PermissionError("current diagnostic publication grant required")
        access.require(self.witness)

    def verify_dossier(self, dossier):
        if type(dossier) is not _dossier_types()[self.dossier_schema] or dossier.identity != self.dossier_id:
            raise EvidenceError("dossier identity differs from its registered publication")
        if self.dossier_schema == "quantbt.ri.quick_dossier.v1":
            observed_cutoffs = (dossier.data["asof_ns"],)
        else:
            observed_cutoffs = tuple(row["cutoff_ns"] for row in dossier.data["provenance"].values())
        if max(observed_cutoffs) > self.source_watermark_ns:
            raise EvidenceError("source watermark precedes the dossier evidence cutoff")


def _read_metadata(directory, name):
    raw = directory.read_bytes(name, max_bytes=_MAX_METADATA, budget=ByteBudget(_MAX_METADATA))
    value = strict_json(raw)
    if type(value) is not dict or Record.of(value).payload.encode() != raw:
        raise EvidenceError("canonical dossier publication metadata required")
    return value


def _exists(directory, name):
    try:
        os.stat(name, dir_fd=directory._descriptor, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


def _put_new(directory, name, value):
    raw = Record.of(value).payload.encode()
    if len(raw) > _MAX_METADATA:
        raise EvidenceError("dossier publication metadata exceeds its budget")
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=directory._descriptor)
    with os.fdopen(fd, "wb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("incomplete publication metadata write")
        stream.flush()
        os.fsync(stream.fileno())


@contextmanager
def _publish_lock(directory):
    import fcntl

    fd = os.open(".publish.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                 0o600, dir_fd=directory._descriptor)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ArchiveSecurityError("explicit regular dossier publication lock required")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise EvidenceConflict("another dossier publication is in progress") from error
        yield
    finally:
        os.close(fd)


def _attempt_id(value):
    if not _is_sha256(value):
        raise EvidenceError("exact 64-character publication attempt identity required")
    return value


def _intent(attempt, registration, expected_previous):
    if expected_previous is not None:
        _attempt_id(expected_previous)
    return dict(schema=_SCHEMA, attempt_id=_attempt_id(attempt),
                registration=asdict(registration), previous_attempt_id=expected_previous)


def _decode_intent(value):
    if (set(value) != {"schema", "attempt_id", "registration", "previous_attempt_id"}
            or value["schema"] != _SCHEMA or type(value["registration"]) is not dict):
        raise EvidenceError("exact publication intent required")
    try:
        registration = DossierPublicationV1(**value["registration"])
    except TypeError as error:
        raise EvidenceError("invalid publication registration fields") from error
    if value != _intent(value["attempt_id"], registration, value["previous_attempt_id"]):
        raise EvidenceError("publication intent identity differs")
    return registration


def _head(directory):
    if not _exists(directory, "CURRENT"):
        return None
    value = _read_metadata(directory, "CURRENT")
    if set(value) != {"intent", "export_sha256"} or not _is_sha256(value["export_sha256"]):
        raise EvidenceError("the current dossier pointer must bind its original export hash")
    if type(value["intent"]) is not dict:
        raise EvidenceError("invalid current dossier intent")
    _decode_intent(value["intent"])
    return value


def _member_path(attempt):
    return "generation-" + _attempt_id(attempt)


def _marker(directory, name):
    return directory.read_bytes(name, max_bytes=64, budget=ByteBudget(64), expected_bytes=64).decode("ascii")


def _verify_root(root, directory):
    with open_root(root) as current:
        if current.identity != directory.identity:
            raise EvidenceConflict("dossier publication root changed during operation")


def _verify_generation(directory, head):
    intent = head["intent"]
    member = _member_path(intent["attempt_id"])
    with directory.directory(member) as generation:
        if _read_metadata(generation, "intent.json") != intent:
            raise EvidenceError("committed dossier intent differs from the current generation")
        if _marker(generation, "dossier/COMMITTED") != head["export_sha256"]:
            raise EvidenceError("committed dossier generation hash differs from CURRENT")
    return member


def publish_dossier(root, dossier, *, registration, attempt_id, expected_previous, access,
                    max_bytes=64 * 1024**2, chunk_bytes=64 * 1024):
    """Publish one complete export with an exact predecessor and a newer source watermark."""
    if type(registration) is not DossierPublicationV1:
        raise TypeError("typed dossier publication registration required")
    registration.require(access)
    registration.verify_dossier(dossier)
    intent = _intent(attempt_id, registration, expected_previous)
    path = Path(root_path(root))
    if any(path.is_relative_to(source) or Path(source).is_relative_to(path)
           for source in dossier.protected_roots):
        raise ArchiveSecurityError("publication root must be outside protected evidence and dossier roots")
    with open_root(path) as directory, _publish_lock(directory):
        head = _head(directory)
        if head is not None:
            active = head["intent"]
            previous = _decode_intent(active)
            if (previous.stream_id, previous.role, previous.dossier_schema) != (
                    registration.stream_id, registration.role, registration.dossier_schema):
                raise EvidenceConflict("registered dossier stream differs from CURRENT")
            previous.require(access)
            _verify_generation(directory, head)
            if active == intent:
                return Record.of(head)
            if expected_previous != active["attempt_id"]:
                raise EvidenceConflict("publication predecessor differs from CURRENT")
            if registration.source_watermark_ns <= previous.source_watermark_ns:
                raise EvidenceConflict("source watermark has not advanced")
        elif expected_previous is not None:
            raise EvidenceConflict("publication predecessor is absent")

        name = _member_path(attempt_id)
        os.mkdir(name, mode=0o700, dir_fd=directory._descriptor)
        with directory.directory(name) as generation:
            _put_new(generation, "intent.json", intent)
            os.fsync(generation._descriptor)
            os.fsync(directory._descriptor)
            dossier._export(path / name / "dossier", max_bytes=max_bytes, chunk_bytes=chunk_bytes,
                            expected_parent_identity=generation.identity)
            export_sha = _marker(generation, "dossier/COMMITTED")
        head = dict(intent=intent, export_sha256=export_sha)
        _verify_root(path, directory)
        _verify_generation(directory, head)
        temporary = ".current-" + attempt_id
        _put_new(directory, temporary, head)
        os.replace(temporary, "CURRENT", src_dir_fd=directory._descriptor, dst_dir_fd=directory._descriptor)
        os.fsync(directory._descriptor)
    return Record.of(head)


def open_published_dossier(root, *, access, expected_stream, min_watermark_ns=None, max_bytes=64 * 1024**2):
    """Open only the generation selected by one atomic CURRENT snapshot."""
    require_text(expected_stream)
    if min_watermark_ns is not None and type(min_watermark_ns) is not int:
        raise EvidenceError("minimum source watermark must be an exact integer")
    path = Path(root_path(root))
    with open_root(path) as directory:
        head = _head(directory)
        if head is None:
            raise EvidenceError("no dossier generation has been published")
        registration = _decode_intent(head["intent"])
        registration.require(access)
        if registration.stream_id != expected_stream:
            raise EvidenceConflict("current dossier has a different stream identity")
        if min_watermark_ns is not None and registration.source_watermark_ns < min_watermark_ns:
            raise EvidenceConflict("current dossier source watermark is stale")
        member = _verify_generation(directory, head)
        reader = _dossier_types()[registration.dossier_schema]
        dossier = reader.read_export(path / member / "dossier", max_bytes=max_bytes,
                                    expected_manifest_sha256=head["export_sha256"])
        _verify_root(path, directory)
        _verify_generation(directory, head)
        registration.verify_dossier(dossier)
    return dossier


def inspect_publication_attempt(root, *, attempt_id, access):
    """Return the retained attempt disposition without opening dossier tables."""
    path = root_path(root)
    with open_root(path) as directory, directory.directory(_member_path(attempt_id)) as generation:
        intent = _read_metadata(generation, "intent.json")
        _decode_intent(intent).require(access)
        if intent["attempt_id"] != attempt_id:
            raise EvidenceError("publication intent points to a different attempt")
        sealed = False
        if _exists(generation, "dossier"):
            with generation.directory("dossier") as exports:
                sealed = _exists(exports, "COMMITTED")
        head = _head(directory)
        status = "INCOMPLETE"
        if head is not None and head["intent"] == intent:
            _verify_generation(directory, head)
            status = "COMMITTED"
        elif sealed:
            status = "SEALED_INACTIVE"
    return Record.of(dict(status=status, intent=intent))
