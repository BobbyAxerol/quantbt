"""Mutate individual observed fields together with the claimed expectation."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reconcile_486_495 import review


def mutations(value, path=()):
    if isinstance(value, (dict, list)):
        if not value:
            yield path, {"extra": 1} if isinstance(value, dict) else [1]
        for k in value if isinstance(value, dict) else range(len(value)):
            yield from mutations(value[k], (*path, k))
    elif isinstance(value, bool):
        yield path, not value
    elif isinstance(value, (int, float)):
        yield path, value + 1
    else:
        yield path, str(value) + "!"


def check(n, rows):
    count = review(n, rows)
    rejected = 0
    for i, row in enumerate(rows):
        for path, bad in mutations(row["got"]):
            candidate = deepcopy(row)
            obj = candidate["got"]
            for key in path[:-1]:
                obj = obj[key]
            obj[path[-1]] = bad
            candidate["exp"] = deepcopy(candidate["got"])
            assert row["got"] != candidate["got"] == candidate["exp"]
            updated = rows.copy()
            updated[i] = candidate
            try:
                review(n, updated)
            except AssertionError:
                rejected += 1
            else:
                raise AssertionError((row["test_id"], path))
    assert review(n, rows) == count
    return dict(rows=count, rejected=rejected)


def run(roots):
    if not __debug__:
        raise RuntimeError("assertions required")
    result = {}
    for folder in map(Path, roots):
        for src in sorted(folder.glob("intake-*.json")):
            meta = json.loads(src.read_bytes())
            number = int(meta["round"][2:])
            raw = (folder / f"{number}.json").read_bytes()
            assert (
                number not in result
                and hashlib.sha256(raw).hexdigest() == meta["workload"]
            )
            result[number] = dict(
                workload=meta["workload"], **check(number, json.loads(raw))
            )
    assert result
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    run(sys.argv[1:])
