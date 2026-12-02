#!/usr/bin/env python3
"""Verify staged core/native wheels without importing source-tree QuantBT.

The verifier has two layers.  It first compares Python production modules in a
core wheel with ``src/quantbt``.  It then creates isolated virtual environments
and imports only the staged artifacts from a temporary working directory.  A
native pair must be an exact pair declared by the generated product registry;
this tool never turns native availability into automatic backend promotion.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any
import zipfile


ROOT = Path(__file__).resolve().parents[1]
SOURCE_PACKAGE = ROOT / "src" / "quantbt"
PRODUCT_REGISTRY = ROOT / "contracts" / "native_event_product_registry.json"


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _normalized_distribution(name: str) -> str:
    return name.replace("-", "_").replace(".", "_").lower()


def find_artifact(dist: Path, distribution: str, suffix: str) -> Path:
    """Find exactly one staged artifact for the declared distribution."""

    normalized = _normalized_distribution(distribution)
    candidates = sorted(path for path in dist.glob(f"{normalized}-*{suffix}") if path.is_file())
    if len(candidates) != 1:
        raise ValueError(f"expected exactly one {suffix} artifact for {distribution} in {dist}, found {candidates}")
    return candidates[0]


def core_wheel_source_differences(wheel: Path, source: Path = SOURCE_PACKAGE) -> dict[str, list[str]]:
    """Compare every shipped Python module against canonical ``src`` source."""

    expected = {path.relative_to(source).as_posix(): _sha256_bytes(path.read_bytes()) for path in source.rglob("*.py")}
    with zipfile.ZipFile(wheel) as archive:
        actual = {
            name.removeprefix("quantbt/"): _sha256_bytes(archive.read(name))
            for name in archive.namelist()
            if name.startswith("quantbt/") and name.endswith(".py")
        }
    return {
        "missing": sorted(set(expected) - set(actual)),
        "extra": sorted(set(actual) - set(expected)),
        "drift": sorted(name for name in set(expected) & set(actual) if expected[name] != actual[name]),
    }


def _registry_pair(core_version: str, native_version: str) -> dict[str, Any] | None:
    payload = json.loads(PRODUCT_REGISTRY.read_text(encoding="utf-8"))
    for item in payload["compatibility"]:
        if str(item["core_version"]) == str(core_version) and str(item["native_version"]) == str(native_version):
            return dict(item)
    return None


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    for name in ("PYTHONPATH", "VIRTUAL_ENV", "CONDA_PREFIX", "POETRY_ACTIVE"):
        env.pop(name, None)
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    return env


def _venv_python(venv: Path) -> Path:
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _run(command: list[str], *, cwd: Path, env: dict[str, str]) -> None:
    completed = subprocess.run(command, cwd=cwd, env=env, text=True, capture_output=True, check=False)
    if completed.returncode != 0:
        raise RuntimeError(
            f"command failed ({' '.join(command)}):\nstdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
        )


def _installed_script(
    core_version: str,
    expect_native: bool,
    *,
    direct_target_smoke: bool = False,
    public_surface_smoke: bool = False,
) -> str:
    if direct_target_smoke and not expect_native:
        raise ValueError("direct target wheel smoke requires a staged native wheel")
    if public_surface_smoke and not expect_native:
        raise ValueError("public surface wheel smoke requires a staged native wheel")
    native_check = ""
    if expect_native:
        native_check = """
import _quantbt_native
from quantbt.core.product_contracts import require_native_package_pair
native_path = pathlib.Path(_quantbt_native.__file__).resolve()
assert "site-packages" in native_path.parts or "dist-packages" in native_path.parts, native_path
pair = require_native_package_pair(
    metadata.version("quantbt-engine"),
    _quantbt_native.version(),
)
assert pair.status == "exact_staged_pair"
assert _quantbt_native.api_version() == "0.4"
"""
    direct_target_check = ""
    if direct_target_smoke:
        direct_target_check = """
import numpy as np
import pandas as pd
from quantbt.backends import NativeVectorizedBackend, NativeVectorizedConfig
from quantbt.core.schema import AccountConfig, ExecutionConfig

