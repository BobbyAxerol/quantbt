# Native Release Handoff

[Version pair and migration](quantbt_1_5_0.md) · `quantbt-engine==1.5.0` and
`quantbt-native==0.4.7` on supported Linux. [Capabilities, evidence and publication status](../qualification_1_5_0.md).

This guide is the release-facing contract for the governed
`quantbt-native` companion. It supplements the generated
[compatibility table](../contracts/generated_product_compatibility.md); the
generated registry remains the executable source of truth.

## Release identity

The GitHub MAC release paired `quantbt-engine==1.4.0` with
`quantbt-native==0.4.6`, native API 0.4 and core ABI 0.5. These
distribution labels are reserved. Check [distribution status](../release_packaging.md)
before promoting the staged pair.
See the [MAC release plan](../upgrades/mac-v0.5/p14/pre_release_audit.md)
for historical gates.

Use the published `1.3.0/0.4.5` pair for rollback. The previous release scope is
recorded in [NEXT-06](../../upgrade/QUANTBT_NEXT_RELEASE_QUALIFICATION_PLAN_VI.md#next-06-review-packet). The
[Q121 acceptance report](../upgrades/q121-16/CURRENT_ACCEPTANCE_STATUS.md)
and [migration](../upgrades/q121-16/migration.md) preserve earlier evidence.
CI, merge, tags, publication and default promotion require separate authority;
a version label does not grant the new component capabilities.

The candidate rejects V3 execution and planning requests with
`EVENT_V3_RETIRED`. The historical promotion matrix below still describes the
older builds. For supported next-open execution, select
`ChronologicalOHLCV1` with verified `opening_ns` and an explicit joint OHLC or
OLHC path. See [OHLCV execution](../ohlcv_execution.md).

## Historical 1.2.0 Handoff

`quantbt-engine` owns the public Python API. Eligible portable routes can run
without native code; explicit Rust/native-required contracts cannot. The governed
prepared pair for the historical handoff below was
`quantbt-engine==1.2.0` and `quantbt-native==0.4.3`: supported
Linux x86_64 / glibc / CPython 3.11-3.13 consumers receive the exact pre-built
companion through the core's direct platform dependency. No consumer compiles
Rust during installation.

That checkpoint was preparation-only, not a public-index claim. Its recorded
published predecessor was `1.1.1 / 0.4.2`; this is historical context, not a
fresh check of the public index. The
[QMS handoff](../meta_selection/RELEASE_HANDOFF.md) retains the earlier
qualification/default-promotion scope; it is not a certificate for all Q121
contracts or the final candidate.

The public consumer contract is intentionally ordinary:

```bash
poetry add quantbt-engine
```

On the supported glibc matrix this resolves the exact companion. The dependency
marker cannot distinguish glibc from musl: Alpine/musl can fail wheel resolution
rather than automatically use a core-only install. Marker-excluded platforms
can use portable routes only where the other core dependencies support them.
Read the [installation limits](../native/install.md).

The [1.2.0 supplement](../mode5/M5_12_RELEASE120_REPORT.md) records exact local
artifact/consumer qualification. The earlier
[preparation checklist](../mode5/M5_12_PREPARATION.md) retains its historical
1.1.2 scope. New-source remote/manylinux and public-index proof remain separate;
unchanged ABI/signatures do not certify an older native wheel. Generated native
product metadata was rebuilt for 1.2.0 while retaining native version 0.4.3.

`src/quantbt/` is the sole package and wheel source. NEXT-03 retired the former
root-level mirror (`endpoint.py`, `backends/`, `core/`, and related entries)
after canonical-origin and clean-consumer evidence. Do not recreate root source
entries or treat a repository-root import as installed-wheel proof; use an
editable install for local development or an isolated candidate wheel for
consumer verification.

## Historical Promotion Matrix

This matrix records the bounded automatic-promotion policy of the earlier
handoff. It does not replace current explicit financial/family/WFO capability
selection, expand `backend="auto"`, or certify new Q121 economics. Use the
current migration/acceptance references above for those opt-in routes.

| Workload | `backend="auto"` with matching native wheel | Default elsewhere |
|---|---|---|
| Static V2/V3 command tape, any size | Python; explicit Rust only | Python |
| Bounded one-symbol Native Strategy IR v1 `score`, at least 2,000 bars | Rust | Python |
| Native Strategy IR `minimal` / `standard` / `audit`, or fewer than 2,000 bars | Python; explicit Rust only where supported | Python |
| Direct `run_portfolio_target_market(...)` | Explicit Rust helper only | Not a generic endpoint route |
| Direct `run_atomic_package_market(...)` | Explicit Rust helper only | Not a generic endpoint route |
| Callback, reactive, generic portfolio/basket/arbitrage, unsupported account/contract | Python | Python |

The bounded E4/E5 helpers cover linear quote-settled gross-cross `target_units`
and one same-bar all-or-none market package. They do not certify target weight
or notional allocation, risk parity, cross-margin, partial fills, queue/depth,
cross-venue settlement, or general arbitrage semantics.

## Deterministic Controls

```python
# Always run the Python oracle/fallback.
QuantBTEndpoint.event_driven(backend="python", ...)

# Require a compatible native wheel and fail closed otherwise.
QuantBTEndpoint.event_driven(backend="rust", ...)
```

```bash
# Emergency local rollback for auto routing.
export QUANTBT_DISABLE_NATIVE=1

# Keep an installed companion but prohibit automatic promotion.
export QUANTBT_NATIVE_PROMOTION_MAX=explicit_only
```

Every eligible result records the resolved backend, policy-table version and
fallback reason in execution metadata. An internal Rust failure is not silently
replayed by Python. The exact Phase 78 route predicate and measured admission
evidence are documented in [Public Rust Promotion](../native/public_rust_promotion.md).

## Reproduce A Candidate Gate

Run from the exact clean release commit. These commands build local artifacts;
they do not tag, publish, or modify public releases.

```bash
make test-contracts
make test-rust-unit
make build-core-wheel
make build-native-wheel
make migration-audit
make certify-native-release
```

`make certify-native-release` stages one core wheel, one core sdist and one
native wheel, then creates isolated core-only and exact-pair virtual
environments. It verifies source-to-wheel hashes, package versions/API
handshake, no repository import leakage, promotion/rollback decisions,
static/IR public routes, and the bounded target/package helpers against the
installed Python oracle. The JSON certificate is prerequisite evidence; public
upload still requires the trusted-publishing and Poetry consumer gates.

## Release Owner Checklist

1. For TestPyPI, create a matching `vX.Y.ZrcN` tag at the current `dev` tip,
   publish native then core, and inspect the 3-wheel matrix and consumer proof.
2. Merge the verified final release commit through the normal protected branch
   flow and create a matching final `vX.Y.Z` tag from the current `main` tip.
3. Publish `quantbt-native` to protected PyPI first, then create the GitHub
   Release that triggers the protected core OIDC workflow.
4. Run and archive the PyPI consumer proof, core manifest, native matrix, and
   installed-pair certificate with the release notes.

The companion does not enable generic portfolio/package auto routing or remove
the Python oracle. Each broader route still needs its own domain contract,
installed-wheel parity corpus, benchmark/RSS evidence, migration window, and
explicit promotion decision. The exact release steps are maintained in the
[TestPyPI release checklist](../testpypi_release_checklist.md).
