"""Corrupt measured and expected values together, using copied receipts only."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reconcile_465_470 import review as execution
from reconcile_471_475 import review as margin
from reconcile_revision_460_465 import review as revision


def flip(value):
    if type(value) is bool:
        return not value
    if isinstance(value, (float, int)):
        return value + 1
    if isinstance(value, list):
        return value[:-1] if value else [1]
    return "wrong"


def check(number, rows, review):
    count = review(number, rows)
    rejected = 0
    selected = {}
    for i, r in enumerate(rows):
        if "got" not in r and "outcome" not in r:
            continue
        sample = deepcopy(r)
        if "got" in sample:
            got = sample["got"]
            # Choose a shared field if AG only supplied a partial expectation.
            keys = list(sample.get("exp") or got)
            key = keys[i % len(keys)]
            got[key] = flip(got[key])
            sample["exp"] = deepcopy(got)
            assert sample["exp"] == got and got != r["got"]
        else:
            key = "outcome"
            sample[key] = sample["exp"] = flip(sample[key])
        selected[key] = selected.get(key, 0) + 1
        altered = rows.copy()
        altered[i] = sample
        try:
            review(number, altered)
        except AssertionError:
            rejected += 1
        else:
            raise AssertionError((number, key, r["test_id"]))
    assert rejected == count and review(number, rows) == count
    return dict(rejected=rejected, fields=selected)


def main(folders):
    if not __debug__:
        raise RuntimeError("assertions required")
    result = {}
    for root in map(Path, folders):
        for entry in sorted(root.glob("intake-*.json")):
            meta = json.loads(entry.read_bytes())
            n = int(meta["round"][2:])
            source = root / f"{n}.json"
            raw = source.read_bytes()
            assert hashlib.sha256(raw).hexdigest() == meta["workload"]
            oracle = (
                revision
                if meta["attempt"] == 2 and n != 463
                else execution
                if 465 <= n <= 470
                else margin
            )
            tag = f"AG{n}.{meta['attempt']:03d}"
            assert tag not in result
            result[tag] = dict(
                workload=meta["workload"], **check(n, json.loads(raw), oracle)
            )
            assert source.read_bytes() == raw
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
