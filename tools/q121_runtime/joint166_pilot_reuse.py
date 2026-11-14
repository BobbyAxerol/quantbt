"""Exact reuse of139 completed cold nodes after one isolated getter fixture fix."""
import ast
import json

from . import qualify as q

HISTORY = "tests/q12116/test_joint166_history.py"
FUNCTION = "test_flat_control_can_have_no_controller_without_skipping_array_ownership"
LANE = "tools/q121_runtime/joint166_pilot_lane.py"


def reuse(root):
    old = root/".maturin/q121-16-6/attempt-001/joint-pilot-source-02"
    entry = json.loads((old/"seal.json").read_bytes())
    copies = {HISTORY:old/"history-tests-before.py", LANE:old/"lane-before.py"}
    for name, sha in entry["pins"].items():
        path = copies.get(name, root/name)
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("predecessor cold evidence/source changed: "+name)
    def normalized(path):
        tree = ast.parse(path.read_bytes())
        tree.body = [n for n in tree.body if getattr(n, "name", None) != FUNCTION]
        return ast.dump(tree, include_attributes=False)
    if normalized(root/HISTORY) != normalized(copies[HISTORY]):
        raise ValueError("getter fix changed shared history fixtures or other tests")
    command = old/"commands/pure"
    receipt = json.loads((command/"receipt.json").read_bytes())
    if not receipt["source_unchanged"] or q.digest(command/"command.log") != receipt["log_sha256"]:
        raise ValueError("predecessor cold receipt/log authentication")
    value = json.loads((command/"test-results.json").read_bytes())
    nodes = [row["nodeid"] for row in value["reports"]
             if row["when"] == "call" and row["outcome"] == "passed"]
    if len(nodes) != len(set(nodes)) or len(nodes) != 139 or any(FUNCTION in n for n in nodes):
        raise ValueError("exact139unaffected cold nodes required")
    return dict(nodes=nodes, previous=str(old.relative_to(root)),
        reason="ISOLATED_ONE_TEST_STORAGE_FIX_ALL_SHARED_HELPERS_AND_FINANCIAL_SOURCE_UNCHANGED")