index = pd.date_range("2025-01-01", periods=4, freq="1h", tz="UTC")
close = pd.Series([100.0, 101.0, 99.0, 102.0], index=index)
backend = NativeVectorizedBackend(
    NativeVectorizedConfig(
        account=AccountConfig(initial_capital=1_000.0, leverage=3.0),
        execution=ExecutionConfig(slippage_bps=2.0),
        fee_rate=0.0005,
        target_runtime="rust",
    )
)
common = dict(
    datetime_index=index,
    closes={"BTCUSDT": close},
    highs={"BTCUSDT": close + 1.0},
    lows={"BTCUSDT": close - 1.0},
    symbols=["BTCUSDT"],
)

def assert_direct_target(result, target_kind):
    assert result.metadata["target_runtime"] == "rust_direct_target_v1"
    native = result.metadata["native_target_execution"]
    assert native["native_target_no_order_arena"] is True
    assert result.metadata["target_intent_kind"] == target_kind
    expected_native_kind = {
        "units": "target_units_v1",
        "notional": "target_notional_v1",
        "weight": "target_weight_v1",
        "equity_fraction": "equity_fraction_v1",
    }[target_kind]
    assert native["direct_target_kind"] == expected_native_kind
    assert len(result.equity) == len(index)
    assert float(result.positions.iloc[-1, 0]) == 0.0

assert_direct_target(
    backend.run_target_units(
        target_units={"BTCUSDT": pd.Series([0.0, 1.0, 1.0, 0.0], index=index)},
        **common,
    ),
    "units",
)
assert_direct_target(
    backend.run_target_notionals(
        target_notionals={"BTCUSDT": pd.Series([0.0, 100.0, 100.0, 0.0], index=index)},
        **common,
    ),
    "notional",
)
assert_direct_target(
    backend.run_target_weights(
        target_weights={"BTCUSDT": pd.Series([0.0, 0.1, 0.1, 0.0], index=index)},
        **common,
    ),
    "weight",
)
assert_direct_target(
    backend.run_equity_fraction_targets(
        target_fractions={"BTCUSDT": pd.Series([0.0, 0.5, 0.5, 0.0], index=index)},
        equity_fraction=0.5,
        **common,
    ),
    "equity_fraction",
)
assert_direct_target(
    backend.run_static_dca_schedule(
        datetime_index=index,
        symbol="BTCUSDT",
        closes=close,
        schedule={index[1]: 1.0, index[3]: 0.0},
        **{
            key: value
            for key, value in common.items()
            if key not in {"datetime_index", "closes", "symbols"}
        },
    ),
    "units",
)
"""
    public_surface_check = ""
    if public_surface_smoke:
        public_surface_check = """
import numpy as np
import pandas as pd
from quantbt import OrderCommand, OrderSide, OrderType, QuantBTEndpoint, TimeInForce

index = pd.date_range("2020-01-01", periods=420, freq="1D", tz="UTC")
close = 100.0 + np.arange(len(index), dtype=np.float64) * 0.1
bars = pd.DataFrame(
    {
        "open": close - 0.1,
        "high": close + 0.5,
        "low": close - 0.5,
        "close": close,
        "volume": np.full(len(index), 1_000.0),
    },
    index=index,
)

# Ordinary static facade: the installed result must be populated without a
# repository-relative import or a native-only execution requirement.
static_result = QuantBTEndpoint.pct_equity(
    initial_capital=10_000.0,
    fee_rate=0.0002,
    use_funding=False,
).backtest(
    data=bars,
    signal=pd.Series(np.where(np.arange(len(index)) % 7 < 4, 1.0, 0.0), index=index),
    symbols=["BTC"],
)
assert len(static_result.equity) == len(bars)

class _InstalledReactiveStrategy:
    def on_bar_close(self, context):
        if context.bar_index == 0:
            return (
                OrderCommand(
                    timestamp=context.timestamp,
                    symbol=context.symbols[0],
                    side=OrderSide.BUY,
                    order_type=OrderType.MARKET,
                    qty=1.0,
                    tif=TimeInForce.IOC,
                    order_id="installed-entry",
                ),
            )
        if context.bar_index == 4:
            return (
                OrderCommand(
                    timestamp=context.timestamp,
                    symbol=context.symbols[0],
                    side=OrderSide.SELL,
                    order_type=OrderType.MARKET,
                    qty=1.0,
                    tif=TimeInForce.IOC,
                    reduce_only=True,
                    order_id="installed-exit",
                ),
            )
        return ()


