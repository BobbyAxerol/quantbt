"""Check the exact prior wheel rejects V2 before execution, outside site-packages."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from .qualify import ROOT

WHEEL = ROOT / ".maturin/q121-16-3/attempt-001/native-wheel-v5/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl"
SHA256 = "762c4078471c8280981f5918d3706057199bb5710108b8e48b8576f2d2b4a8f1"

SCRIPT = r'''
import _quantbt_native as native
from dataclasses import replace
from quantbt.core.financial_observations import FinancialObservationPlan, FinancialObservationPlanV2
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest, run_financial_replay
from quantbt.core.financial_transport import FinancialExecutionRequestV1
assert not hasattr(native, "FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION")
request = FinancialReplayRequest((0,), (FinancialCurrency("1"),), (), 10, 0,
    (FinancialPrice(1., 0, 0, maximum_age_ns=100),),
    opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
    observation_plan=FinancialObservationPlan(opening_at=0))
execute, calls = native.run_financial_account_v1, []
def counted(value):
    calls.append(value)
    return execute(value)
native.run_financial_account_v1 = counted
out = run_financial_replay(request)
assert out.status == "COMPLETE" and len(calls) == 1
candidate = replace(request, observation_plan=FinancialObservationPlanV2(opening_at=0))
for value in (candidate, FinancialExecutionRequestV1(financial=candidate)):
    try:
        run_financial_replay(value)
    except (RuntimeError, ValueError) as error:
        assert "budget v2" in str(error) or "MISSING_NATIVE_CAPABILITY" in str(error)
    else:
        raise AssertionError("previous wheel accepted V2")
assert len(calls) == 1
try:
    execute(candidate)
except ValueError as error:
    assert "unsupported financial observation schema" in str(error)
    assert not hasattr(error, "quantbt_financial_partial")
else:
    raise AssertionError("previous raw FFI accepted V2")
print("PRIOR_WHEEL_V1_ACCEPTED_V2_PREFLIGHT_AND_RAW_FFI_REJECTED")
'''


def main():
    if WHEEL.is_symlink() or hashlib.sha256(WHEEL.read_bytes()).hexdigest() != SHA256:
        raise ValueError("prior exact wheel custody differs")
    target = Path(tempfile.mkdtemp(prefix="previous-native-", dir=os.environ["TMPDIR"]))
    # Leave the registered extraction to terminal host-verified cleanup.
    files = {}
    with zipfile.ZipFile(WHEEL) as archive:
        for member in archive.namelist():
            path = Path(member)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("unsafe prior wheel member")
            if not member.endswith("/") and (path.parts[0] == "_quantbt_native"
                    or (path.name.startswith("_quantbt_native") and path.suffix == ".so")):
                data = archive.read(member)
                destination = target / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as stream:
                    stream.write(data)
                files[member] = hashlib.sha256(data).hexdigest()
    if sum(name.endswith(".so") for name in files) != 1:
        raise ValueError("one prior native extension required")
    env = dict(os.environ, PYTHONPATH=str(target)+os.pathsep+str(ROOT / "src"))
    result = subprocess.run([sys.executable, "-B", "-c", SCRIPT], cwd=target,
                            env=env, capture_output=True, text=True, timeout=60)
    print(result.stdout, end="")
    print(result.stderr, end="", file=sys.stderr)
    if result.returncode:
        raise RuntimeError("previous exact wheel proof failed; no retry")
    print(json.dumps(dict(wheel=str(WHEEL.relative_to(ROOT)), wheel_sha256=SHA256,
                         members=files, site_packages_modified=False), sort_keys=True))


if __name__ == "__main__":
    main()
