# P0 Existing-Owner Chronological Integration Admission

2026-11-18 UTC, baseline `444ec81`. The preceding turn was a status clarification,
not implementation progress. Continue the approved
[P0--P3 correction](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan)
and completion/architecture/cleanup contracts. Execution correctness precedes
the checkpointed telemetry lane. Parent custody is arithmetic-source-01's
`publication/final-protected-delta.json`.

## Scope And Contract Before Outcomes

Integrate an internal, immutable `ChronologicalOHLCV1` profile into the existing
Python reactive account owner. It is not a new account/PnL implementation or a
public V4 capability. Public V2/V3, defaults, registry and native wheels retain
their exact contracts. Static/compiled/Rust/public integration remains required
before P0 completion; do not label internal controls as endpoint qualification.

- Explicit UTC opening times precede close labels and do not overlap the prior
  bar. Bar zero is the opening observation, with no commands; no clock inference
  across gaps. Caller chooses joint OHLC or OLHC linear segments for all symbols.
  Last-price valuation/risk only; other feeds and off-boundary expiry reject.
- Mark carried actual positions at open; expire due orders; check maintenance
  before opening commands. A reducing fill may proceed with negative free IM,
  but not after genuine opening maintenance failure. Risk precedes ordinary
  order crossings at the same modeled path point. Recheck risk after each fill.
- Process each segment in first-crossing order, retaining the current price
  vector for equity, sizing and margin. Children use only their activation
  point and remaining suffix. A stop-limit trigger is not a fill. Conditional
  IOC/FOK waits for its trigger, then uses its immediate matching opportunity.
  Limits cannot fill beyond their limit due to slippage. OHLC capacity is
  explicitly modeled full eligible quantity; only reduce-only clipping exists.
- Funding is supported only as explicitly supplied close-boundary settlement
  on this profile; settle before close fills and recheck risk. No claim of
  arbitrary intrabar funding from aggregated bar rates. Expiry precedes fills
  on its declared open/close boundary. Context is emitted only after close.
  The price-arrival maintenance crossing is inclusive at close and precedes
  settlement there; a funding credit cannot revive an already-liquidated
  account. At a solvent close, funding still precedes order fills and has its
  own maintenance recheck. This tie clarification is frozen before controls.
  Increasing fills must satisfy post-slippage/post-fee equity versus IM at the
  current point, not IM valued at execution price; reducing exceptions remain.
- Existing gross-cross/netting and zero-equity liquidation convention remain;
  retain explicit phase/path/fraction provenance without inventing observed
  intrabar timestamps or liquidation fills. No exchange OMS or book model.

## Named Expected Controls And Capture

Reuse the original retained counterexamples as baseline; do not replay those
accounts merely to refresh evidence. New integrated-owner controls cover both
sides: solvent open100 ->998.48, solvent long80 ->618.632/short120 ->618.328;
under-MM long47.6/short151.9 and insolvent long40/short160 still liquidate.
Also cover parent suffix, order versus risk crossing/ties, stop-limit waiting,
IOC trigger, close funding/expiry, per-fill risk, future-close independence,
multi-symbol joint path and legacy-branch regression. Tests capture every
available owner attribute except the nonserializable sizing function before
financial assertions, including inputs, schedules, paths, orders, fills/events,
parent facts, margin/counters and terminal state. Record attempted/completed
account controls separately from pure tests, at most96 tiny owner instances.
Full capture is lossless pickle/gzip plus SHA-256, <=1MiB/account and32MiB total;
no truncation or field stripping on overflow. No optimizer/native/JIT/build.

## Resources, Recovery And Exit

Fresh90min/600 cumulative command seconds, <=120s/command, one worker/thread,
wall origin21:41:26UTC (amendments do not reset it),
RSS<=512MiB, retained<=64MiB/scratch<=64MiB, RAMavailable>=512MiB, disk>=5GiB
plus128MiB whole forecast. Disjoint source/test writers finish before sealing.
Collect then execute once; on failure keep output and register a narrow cold
successor before continuation. No financial retry without invalidation proof.
Architecture, legacy controls, complete-capture census, host-visible ownership,
parent/preimage hash custody and exact inactive scratch cleanup precede commit.
Only this lane's scratch is disposable; source/data/alphas/environments/offline
dependencies/all FAILs remain. No CI/release or whole-P0 completion claim.
