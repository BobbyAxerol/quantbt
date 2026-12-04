# Compiled Chronological Intrabar Qualification

19 November 2026 UTC. Baseline `fdb6662`; approved P0/P3 continuation within
Q121-16.7, not another research phase or a performance-superiority study.
[Admission](INTRABAR_NUMBA_CHRONOLOGY_ADMISSION.md) /
[machine evidence](intrabar_numba_chronology_result.json) /
[plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## Implemented And Verified

The existing scalar and session Numba kernels now accept the explicit
`intrabar_bracket_chronological_v1` contract. They retain their account/fill
ownership; a shared compiled helper resolves boundary geometry only. There is
no Python financial fallback, new endpoint or replacement ledger. Both owners
have actual nopython signatures, without object mode or fast-math.

Opening insolvency/maintenance still precedes ordinary exits. Solvent opening
orders can exit before later wicks. Actual entry slippage is marked back to the
opening reference before path risk. Maintenance/SL/TP use first passage along
the declared OHLC/OLHC path, risk first at ties. Opening funding and closing
settlement retain their declared phases and risk rechecks; a credit cannot
rescue already insolvent arrival. Trailing affects later bars only. Legacy
policy/default numerical behavior remains separate and regression-tested.

The old public preparation method was executed without accounts from its saved
source: distinct OHLC/OLHC contracts produced the same prepared signature.
Financial-profile V2 now includes the full contract, account, sizing, clock,
session, market and active funding-config identity. Config or runner-owned
contract/policy drift rejects before execution. Inspection and result metadata
are fresh projections from immutable bytes, not authoritative mutable aliases.
Old unbound runners require fresh preparation. Python prepared signatures are
intentionally versioned; native request identities are not redefined.

## Financial Evidence

Twelve saved native financial outputs were compared with new Numba executions,
not rerun. Audit paths, inventory, average entry, protection, fees, funding,
flags, actual fills and dispositions match where that profile retains them.
Score retention only supports its retained summary, not missing paths or fills;
different inactive endpoint defaults do not imply equal full fingerprints.

Thirteen new public Rust accounts were matched with Numba and reference; three
additional sizing and four decimal-TP controls use the existing low-level Rust
kernel interface. All twenty native outputs are complete and cold-audited, with no native retry
or build. The exact existing 0.4.4 wheel `9cea3280...` was freshly staged and
verified against source, RECORD, capabilities and loaded module origin.

| New Control | Literal Final Equity | Specific Evidence |
| --- | ---: | --- |
| Session reversal, multiplier 2, fees and funding | 1,179.616 | Gross +180; fees 0.984; funding net credit 0.6 |
| Trailing updated after close | 1,015 | New stop 105 applies only to the next bar |
| TP gap improvement / adverse SL gap | 1,045 / 970 | Actual opening execution, not trigger-only prices |
| Protective reentry suppression | 985 | Signal-bar reentry remains blocked |
| Session force/reset / window/stale signal | 1,000 / 1,000 | Actual exits, reset and suppression flags |
| Flat-only session | 1,030 | Opposite signal does not silently reverse |
| Both SL and TP, OHLC / OLHC | 1,015 / 985 | Declared path determines which event occurs first |
| Terminal close | 1,030 | Explicit final liquidation of inventory, not an implicit default |
| Future suffix 90 / 130 | 970 / 1,090 | Identical earlier equity, positions, costs and flags |
| Equity allocation 50%, multiplier 10 | 1,050 | 0.5 contracts, not 5 contracts |
| Risk 10%, stop 90, multiplier 10 | 1,100 | 1 contract from the declared stop distance |
| Quantity 3, multiplier 2, slippage 1%, fee 0.0004 | 1,046.89624 | Entry 101, exit 108.9, costs 0.50376 |
| Long TP on decimal tick, scalar/session/gap | 10,001.6 | Stored target 2,201.6 is not rounded twice |
| Short TP on decimal tick | 10,003.3 | Buy limit remains the stored 2,201.7 |

Three further actual public prepared Numba accounts reuse one runner across
audit/standard/minimal. All match the saved funded-reversal native account;
mutating inspection/previous-result metadata does not affect the next binding
or account. Retention does not change accounting. No new native replay is used.
Numba lacks the admitted executed-outcome facts required for net closed-outcome
reporting, so that report remains unavailable rather than inferred from bars.

## Tests And Work

The initial selected suite qualified 730 distinct nodes: 176 exact unchanged
PASS reused and 554 fresh PASS. Subsequent prepared-source changes requalified
20 affected nodes, including seven new negative tests; three new permanent
sizing nodes then passed. Four decimal-TP and one legacy-compatibility nodes
bring this to **745 distinct qualified nodes**, not a sum of reruns. This is a
dependency-scoped composite certificate, not 745 fresh executions on the final
source: the final changed TP branch has fresh scalar/session/short/gap witnesses,
and the cold reuse inventory verifies older current outcomes have no affected
fractional-tick TP branch. Source dependencies and JUnit are indexed.
One historical speed test is deliberately excluded from instrumented correctness
qualification; no performance PASS is inferred.

Cumulative instrumentation records 86 Numba API attempts, 131 completed compiled
kernel passes, 54 reference API attempts and 3 legacy FillReplay calls. These
are not all financial executions: expected preflight refusals and two failed
no-touch captures are retained. Completed accounts are 67 Numba and 46 reference,
including the incorrect-weight fixture and pre-fix TP diagnostics. The named clinical
panels and unit regressions remain separately identifiable. Six deliberate
whole-output/fill mutations are rejected by the cold oracle.

Seven failed supervisor attempts remain intact: import resource reserve,
two sentinel-capture faults, an overbroad dispatcher requirement, source-pin
key mapping, funding-mask dimension and the accidental sizing weight. The last
correctly produced 1.5 contracts under weight 3; its successor uses the intended
weight 1, not a changed sizing formula or gate. Successful accounts were reused
from saved packets; failures were not rewritten as PASS.
Two publication attempts also stopped before cleanup on a source-pin lookup:
the publisher first assumed a relative key, then confused Rust-only pins with
the full source registration. Both receipts are retained. The successor reads
the exact original registration authenticated by each command entry SHA-256,
then resolves producer paths/hashes. No financial execution or deletion occurred.

Independent review also exposed a financial rounding defect after the initial
panel. Actual pre-fix scalar/session/reference all filled the stored 2,201.6
target at 2,201.5. The chronological owners now consume that stored target
directly and quantize/clamp only genuine opening improvement, matching Rust.
Four new native counterparts and five permanent tests (including unchanged
legacy behavior) qualify this correction. The old three counterexample accounts
are retained as pre-fix, never reused as current financial certification.

## Limits And Handoff

This qualifies bounded modeled OHLC single-TP execution and prepared provenance,
not tick/queue/exchange liquidation or venue-native Binance/OKX protection.
Multi-TP still requires the explicitly supported Rust route; Numba refuses it
before account/execution input access. Generic chronological V4 is a different
contract. Existing whole-P0/P1/P2/P3, generic compiled routes, Mode4/5/holdout
policy continuity, full WFO, remaining performance/soak and final installed
artifact qualification remain required under the plan.

Active Series funding-config verification is O(N); no claim of a free prepared
hash or measured speedup is made. Its matched performance impact belongs to
the existing 16.7 gates. No optimizer/private-alpha study, CI, push or release
was run. Host ownership, two protected hash passes, exact inactive-scratch
cleanup, retained resource/failure ledger and source/artifact references are
recorded in the machine index. Next native use requires fresh staging.
