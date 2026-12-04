# P0 Public Chronological Python Route Admission

2026-11-18, baseline `af48aed`, wall origin22:10:15UTC. Continue the approved
[P0--P3 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
architecture/completion/cleanup contracts. Prior private-owner proof is not
public support. Parent custody is owner-01/publication/final-protected-delta.

## Contract And Scope Before Outcomes

- Make immutable, pickle-safe `ChronologicalOHLCV1` a shared core request,
  usable as existing `execution_contract` in public commands/strategy calls.
  It requires explicit opening nanoseconds and joint OHLC/OLHC path. Resolve
  to `event_lifecycle_v4_chronological`,code4,with its own versioned source
  bundle fingerprint. Keep the generated legacy registry/fingerprint, V2/V3
  meanings and all defaults unchanged; no old native capability is inherited.
- Run static commands directly on the existing owner, not a fake per-bar Python
  strategy or a second account. Callback execution uses that same owner. No
  arbitrary Python compilation claim. Explicit Rust/numeric/compiled-tape
  requests must reject before account mutation until those consumers exist.
  Auto may resolve to the declared Python route and must report that choice.
- Require exact finite positive OHLC source calendars; do not hide missing data
  through legacy forward-fill. Prepared data requires explicit verified opening
  arrays. Bare V4 without its path/clocks, mismatched clock/profile, off-boundary
  expiry or unsupported feed rejects. Do not infer intrabar observation clocks.
- Keep owner-01's opening/path/close-risk/expiry/funding tie rules. Move minimum
  notional validation to actual eligible fill price for V4; quantity step/minimum
  quantity remain deterministic preflight without reading a future close.
  Reduce-only residual exceptions remain. Record rejection reason, never clip
  price or silently adjust desired notional. V2/V3 preflight remains frozen.
- Preserve phase/path/fraction and trigger-without-fill provenance in full
  results. Use actual order events for terminal dispositions, including orders
  canceled by liquidation and outside-horizon intent. The chronological journal
  is authoritative for modeled event order; existing canonical-v1 accounting
  projection is labeled as projection, not an observed tick history. Audit
  policy must declare joint modeled path, actual close funding and zero-equity
  terminal allocation rather than claim simultaneous-worst chronology.
- Profiles score/minimal/standard/audit must keep accounting identical. Single
  pass is required for the new callback profile in this stage; no hidden replay
  or optimistic fallback to V3. Keep WFO/campaign continuity and compiled/Rust
  qualification OPEN until separately demonstrated, not removed from P0/P3.

## Controls And Proof

Tiny independent controls for both paths and sides on static/callback/facade:
solvent opening exit998.48, long gap618.632, short gap618.328; true opening
under-maintenance/negative equity still liquidate. Also future-close mutation
of minimum notional/admission, actual fill-phase minimum rejection, delayed
child/stop-limit trigger, funding/expiry, per-fill risk, immutable request/copy/
pickle, exact input rejection, unsupported backend before execution and
retention/metadata/ordered-journal parity. Reuse old24counterexamples and61owner
archives only by exact scoped dependency; do not rerun them for fresh receipts.
Save full results/errors before assertions and cold-check money/trace identities.
At most192new tiny public invocations,0optimizer/native/JIT/build/network/CI.
Per-result complete compressed capture<=1MiB,total<=64MiB; retain any overflow
as FAIL,never truncate or drop audit fields. Negative prelaunch cases count
separately and may not instantiate an account.

## Resources And Exit

Fresh3h/1200guarded commandseconds,<=120s/command,one worker/numeric thread,
RSS<=512MiB,RAMavailable>=512MiB,retained<=96MiB/scratch<=64MiB/publication8MiB,
diskreserve>=5GiB+168MiB whole forecast. Disjoint source/test writers finish
before seal/collect/once-only execution. On a failure retain packets/ledger,
diagnose cold and register a narrow successor before continuing; no blind
financial retry. Host owner checks, all prior protected hashes/preimages,
inactive scratch cleanup, readable report/current status and local commit are
required. No cache/data/alpha/environment/evidence deletion. No full-P0, whole
phase, performance, installed-consumer or release claim from this source lane.
