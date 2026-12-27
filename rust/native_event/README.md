# quantbt-native

Version 0.4.7 accompanies `quantbt-engine==1.5.0`. Wait for the matching
core release before updating an existing environment.

This wheel provides the internal PyO3 extension used by
[`quantbt-engine`](https://pypi.org/project/quantbt-engine/). Install the
core package in a clean environment and import `quantbt` in Python.

```bash
python -m pip install quantbt-engine
python -m pip show quantbt-engine quantbt-native
python -m pip check
```

The core pins its companion on Linux x86-64 CPython 3.11–3.13.
Published native wheels target glibc 2.17 or later. The platform marker
cannot distinguish musl. Portable core routes depend on their own
requirements. Explicit Rust execution needs the matching wheel.

## Scope

Support depends on the resolved route, schema, API, ABI and capability
descriptor. A static strategy tape, a reactive callback and a native
financial request have different contracts. Check the requested retention
profile before relying on order history. Selected profiles support
multi-symbol accounting, funding and liquidation. Confirm liquidation
from fills and ledger entries. A breach report alone is insufficient.

Distribution versions are separate from Native Event API 0.4 and core
ABI 0.5. Do not substitute a newer extension into an older core. See the
[installation guide](https://github.com/BobbyAxerol/quantbt/blob/main/docs/native/install.md)
and the [release history](https://github.com/BobbyAxerol/quantbt/releases).

## Local build

From the repository root:

```bash
cargo fmt --check --manifest-path rust/native_event/Cargo.toml
cargo test --manifest-path rust/native_event/Cargo.toml
maturin build --release --manifest-path rust/native_event/Cargo.toml
```

Install the resulting wheel together with the matching local `quantbt-engine`
wheel, then run the focused Rust/Python parity and RSS tests. Do not enable a
native extra or `native_backend="auto"` based on a local build alone.

## Release gate

The release gate requires CPython 3.11, 3.12, and 3.13 manylinux wheels,
installed-wheel parity, fallback checks, and public Poetry consumer proof on
Ubuntu 22.04 and 24.04. The core declares the matching wheel as a Linux x86_64
runtime dependency. Review platform support before installation.
