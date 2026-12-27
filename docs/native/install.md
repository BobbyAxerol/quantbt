# Native Companion Installation

[Version pair and migration](../migration/quantbt_1_5_0.md) · `quantbt-engine==1.5.0` and
`quantbt-native==0.4.7` on supported Linux. [Capabilities, evidence and publication status](../qualification_1_5_0.md).

QuantBT has one public Python API and two release artifacts:

| Distribution | Imported by users | Responsibility |
|---|---|---|
| `quantbt-engine` | `quantbt` | endpoint, Python/Numba engines, reports, compatibility oracle |
| `quantbt-native` | never directly | internal `_quantbt_native` PyO3 extension for certified workloads |

Ordinary portable routes use the Python core. Explicit Rust contracts and
required native numeric capabilities need the exact compatible companion:

```bash
pip install quantbt-engine
```

The GitHub MAC release declared `quantbt-engine==1.4.0` with
`quantbt-native==0.4.6`. This pair was not available together from
PyPI on 2026-12-27. Check [distribution status](../release_packaging.md).
Never install an unrelated native wheel to enable a feature.

```bash
python -m pip show quantbt-engine quantbt-native
python -m pip check
```

For local qualification use a separate environment with the exact
staged artifacts. Retain their hashes and check the native handshake.

The published `v1.3.0` rollback baseline installs `quantbt-engine==1.3.0` with
`quantbt-native==0.4.5` on the supported Linux profile. Six fresh PyPI
installs verified the pair on Ubuntu 22.04 and 24.04 with CPython 3.11–3.13.
The earlier rollback from `v1.3.0` uses core `1.2.1` and native `0.4.4`.
[Production verification](../../upgrade/implement.md#next-06-production-exit)

Historical `1.2.0 / 0.4.3` source/artifact qualification remains in the
[release120 report](../mode5/M5_12_RELEASE120_REPORT.md), under its original
scope and statuses. It is not qualification of the new pair. The earlier
documented `1.1.1 / 0.4.2` pair remains historical context.
See the [QMS release handoff](../meta_selection/RELEASE_HANDOFF.md) and
[M5-12 preparation](../mode5/M5_12_PREPARATION.md) for the earlier1.1.2local
qualification. Match the installed distribution and native descriptor
against the release manifest for exact artifact provenance.
The core declares the companion as a direct,
platform-marked dependency, so a normal supported consumer command remains:

```bash
pip install quantbt-engine
# or, in a fresh Poetry project:
poetry add quantbt-engine
```

These unpinned commands select the current compatible index version.
Use `pip install quantbt-engine==1.3.0` to reproduce the verified pair.

On Linux x86_64 / glibc / CPython 3.11-3.13, the resolver installs a matching
**pre-built** manylinux wheel. It is not a portable blanket acceleration, and
users never need Cargo, Rust, or Maturin to install it. The required release
order and public-index proof are maintained in the
[TestPyPI release checklist](../testpypi_release_checklist.md).

The dependency marker checks Linux, x86_64 and CPython 3.11-3.13, **not libc**.
Alpine/musl on that platform therefore matches the dependency marker but has
no certified wheel; the resolver may fail. There is no automatic core-only
resolver fallback for musl, and no source-build/Rust-toolchain installation
promise. Other platforms excluded by the marker can use portable routes only
where all core dependencies support them; they are not native-certified.

| Consumer platform | Resolver behavior | Runtime policy |
| --- | --- | --- |
| Linux x86_64 glibc, CPython 3.11-3.13 | core plus exact pre-built `quantbt-native` wheel | Rust auto only for exact Native Strategy IR `score`; Python otherwise |
| Linux x86_64 musl / Alpine, CPython 3.11-3.13 | marker requests native, but no supported wheel | unsupported install; no automatic resolver fallback |
| macOS, Windows, Linux ARM64, non-CPython | marker excludes native | portable routes only if core dependencies support the platform |
| Python outside 3.11-3.13 | excluded by core `Requires-Python` | unsupported core installation |

## Verify A Consumer Install

Run this outside the repository so a local checkout cannot shadow the wheel:

```bash
python - <<'PY'
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import quantbt

print("quantbt-engine:", version("quantbt-engine"))
print("quantbt import:", Path(quantbt.__file__).resolve())
try:
    print("quantbt-native:", version("quantbt-native"))
except PackageNotFoundError:
    print("quantbt-native: not installed; explicit Rust contracts are unavailable")
PY
```

A pinned `v1.3.0` install on supported Linux reports these versions:

```text
quantbt-engine: 1.3.0
quantbt-native: 0.4.5
```

The native package being installed does not mean every endpoint executes in
Rust. Promotion is decided per workload after version, ABI, capability,
contract, and scale checks. The public consumer receipt records platform, interpreter, artifact and
workload scope for the six verified installs.

## Local staged verification

From a clean release ref:

```bash
make build-core-wheel
make build-native-wheel
make verify-staged-wheels
```

The verifier checks that the core wheel has byte-identical Python modules to
`src/quantbt`, creates clean temporary environments, prevents repository-path
imports, and checks the exact core/native mapping from the product registry.

## Runtime behavior

- Missing native extension: eligible portable routes retain their documented
  fallback; explicit Rust and native-required requests fail clearly.
- `backend="python"`: always selects the reference implementation.
- `backend="rust"`: explicitly requests a certified static command-tape or
  bounded Native Strategy IR/batch route, verifies the extension descriptor,
  and fails clearly when the pair or workload is not compatible.
- `backend="auto"`: selects Rust only for the exact one-symbol
  `NativeStrategyIR` v1 `score` route at 2,000 or more bars. Static command
  tapes and IR `minimal`/`standard`/`audit` profiles remain Python-auto. Every
  other request retains a structured Python fallback reason.

The direct `run_portfolio_target_market(...)` and
`run_atomic_package_market(...)` helpers are separately certified bounded Rust
contracts. They remain explicit-only: installing the companion does **not**
change the generic portfolio, basket, or arbitrage endpoint route.

For a public event-driven run, inspect the routing evidence rather than
inferring the backend from package presence:

```python
decision = result.metadata.get("native_event_promotion_v1", {})
resolved = result.metadata.get("native_event_backend_resolved")
if resolved is None:
    resolved = result.metadata.get("native_strategy_ir_execution_v1", {}).get("backend")
print(resolved)
print(decision.get("reason"))
```

Set `QUANTBT_DISABLE_NATIVE=1` to force the Python route, or
`QUANTBT_NATIVE_PROMOTION_MAX=explicit_only` to cap local automatic promotion
without changing code. Explicit `backend="rust"` remains fail-fast.

See [Public Rust Promotion](public_rust_promotion.md), [Capabilities](capabilities.md),
the [native release handoff](../migration/native_release_handoff.md), and
[Troubleshooting](troubleshooting.md).
