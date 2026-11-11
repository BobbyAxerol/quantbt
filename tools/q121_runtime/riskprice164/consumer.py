"""Verify source core and loaded native before executing synthetic tests."""
import importlib.machinery
import json
import os
from pathlib import Path
import sys

from . import ROOT, TARGET, q
from .candidate import verify


def main():
    candidate = verify()
    if os.environ.get("Q121_RISK_PRICE_NATIVE_ROOT") != str(TARGET):
        raise ValueError("exact risk-price candidate owner required")
    import _quantbt_native as native
    import quantbt
    if Path(quantbt.__file__).resolve() != ROOT / "src/quantbt/__init__.py":
        raise ValueError("source core origin mismatch")
    if not Path(native.__file__).resolve().is_relative_to(TARGET):
        raise ValueError("native wrapper imported outside staging")
    loaded = [(name, Path(module.__file__).resolve()) for name, module in sys.modules.items()
        if name.startswith("_quantbt_native") and getattr(module, "__file__", None)
        and any(str(module.__file__).endswith(s) for s in importlib.machinery.EXTENSION_SUFFIXES)]
    if len(loaded) != 1:
        raise ValueError("one loaded native extension required")
    path = loaded[0][1]
    if not path.is_relative_to(TARGET) or q.digest(path) != candidate["files"].get(str(path.relative_to(TARGET))):
        raise ValueError("loaded native digest mismatch")
    schemas = dict(FINANCIAL_OBSERVATION_SCHEMA_VERSION=1,
        FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION=2, FINANCIAL_CARRY_SCHEMA_VERSION=1,
        FINANCIAL_RISK_SCHEMA_VERSION=1, ORDER_EXECUTION_SCHEMA_VERSION=1,
        ORDER_RISK_OBSERVATION_SCHEMA_VERSION=1, ORDER_EFFECTIVE_RULES_SCHEMA_VERSION=1,
        LIQUIDITY_EXECUTION_SCHEMA_VERSION=1)
    if (native.__version__ != "0.4.4" or native.api_version() != "0.4"
            or native.core_abi_version() != "0.5"
            or any(getattr(native,k,None)!=v for k,v in schemas.items())):
        raise ValueError("native version/handshake mismatch")
    print(json.dumps(dict(core_origin=quantbt.__file__, native_origin=str(path),
        extension_sha256=q.digest(path), wheel_sha256=candidate["wheel_sha256"],
        native_version=native.__version__, native_api=native.api_version(),
        core_abi=native.core_abi_version(), schemas=schemas)), flush=True)
    if not sys.argv[1:]:
        return 0
    import pytest
    return pytest.main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
