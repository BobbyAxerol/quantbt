"""Fail before tests if this process did not import the exact staged native."""
from __future__ import annotations

import importlib.machinery
import json
import os
from pathlib import Path
import sys

from . import qualify as q
from .dust164_candidate import verify_candidate
from .dust164_qualify import TARGET


def main():
    candidate = verify_candidate()
    if os.environ.get("Q121_DUST_NATIVE_ROOT") != str(TARGET):
        raise ValueError("pending-dust native owner environment required")
    import _quantbt_native as native
    if not Path(native.__file__).resolve().is_relative_to(TARGET):
        raise ValueError("native imported outside exact staging")
    loaded = [(name, Path(module.__file__).resolve()) for name, module in sys.modules.items()
              if name.startswith("_quantbt_native") and getattr(module, "__file__", None)
              and any(str(module.__file__).endswith(suffix) for suffix in importlib.machinery.EXTENSION_SUFFIXES)]
    if len(loaded) != 1:
        raise ValueError("one loaded staged extension required")
    path = loaded[0][1]
    if not path.is_relative_to(TARGET) or q.digest(path) != candidate["files"].get(str(path.relative_to(TARGET))):
        raise ValueError("loaded extension digest mismatch")
    required = dict(FINANCIAL_OBSERVATION_SCHEMA_VERSION=1,
                    FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION=2,
                    FINANCIAL_CARRY_SCHEMA_VERSION=1, FINANCIAL_RISK_SCHEMA_VERSION=1,
                    ORDER_EXECUTION_SCHEMA_VERSION=1, ORDER_RISK_OBSERVATION_SCHEMA_VERSION=1,
                    ORDER_EFFECTIVE_RULES_SCHEMA_VERSION=1, LIQUIDITY_EXECUTION_SCHEMA_VERSION=1)
    if native.__version__ != "0.4.4" or any(getattr(native, name, None) != value for name, value in required.items()):
        raise ValueError("candidate native version/capability mismatch")
    print(json.dumps(dict(native_origin=str(path), extension_sha256=q.digest(path),
                         wheel_sha256=candidate["wheel_sha256"], exact_source_build=True,
                         native_version=native.__version__, schemas=required)), flush=True)
    if not sys.argv[1:]:
        return 0
    import pytest
    return pytest.main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
