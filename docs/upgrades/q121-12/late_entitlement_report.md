# Q121-12 Historical Funding Continuation

**Status: PASS within the declared generic modeled local Q121-12 scope.**
The owner-approved W01 blocker is closed. Source, native artifact, actual
accounting/chronology, prior-family parity and terminal cleanup gates passed.
This does not activate a package version, venue profile, remote or release gate.

## Approved Scope And Implementation

The owner-approved [contract](late_entitlement_contract.md) closes W01 only.
`FinancialAccountV1::position_lots_before` projects integer lots from the
declared complete opening state and committed canonical operation history.
It does not run matching, callbacks, cash accounting or an alternate account.
No Python execution replay or per-bar Python/Rust boundary was introduced.

Timely entitlements retain their existing snapshot path. Historical default
boundaries exclude same-timestamp fills. Fill corrections already known before
sealing revise that original fill in the projection; later corrections cannot
reach a sealed entitlement or automatically change its settled cashflow.
`funding_correction` alone posts corrected-minus-old funding at its new frontier.
Existing explicitly causal/microstep timely snapshots remain a distinct declared
contract, not relabeled as the default before-fill historical boundary.

All retention levels already retain the canonical financial operations. The new
read-only query uses those records, including local terminal closes and variation
settlement. It validates completeness, knowledge frontier, account/instrument and
poison state. A terminal settlement with ambiguous same-boundary/backdated rights
fails closed; no expiry/funding subphase is invented. Unknown external missing
fills cannot be reconstructed: a complete opening state and input provenance
remain caller requirements.

The query is O(H log H) in committed history with temporary bounded indexes;
it is not a constant-time history cache and adds no permanent per-bar snapshot.
The timely funding fast path is unchanged. Large repeated delayed-entitlement
workloads are not claimed to have a universal speedup from tiny fixtures.

An additive native `FUNDING_ENTITLEMENT_HISTORY_SCHEMA_VERSION=1` capability
guards historical requests. Old wheels fail before execution, not via current
positions or zero funding. Funding remains an exogenous carry input; endogenous
package nodes cannot invent entitlement events. Public result metadata/summary
reports `historical_actual_lots_v1` for requests requiring the new path.

## Independent Expected Amounts

| Case | Expected |
|---|---|
| Short2 at boundary, flat before publication | Funding+.20 at rate.001 and reference100 |
| Opening short3, cover1 before boundary, cover2 exactly at boundary | Eligible short2, not flat |
| Original short2 revised to short3 before seal | Eligible short3; payment+.30 |
| Further fill revision to short4 after seal | Funding remains+.30, despite actual inventory change |
| Explicit funding correction from.001 to.002 | Additional+.30, total+.60 using sealed short3 |
| Positive/negative/zero rates and long/short | Correct signed cash; explicit zero is valid |
| Actual public spot/perp round trip, entitlement after both exits | Four fills; fees8.20;991.80before funding ->992.00after |

Future fill revisions/rates cannot change earlier prefix balances, positions or
entitlement traces. Identical payment/correction deliveries cannot post twice.
Score/compact/audit share cash and quantities; missing/poisoned/incomplete history
and unqualified late fill/settlement clocks reject rather than guess.

## Artifact And Gate Ownership

Rust `late-rust-certified-v2`:374engine unit tests plus16carry-lifecycle,
9carry-review and1history integration test, total400passed. The original partial
receipts and old wheel remain immutable. Native revision2 is rebuilt offline
from changed Rust source; reuse of candidate001 is no longer source-matched.
Package versions/API/ABI are not activated or published by this local candidate.

## Actual Final Qualification

| Gate | Actual Receipt |
|---|---|
| Rust |400passed across the four selected suites |
| Public tiny |66passed; no skips |
| Final selected Python regression |3252passed,0failed,0skipped; two known optional Nautilus baseline failures deselected, not PASS |
| Architecture |PASS without raising limits |
| Artifact |Fresh offline native revision2, exact extension used for Python/public evidence |
| Prior-family parity |15/15 exact NAV, balances, positions, carry and order-buffer matches against retained candidate001 packets |
| New evidence |16actual public packets,48matched retention cost cells |
| Cleanup |159host PIDs checked;1314protected files,0mismatches;569,831,424bytes recovered |

The current [qualification](late_entitlement_qualification.json) contains the
actual receipt paths, source/build pins, artifact hashes, prior-packet comparison
and cleanup result. [Latest receipt](latest_receipt.json) disambiguates this
closure from the preserved [historical partial receipt](local_qualification.json).
Current [coverage](acceptance_coverage_matrix-current.json),
[family results](economic_family_fixture_results-current.json) and
[retention measurements](performance-current.json) bind the new artifact.

New wheel SHA256:
`a52a0a9d55edcb0d6f87c32f4f71a0716134fcc6a20569f19fb99930bccbd024`.
New extension SHA256:
`d04644f8b1073aff878db186c56c03a8c8ffe7458d578729bedc7d9ad94fe926`.
The wheel carries local metadata0.4.3 and is not the published0.4.3 artifact;
it is not version activation for the approved future1.2.1/0.4.4 release pair.
Neither site-packages nor existing environments were changed.

Native build wrapper wall257.31s, observed peak tree RSS1,000,693,760bytes.
Final Python selected gate wall76.61s, observed peak tree RSS805,392,384bytes.
These are full command measurements, not kernel speedups or a WFO benchmark.
The prior failed/partial receipts, old exact wheel and original account packets
are preserved. No new financial failure appeared in this continuation.

Terminal cleanup removed only registered cargo/pytest/Numba/extracted-native
scratch after all owned execution ended. Available space increased from
15,024,787,456 to15,594,618,880bytes (about543.43MiB observed recovery), with
6,221,293free inodes. The named receipt
`.maturin/q121-12/attempt-001/cleanup-late-entitlement.json` does not overwrite
the original round's cleanup.json. Retained exact wheels/evidence remain; native
rerun requires fresh extraction before execution.

No known unresolved correctness blocker remains within this declared scope.
Ambiguous terminal-settlement rights, inverse order matching, observed venue
calibration, flow-adjusted returns/plots and installed/remote/release work are
not inferred from these tests. Q121-13 has not started.
