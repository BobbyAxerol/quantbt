"""Verify every top-level measurement independently of paired AG expectations."""

import hashlib
import json
import sys
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reconcile_476_485 import review


def perturb(x):
    if isinstance(x, list):
        return x[:-1] if x else [1]
    if isinstance(x, dict):
        return {}
    if isinstance(x, bool):
        return not x
    if isinstance(x, str):
        return x + "!"
    return x + 1


def controls(number, rows):
    count = review(number, rows)
    rejected = errors = 0
    for i, row in enumerate(rows):
        if "got_error" in row:
            fields = ["got_error"]
            errors += 1
        else:
            fields = row.get("got", {})
        for field in fields:
            sample = deepcopy(row)
            if field == "got_error":
                sample[field] = perturb(sample[field])
                sample["expected"] = sample[field]
            else:
                sample["got"][field] = perturb(sample["got"][field])
                sample["exp"] = deepcopy(sample["got"])
            trial = rows.copy()
            trial[i] = sample
            try:
                review(number, trial)
            except AssertionError:
                rejected += 1
            else:
                raise AssertionError((row["test_id"], field))
    assert review(number, rows) == count
    return dict(measured=count, errors=errors, rejected=rejected)


def main(roots):
    if not __debug__:
        raise RuntimeError("assertions required")
    results = {}
    for folder in map(Path, roots):
        for src in sorted(folder.glob("intake-*.json")):
            packet = json.loads(src.read_bytes())
            number = int(packet["round"][2:])
            raw = (folder / f"{number}.json").read_bytes()
            assert hashlib.sha256(raw).hexdigest() == packet["workload"]
            assert number not in results
            results[number] = dict(
                workload=packet["workload"], **controls(number, json.loads(raw))
            )
    assert sorted(results) == list(range(476, 486))
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
