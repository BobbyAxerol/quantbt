# QuantBT Public Core/Native Release Checklist

[Version pair and migration](migration/quantbt_1_5_0.md) · `quantbt-engine==1.5.0` and
`quantbt-native==0.4.7` on supported Linux. [Capabilities, evidence and publication status](qualification_1_5_0.md).

Check [publication status](release_packaging.md) before preparing either
artifact. The GitHub pair `quantbt-engine==1.4.0` and `quantbt-native==0.4.6`
is historical. Never reuse that tag or the published native version.
The placeholders below require a newly approved pair.

For a later release, select new unpublished core/native versions and update
current-candidate examples to that exact pair; preserve historical reports,
receipts and their version references. The local qualification artifacts
cannot be uploaded again under old filenames. Update versions, generated
contracts and lockfiles on `dev`, then merge the checked commit to `main`
before creating the final tag.

[The MAC release plan](upgrades/mac-v0.5/p14/pre_release_audit.md)
defines the scope, owner decisions and fresh evidence matrix. Run the
candidate checks on the exact release SHA/tree. Use the published
`1.3.0/0.4.5` pair for the rollback consumer check.

| Candidate gate | Current scope/status |
| --- | --- |
| Staged CPython/Linux qualification | Requires exact wheel/sdist and native receipts |
| Remote CI/native/platform matrix | Requires the exact release SHA/tree |
| Index publication | PyPI uses the protected native-first sequence. TestPyPI requires separate matching RC metadata. |
| Public-index consumer proof | Six fresh consumer jobs after both distributions are available on PyPI |

The [QMS handoff](meta_selection/RELEASE_HANDOFF.md) distinguishes installed
artifact qualification from the pending public-index proof. Meta stays opt-in.

The installed QMS candidate gate requires 17 pct-equity cases and three alias
cases on each core artifact role. The pct-equity roster includes the prepared
WFO instrument-multiplier check from [MAC P02](upgrades/mac-v0.5/p02/phase_review.md).

The [M5-12 preparation](mode5/M5_12_PREPARATION.md) preserves the earlier1.1.2
qualification. The historical
[1.2.0 supplement](mode5/M5_12_RELEASE120_REPORT.md) retains its original
`1.2.0 / 0.4.3` source/artifact receipts and statuses. Historical local/remote
proof remains tied to its original pair. See the unified plan for the
`1.2.1 / 0.4.4` qualification used as the NEXT-06 predecessor.

CI and native-release tests require full Git history (`fetch-depth: 0`) because
the source qualification validates ancestry of its recorded candidate commit.
Before merging, require both CI and Native Event API 0.4 Gate to pass on the
current PR/commit. A source hash or local test pass does not replace that matrix.

Release regression uses the same fresh-native identity and isolated host-custody
test contract as core CI: build with the locked Cargo graph, install the exact
workflow wheel, pin its extension SHA before pytest, and use `--sudo-host-tests`
only for the singleton fake-worker host PID-view suite on disposable Linux
runners. Financial/ordinary tests remain unprivileged; no host safety guard or
parity assertion is disabled for publishing.

The core remains a complete Python package. On Linux x86_64 with CPython
3.11-3.13 with glibc, its direct platform marker resolves a pre-built native
wheel. No supported consumer compiles Rust. The marker cannot test libc;
musl may fail resolution, not automatically fall back. Marker-excluded
platforms can use eligible portable routes where other core dependencies
support them; explicit Rust/native-required requests still need the companion.

The release channels are deliberately separate:

| Channel | Branch tip | Tag shape | Index |
| --- | --- | --- | --- |
| Research candidate | `dev` | `vX.Y.ZrcN` | TestPyPI |
| Public release | `main` | `vX.Y.Z` | PyPI |

The workflows enforce this provenance. A final main tag does not go through
TestPyPI, and an RC tag cannot publish to PyPI. Within either channel, publish
`quantbt-native` first after its staged exact-pair certificate, then publish
`quantbt-engine`, and finally prove public consumers against the public pair.

## One-Time Trusted Publishing Setup

Configure two pending publishers on **TestPyPI**, then repeat the same setup on
**PyPI**. No API token is needed.

| Distribution | GitHub repository | Workflow | Environment |
| --- | --- | --- | --- |
| `quantbt-native` | `BobbyAxerol/quantbt` | `publish-native.yml` | `testpypi` or `pypi` |
| `quantbt-engine` | `BobbyAxerol/quantbt` | `publish-testpypi.yml` on TestPyPI; `publish.yml` on PyPI | `testpypi` or `pypi` |

Protect the GitHub `pypi` environment with reviewer approval. The native
workflow is dispatch-only, so creating a Git tag cannot accidentally upload a
binary wheel.

## TestPyPI Sequence

