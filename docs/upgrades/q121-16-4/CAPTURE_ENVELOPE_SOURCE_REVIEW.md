# Continuous Campaign Capture Envelope

Status: SOURCE_REVIEW_ONLY / PROPOSED_LIMITS_NOT_ADMITTED.
This is not a native run, exact realized event count, financial PASS or launch
grant. Read the [V2 qualification](OBSERVATION_BUDGET_V2_REPORT.md),
[historical lower bound](COMBINED_ORACLE_AND_CAPTURE_REVIEW.md) and
[long-campaign proposal](LONG_CAMPAIGN_PROPOSAL.md).

## Source Contract

Review uses current Rust sources at implementation `c8ed92c` / qualification
`72435f8`. The exact native artifact is the source-bound observation-V2 wheel
with SHA-256 `0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c`.
No new build/import, financial execution, HTTP or optimizer is performed.

1. `session/causal_clock.rs:416` rejects admission when the new batch exceeds
   `max_events - entries.len()`. Generated admission uses the same header check
   before the optimized append path. `pop_next` marks entries dispatched and
   does not remove them. Therefore successful dispatch count is at most the
   configured cumulative event ceiling **M**, not a reusable pending-queue cap.
2. `account/carry/observations.rs` captures opening once, each requested grid
   once using its monotone cursor, closing once, and one post-dispatch row per
   event when `capture_events=True`. An external Capital operation may add a
   pre-flow row. If **C** bounds those pre-flow rows, snapshot count satisfies
   **S <= M + C + G + 2**, where G counts all explicit grid rows, including a
   grid coincident with opening/closing. Coincident rows are not deduplicated.
3. No financial owner reset, checkpoint replay, second finish, history merge or
   manually injected observation is allowed inside this continuous candidate.
   A new independent account starts a new bound, not an extension of this one.
4. The proposed three recipes have no external Capital operations. Opening
   cash is opening state; borrow/repay are liabilities, not deposits/withdrawals.
   The constructor must verify this restriction before execution. Thus **C=0**.
5. The declared account has two currencies, one linear position binding, no
   extra transfer/receipt/option instrument or account. Balance rows <=2,
   position rows <=1, account rows=1, FX slots=2, mark slots=1: at most **7
   conceptual cells per snapshot**. Unused price slots still count.

Source references are relative to `rust/crates/quantbt-engine/src/` unless
otherwise stated. At ingress, `rust/native_event/src/order_request/limits.rs`
uses the minimum of the carry/order event ceilings; both components must
explicitly carry the proposed ceiling, rather than relying on a larger field
which is silently reduced by the other component.

## Proposed Long Envelope

| Input / derived quantity | Value |
|---|---:|
| Carry and order cumulative event ceiling M | 180,000 each |
| External pre-flow upper bound C | 0 |
| UTC daily grid rows G, 2022-01-02..2024-01-01 inclusive | 730 |
| Snapshot upper bound, if the clock completes | 180,732 |
| Conceptual-cell upper bound | 1,265,124 |
| V2 snapshot / cell ceilings | 200,000 / 2,000,000 |

The historical conditional lower bound 100,913 remains unchanged. It counts
different information: required known inputs/feedback under its assumptions.
The new envelope bounds the output of a run which fits its complete clock; it
does **not** prove that all generated work will fit M=180,000. If event capacity,
microsteps, account/risk/price validity or output capacity fails, preserve the
failure and actual committed facts; do not truncate, split the account, drop
observations, retry automatically, or increase a cap without approval.

## Small Traded-Loan Controls

The separately approved controls keep the original Jan 3..10 source week and
use a 4,096 cumulative event ceiling in both carry/order components. Their
daily-plus-terminal grid has 8 rows; no external Capital flow is permitted.
Conditional bounds are therefore 4,106 snapshots and 28,742 cells, inside an
explicit V2 request of 5,000 snapshots / 40,000 cells. This is a prospective
resource envelope, not another execution of the old 18-session pilot.

## Retention Is A Separate Gate