# The generic callback is intentionally exercised through the Python route.
# It remains a supported public fallback regardless of an installed native
# companion.
reactive_result = QuantBTEndpoint.event_driven(
    profile="research",
    backend="python",
    initial_capital=10_000.0,
    use_funding=False,
).simulate(data=bars.iloc[:12], strategy=_InstalledReactiveStrategy(), symbols=["BTC"])
assert len(reactive_result.equity) == 12

# A capability the installed native descriptor does not advertise must fail
# during immutable planning. This is more precise than treating every Python
# callback as unsupported: the callback route itself is an explicit
# experimental co-runtime surface.
from quantbt.planning.models import BacktestRequest, RunProfile, StrategyMode, WorkloadClass
from quantbt.planning.resolve import PlanningError, resolve_execution_plan

try:
    resolve_execution_plan(
        BacktestRequest(
            endpoint_mode="event_driven",
            input_mode="strategy",
            requested_backend="rust",
            execution_contract_id="event_lifecycle_v2_next_bar_close",
            strategy_mode=StrategyMode.PYTHON_CALLBACK_COMPAT,
            workload=WorkloadClass.PYTHON_CALLBACK,
            profile=RunProfile.MINIMAL,
            report_level="minimal",
            audit_sink="none",
            symbols=("BTC",),
            bars=12,
            required_capabilities=("next03_intentionally_unsupported_capability",),
        )
    )
except PlanningError as exc:
    assert "failed before preparation" in str(exc)
else:
    raise AssertionError("unsupported native capability unexpectedly bypassed planning")

def _installed_wfo_strategy(data, params, train_index, test_index, fold):
    del data, train_index, fold
    return pd.Series(float(params["side"]), index=test_index, dtype=float)


# The small Mode 4 causal run proves that the normal WFO facade, Optuna
# dependency, strategy callback, and final stitched result work from a clean
# installed package. It is not a performance benchmark.
wfo_result = QuantBTEndpoint.walk_forward(
    strategy_class=_installed_wfo_strategy,
    split_mode="2020-07-01",
    split_frequency="quarterly",
    window_mode="rolling",
    train_window="120D",
    target_mode="signal_notional",
    optimization_mode="mode_4_is_only_robust",
    optimization_schedule="per_fold_causal",
    optimization_config={
        "candidate_selection_metric": "is_only_robust",
        "top_is_fraction": 1.0,
        "flat_eps": 1.0,
        "flat_min_samples": 1,
        "is_subperiods": 2,
        "scoring_backend": "proxy",
    },
    optuna_trials=1,
    optuna_early_stopping=None,
    random_seed=41,
    initial_capital=10_000.0,
    alloc_per_trade=1_000.0,
    fee_rate=0.0,
    use_funding=False,
).backtest(data=bars, symbols=["BTC"], param_ranges={"side": [1]})
assert len(wfo_result.equity) == len(bars)
assert wfo_result.metadata["walk_forward"]["n_folds"] == 3
"""
    return f"""
import importlib.metadata as metadata
import pathlib
import quantbt

path = pathlib.Path(quantbt.__file__).resolve()
assert "site-packages" in path.parts or "dist-packages" in path.parts, path
assert metadata.version("quantbt-engine") == {core_version!r}
{native_check}
{direct_target_check}
{public_surface_check}
print(path)
"""


def _editable_developer_script(core_version: str) -> str:
    """Return the isolated editable-install identity probe.

    An editable developer install is deliberately allowed to resolve to the
    repository's canonical ``src/quantbt`` package. It must never resolve to
    the retired root mirror, and its public classes must remain singletons.
    """

    return f"""
import importlib.metadata as metadata
import pathlib
import sys
import quantbt
from quantbt import NativeEventBackend, QuantBTEndpoint, ResearchAuditArtifactV1
from quantbt.backends import NativeEventBackend as DirectNativeEventBackend
from quantbt.core.research_audit import ResearchAuditArtifactV1 as DirectResearchAuditArtifactV1
from quantbt.endpoint import QuantBTEndpoint as DirectQuantBTEndpoint