This optional channel requires separately prepared and approved RC metadata.
Prepare matching
RC metadata before creating an RC tag. An RC/core-version change also regenerates native
product metadata and requires a matching artifact certificate. This section
does not authorize creating an RC or dispatching any workflow. The RC examples
below are hypothetical; they are not the approved local final-shaped artifacts.

1. Work from the clean current `dev` commit and create a matching RC tag, for
   example `v1.2.1rc1`. The RC tag must equal `project.version` and point to
   the exact current `dev` tip.
2. Run **Publish quantbt-native** manually with:

   ```text
   ref:   v1.2.1rc1
   index: testpypi
   ```

   It builds wheel-only `manylinux2014` artifacts for CPython 3.11, 3.12 and
   3.13, validates their tags and exact core dependency metadata, then runs an
   installed-pair certificate before the OIDC upload job.
3. Inspect the uploaded certification artifact and confirm all three native
   wheels exist. Do not continue if a wheel is missing or an sdist appears.
4. Run **Publish quantbt-engine to TestPyPI** manually with `ref: v1.2.1rc1`.
   Its preflight resolves `quantbt-native==0.4.4` from TestPyPI before it can
   publish the core wheel/sdist.
5. Run **Public Native Consumer Proof** with:

   ```text
   ref:   v1.2.1rc1
   index: testpypi
   ```

   The six isolated jobs cover Ubuntu 22.04 and 24.04 across CPython
   3.11-3.13. Each creates an empty Poetry project and runs exactly:

   ```bash
   poetry add quantbt-engine
   ```

   The proof requires the matching native distribution, validates the native
   descriptor, confirms the governed Native Strategy IR score route selects Rust
   at the supported threshold (static command tapes remain Python-auto), then
   proves forced Python, disabled-native fallback, and explicit-Rust
   fail-closed behavior.
6. Download and archive the native wheel matrix, installed-pair certificate,
   core release manifest, and all six consumer JSON artifacts with the release
   notes.

## Manual Poetry Smoke

The workflow is the release gate; this is a short human-readable repeat of the
same consumer behavior. Use it only after both TestPyPI artifacts are visible:

```bash
export EXPECTED_CORE_VERSION=1.2.1rc1
export EXPECTED_NATIVE_VERSION=0.4.4
smoke_dir="$(mktemp -d)"
cd "$smoke_dir"
poetry init --name quantbt-public-smoke --python '>=3.11,<3.14' --no-interaction
poetry source add --priority=primary testpypi https://test.pypi.org/simple/
poetry source add --priority=supplemental PyPI
poetry add quantbt-engine
poetry run python - <<'PY'
import importlib.metadata as metadata
import os
import _quantbt_native
from quantbt.backends._native_event_rust import probe_native_event_rust_extension

assert metadata.version("quantbt-engine") == os.environ["EXPECTED_CORE_VERSION"]
assert metadata.version("quantbt-native") == os.environ["EXPECTED_NATIVE_VERSION"]
status = probe_native_event_rust_extension()
assert status.compatible and status.executable, status.reason
print(status)
PY
```

Set `EXPECTED_CORE_VERSION` and `EXPECTED_NATIVE_VERSION` to the approved
pair. Use a fresh project with the default PyPI source for the production
smoke after both uploads. Do not reuse TestPyPI source settings.

## Production Sequence

1. Confirm both versions are unused and the final clean `main` commit
   matches the qualified source. Create the previously unused tag
   `v<core-version>` matching `project.version` at that exact tip.
2. Verify **Native Release Certification** on the final tag. Run
   **Publish quantbt-native** with that tag and `index: pypi`. Approve
   its protected environment after checking wheel names and certificates.
3. Verify the exact approved native wheels on PyPI for CPython 3.11–3.13.
4. Publish the GitHub Release on the same new tag. The existing
   **Publish quantbt-engine** workflow preflights the public companion,
   performs core regression/build/install gates, and then waits for the
   protected PyPI approval before upload.
5. Run **Public Native Consumer Proof** again with `index: pypi` and archive
   its six reports. This is the final public-install evidence.

## Release Boundaries

- `backend="auto"` promotes only the Phase 78 one-symbol Native Strategy IR
  v1 `score` route at >=2,000 bars after the exact core/native pair and
  capability gate pass. Static command tapes and IR materialized profiles stay
  Python-auto; see [Public Rust Promotion](native/public_rust_promotion.md).
- `backend="python"` remains the oracle and always forces Python.
- `backend="rust"` is explicit and fails before execution if the companion or
  capability contract is unavailable.
- Callback/reactive strategies and generic portfolio, basket, arbitrage, and
  options endpoints remain Python routes. Installing the companion does not
  expand their domain contract.
- `QUANTBT_DISABLE_NATIVE=1` and
  `QUANTBT_NATIVE_PROMOTION_MAX=explicit_only` are deterministic local
  rollback controls.
