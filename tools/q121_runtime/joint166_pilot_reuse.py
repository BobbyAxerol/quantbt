"""Dependency-scoped cold reuse after accounting/harness recovery, never finance."""
import hashlib
import json
import tarfile

from . import qualify as q

CHANGED = frozenset(("tools/q121_runtime/joint166_accounting.py",
    "tools/q121_runtime/joint166_pilot_lane.py", "tools/q121_runtime/joint166_pilot_worker.py",
    "tools/q121_runtime/joint166_pilot_reuse.py", "tests/q12116/test_joint166_accounting.py",
    "tests/q12116/test_joint166_pilot.py", "tests/q12116/test_joint166_pilot_custody.py"))
INVALIDATED = tuple("tests/q12116/test_joint166_"+part+".py::"
                    for part in ("accounting", "pilot", "pilot_custody"))


def reuse(root):
    base = root/".maturin/q121-16-6/attempt-001"
    old = base/"joint-pilot-source-03"
    entry = json.loads((old/"seal.json").read_bytes())
    with tarfile.open(base/"joint-pilot-runtime-01/pre-recovery-source.tar", "r:") as source:
        members = source.getmembers()
        if ({m.name for m in members if m.isfile()} != CHANGED or any(not (
                m.isfile() or m.isdir() and m.name.rstrip("/") in {"tools", "tools/q121_runtime", "tests", "tests/q12116"})
                for m in members)):
            raise ValueError("exact bounded predecessor source archive required")
        for name, sha in entry["pins"].items():
            if name in CHANGED:
                member = source.getmember(name)
                if not member.isfile() or member.size > 1024**2:
                    raise ValueError("regular bounded predecessor source member required")
                actual = hashlib.sha256(source.extractfile(member).read()).hexdigest()
            else:
                path = root/name
                if path.is_symlink() or not path.is_file():
                    raise ValueError("missing predecessor evidence/source: "+name)
                actual = q.digest(path)
            if actual != sha:
                raise ValueError("predecessor cold evidence/source changed: "+name)
    command = old/"commands/pure"
    receipt = json.loads((command/"receipt.json").read_bytes())
    if not receipt["source_unchanged"] or q.digest(command/"command.log") != receipt["log_sha256"]:
        raise ValueError("predecessor cold receipt/log authentication")
    value = json.loads((command/"test-results.json").read_bytes())
    previous = json.loads((base/"joint-pilot-source-02/commands/pure/test-results.json").read_bytes())
    nodes = [row["nodeid"] for report in (previous, value) for row in report["reports"]
             if row["when"] == "call" and row["outcome"] == "passed"]
    if len(nodes) != len(set(nodes)) or len(nodes) != 371:
        raise ValueError("exact371distinct predecessor cold nodes required")
    reused = [node for node in nodes if not node.startswith(INVALIDATED)]
    return dict(nodes=reused, invalidated_nodes=[node for node in nodes if node not in reused],
        previous=str(old.relative_to(root)), reason="ACCOUNTING_AND_LAUNCHER_TESTS_INVALIDATED_OTHERS_EXACT_SOURCE_REUSE")
