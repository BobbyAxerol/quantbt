"""One preregistered RI look using existing manifest rights and QMS history."""

from contextlib import contextmanager
from dataclasses import asdict, dataclass
import os
from pathlib import Path
import re
import stat
from collections.abc import Callable

import pandas as pd

from quantbt.mode5.dossier.records import Record, require_text
from quantbt.optimization.meta_selection.history import MetaHistory, SealedTaskRevision

from ..access import AccessPolicy, AccessWitness
from ..apf.safe_io import ByteBudget, open_root, relative_parts, strict_json
from .contracts import FoldSlot


DAY_NS = 86_400_000_000_000
MAX_RECORD_BYTES = 4 * 1024**2
INDEPENDENT_ROLE = "independent_holdout"
DEVELOPMENT_ROLES = frozenset({"development", "diagnostic_development", "DEVELOPMENT_REVIEWED"})


def _sha256(value):
    if type(value) is not str or re.fullmatch("[0-9a-f]{64}", value) is None:
        raise ValueError("exact SHA-256 identity required")


@dataclass(frozen=True)
class ConfirmationSource:
    """Manifest metadata only. Outcome bytes are read after the look is booked."""

    witness: AccessWitness
    dataset_version: str
    source_sha256: str
    member: str
    bytes: int

    def __post_init__(self):
        if not isinstance(self.witness, AccessWitness):
            raise TypeError("existing typed manifest witness required")
        require_text(self.dataset_version)
        _sha256(self.source_sha256)
        relative_parts(self.member)
        if type(self.bytes) is not int or not 0 < self.bytes <= 16 * 1024**2:
            raise ValueError("confirmation input byte limit exceeded")

    @property
    def identity(self):
        return Record.of(asdict(self)).identity


@dataclass(frozen=True)
class ConfirmationPlan:
    """Exact registration of one common continuous account window."""

    protocol: Record
    source: ConfirmationSource
    registered_ns: int
    cutoff_ns: int
    owner: str
    researcher: str
    reviewer: str
    instrument: str
    origins: tuple[FoldSlot, ...]
    development: tuple[AccessWitness, ...] = ()
    selection_revision_ids: tuple[str, ...] = ()
    look: int = 1

    def __post_init__(self):
        if not isinstance(self.protocol, Record) or not isinstance(self.source, ConfirmationSource):
            raise TypeError("frozen protocol and manifest metadata required")
        for value in (self.owner, self.researcher, self.reviewer, self.instrument):
            require_text(value)
        if (self.reviewer in {self.owner, self.researcher} or type(self.look) is not int or self.look != 1
                or any(type(t) is not int for t in (self.registered_ns, self.cutoff_ns))):
            raise ValueError("one look with an independently identified reviewer and explicit clock required")
        if (type(self.origins) is not tuple or not 1 <= len(self.origins) <= 128
                or any(type(s) is not FoldSlot for s in self.origins)
                or tuple(s.fold_id for s in self.origins) != tuple(map(str, range(len(self.origins))))):
            raise ValueError("distinct fixed origin groups required")
        for slot in self.origins:
            start = pd.Timestamp(slot.start_ns, unit="ns", tz="UTC")
            end = start + pd.offsets.MonthBegin()
            if start.day != 1 or slot.start_ns % DAY_NS or slot.stop_ns != end.value - DAY_NS + 1:
                raise ValueError("fixed complete UTC calendar-month groups required")
        if any(a.stop_ns + DAY_NS - 1 != b.start_ns for a, b in zip(self.origins, self.origins[1:])):
            raise ValueError("overlapping, reordered or gapped confirmation origins")
        witness = self.source.witness
        if (witness.role not in {INDEPENDENT_ROLE, "synthetic"}
                or not self.registered_ns < self.cutoff_ns
                or not witness.start_ns <= self.origins[0].start_ns
                or not self.origins[-1].stop_ns <= witness.end_ns <= witness.ready_ns <= self.cutoff_ns):
            raise ValueError("source does not cover a prospectively registered and mature evaluation calendar")
        if (type(self.development) is not tuple or len(self.development) > 128
                or any(type(s) is not AccessWitness for s in self.development)
                or len({s.manifest_id for s in self.development}) != len(self.development)):
            raise ValueError("distinct bounded development source roster required")
        roles = DEVELOPMENT_ROLES | {"synthetic"} if self.synthetic else DEVELOPMENT_ROLES
        for source in self.development:
            if (source.role not in roles or source.manifest_id == witness.manifest_id
                    or source.end_ns > witness.start_ns or source.ready_ns >= self.origins[0].start_ns - DAY_NS):
                raise PermissionError("development role, protected interval overlap or development publication")
        if (type(self.selection_revision_ids) is not tuple or len(self.selection_revision_ids) > 512
                or len(set(self.selection_revision_ids)) != len(self.selection_revision_ids)
                or bool(self.selection_revision_ids) != bool(self.development)):
            raise ValueError("frozen eligible revisions and corresponding development sources required")
        for revision in self.selection_revision_ids:
            _sha256(revision)

    @property
    def identity(self):
        return Record.of(asdict(self)).identity

    @property
    def synthetic(self):
        return self.source.witness.role == "synthetic"


