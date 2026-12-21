"""Track AG376–410 evidence changes independently of the running AG361–375 reader."""

import argparse
from datetime import datetime, timezone
import fcntl
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from watch_handoffs import AG, BOARD, inspect

ROUNDS = range(376, 411)
NAME = "CODEX_STATUS_AG376_410"


def scan(root, previous):
    rows = {}
    history = previous.get("changes", []).copy()
    now = datetime.now(timezone.utc).isoformat()
    for number in ROUNDS:
        key = str(number)
        try:
            row = inspect(root, number)
        except Exception as exc:
            row = {"status": "REVIEW", "error": type(exc).__name__}
        rows[key] = row
        old = previous.get("rounds", {}).get(key)
        if row != old and (old or row["status"] != "NOT_SUBMITTED"):
            history.append({"utc": now, "round": key, **row})
    return {"utc": now, "rounds": rows, "changes": history}


def watch(root, board):
    path = board / f"{NAME}.json"
    until = time.monotonic() + 6 * 3600
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = json.loads(path.read_bytes()) if path.exists() else {}
        while True:
            state = scan(root, state)
            done = all(r["status"] == "PRELIMINARY" for r in state["rounds"].values())
            state["monitor"] = (
                "ALL_SUBMITTED"
                if done
                else ("TIME_LIMIT" if time.monotonic() >= until else "RUNNING")
            )
            data = json.dumps(state, indent=2) + "\n"
            if len(data) > 3 * 1024**2:
                raise ValueError("AG status exceeds monitor budget")
            temp = path.with_suffix(".tmp")
            with temp.open("x") as out:
                out.write(data)
            temp.replace(path)
            if state["monitor"] != "RUNNING":
                return
            time.sleep(60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true")
    if parser.parse_args().watch:
        watch(AG, BOARD)
    else:
        print(json.dumps(scan(AG, {}), indent=2))