repository = pathlib.Path(sys.argv[1]).resolve()
path = pathlib.Path(quantbt.__file__).resolve()
assert path == repository / "src" / "quantbt" / "__init__.py", path
assert metadata.version("quantbt-engine") == {core_version!r}
assert QuantBTEndpoint is DirectQuantBTEndpoint
assert NativeEventBackend is DirectNativeEventBackend
assert ResearchAuditArtifactV1 is DirectResearchAuditArtifactV1
print(path)
"""


def editable_developer_smoke(
    *,
    core_version: str,
    native_wheel: Path,
) -> None:
    """Prove a fresh editable developer install resolves only canonical ``src``.

    This intentionally has a different origin assertion from the wheel/sdist
    lanes. It is a package-layout proof, not a substitute for distributed
    artifact qualification.
    """

    with tempfile.TemporaryDirectory(prefix="quantbt-editable-") as raw:
        root = Path(raw)
        venv = root / "venv"
        env = _clean_env()
        _run([sys.executable, "-m", "venv", str(venv)], cwd=root, env=env)
        python = _venv_python(venv)
        _run([str(python), "-m", "pip", "install", "--upgrade", "pip"], cwd=root, env=env)
        _run([str(python), "-m", "pip", "install", str(native_wheel)], cwd=root, env=env)
        _run(
            [str(python), "-m", "pip", "install", "-e", f"{ROOT}[optimization]"],
            cwd=root,
            env=env,
        )
        _run([str(python), "-m", "pip", "check"], cwd=root, env=env)
        _run(
            [str(python), "-I", "-c", _editable_developer_script(core_version), str(ROOT)],
            cwd=root,
            env=env,
        )


def clean_install_smoke(
    core_artifact: Path,
    *,
    core_version: str,
    native_wheel: Path | None = None,
    direct_target_smoke: bool = False,
    public_surface_smoke: bool = False,
) -> None:
    """Install artifacts in a fresh venv and assert imports cannot leak from the repo."""

    with tempfile.TemporaryDirectory(prefix="quantbt-wheel-") as raw:
        root = Path(raw)
        venv = root / "venv"
        env = _clean_env()
        _run([sys.executable, "-m", "venv", str(venv)], cwd=root, env=env)
        python = _venv_python(venv)
        _run([str(python), "-m", "pip", "install", "--upgrade", "pip"], cwd=root, env=env)
        core_install_target = str(core_artifact)
        if public_surface_smoke:
            # WFO optimization is intentionally an optional dependency. The
            # public consumer proof asks pip for the declared extra instead of
            # accidentally relying on the developer environment's Optuna.
            core_install_target = f"{core_artifact}[optimization]"
        if native_wheel is not None:
            # Core metadata now requires the exact companion on supported Linux.
            # Install the staged binary first so pip never attempts an index or
            # source build during the consumer-pair proof.
            _run([str(python), "-m", "pip", "install", str(native_wheel)], cwd=root, env=env)
            _run([str(python), "-m", "pip", "install", core_install_target], cwd=root, env=env)
            _run([str(python), "-m", "pip", "check"], cwd=root, env=env)
        else:
            # This is only a core fallback import probe. The normal supported
            # Linux consumer proof installs the exact native pair above.
            _run([str(python), "-m", "pip", "install", "--no-deps", str(core_artifact)], cwd=root, env=env)
        _run(
            [
                str(python),
                "-I",
                "-c",
                _installed_script(
                    core_version,
                    native_wheel is not None,
                    direct_target_smoke=direct_target_smoke,
                    public_surface_smoke=public_surface_smoke,
                ),
            ],
            cwd=root,
            env=env,
        )


def verify_staged_wheels(
    dist: Path,
    *,
    require_native: bool,
    install: bool,
    direct_target_smoke: bool = False,
    public_surface_smoke: bool = False,
    editable_source_smoke: bool = False,
    bind_artifacts: bool = False,
) -> dict[str, Any]:
    """Return an auditable wheel verification result or raise on a release blocker."""

    registry = json.loads(PRODUCT_REGISTRY.read_text(encoding="utf-8"))
    core_metadata = registry["versions"]["core_package"]
    native_metadata = registry["versions"]["native_package"]
    core_wheel = find_artifact(dist, core_metadata["distribution"], ".whl")
    native_wheel = None
    native_candidates = sorted(dist.glob("quantbt_native-*.whl"))
    if native_candidates:
        if len(native_candidates) != 1:
            raise RuntimeError(f"expected at most one staged native wheel, found {native_candidates}")
        native_wheel = native_candidates[0]
    if require_native and native_wheel is None:
        raise RuntimeError("native wheel required but absent from staged directory")
    if direct_target_smoke and native_wheel is None:
        raise RuntimeError("direct target wheel smoke requires a staged native wheel")
    if public_surface_smoke and native_wheel is None:
        raise RuntimeError("public surface wheel smoke requires a staged native wheel")
    if editable_source_smoke and native_wheel is None:
        raise RuntimeError("editable source smoke requires a staged native wheel")
    sdist = find_artifact(dist, core_metadata["distribution"], ".tar.gz") if bind_artifacts else None
    artifact_paths = {
        role: path for role, path in (
            ("core_wheel", core_wheel), ("core_sdist", sdist), ("native_wheel", native_wheel)
        ) if path is not None
    }
    artifact_hashes = {role: sha256_file(path) for role, path in artifact_paths.items()} if bind_artifacts else {}
    differences = core_wheel_source_differences(core_wheel)
    if any(differences.values()):
        raise RuntimeError(f"core wheel source hash mismatch: {differences}")
    pair = None
    if native_wheel is not None:
        pair = _registry_pair(str(core_metadata["version"]), str(native_metadata["version"]))
        if pair is None:
            raise RuntimeError("staged core/native versions are not declared by the product registry")
    if install:
        clean_install_smoke(
            core_wheel,
            core_version=str(core_metadata["version"]),
            native_wheel=native_wheel,
            direct_target_smoke=direct_target_smoke,
            public_surface_smoke=public_surface_smoke,
        )
        if editable_source_smoke:
            assert native_wheel is not None
            editable_developer_smoke(
                core_version=str(core_metadata["version"]),
                native_wheel=native_wheel,
            )
        if sdist is None:
            sdist = find_artifact(dist, core_metadata["distribution"], ".tar.gz")
        clean_install_smoke(
            sdist,
            core_version=str(core_metadata["version"]),
            native_wheel=native_wheel,
            direct_target_smoke=direct_target_smoke,
            public_surface_smoke=public_surface_smoke,
        )
    result = {
        "schema": "quantbt-staged-wheel-verification-v1",
        "core_wheel": core_wheel.name,
        "native_wheel": native_wheel.name if native_wheel else None,
        "source_hash_parity": not any(differences.values()),
        "native_pair": pair,
        "clean_install": bool(install),
        "direct_target_smoke": bool(direct_target_smoke and install),
        "public_surface_smoke": bool(public_surface_smoke and install),
        "public_surface_extras": ["optimization"] if public_surface_smoke else [],
        "editable_source_smoke": bool(editable_source_smoke and install),
    }
    if bind_artifacts:
        for role, path in artifact_paths.items():
            if sha256_file(path) != artifact_hashes[role]:
                raise RuntimeError(f"{role} changed during staged verification")
        assert sdist is not None
        result.update(core_sdist=sdist.name, artifact_sha256=artifact_hashes)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, required=True)
    parser.add_argument("--require-native", action="store_true")
    parser.add_argument("--skip-install", action="store_true")
    parser.add_argument("--bind-artifacts", action="store_true", help="include the exact distribution hashes")
    parser.add_argument(
        "--direct-target-smoke",
        action="store_true",
        help="run the explicit Rust direct-target smoke after each clean staged install",
    )
    parser.add_argument(
        "--editable-source-smoke",
        action="store_true",
        help="prove a fresh editable install resolves src/quantbt with one public type identity",
    )
    parser.add_argument(
        "--public-surface-smoke",
        action="store_true",
        help=(
            "run installed static, Python-reactive, Mode 4 causal WFO, and "
            "unsupported-explicit-Rust capability smokes after each clean install"
        ),
    )
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args(argv)
    try:
        result = verify_staged_wheels(
            args.dist.resolve(),
            require_native=args.require_native,
            install=not args.skip_install,
            direct_target_smoke=args.direct_target_smoke,
            public_surface_smoke=args.public_surface_smoke,
            editable_source_smoke=args.editable_source_smoke,
            bind_artifacts=args.bind_artifacts,
        )
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        print(f"staged wheel verification failed: {exc}", file=sys.stderr)
        return 1
    output = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(output, encoding="utf-8")
    print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
