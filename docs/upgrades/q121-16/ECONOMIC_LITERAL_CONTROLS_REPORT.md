# Literal Economic Controls And Requirement Decisions

24 November 2026 UTC. Existing
[Q121-16.8](../../../upgrade/implement.md#q121-16-8), under the standing
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[twelve-control admission](ECONOMIC_LITERAL_CONTROLS_ADMISSION.md) and
[one-waterfall supplement](ECONOMIC_WATERFALL_SUPPLEMENT_ADMISSION.md), followed
by the [equal-locked successor](ECONOMIC_EQUAL_LOCKED_SUCCESSOR_ADMISSION.md).
[Machine result](economic_literal_controls_result.json).

## Result And Scope

**Fourteen new native Rust test functions PASS.** They resolve the inspected
literal setup/expected-result remainders of nine E121 requirements under the
registered synthetic profiles. Full actual states, NAV results, assertions,
execution receipts and current source dependencies are linked in the result.
No accounting discrepancy was reproduced in this batch; no production patch
was needed. These are economic accounting controls, not profitable-alpha,
latency or venue-fidelity evidence.

The original review and its verdicts remain immutable. The additive decisions
retain all36 original fields:18 setup/expected-result fields have behavioral
witnesses;18 title/phase fields remain context or provenance, not18 more runs.
The scoped decisions do not certify every product/profile of each requirement,
every endpoint, all310records, or final release readiness.

## Actual Numerical Checks

All quantities below are economic units; ledger counts use explicit0.001
currency quanta. Fixed FX/marks and expected arithmetic were declared before
execution. Native state/NAV is captured before assertions, not reconstructed
from a desired terminal number afterward.

| Requirement | Actual control and result | Important boundary |
| --- | --- | --- |
| E121-04 | Borrow40 BASE with NAV100: available40/principal40, NAV100; finite capacity100 becomes60. Duplicate is a no-op; extra61 is rejected without mutation. | Explicit constant FX and finite credit owner, not observed borrowing capacity. |
| E121-05 | Two independent branches borrow100, then accrue5: NAV1000 becomes995. Capitalization gives principal105/cash1100; payment gives principal100/cash1095. NAV stays995; duplicate/source-conflict checks preserve state. | Declared capitalization/payment policies, not every rate law. |
| E121-06 | First case pays3 interest, retains locked10/principal100/interest2/NAV108. Principal supplement retains locked2/principal94/interest0/NAV108. Exact equal-quantity successor opens available8/locked8, pays interest2 then principal6, leaves available0/locked8/principal94/interest0/NAV114. | Interest-first partial policy; exact equal-quantity setup, posting order and unresolved debt checked. Locked assets are not spent. |
| E121-07 | Buy2 at100: quote fee1 gives cash799/BASE2/NAV999; base fee0.002 gives cash800/BASE1.998/NAV999.8. Fee0.5 third-token at FX2 gives cash800/BASE2/token0.5/NAV1001 from opening1002, with no extra quote fee. | Actual financial SpotFill operations, not queue/matching or venue fee-tier calibration. |
| E121-08 | Wallet1000, long1/basis100, mark110: NAV1010. Variation pays10 and resets settlement basis110 while quantity1/campaign stays open and trade basis100. Mark105 then final close gives cash/NAV1005 before fees. | Synthetic LinearFuture lifecycle/fixing clocks, not observed through-expiry or three quarterly cycles. |
| E121-10 | Derivative settlement creates receivable10 with cash1000/NAV1010. A request spending1001 cash is rejected, state unchanged. Payment gives cash1010/claim0 without NAV gain; repeated payment is rejected. | Actual derivative claim, not a reward substituted for settlement. Synthetic profile only. |
| E121-15 | Rebase quantity10 to11 at50 and separate share quantity10 with ratio1 to1.1 both give NAV500 to550. Shares quantity stays10; no extra cash, claim or flow is credited. | Two independent owners and explicit underlying FX, not an empirical receipt instrument. |
| E121-16 | Holder A has BASE10 at5; recipient B cash50. Reward claim5 gives aggregate NAV105; payment leaves B cash55/claim0/account NAV55, A account NAV50 unchanged, aggregate NAV105. Holder/recipient/source lineage is checked; repeat payment is rejected. | Declared cross-account reward recipient, not an observed issuer/reward pack. |
| E121-18 | A100/B0 transfers30 with fee0.25. In transit: A cash69.75 plus claim30, B0, aggregate99.75. B cannot spend30 early. Settlement gives A69.75/B30/claim0/NAV99.75; duplicate is a no-op. | Full transfer with explicit fee, not all partial/refund/latency profiles. |

The extra E121-06 control was admitted separately because the first case only
exercised the interest stage. It ran once; the original twelve successful
controls were not repeated. Final mapping review then identified that neither
repayment fixture had equal spendable/locked amounts, as required by the
original setup. One separately admitted equal-quantity control closes that
specific gap; all prior13 controls remain untouched. Three exact exercised
binaries are retained with lossless compression and full uncompressed SHA-256
readback.

## Dependency And Work Accounting

The controls compile current public Rust engine/domain APIs offline. Every
compiled engine/domain/Cargo input is checked against the selected native
source pins. The exact asserted owners are `FinancialAccountV1` apply/preview,
liquidity and valuation, plus `CarrySessionV1` repayment, product, income and
claim processing. This joins the current executed branches; matching source
hashes alone are not the behavioral proof.

These are **direct Rust controls**, not new FFI or installed endpoint calls.
Core1.2.1/native0.4.4 wheels and SDK/Rust production remain unchanged. Existing
installed/public proofs keep their own scopes and final applicability review.
No wheel rebuild, install, Python financial account, optimizer proposal,
model fit, download, benchmark, CI or release was performed here.

The14 test functions contain15 top-level engine owners by source inspection
(the rebase/share test has two). That is not an instrumented generic native
work census. Some tests deliberately exercise rejected requests and an expected
terminal carry error after repeated payment; test PASS does not mean every
owner ended with a financial `SUCCESS` status. Complete command receipts keep
compilation/listing/control costs separately from owner/test counts.

Independent review accepted the original eight complete literal scopes and
identified that the first repayment case never reached principal; the separately
admitted successful supplement above resolves that exact gap. It also identified
missing RSS samples for short children. A zero polling value means **not
captured**, not measured zero memory. Those receipts remain unchanged; this
batch does not certify their true peak RSS or claim a performance PASS. No
financial replay is used to replace missing instrumentation. Final mapping
review also corrected a report ambiguity: B's NAV55 is distinct from aggregate
NAV105. Original review findings/drafts are retained unchanged; main's exact
successor evidence and wording correction are additive adjudications, not a
relabeling of the review's original CHANGES_REQUESTED verdict.

Before the original seal, a controller syntax error stopped three invocations
at parse time. No function, compilation or account dispatched. Its preimage,
failure reconciliation and costs remain; the corrected controller was sealed
before compilation. No financial retry or favorable-result selection occurred.

## Custody And Remaining Work

The machine result names the required terminal `closure/final-validation.json`.
Only that actual receipt certifies host ownership checks, two complete protected
reads and removal of this lane's isolated Cargo scratch. Exact binaries,
sources, full logs, original FAILs, artifacts, data, alphas, environments and
offline dependencies are preserved. Current documents have genuine retained
pre-edit bytes linked to the last certified linear custody image.

Other original requirement decisions, classified data-to-output/current-
artifact/installed/pilot joins, the complete historical command ledger and
five-manifest/local handoff reconciliation remain open. The89 literal-role/
seven owner-boundary96WP tally is unchanged and does not become310/734PASS.
R05 stays INCONCLUSIVE with the accepted conditional local exception;16.6 is
not reopened. Accepted fidelity/activity/data/lifecycle limits remain. There
is no CI, push, release, publication or default-promotion authority here.
