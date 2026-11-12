"""Durable, roster-indexed pytest custody for opt-in source-only successors."""
import gzip
import hashlib
import json
import os


def _bytes(value):
    return (json.dumps(value, separators=(",", ":"), allow_nan=False)+"\n").encode()


def _sync_parents(path):
    # A file fsync alone does not persist its name or newly created parents.
    for directory in (path.parent, *path.parent.parents):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


class NodeJournal:
    def __init__(self, path, roster, *, entry_sha256, collection_sha256):
        if not roster or len(set(roster)) != len(roster):
            raise ValueError("JOURNAL_UNIQUE_ROSTER_REQUIRED")
        self.path, self.roster = path, list(roster)
        self.indices = {node: i for i, node in enumerate(roster)}
        self.seen = set()
        self.header = dict(schema="quantbt.q121165.node_journal.v1", entry_sha256=entry_sha256,
                           collection_sha256=collection_sha256,
                           roster_sha256=hashlib.sha256(_bytes(self.roster)).hexdigest(), cases=len(roster))
        self.stream = path.open("xb")
        self._write(self.header)
        _sync_parents(path)

    def _write(self, value):
        self.stream.write(_bytes(value))
        self.stream.flush()
        os.fsync(self.stream.fileno())

    def append(self, nodeid, when, outcome):
        if nodeid not in self.indices or when not in {"setup", "call", "teardown"} or outcome not in {"passed", "failed", "skipped"}:
            raise ValueError("JOURNAL_REPORT_DOMAIN")
        key = (self.indices[nodeid], when)
        if key in self.seen:
            raise ValueError("JOURNAL_DUPLICATE_PHASE")
        self._write([*key, outcome])
        self.seen.add(key)

    def close(self):
        self.stream.close()

    def reconcile(self, reports, *, require_complete):
        raw = self.path.read_bytes()
        rows = [json.loads(line) for line in raw.splitlines()]
        expected = [[self.indices[r["nodeid"]], r["when"], r["outcome"]] for r in reports]
        if rows != [self.header, *expected]:
            raise ValueError("JOURNAL_TERMINAL_MISMATCH")
        complete = [[i, phase, "passed"] for i in range(len(self.roster)) for phase in ("setup", "call", "teardown")]
        if require_complete and expected != complete:
            raise ValueError("JOURNAL_INCOMPLETE_PASS")
        return dict(schema=self.header["schema"], reports=len(expected), cases=len(self.roster),
                    sha256=hashlib.sha256(raw).hexdigest(), terminal_reconciled=True,
                    all_phases_passed=expected == complete)


def self_check(root):
    """Small independent file/negative controls, counted separately from pytest."""
    root.mkdir()
    journal = NodeJournal(root/"positive.jsonl", ["one"], entry_sha256="a"*64, collection_sha256="b"*64)
    reports = [dict(nodeid="one", when=p, outcome="passed") for p in ("setup", "call", "teardown")]
    for row in reports:
        journal.append(**row)
    for args, message in ((("other", "call", "passed"), "JOURNAL_REPORT_DOMAIN"),
                          (("one", "other", "passed"), "JOURNAL_REPORT_DOMAIN"),
                          (("one", "call", "passed"), "JOURNAL_DUPLICATE_PHASE")):
        try:
            journal.append(*args)
        except ValueError as exc:
            if str(exc) != message:
                raise
        else:
            raise AssertionError(message)
    journal.close()
    result = journal.reconcile(reports, require_complete=True)
    assert result["reports"] == 3 and result["all_phases_passed"]
    assert json.loads(journal.path.read_bytes().splitlines()[1]) == [0, "setup", "passed"]
    for rows, complete, message in ((reports[:-1], False, "JOURNAL_TERMINAL_MISMATCH"),):
        try:
            journal.reconcile(rows, require_complete=complete)
        except ValueError as exc:
            if str(exc) != message:
                raise
        else:
            raise AssertionError(message)
    partial = NodeJournal(root/"partial.jsonl", ["one"], entry_sha256="a"*64, collection_sha256="b"*64)
    partial.append("one", "setup", "passed")
    partial.close()
    try:
        partial.reconcile(reports[:1], require_complete=True)
    except ValueError as exc:
        if str(exc) != "JOURNAL_INCOMPLETE_PASS":
            raise
    else:
        raise AssertionError("JOURNAL_INCOMPLETE_PASS")
    return dict(status="PASS", controls=6, scope="JOURNAL_ONLY_NOT_DOMAIN_TESTS")


def compress_junit(path):
    raw = path.read_bytes()
    encoded = gzip.compress(raw, mtime=0)
    target = path.with_name(path.name+".gz")
    with target.open("xb") as stream:
        stream.write(encoded)
        stream.flush(); os.fsync(stream.fileno())
    if gzip.decompress(target.read_bytes()) != raw:
        raise ValueError("JUNIT_LOSSLESS_ENCODING")
    _sync_parents(target)
    path.unlink()
    _sync_parents(path)
    return dict(encoding="gzip", raw_sha256=hashlib.sha256(raw).hexdigest(),
                encoded_sha256=hashlib.sha256(encoded).hexdigest(), raw_bytes=len(raw), encoded_bytes=len(encoded))