Conceptual cells are not serialized bytes. The packet also retains canonical
clock identities, offsets, source prices, wallet/position values, order/package
facts and independent oracle lineage. The V2 stress proof does not certify a
compression ratio, the long campaign's total disk footprint, or venue realism.
The old 41-MiB nine-packet projection must not be treated as a worst-case bound;
the post-V2 checkpoint already retained about 26.28 MiB, not the earlier 13 MiB;
after short-control cleanup this is about 28.61 MiB, with final receipts checked
separately.

An independent read-only SoA inventory yields a numeric-history upper bound
of **424*S + 32 bytes**, under the declared row cardinalities:

| Maximum numeric component per snapshot | Bytes |
|---|---:|
| Four clocks, three identities, kind, NAV, valid flag, flow count | 74 |
| Four offset arrays, excluding their initial sentinels | 32 |
| Two wallet rows: each two uint32 keys and seven int64 counts | 128 |
| One account row: uint32 ID, float64 NAV, bool validity | 13 |
| One position row: two uint32 keys, int64 lots, two float64 values, bool | 33 |
| Three price rows: each two uint32 keys, three int64 clocks, uint64 revision, float64 value | 144 |

Four offset sentinels add 32 bytes once per history. Types and row validation
are in `src/quantbt/backends/financial_observations.py:19,181`; native
initialization/population/getters are in
`rust/native_event/src/financial_observations.rs:94,114,184`.
For S=180,732 this is **76,630,400 bytes / 73.080 MiB for one history alone**.
For the short 4,106-row control envelope it is 1,740,976 bytes per history.
Neither number includes issue/header strings, JSON/ZIP metadata, native/order/
package arrays, canonical requests, Python/Rust objects or allocation copies.
It is not peak RSS and not a guaranteed compressed file size.

Even the earlier requested 96-MiB long cap had only about 69.72 MiB left at the
post-V2 checkpoint, less than one worst-case raw history; the later retained
footprint leaves still less. The queued nine-packet total
therefore cannot be certified by a raw upper bound under that cap. Measure
compressed active controls, separate every buffer group, verify equality before
deduplicating, and present the resulting forecast/guard explicitly; do not
claim a compression guarantee or silently increase retention.

Before any long launch, freeze a complete column/byte inventory, require exact
comparison before deduplicating equal data, and measure the active traded-loan
control's packet. A 96-MiB long-retention ceiling remains a requested policy,
not current authority or a guarantee that complete evidence fits. Missing byte
support blocks launch; it is not permission to drop requested output.

## Prospective Clock Approval

The approved `pilot_admission.json` and source-readback protocol specify the
Jan 3 decision at midnight +1 ns. `PILOT_ADMISSION.md` also says bar decision
availability is no earlier than close +1 ms. Those statements need explicit
reconciliation before a new signal-bearing campaign. No earlier run, hash or
receipt is changed or retrospectively called a different clock profile.

Owner approved on 9 November 2026: for the **new long signal policy**, use weekly decision at
00:00 +1 ms, still execute at 01:00. Require the completed close's declared
signal-availability <= that cutoff and retain exact funding `calc_time` <=
cutoff. Separate signal knowledge from the already declared native valuation
event clocks; never round funding or backdate an action. This is a proposed
clock clarification, not a long-campaign launch grant or completed policy implementation.
The forced-entry conformance controls do not consume a basis/funding signal and
cannot settle this signal-policy question by themselves.

## Verification Disposition

The earlier proposed standalone standard-library metadata command was not
launched as a separate lane. Arithmetic, source and artifact checks instead
complete within the approved four-control grant's bounded cold metadata job,
which also imports NumPy to inspect original stored packets; it performs no
new native execution/build/HTTP/model fit. Its receipt records 0.932484 seconds,
781 production/295 Rust hashes, both exact wheels, all 16 old pilot intents and
the capture arithmetic above. This is not an extra financial grant.

The [control report](TRADED_FINANCING_CONTROL_REPORT.md) separates active native
measurements from this source envelope and records required cleanup. Restoring
the exact V2 import for approved controls does not retrospectively alter the
earlier cleanup receipt; terminal cleanup must again remove only its registered
inactive roots after host PID/FD/maps/cwd and protected-hash checks.
