# Existing Intrabar Endpoint: Multi-TP Public Integration

19 November 2026 UTC, baseline `df089b5`. Continue the approved
[P0--P3 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[Q121-15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [core qualification](INTRABAR_MULTI_TP_CORE_REPORT.md).
The previous goal turn made concrete progress at `df089b5`; this is not another
research phase or permission for CI/release.

## Contract And Scope

Connect the already implemented `IntrabarRequestV1.with_multi_tp` financial
kernel to the existing `IntrabarIntentTape`, `intrabar_bracket_rust`, prepared
intrabar runner/cache and evaluator. No new endpoint, account engine, per-bar
Python callback or independent PnL ledger. Reuse exact `LevelSpecV1`,
`QuantitySpecV1` and `RoundingMode`. New typed immutable target rows carry level
kind/numerator/denominator, quantity kind/numerator/denominator and rounding;
each market row has the same1..64 target width. Anchor resolution and quotas
remain native actual-admitted-entry facts, not Python precomputed entry guesses.

This profile keeps next-open full-eligible market entries, one campaign at a
time, fixed actual-entry quotas/VWAP basis, independent resting limit targets,
remaining stop/runner, technical/reversal/session/final exits and modeled joint
OHLC/OLHC. Tick/lot grids must be positive and the existing post-entry-fee
margin policy explicitly selected. Scalar TP and multi-TP cannot coexist.
Disabled behavior retains prior request identity and output keys. Do not infer
partial venue liquidity or Binance/OKX attached-order behavior. Generic partial
parent/child/reject/cancel profiles remain separate mandatory P1/P2 work.

Transport is additive/versioned and checks dtype/shape/domain/capability before
account execution. Old wheels reject without fallback. Public Python-reference
and Numba endpoints must explicitly refuse multi-TP before execution until their
identical financial contract is implemented and qualified; never silently run
only TP1. Their existing scalar-TP behavior stays unchanged. This boundary does
not waive their broader P0/P3 obligations or certify whole WFO methodology.

## Outputs And Gates

Preserve actual native policy, campaign/target IDs, residual lots, frozen target
prices, remaining target quotas, stop deficit/liquidation witnesses and complete
fill/cost/accounting outputs. Score/compact/audit must share accounting; no
fabricated dense result from score output. Keep complete native output on
adaptation error before any assertion/renderer. Audit capacity must account for
up to64 targets, not retain the old three-fill estimate.

Source/pure/negative/architecture and affected Rust unit suites precede one
default0.4.4 wheel. Exact RECORD/origin/capability/ownership proof precedes at most
48 tiny native clinical executions. Reuse core expected traces without rerunning
optimizers; include long/short, both paths, four targets+runner, rounded quotas,
multiplier/slippage, funding, open gap, genuine margin failure, final/residual,
request identity/isolation, retention and prepared evaluator. Independently
reconcile quantities, money, fees and order sequence, not only final equity.
Typed level resolution tests are not a Python financial-engine certificate.

## Resources And Cleanup

Planning11:14:07UTC, hard stop13:14:07UTC, at most2,400commandseconds/900 per
command. One financial/compiler worker and numeric thread; source RSS512MiB,
native/build2GiB, RAMavailable512MiB, scratch3GiB, retained128MiB+8MiBpublication.
Keep disk5GiB plus whole3,208MiB forecast and10,000free inodes. Source writers
finish before seal; never mutate pinned code during a guarded command.

Retain preimages, exact binaries/wheel, every output and failed receipt. Delete
only this lane's registered inactive scratch after host PID/FD/maps review and
two complete protected hash passes. No private alpha/data, network, optimizer,
long study, benchmark claim, default promotion, CI/push/release or16.8 exit.
Unexpected finance errors stop; no blind account retry or gate weakening.