@dataclass(frozen=True)
class ConfirmationRights:
    """Grant chronology and externally authenticated owner/reviewer receipts."""

    access: AccessPolicy
    issued_ns: int
    expires_ns: int
    owner_receipt: Record | None = None
    reviewer_receipt: Record | None = None

    @property
    def identity(self):
        return Record.of(asdict(self)).identity

    def require(self, plan, now_ns, authenticate):
        witness = plan.source.witness
        expected_purpose = "diagnostic" if plan.synthetic else "independent_validation"
        if (not isinstance(self.access, AccessPolicy) or self.access.purpose != expected_purpose
                or self.access.roles != (witness.role,) or self.access.manifests != (witness.manifest_id,)
                or self.access.cutoff_ns != plan.cutoff_ns):
            raise PermissionError("exact manifest, role, purpose and fixed cutoff grant required")
        if (any(type(t) is not int for t in (self.issued_ns, self.expires_ns, now_ns))
                or not plan.registered_ns <= self.issued_ns <= now_ns < self.expires_ns
                or now_ns < plan.cutoff_ns):
            raise PermissionError("future, expired or premature confirmation grant")
        self.access.require(witness)
        if plan.synthetic:
            if self.owner_receipt is not None or self.reviewer_receipt is not None:
                raise PermissionError("synthetic rehearsal cannot carry independent attestation")
            return
        owner = dict(schema="quantbt.ri.untouched_attestation.v1", signer=plan.owner, plan_id=plan.identity,
                     source_id=plan.source.identity, untouched=True, prior_outcome_looks=0,
                     no_development_selection=True)
        reviewer = dict(schema="quantbt.ri.independent_admission.v1", signer=plan.reviewer,
                        plan_id=plan.identity, source_id=plan.source.identity, grant_id=self.access.identity,
                        issued_ns=self.issued_ns, expires_ns=self.expires_ns,
                        independent_of_policy_selection_and_outcomes=True,
                        owner_receipt_id=Record.of(owner).identity)
        for signed, expected in ((self.owner_receipt, owner), (self.reviewer_receipt, reviewer)):
            if (signed != Record.of(expected)
                    or not callable(authenticate) or authenticate(signed) != expected["signer"]):
                raise PermissionError("exact authenticated owner and independent reviewer evidence required")


class FrozenConfirmationHistory(MetaHistory):
    """Keep owner-generated evaluation revisions outside every fitting snapshot."""

    def __init__(self, plan: ConfirmationPlan, revisions: tuple[SealedTaskRevision, ...]):
        super().__init__()
        self._manifest = plan.source.witness.manifest_id
        self._training = MetaHistory()
        sources = {witness.manifest_id: witness for witness in plan.development}
        if (type(revisions) is not tuple or any(type(r) is not SealedTaskRevision for r in revisions)
                or tuple(r.revision_id for r in revisions) != plan.selection_revision_ids):
            raise PermissionError("training revision roster differs from the frozen plan")
        for revision in revisions:
            task = revision.task
            source = sources.get(task.corpus_id)
            if (source is None or revision.verification == "unverified"
                    or task.is_start.value < source.start_ns or task.forward_end.value >= source.end_ns
                    or revision.revision_available_at.value > source.ready_ns):
                raise PermissionError("training revision is outside its frozen development-only witness")
            self._training.append(revision)

    def append(self, revision: SealedTaskRevision):
        if revision.task.corpus_id != self._manifest:
            raise PermissionError("evaluation history writers may only append the evaluation manifest")
        return super().append(revision)

    def snapshot(self, **kwargs):
        return self._training.snapshot(**kwargs)


