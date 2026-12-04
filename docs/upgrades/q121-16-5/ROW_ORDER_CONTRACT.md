# Limited Archive Row-Order Contract V1

## Authority And Scope

Owner approved this contract/pure-gate step after `3e81d98`. It is a source
qualification model, **not an executable native profile or endpoint change**.
The original [source report](ONE_DAY_SOURCE_REPORT.md), receipts and strict
replay blockers remain unchanged. No new download, archive decompression,
account, native import/pilot, build, optimizer, CI/push/release or phase16.6.

Detailed authority: guide [09.A-I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-09),
[37.4-37.5](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-handoff)
and companion [6](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md#6-orderbook-và-trades-dữ-liệu-tối-thiểu-cho-mô-phỏng-sâu).
Order/account/package obligations of guide08/10/11 are not replaced by this
small source-only gate.

## Frozen Semantics

| Subject | Contract | Forbidden Inference |
|---|---|---|
| Identity | `q121165.archive_row_order.v1`; one SHA256/member/instrument (ETH-USDT) per book gate; native price USDT/ETH and size ETH | Row ordinal is not exchange sequence or continuity |
| Representation | Snapshot replaces known levels; updates set absolute sizes; zero deletes; native decimal text and opaque field retained | No synthetic deltas, rounding, hidden depth or unverified live-channel semantics |
| Scope | `DECLARED_ARCHIVE_MODEL`, source sequence/receive/rules/framing remain unqualified | No venue-exact, observed-fill, passive queue or empirical calibration PASS |
| Clock | Native epoch milliseconds unchanged; modeled availability equals event time, explicitly named; historical receive stays null | Retrieval/HTTP Date/filename bucket are not receipt time; no epoch shifts |
| Ties | One complete same-timestamp book group is the indivisible source frontier; preserve row order inside it; no intermediate strategy view | No decision/fill between rows sharing a timestamp |
| Cross-stream | Equal timestamps form an unordered cross-stream information frontier; public trades are display-only, not liquidity mutations | No trade-before-book or book-before-trade venue-order claim, no double consumption |
| Decision/action | Decision sees only closed groups at/before its cutoff; a dependent action requires a strictly later event within the half-open window | No action on the group that generated it; closing witness is not actionable |
| Bootstrap | Require bound snapshot/prefix provenance and cutoff<=opening; retain source snapshot and tail row/time separately | Derived state is not a provider snapshot or account checkpoint |
| Missing opening | WAIT_FOR_SNAPSHOT; preserve original scoring interval and unavailable duration | No reset-flat account, backdating +3 ms snapshot to midnight or shortening denominator |
| Gaps | Local row gap or declared invalidation blocks conditional book until a fresh snapshot; record every invalidation/reset | No forward-fill through invalidity or claim snapshot heals missing history |
| Staleness | Caller must provide positive finite integer `max_age_ms` and `max_gap_ms`; age boundary inclusive | No inferred latency; a long interval alone does not prove a feed outage |
| Depth | Only known distinct levels can be returned; insufficient levels are `INSUFFICIENT_DEPTH_EVIDENCE` | No proof of zero liquidity outside the truncated book or infinite final-level fill |
| Snapshots | Identical snapshot replaces observed representation only; no replenishment signal emitted | No restoration of hypothetical consumed liquidity or queue priority |

No default freshness thresholds are activated for the acquired market. Tiny
synthetic tests use age100 ms/gap50 ms, declared before execution; those are
arithmetic witnesses, not fitted production parameters. A future pilot must
register its thresholds, historical rules versus modeled rules, source
eligibility, arrival phase, consumption overlay and remainder policy separately.

## Prefix And Mutation Rules

`DerivedBootstrap` binds archive SHA256, member, original snapshot row/time,
prefix tail row/time, cutoff, prefix digest and immutable level tuples. This
describes lineage; hash syntax alone does not certify truth. The outer harness
checks existing custody. No cross-member restart or missing intermediate prefix
is silently admitted. Invalid input/group validation is transactional; failure
does not partially update source state. Independent gates share no mutable book.

Within a closed source timestamp group, row cursors must be consecutive; replay
of an already closed timestamp is rejected. A source-timestamp regression,
wrong member/hash or malformed group is rejected. A local cursor gap is kept as
an invalid segment, not relabeled exchange loss. Snapshot reset only restores
conditional known-book usability from its own time, with earlier gaps retained.
Future rows/labels/metadata cannot change earlier source views. This step does
not certify full native no-leakage or account restoration.
Group overflow poisons the entire pending group: neither a later row nor a
closing marker may publish a truncated prefix. Explicit exclusive closure
watermarks persist across chunks. Display trades stop at the first future row;
later backdated rows cannot be pulled into an earlier source prefix.

## Expected Traces And Pure Gates

- Snapshot bid99x2/ask101x3; absolute update bid99x1.5 and ask101x0 gives only
  bid99x1.5. A later snapshot bid98x4/ask102x5 removes all previous levels.
- In `[0,180000)`, first snapshot at3 means opening unavailable3 ms. A view at0
  cannot read it. Decision at3 can first act on an event>3, never at3/end.
- Derived bootstrap snapshot80/tail95/cutoff100 is eligible at100; tail>100,
  mismatched member/hash, bad prefix bounds or skipped opening row are blocked.
- With max gap50, update at61 after snapshot10 invalidates; update62 cannot
  heal it; snapshot70 can start a new conditional segment. History remains.
- With age100, observation10 is usable110 but stale111; no extrapolated event,
  receive time or market activity is invented.
- Two rows at10 are applied as one group; no partial view. Later independent
  trade10 cannot alter book quantities; future trade11 is hidden at cutoff10.
- Missing level5, empty/crossed book, malformed exact decimals, duplicate
  numeric prices, bad cursors and mutable input shapes have explicit outcomes.

These checks cannot assert native fills, liquidity depletion, order budgets,
cancel races, passive eligibility or the guide100-task/30-fill requirements.
The grouping buffer carries an incomplete timestamp group across chunks. A
later source timestamp or declared complete boundary closes the group without
exposing that later row's prices. Availability at the original event timestamp
is still the declared batch/event-time model, not a measured receive-time fact.
If a decision uses both streams, `joint_frontier` requires both explicit stream
closure watermarks at/beyond the decision cutoff; partial cross-stream views
are rejected. The closure marker is a caller/source-processing assertion, not
proof of live receive time or otherwise missing exchange events.
Quantity evidence uses exact rational sums and reports unknown liquidity beyond
known levels; it does not check price limits, account eligibility or fillability.

## Execution And Cleanup Admission

One serial pure worker/thread; RSS<=512 MiB; commands/tests/readback/cleanup
<=600 seconds combined (each worker<=120 seconds); new scratch<=32 MiB and
new retained metadata<=4 MiB. Preserve the existing32 MiB source-evidence cap,
protected raw+scratch<=512 MiB and disk reserve>=5 GiB+512 MiB/RAM>=512 MiB.
This is a new bounded pure grant, not a reset of old acquisition/decompression
cost. Zero new archive decoding: reuse existing JSON facts/lineage only.

Disposable inventory:
`.maturin/q121-16-5/attempt-001/scratch/row-order-01` only. Retained lane:
`.maturin/q121-16-5/attempt-001/row-order-01`. Source, tests, this contract,
prior terminal pins and command plans are sealed before tests. Failures stop
the lane and remain immutable; executable/discovery inventories are rechecked
before test imports. Audit guards deny socket, process and ctypes entry points
used outside this grant; this is not an arbitrary-code security sandbox.
No automatic retry. Host PID/lock/hash checks
precede scratch cleanup. Existing raw/normalized facts are not disposable.

Exit: all registered pure assertions, source custody, import/network guards,
docs and cleanup PASS **within this contract only**. Strict source sequence,
native execution and empirical claims keep their old BLOCKED/NOT_RUN statuses.
