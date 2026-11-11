"""One bounded cold source-row diagnosis after the retained trade parser stop."""
from __future__ import annotations

import json
import time

from .archives import DecodeBudget, members, lines
from .control import ROOT, LANE, RAW, PLAN, current_entry, verify, digest, resources
from .decode import trade_row
from ..owner import runtime_owner
from ..source165.metadata import save


def main():
    started = time.monotonic()
    failed = json.loads((LANE / "decode/result.json").read_bytes())
    if failed["failure"] != {"type": "SliceError", "message": "invalid_decimal_string:trade_size"}:
        raise ValueError("diagnosis does not match retained failure")
    directory = LANE / "trade-diagnosis"; directory.mkdir()
    entry = json.loads(current_entry().read_bytes()); verify(entry["pins"])
    save(directory / "intent.json", {"source_sha256": digest(__import__('pathlib').Path(__file__)),
         "input_entry_sha256": digest(current_entry()), "maximum_decompressed_bytes": 32 * 1024**2,
         "maximum_seconds": 60, "http_calls": 0, "native_calls": 0})
    budget = DecodeBudget(32 * 1024**2)
    item = json.loads(PLAN.read_bytes())["objects"][1]
    found = None
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.5-trade-diagnosis", command="bounded cold source-row diagnosis"):
        resources()
        with members(RAW / (item["filename"] + ".payload"), "trades", budget, prefix_only=True) as streams:
            for name, _, stream in streams:
                for ordinal, raw in enumerate(lines(stream), 1):
                    if time.monotonic() - started > 60:
                        raise ValueError("diagnostic time guard")
                    if ordinal == 1:
                        continue
                    try:
                        trade_row(raw)
                    except ValueError as error:
                        found = {"member": name, "row": ordinal, "raw_utf8": raw.decode("utf-8"),
                                 "error": type(error).__name__ + ":" + str(error)}
                        break
                break
    value = {"status": "ROW_IDENTIFIED" if found else "NOT_IDENTIFIED", "row": found,
             "decompressed_bytes_attempted": budget.used, "elapsed_seconds": time.monotonic() - started,
             "native_calls": 0, "http_requests": 0, "whole_zip_crc_claimed": False}
    save(directory / "result.json", value)
    print(json.dumps(value, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
