"""Independent authored numbers are checked without importing the runtime."""
from fractions import Fraction
import json
from pathlib import Path

import pytest

from .reference_oracle import reference_case

CASES = [case for path in sorted((Path(__file__).parent / "fixtures").glob("*.json"))
         for case in json.loads(path.read_text())["cases"]]


def assert_record(actual, expected, path="root"):
    if isinstance(expected, dict):
        assert isinstance(actual, dict), path
        for key, value in expected.items():
            assert key in actual, (path, key)
            assert_record(actual[key], value, path+"."+key)
    elif isinstance(expected, list):
        assert len(actual) == len(expected), path
        for i, (left, right) in enumerate(zip(actual, expected, strict=True)):
            assert_record(left, right, path+f"[{i}]")
    elif isinstance(expected, str) and isinstance(actual, str):
        try:
            left, right = Fraction(actual), Fraction(expected)
        except ValueError:
            assert actual == expected, path
        else:
            assert left == right, (path, left, right)
    else:
        assert actual == expected, (path, actual, expected)


@pytest.mark.parametrize("case", CASES, ids=lambda row: row["case_id"])
def test_independent_authored_product_amounts(case):
    assert_record(reference_case(case), case["expected"])
