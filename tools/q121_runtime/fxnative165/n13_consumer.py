"""Native-denied N13 assertion replay on five authenticated saved JSON packets."""
import importlib.abc
import json
import os
from pathlib import Path
import sys

from ..qualify import digest, save
from .context import CONTEXT as C, ROOT
from .n13_oracle import assert_n13_rollback, require
from .run import verify_seal


def main():
    require(C.key == "fx-n13-v4", "explicit N13 cold context required")
    seal = verify_seal()
    paths = seal["reused_public_evidence"]["n13_packet_paths"]
    allowed = {ROOT / name for name in paths.values()}
    denied = []
    def forbidden(name):
        return name.split(".", 1)[0] in {"_quantbt_native", "quantbt_native"}
    require(not any(forbidden(n) for n in sys.modules), "native loaded before cold proof")
    class DenyNative(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if forbidden(fullname):
                denied.append(fullname)
                raise RuntimeError("native/account execution is not admitted by cold proof")
    sys.meta_path.insert(0, DenyNative())
    def guard(event, args):
        if event.startswith(("socket.", "http.client.")) or event == "subprocess.Popen":
            raise RuntimeError("network/process launch is not admitted by cold proof")
        if event == "open" and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0])).resolve()
            if path.is_relative_to(ROOT / ".maturin") and path not in allowed and not path.is_relative_to(C.lane):
                raise RuntimeError("unregistered retained payload read")
    sys.addaudithook(guard)
    values = {}
    for key, name in paths.items():
        path = ROOT / name
        require(path.resolve() == path and path.stat().st_size <= 2 * 1024**2, "unsafe/oversized cold packet")
        require(digest(path) == seal["predecessor_pins"][name], "cold packet pin mismatch")
        values[key] = json.loads(path.read_text())
    for tag, label, at in (("019", "N13.rollback.committed-prefix", 19),
                           ("020", "N13.rollback.microstep-exhausted", 30)):
        intent = values["intent" + tag]
        request = intent["kwargs"]["financial_request"]["financial"]
        require(intent["label"] == label and request["as_of"] == at, "wrong request lineage/cutoff")
        operations = request["operations"]
        require(len(operations) == 1 and operations[0]["kind"] == "capital"
                and operations[0]["payload"] == [0, -1, 0, 700]
                and operations[0]["economic_at"] == operations[0]["available_at"] == 5,
                "frozen capital input changed")
    before, failed, snapshot = values["result019"], values["result020"], values["snapshot"]
    require(before["status"] == "RETURNED" and failed["status"] == "RAISED"
            and failed["type"] == "ValueError" and "generated order causal batch" in failed["message"],
            "original native returned/expected exception lineage missing")
    require(snapshot["label"] == "N13.rollback.public-state", "wrong snapshot")
    payload = snapshot["value"]
    require(payload["prefix"] == before["output"]["native"] and payload["partial"] == failed["partial"],
            "snapshot/result mismatch")
    result = assert_n13_rollback(payload["prefix"], payload["partial"],
        failed_operation=payload["failed_operation"], capital_payload=(0, -1, 0, 700))
    require(not denied and not any(forbidden(n) for n in sys.modules), "cold proof imported native")
    row = dict(status="PASS_COLD_SAVED_PACKET_QUALIFICATION", oracle=result,
        packet_pins={name: seal["predecessor_pins"][name] for name in paths.values()},
        actual_native_rerun=False, new_control_accounts=0, native_import_attempts=len(denied),
        native_loaded=False, original_native_pytest_status="FAIL_RETAINED_UNCHANGED",
        reused_actual_passes=42, cumulative_new_control_attempts=45)
    save(C.lane / "commands/cold/result.json", row)
    print(json.dumps(row, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
