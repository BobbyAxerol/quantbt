"""Exact preparation-specific dependency exceptions, not runtime authorization."""
import ast
import hashlib
import os
import stat
import time

from . import campaign164_store as store

RUNTIME = "tools/q121_runtime/carry167_full_lane.py"
GRANT_TEST = "tests/q12116/test_carry167_full_lane.py"
OUTPUT_SOURCE = "tools/q121_runtime/carry167_study_provenance.py"
REVIEWED = frozenset({
    "src/quantbt/endpoint.py", "src/quantbt/optimization/wfo_work_lineage.py",
    "src/quantbt/optimization/work_capture.py", "src/quantbt/optimization/work_lineage.py",
    "tests/q12116/test_carry167_coordinator.py", GRANT_TEST,
    "tools/q121_runtime/carry167_capacity_lane.py", "tools/q121_runtime/carry167_coordinator.py",
    "tools/q121_runtime/controller_native/run.py", OUTPUT_SOURCE,
})
NEW_TOOLS = frozenset("tools/q121_runtime/" + name + ".py" for name in (
    "carry167_complete_preparation", "carry167_preparation_dependencies",
    "carry167_requalification_lane", "carry167_requalification_worker",
    "carry167_requalification_receipt"))
REVIEWED_ADDITIONS = frozenset({"src/quantbt/optimization/legacy_work_ledger.py",
    "src/quantbt/optimization/source_work_plan.py", *("tools/q121_runtime/" + name + ".py" for name in (
        "carry167_authority_source", "carry167_capacity_recovery", "carry167_dedup_approved",
        "carry167_immutable_dedup", "carry167_metadata_cold", "legacy167_whole_source"))})


def _need(value, reason):
    store.require(value, "Carry preparation dependencies: " + reason)


def _sha(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _pin_map(value):
    _need(type(value) is dict and all(type(k) is str and k and ".." not in k.split("/")
        and _sha(v) for k, v in value.items()), "canonical exact pin mapping required")


def body_only_change(before, after, name):
    """Keep import-time definitions/signatures and every unrelated body exact."""
    _need(type(before) is bytes and type(after) is bytes, "exact source preimage bytes required")
    trees = [ast.parse(raw) for raw in (before, after)]
    for tree in trees:
        matches = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
        _need(len(matches) == 1, "one declared top-level integration function required")
        matches[0].body = [ast.Pass()]
    _need(ast.dump(trees[0], include_attributes=False) == ast.dump(trees[1], include_attributes=False),
        "integration changed more than the declared function body")


def output_partition_only_change(before, after):
    """Normalize only the reviewed assignment, never the surrounding method."""
    _need(type(before) is bytes and type(after) is bytes, "exact output source preimage bytes required")
    trees = [ast.parse(raw) for raw in (before, after)]
    predicates = (
        'page_rows = 1 if table == "public_meta_snapshots" else self.page_rows',
        'page_rows = 1 if table in {"public_meta_snapshots", "public_wfo_metadata", "public_result_metadata"} else self.page_rows',
    )
    for tree, expected in zip(trees, predicates, strict=True):
        classes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "StudySink"]
        _need(len(classes) == 1, "one declared top-level StudySink class required")
        methods = [n for n in classes[0].body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "rows"]
        _need(len(methods) == 1 and isinstance(methods[0], ast.FunctionDef), "one declared rows method required")
        assignments = [n for n in ast.walk(methods[0]) if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "page_rows" for t in n.targets)]
        _need(len(assignments) == 1, "one declared page_rows assignment required")
        assignment = assignments[0]
        _need(ast.dump(assignment, include_attributes=False) == ast.dump(ast.parse(expected).body[0], include_attributes=False),
            "output partition predicate differs from the exact reviewed change")
        assignment.value = ast.Constant(value=None)
    _need(ast.dump(trees[0], include_attributes=False) == ast.dump(trees[1], include_attributes=False),
        "output source changed beyond the exact partition assignment")


