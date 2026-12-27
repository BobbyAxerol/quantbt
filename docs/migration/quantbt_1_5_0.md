# Upgrading to QuantBT 1.5.0

**Release preparation only.** The candidate pairs `quantbt-engine==1.5.0`
with `quantbt-native==0.4.7` on supported Linux. Native Event API 0.4
and core ABI 0.5 remain separate from distribution versions. Wait for
[public installation verification](../testpypi_release_checklist.md)
before using the new pair from PyPI.

## Select the correct baseline

- From PyPI 1.3.0, retain the working 0.4.5 companion and environment.
  Read the [multi-alpha account contract](../alpha_portfolio.md) before
  moving standalone strategies into a shared ledger. Compare each
  strategy on its original instruments and capital first.
- From the GitHub v1.4.0 source or a local MAC build, retain its commit,
  exact wheels and checkpoint reader. Public native 0.4.6 and later
  development builds can share a version label while differing in code.
  Do not mix them or copy a compiled extension into a new environment.

After publication, install in a new environment with
`python -m pip install "quantbt-engine==1.5.0"`. Run `python -m pip check`
and `python -m pip show quantbt-engine quantbt-native`. On glibc Linux
x86-64 CPython 3.11–3.13 the core should resolve native 0.4.7. Explicit
Rust workloads also need a successful capability handshake.

## Requalify the strategy

1. Enable the [retired profile guard](../ohlcv_execution.md#retired-execution-profiles)
   before creating endpoints. Rebuild V3 tapes for verified V4 opens.
   For supported close ingress, choose V5 explicitly.
2. For [BAR1M](../upgrades/p0/bar1m.md), retain complete minute inputs,
   parent receipt times, modeled path and liquidity policy. Compare
   OHLC and OLHC from the same initial state.
3. For [linear spreads](../upgrades/p0/arbitrage.md), pass numeric
   multipliers and weights and boolean funding flags. Inspect rejections
   and actual legs after changes to capital or minimum lots.
4. Keep the [shared reduction policy](../upgrades/p0/shared.md) explicit.
   Compare fees, funding, available cash, positions and actual fills
   at the same receipt cutoff. Compare metrics only after reconciliation.
5. Preserve each earlier run. On an incompatible checkpoint, restore
   with its original reader or replay from the initial state. For a
   rollback, switch back to the saved environment and its own state.
   Do not edit a fingerprint to force a restore.

Read the [capability map](../execution_capabilities.md) for known limits.
The P0 evidence identifies the reviewed source. It does not certify
hosted CI or production parity for the new distributions.