class ConfirmationLedger:
    """Audit stores use a caller-owned directory with durable, exclusive claims."""

    def __init__(self, directory: Path):
        self.directory = Path(directory).absolute()
        if self.directory.resolve(strict=True) != self.directory or not self.directory.is_dir():
            raise ValueError("a canonical ledger directory is required")

    @contextmanager
    def _store(self):
        fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            yield fd
        finally:
            os.close(fd)

    def _require_current_store(self, fd, when):
        message = f"ledger directory changed {when}"
        try:
            current = self.directory.stat(follow_symlinks=False)
        except (FileNotFoundError, NotADirectoryError) as exc:
            raise PermissionError(message) from exc
        if not os.path.samestat(current, os.fstat(fd)):
            raise PermissionError(message)

    @staticmethod
    def _read(fd, file):
        handle = os.open(file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(handle, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError("regular immutable ledger receipt required")
            payload = stream.read(MAX_RECORD_BYTES + 1)
        if len(payload) > MAX_RECORD_BYTES:
            raise ValueError("ledger receipt byte limit exceeded")
        envelope = strict_json(payload)
        record = Record.of(envelope["record"])
        if envelope != {"record": record.data, "sha256": record.identity}:
            raise ValueError("ledger receipt integrity check failed")
        return record.data

    @staticmethod
    def _seal(fd, name, data):
        record = Record.of(data)
        envelope = Record.of({"record": record.data, "sha256": record.identity}).payload.encode()
        if len(envelope) > MAX_RECORD_BYTES:
            raise ValueError("ledger receipt byte limit exceeded")
        handle = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        with os.fdopen(handle, "wb") as stream:
            stream.write(envelope)
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(fd)
        return record

    @staticmethod
    def _booking(plan, rights):
        from .confirmation_results import PROTOCOL

        if plan.protocol != PROTOCOL:
            raise PermissionError("unregistered RI protocol or changed thresholds")
        name = PROTOCOL.data["hypothesis_family_id"] + ("-synthetic" if plan.synthetic else "-independent")
        return name, dict(schema="quantbt.ri.confirmation_look.v1", plan_id=plan.identity,
                          rights_id=rights.identity, source_id=plan.source.identity, look=plan.look,
                          hypothesis_family_id=PROTOCOL.data["hypothesis_family_id"], synthetic=plan.synthetic)

    def run(self, plan: ConfirmationPlan, rights: ConfirmationRights, *, now_ns: int, archive: Path,
            execute_arm: Callable, training: tuple[SealedTaskRevision, ...] = (), authenticate=None):
        """Spend one look before the first verified source read and retain any failure."""
        from .confirmation_results import analyze_pair, read_arm

        with self._store() as fd:
            rights.require(plan, now_ns, authenticate)
            name, booking = self._booking(plan, rights)
            histories = {arm: FrozenConfirmationHistory(plan, training) for arm in ("C0", "C1")}
            self._require_current_store(fd, "during booking")
            try:
                self._seal(fd, name + ".start.json", booking)
            except FileExistsError as exc:
                raise PermissionError("look already spent or in progress; use verified readback") from exc
            try:
                self._require_current_store(fd, "before confirmation source read")
                source = plan.source
                with open_root(archive) as root:
                    payload = root.read_bytes(source.member, max_bytes=source.bytes, budget=ByteBudget(source.bytes),
                                              expected_bytes=source.bytes, expected_sha256=source.source_sha256)
                arms = {arm: read_arm(arm, plan, rights.access, execute_arm, payload, histories[arm])
                        for arm in histories}
                result = analyze_pair(plan, arms)
                scope = "SYNTHETIC_REHEARSAL" if plan.synthetic else "INDEPENDENT_REVIEW_REQUIRED"
                terminal = booking | {"status": "SEALED", "scope": scope, "result": result}
                return self._seal(fd, name + ".end.json", terminal)
            except Exception as exc:
                try:
                    self._seal(fd, name + ".end.json",
                               booking | {"status": "FAILED", "error_type": type(exc).__name__})
                except FileExistsError:
                    # A terminal write interrupted at the filesystem boundary
                    # stays quarantined behind the spent look.
                    pass
                raise

    def read(self, plan: ConfirmationPlan, rights: ConfirmationRights, *, now_ns: int, authenticate=None):
        """Return the recorded look through the same current rights, without reopening outcomes."""
        rights.require(plan, now_ns, authenticate)
        name, booking = self._booking(plan, rights)
        with self._store() as fd:
            return self._read_booked_terminal(fd, name, booking)

    def _read_booked_terminal(self, fd, name, booking):
        if self._read(fd, name + ".start.json") != booking:
            raise PermissionError("the stored look is bound to another plan, source or grant")
        terminal = self._read(fd, name + ".end.json")
        if any(terminal.get(k) != v for k, v in booking.items()) or terminal.get("status") not in {"FAILED", "SEALED"}:
            raise ValueError("terminal confirmation receipt does not match the booked look")
        return Record.of(terminal)

    def seal_review(self, plan, rights, reviewer_receipt, *, now_ns, authenticate):
        """Bind the external review to the exact result without reopening the archive."""
        if plan.synthetic:
            raise PermissionError("synthetic rehearsals are ineligible for independent review")
        rights.require(plan, now_ns, authenticate)
        name, booking = self._booking(plan, rights)
        with self._store() as fd:
            terminal = self._read_booked_terminal(fd, name, booking)
            result = terminal.data
            if result["status"] != "SEALED":
                raise ValueError("terminal evaluation result required before scientific review")
            expected = dict(schema="quantbt.ri.independent_confirmation_review.v1", signer=plan.reviewer,
                plan_id=plan.identity, look_receipt_id=terminal.identity, verdict=result["result"]["verdict"])
            if (reviewer_receipt != Record.of(expected)
                    or authenticate(reviewer_receipt) != plan.reviewer):
                raise PermissionError("authenticated independent review of the exact evaluation is required")
            self._require_current_store(fd, "during review")
            # A later path replacement cannot redirect the write away from this descriptor.
            return self._seal(fd, name + ".review.json", expected | {"review_receipt_id": reviewer_receipt.identity})