class _Reader:
    def __init__(self, root, *, maximum_bytes, deadline):
        self.root, self.maximum_bytes, self.deadline = root, maximum_bytes, deadline
        self.bytes, self.digests = 0, {}

    def read(self, name, *, source=False):
        if name in self.digests and not source:
            return self.digests[name], None
        path = self.root / name
        digest, chunks = hashlib.sha256(), [] if source else None
        with store.directory(path.parent) as parent:
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            with os.fdopen(fd, "rb") as stream:
                info = os.fstat(stream.fileno())
                _need(stat.S_ISREG(info.st_mode), "regular original dependency required")
                _need(not source or info.st_size <= 2 * 1024**2, "bounded integration source required")
                while chunk := stream.read(64 * 1024):
                    self.bytes += len(chunk)
                    _need(self.bytes <= self.maximum_bytes and time.monotonic() < self.deadline,
                        "dependency read/time budget exhausted")
                    digest.update(chunk)
                    if source: chunks.append(chunk)
                after = os.fstat(stream.fileno())
                _need((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) ==
                    (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                    "dependency changed during read")
        value = digest.hexdigest()
        self.digests[name] = value
        return value, None if chunks is None else b"".join(chunks)


def verify_preparation_dependencies(repository, *, historical_seal, reviewed_source,
        current_source_pins, runtime_preimage, grant_test_preimage,
        output_preimage=None, maximum_bytes=2 * 1024**3, maximum_seconds=120):
    """Caller seals the historical/audit authorities; no builder is imported."""
    root = store.absolute(repository)
    _need(root == root.resolve() and not root.is_symlink(), "canonical repository required")
    _need(type(maximum_bytes) is int and 0 < maximum_bytes <= 2 * 1024**3
        and type(maximum_seconds) in (int, float) and 0 < maximum_seconds <= 180,
        "finite dependency budgets required")
    old_pins, old_source = historical_seal["pins"], historical_seal["source_pins"]
    for pins in (old_pins, old_source, current_source_pins): _pin_map(pins)
    _need(set(old_source) <= set(current_source_pins) and all(old_pins.get(k) == v for k, v in old_source.items()),
        "complete historical source/dependency roster required")
    rows = reviewed_source["changed"]
    _need(type(rows) is list, "reviewed source changes required")
    reviewed = {row["path"]: row for row in rows}
    _need(len(rows) == len(reviewed) and set(reviewed) <= REVIEWED,
        "only explicit reviewed source exceptions permitted")
    for name, row in reviewed.items():
        _need(row["historical_sha256"] == old_source.get(name) and _sha(row["current_sha256"]),
            "reviewed exception does not authenticate its original source")
    additions = {row["path"]: row["current_sha256"] for row in reviewed_source["added"]}
    _need(len(additions) == len(reviewed_source["added"]) and set(additions) <= REVIEWED_ADDITIONS
        and all(_sha(v) for v in additions.values()),
        "exact reviewed additions required")
    expected_additions = set(current_source_pins) - set(old_source)
    _need(expected_additions <= set(additions) | NEW_TOOLS and set(additions) <= expected_additions,
        "unknown added source or missing reviewed addition")
    _need(store.digest(runtime_preimage) == old_source.get(RUNTIME), "runtime integration preimage differs")
    if GRANT_TEST in reviewed:
        _need(store.digest(grant_test_preimage) == reviewed[GRANT_TEST]["current_sha256"],
            "grant test preimage differs from the audited version")
    if OUTPUT_SOURCE in reviewed:
        _need(type(output_preimage) is bytes and store.digest(output_preimage) == old_source.get(OUTPUT_SOURCE),
            "output integration preimage differs from the historical authority")
    else:
        _need(output_preimage is None, "output preimage requires its exact reviewed source pair")
    started = time.monotonic()
    reader = _Reader(root, maximum_bytes=maximum_bytes, deadline=started + maximum_seconds)
    exceptions = []
    for name, old_sha in old_pins.items():
        source = name in (RUNTIME, GRANT_TEST, OUTPUT_SOURCE)
        actual, raw = reader.read(name, source=source)
        if name == RUNTIME:
            body_only_change(runtime_preimage, raw, "runtime_grant")
            expected = current_source_pins[name]
            category = "RUNTIME_RECEIPT_INTEGRATION_ONLY"
        elif name == GRANT_TEST and name in reviewed:
            body_only_change(grant_test_preimage, raw, "grant_tree")
            expected = current_source_pins[name]
            category = "AUTHORED_GRANT_FIXTURE_INTEGRATION_ONLY"
        elif name == OUTPUT_SOURCE and name in reviewed:
            output_partition_only_change(output_preimage, raw)
            expected = reviewed[name]["current_sha256"]
            category = "EXACT_OUTPUT_PARTITION_ONLY_PREPARATION_EXCEPTION"
        elif name in reviewed:
            expected = reviewed[name]["current_sha256"]
            category = "EXACT_AUDITED_PREPARATION_EXCEPTION"
        else:
            expected, category = old_sha, None
        _need(actual == expected, "unknown dependency/source drift: " + name)
        if name in old_source:
            _need(current_source_pins[name] == actual, "current source declaration drift: " + name)
        if actual != old_sha:
            exceptions.append(dict(path=name, historical_sha256=old_sha, current_sha256=actual, disposition=category))
    for name in sorted(expected_additions):
        actual, _ = reader.read(name)
        _need(actual == current_source_pins[name] and (name not in additions or actual == additions[name]),
            "added source differs from its explicit declaration: " + name)
    return dict(schema="quantbt.q121167.preparation_dependencies.v1",
        status="PASS_EXACT_PREPARATION_DEPENDENCIES_NOT_RUNTIME_OR_FINANCIAL_QUALIFICATION",
        historical_pins=len(old_pins), historical_source_files=len(old_source), exceptions=exceptions,
        reviewed_additions=sorted(additions), current_qualification_tools=sorted(expected_additions - set(additions)),
        current_source_pins=dict(current_source_pins), dependency_file_bytes_read=reader.bytes,
        seconds=time.monotonic() - started, request_builders_called=0, financial_invocations=0)
