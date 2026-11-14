"""Exact five-request identity and capture rights, independent of execution."""
import json

from . import qualify as q
from .joint166_identity import canonical_identity

CASES = ("P0", "Pcash5", "Pnew5", "Pcash10", "Pnew10")
OPENING, CLOSING, DAYS = 1640995200000000000, 1704067200000000000, 730
CENSUS = ".maturin/q121-16-6/attempt-001/joint-long-inputs-04/result.json"
CENSUS_SHA = "95bcfd42ee5f2c94e21da56ccfe7d26f0999b1b51708cb19025a7654caba920d"
CODEC = ".maturin/q121-16-6/attempt-001/joint-archive-v2-source-06/qualification.json"
CODEC_SHA = "21660241ece8d1407f93c51006e344f4ce17c65000b81e60a20e0e0a7884dcd1"
HASHES = dict(zip(CASES, (
    "bdecb2495489d064e9c84fa5aeab0a34c6053beff170b5099d393a79f19e4077",
    "00b00cafcff8d8fcdb749e19c556b324fede0bc07c1d1dc917f0439e381c36ea",
    "5a2230006ba16798b9ea2758637d4fccbfff00101b4bfb7bb755d03a3a6a9616",
    "c101ea520a98729e05285acc273b9aa3b1a65be5bde93a1e72c6a745193452b1",
    "a3ee2022c999bea0e0703830d10b0cb8399ac1ca7b0de148b7a4fa0e1a99db6a"), strict=True))
UPPERS = dict(P0=(72273, 650457), Pcash5=(72282, 722820), Pnew5=(122568, 1348248),
              Pcash10=(72282, 722820), Pnew10=(122568, 1348248))


def evidence(root):
    for name, sha in ((CENSUS, CENSUS_SHA), (CODEC, CODEC_SHA)):
        path = root/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("long input/codec evidence pin mismatch: "+name)
    census = json.loads((root/CENSUS).read_bytes())
    if (census["status"] != "PASS_FIVE_INPUTS_NO_FINANCE" or set(census["cases"]) != set(CASES)
            or (census["opening_at_ns"], census["closing_at_ns"], census["daily_periods"]) != (OPENING, CLOSING, DAYS)
            or any(census["cases"][name]["request_identity"]["sha256"] != HASHES[name] for name in CASES)):
        raise ValueError("exact five unchanged730D inputs required")
    codec = json.loads((root/CODEC).read_bytes())
    if codec["status"] != "PASS_CODEC_SOURCE_NOT_LONG_FINANCE" or codec["current_nodes"] != 128:
        raise ValueError("current complete codec source qualification required")
    for name, sha in codec["source_pins"].items():
        if q.digest(root/name) != sha:
            raise ValueError("qualified long codec source drift: "+name)
    return census


def fresh_case(path, name):
    if name not in CASES or path.exists() or path.is_symlink():
        raise ValueError("fresh registered long account required; financial rerun forbidden")


def match_request(request, name, census):
    if name not in CASES:
        raise ValueError("registered long account required")
    actual = canonical_identity(request)
    if actual != census["cases"][name]["request_identity"] or actual["sha256"] != HASHES[name]:
        raise ValueError("long request identity changed before account intent")
    return actual["sha256"]


def complete_capture(packet, binding):
    from .campaign164_store import json_bytes
    if (packet.manifest["complete_output"] is not True or packet.manifest["capture_complete"] is not True
            or packet.manifest["provenance"].get("kind") != "actual_native"
            or packet.manifest["native_class"] != "_quantbt_native.FinancialReplayOutputCore"
            or json_bytes(packet.manifest["binding"]) != json_bytes(binding)
            or packet.result.exception is not None or packet.result.capture_errors):
        raise ValueError("complete original long native capture and exact binding required")


def check_counts(name, history, native):
    upper_rows, upper_cells = UPPERS[name]
    if (type(history["snapshots"]) is not int or type(history["cells"]) is not int
            or history["snapshots"] > upper_rows or history["cells"] > upper_cells
            or history["daily_grid_points"] != DAYS or native.order_execution.order_count > 4096):
        raise ValueError("actual long output exceeds its registered source/count scope")
