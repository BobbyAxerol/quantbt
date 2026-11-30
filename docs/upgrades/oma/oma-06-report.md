# OMA-06 conditional lifecycle and feedback

**Status** APPROVED / IN_PROGRESS on OMA `14b2209`, using the frozen Q121 `/112` ABI and native artifact. The OMA-02/03/04 scoped exits and the renewed foundation qualify the selected synthetic order lifecycle. Q121-03 supplies qualified causal transport on the existing route. Q121-08 supplies static, callback and native order contracts. Q121-10 supplies scoped bracket and algorithm receipts. OMA owns mapping and literal oracles. Q121 owns admission, posting, scheduler and feedback. RI owns downstream evidence at the matching identity and cutoff. [Phase approval and guide](../../../upgrade/QUANTBT_OMA_06_08_GOAL_APPROVAL_V1_2_VI.md#goi-oma-06) · [Unified plan](../../../upgrade/implement.md#oma-06) · [Exact foundation](oma-06-08-baseline-112.json)

| Guide and WP | Public route and source | Owner, clock and capability | Evidence and exit test | Gap at entry |
| --- | --- | --- | --- | --- |
| W1, TRG-01/02/03 | Financial event orders and `VenueAttachedBindingV1`, `ExecutionAlgorithmBundle`, `order_close_all.py` | OMA scope mapping; Q121 registration/acceptance, independent actor horizons | Held cash, declared registry and task identity before trigger, GTC control and fail-closed unsupported channel | Standalone, hedge-open and Binance Conditional service each need exact scoped authority. A protective bracket and an account close-all mandate have distinct scopes. |
| W2, TRG-05/08 and CLK-02 | Event orders with `ExecutionAlgorithmObservation` and `algorithms.rs::feed_algorithm_observation` | Q121 native uses availability, client uses receive; OMA binds mark/index/last and freshness | Price-source mutations, selected-vs-wrong source, stale/missing behavior, trailing and expiry | Exact data-role and age provenance on the public order request needs a bounded binding. |
| W3, TRG-04/06 and EX1-07 | Native generated child through `order_command_arrival`, matcher and order reports | Q121 owns eligibility and financing; OMA owns requested/accepted/actual oracle | Compatible price before arrival, incompatible price at arrival, eligible later fill, two actor clocks and posting | Native venue-specific normalization and same-action resize require their own exact authority. |
| W4, TRG-07 | Feedback/static order routes and `NativeFinancialStreamSessionV2` | Q121 admission generation, pending cancel and report ownership | Stable IDs, exact retry and refusal, late ACK and shared task remainder; retained failed attempts | Retry/split rules, cancel release and proof for remaining/unknown children stay scoped to named owners. |
| W5, TRG-08 | Financial stream, actual clock and retained order trace | Q121 checkpoints/FFI; OMA provenance; RI read cutoff | One-shot and timed resume, type/ABI refusal and fill, fee, reserve, report parity | Checkpoint eligibility follows the exact algorithm and frontier. |
| W6, CLK-02…07 and EX1-03/07 | Explicit minute inputs and native event/callback/eligible path | Q121 owns executable path and actual feedback; OMA owns roles and declared BAR1M boundary | No pre-arrival or pre-publication use, stale/gap/late inputs, plus future-data mutation across eligible minute boundaries | Minute tape and client publication capability require their own exact proof. |
| W7, COR-12 and SDK-04 | Order callback context, native feedback owner and original audit packet | Q121 owns economic/knowledge order; OMA supplies separate sequential and sealed-batch literals | On entry +10, exits −4 and −6, sequential snapshots 10/6/0 versus one sealed snapshot 0, with pending feedback/checkpoint invariants | No sealed-batch receipt at the entry gate. Identify compatible implementation and predecessor behavior before declaring support. |

Initial OMA-06 cases use synthetic spot holdings with one native owner and no borrow, live data or external I/O. The first source lane pins position, task and contract identity, arrival/receive lags and cash counts on the attached-protection tape. It uses one worker, 2 GiB RSS, at most 256 MiB extra scratch and at least 5 GiB free reserve inside the approved five-hour phase. Keep failed logs and exact inputs. Inventory source probe, native site, temporary results and test caches before execution, then record cleanup hashes and observed bytes/inodes.

## Conditional input binding and native clock evidence

The existing static financial `simulate` route accepts an opt-in
`ConditionalTriggerBindingV1` for the exact native bracket and trailing task
bundle. The binding pins symbol, price role, source ID and maximum observation
age before native execution. It checks age at exchange availability for native
tasks and at receive time for client-locus tasks. Unbound sources, stale
values and substituted tapes fail with typed errors. The cold metadata records
caller-declared provenance. The same task bundle is passed to the original
native owner and the unbound compatibility run retains identical fills.

An observation with economic/available/receive clocks 4/5/10 reaches the
native algorithm at 5. Its child is accepted at 5, fills at 8 and is received at
11. An equivalent client-locus task requests at 10, arrives and is accepted at
12, fills at 13 and is received at 16. The two direct/native child clocks
follow the existing scheduler's native submission law and explicit client
latency of two. Eligible fills keep limit 94 and close five actual spot lots,
with ending quote 19,970. A better, expired opportunity before eligibility or
an incompatible 90 bid does not execute the accepted limit. Last/index-only
inputs leave the selected mark unavailable and the five lots still held.

Attempt 1 retained one failed fixture expectation, which applied external
client submit latency to a native generated command. The existing
`algorithms.rs::algorithm_wake` dispatch declares native-local submission, and
the corrected oracle proved each separate clock from the resulting native
reports. The expanded source roster passed 273 cases and cleanup checked
169 host processes and 38 protected files with +28,532,736 available bytes.
The remaining phase gates include standalone/registered conditional scope,
retry and restore, minute publication and paired feedback. [Source and cleanup receipt](oma-06-trigger-clocks-source.json)

## Trailing continuation and sequential callback

A cold checkpoint retains a native trailing high-water mark of 110 with
distance 5 after the original five-lot entry. The appended observation at 105
triggers the selected sell, filling at clock 8 and price 104. The native work
counters prove one inherited fill and one suffix fill, and the resumed fills
match the one-shot ledger with quote 20,020 and base 0. The initial fixture
claimed an ordinary request where this ingress requires an audited request
and an explicit carry budget. The corrected lane reused the established
financial audit and stream contracts.

The existing public strategy callback receives the position snapshots 10, 6
and 0 on the three fill receipts at clocks 8, 13 and 18. Mutating only the
final liquidity observation preserves both earlier snapshots and leaves six
actual lots in the modified run. This is the sequential arm of COR-12.
The paired sealed-batch publication and its pending feedback checkpoint
remain open. Source, including all previous conditional controls, passed
275 tests. Cleanup verified 44 files after checking 177 host processes and
observed +28,532,736 available bytes. [Exact source receipt](oma-06-continuation-source.json)

The interim candidate `f0a2249` passed the same 275 exact tests on the source,
direct core wheel and sdist-built core wheel with the frozen native `/112`.
Each installed role verified 342 module origins, including the conditional
binding. The seven measured commands took 107.66 seconds with peak RSS
238,936,064 bytes. Cleanup checked 171 host processes and 77 hashes and
observed +179,666,944 free bytes. This qualifies the current trigger and
continuation slice while OMA-06 remains open. Q121's concurrent `/120` change
owns detached funding and transfer receipt authority. RI's `68854bd` owns
custody. Neither touched the files for this slice. [Installed receipt](oma-06-trigger-installed.json)

## Client privacy at modeled minute close

The existing `bar_conditional` liquidity producer publishes the declared
minute-close reference. The independent timer at close plus two nanoseconds
submits the same five-lot sell with either first-minute modeled volume 100
or 0. The two callbacks have identical knowledge prefixes before fill
publication, including position/cash observations, delivered order reports
and known liquidity. Synchronous submit returns no business outcome and
leaves the same client-known balance. Native accepts the sell when the
hidden first fill supplied base and rejects it in the zero-volume arm.
Both dispositions arrive at close plus 22 nanoseconds. The funded sell
fills only at the next minute close with five eligible lots. This qualifies
the declared close-capacity boundary. Intraminute paths and grouped
publication have their own evidence gates.

The source lane passed 371 nodes across the new privacy oracle, native depth
and request contracts and OMA-06 trigger/continuation tests. Cleanup checked
171 host processes and 50 protected files with +28,532,736 available bytes.
[Source and cleanup receipt](oma-06-minute-feedback-source.json)

## Client registration and exact conditional limit

The optional client registration uses the existing strategy callback,
`InformationViewV1`, and `OrderExecutionCommand`. It stores dormant intent
and one-shot trigger state. The existing native owner remains responsible for
all accepted orders, liquidity and financial effects. Trigger information has
an explicit last/mark/index role and positive native integer ticks. Touch and
cross are distinct controls, with a bounded active window and freshness from
the bound information selection. A stale gap clears the comparison needed by
cross. An emitted command keeps the same identity across later callbacks.

Fifteen dormant conditions leave quote available 40,000 and hold 0, with
zero native commands. Fifteen ordinary GTC orders on the corresponding
synthetic account leave 10,000 available and 30,000 held, with 15 accepts.
The literal mark 2000 is available at 5 and received at 10. The cross requests
one buy limit 2000 at 10, accepts at 12, and receives ACK at 15. The pre-arrival
2000 opportunities and the 2005 ask at arrival produce zero fills. A fresh
2000 ask at 14 fills exactly one unit. The touch arm can activate on its
first eligible sample. Initial-cross and expired controls preserve
their separate rules. This is a synthetic client policy. Exact venue
standalone and conditional-service equivalence still requires its qualified
account, channel and producer.

The source roster passed 270 nodes including the new client conditions,
historical information vintages and native callback ingress. Cleanup verified
57 files after checking 179 host processes and observed +28,532,736 free bytes.
[Client scope source receipt](oma-06-client-conditional-source.json)

## Client conditional checkpoint and in-flight child

The existing stream checkpoint carries a versioned caller payload. It binds
the exact conditional plan, previous eligible ticks and emitted order IDs.
The cold restore rejected a changed activation policy and reproduced the
original bytes for the exact plan. The checkpoint at 11 contained child 10,
requested at 10 with native arrival still pending. Appending the eligible
opportunity produced a single one-lot fill at 2000 and clock 14. Native suffix
work recorded one original fill and zero new callback submissions. This
supports one-shot continuation of the registered intent through the same
stream owner. Sealed multi-fill publication is a separate open gate.

The source roster passed 271 tests on `/112`. Cleanup rechecked 61 files and
173 host processes and observed +28,532,736 available bytes. The cleanup guard
verified the exact preimage of the plan and the later documentation-only
commit for OMA-09–11 before release of the lane scratch. The OMA-06–08 section
and every source/test pin still matched the admission. [Source and cleanup receipt](oma-06-client-checkpoint-source.json)

## Same-clock sequential and sealed delivery

This optional contract uses the existing native financial strategy endpoint
and stream. `SEQUENTIAL_FEEDBACK` gives a callback immediately after each
eligible order or account receipt is applied. `SEALED_BATCH_FEEDBACK` gives
one view after clock-ready work at that receive timestamp is drained. A
command submitted from either callback uses the existing arrival and
matching scheduler. Commands and later receipts keep their own clocks.
The default keeps the original delivery schedule. The native factory reports
its supported policies before an opt-in owner is constructed, and the stream
checkpoint binds the selected policy in the driver identity.

The exact `/112` control committed position changes +10, −4 and −6 at 5,
10 and 15. Its three callbacks at receive clock 18 all saw the final received
view, and only the first exposed new report IDs. The candidate preserved those
physical postings under both policies. Sequential callbacks at 18 saw one
new fill each and known positions 10, 6 and 0. The sealed policy delivered
one callback with all three report IDs and position 0. Moving the third
receive clock to 19 left the sealed snapshot at 18 with two IDs and position
6. A command submitted at publication could fill only on the later eligible
opportunity in the modeled-arm control. The clock-16 checkpoint left all
three receipts pending. Cold append delivered them once, a pending callback
restored at the same event, and a different requested policy was refused.

The offline native candidate uses the `/112` source base with the OMA delta.
Build took 110.987 seconds with peak group RSS 1,361,207,296 bytes and
326,086,656 bytes of compiler scratch. Build cleanup observed +291,741,696
free bytes after rechecking 614 files. Source passed 571 tests and the exact
predecessor passed three controls, including refusal before construction on
public and stream routes. Source cleanup observed +57,053,184 free bytes
after 175 host checks and rehashing 633 files. Four failed attempts remain
sealed as the original fixture, `/112` red oracle, compile and Python adapter
failures. [Native build, source and predecessor receipt](oma-06-feedback-delivery-source.json)

`OMA-06/feedback/parallel-owner` remains an integration check. Q121's current
receipt work and this delta touch six of the same files. The in-memory
three-way text check was clean against that snapshot. Q121 retains booked and
received native lifecycle ownership. OMA owns delivery-policy conformance and
RI owns the dependent read-side claims. After an authorized integration,
rerun terminal receipt, detached append, restore, account projections and
callback provenance on the exact combined artifact. `OMA-06/feedback/installed`
requires both clean core-wheel roles on this candidate. The broader
producer and fidelity gates remain tied to their specific BAR1M/profile tuples.

The package lane closed `OMA-06/feedback/installed` for candidate `4c93288`.
Source, the direct core wheel and the sdist-derived core wheel each passed
the same 571 nodes with the exact OMA native ELF. Each installed role
verified 337 import origins by wheel member hash, including the endpoint,
financial adapters and conditional adapters. The seven measured commands
took 109.33 seconds and peak RSS was 240,742,400 bytes. Cleanup rehashed
664 files after checking 170 host processes and observed +179,830,784
available bytes. Both core wheels, the sdist, the exact native wheel and
all failed logs remain sealed. [Installed parity and cleanup receipt](oma-06-feedback-delivery-installed.json)

## Retransmission before ACK and hourly release within a minute

The synthetic client crosses at 10. Native accept at 12 reserves 2,000
while the ACK is pending until 15. At 13 the client still sees 40,000 and
has received zero order reports. An identical retransmission keeps the
original command and results in one fill at 14. A changed price with the
same command ID returns `DuplicateConflict`. The failed run retains the
original accepted command and 2,000 hold with zero fills. The suite also
rechecks prior recorded retry, partial cancellation and amendment controls.

In a declared synthetic minute tape the hourly boundary is at the start
of the minute. The selected mark becomes visible 200 ms later and the child
arrives 300 ms after the boundary. Its limit of 2,000 cannot consume the
opening or pre-arrival 2,000 quote, and the 2,005 ask at arrival leaves it
working. A 2,000 ask in the eligible suffix at 400 ms fills; a 2,005 suffix
leaves the command and acceptance unchanged with zero fills. This is the
explicit event-tape suffix witness, with the separate close-capacity witness
above. A full lower-bar OHLC path producer retains its own capability gate.

The expanded source roster passed 755 nodes with the sealed native candidate.
Cleanup rechecked 640 files and 168 host processes and observed
+28,553,216 available bytes. [Source and cleanup receipt](oma-06-retry-minute-source.json)

## Child capacity and price-band revalidation

The strategy requested 25 lots at 1,000 at clock 10 in all three arms.
On the positive tape the 25,000 request filled at 14. In the competing
order arm, the standing GTC consumed 16,000 of the 40,000 quote balance.
The arrival at 12 returned `INSUFFICIENT_NATIVE_CURRENCY`, committing
neither child hold nor fill. In the band arm, the venue definition changed
at availability clock 11, with the definition received at 16. The child
and a separate ordinary GTC with limit 1,000 both reported `PRICE_BAND`
under the new cap of 999. A later executable price of 999 produced zero
fills because the requests had been rejected. Client receipt for the child
arrived at 15. This witnesses the existing generic risk and matcher owner.
Venue-specific resizing and exact field mapping retain the scope gate.

The source lane passed 135 nodes, including the venue-policy scope controls
and effective-definition regressions. Two failed fixture attempts remain
sealed. Cleanup rechecked 644 files and 178 host processes and observed
+28,553,216 available bytes. [Source and cleanup receipt](oma-06-arrival-revalidation-source.json)

## OMA-06 scoped exit and handoff

**Status.** `COMPLETE_SCOPED_WITH_DEFERRED_EVIDENCE` on the approved local
Q121 `/112` base and the OMA feedback native candidate. Source, the direct
core wheel and the sdist-derived core wheel each passed the same 868-node
regression plus four focused continuation nodes, 869 unique tests per role.
The extra trailing case carries a clock-5 checkpoint through deadline 6.
The clock-7 cross and clock-8 quote create zero suffix fills and leave the
actual five lots and 19,500 quote intact. Its exact one-shot run agrees.
All 21 lane scratch inventories are discharged. The retained evidence used
36,675,584 bytes before publication, within the 128 MiB phase ceiling.
[Phase closeout and artifact identity](oma-06-closeout.json)

| WP | Qualified scope and exit evidence |
| --- | --- |
| W1, TRG-01/02/03 | Public synthetic client registration versus ordinary GTC, modeled native attached control and exact venue-service guards through the existing resolver. Two exact registration profiles remain owner-gated below. |
| W2, TRG-05/08 and CLK-02 | Bound source and actor, positive exact ticks, touch/cross/expiry, stale/missing/wrong-role controls, trailing high-water and private-prefix invariance. |
| W3, TRG-04/06 and EX1-07 | Condition-to-arrival lifecycle, original limit and amount, insufficient available cash, concurrent definition revision, ordinary GTC control and eligible later match. |
| W4, TRG-07 and EX1-03 | Retransmission before ACK and conflicting ID preservation, unchanged actual history, bounded native slicing/chase and cancel-pending budget controls in the same regression. Unknown received state keeps the original commitment until an eligible receipt or terminal reconciliation. |
| W5, TRG-08 | Original and suffix identities through cold checkpoint, expired and active trailing controls, native producer origin, checkpoint policy binding and typed predecessor refusal. |
| W6, CLK-02…07 and EX1-03/07 | Declared modeled close capacity and an explicit synthetic event-tape suffix, including separate signal-ready, arrival and receipt clocks, private-volume mutation and actual delayed admission/rejection. Full lower-bar path generation remains gated below. |
| W7, COR-12 and SDK-04 | Three same-clock sequential observations versus one sealed observation, later receive-clock isolation, callback commands, one-shot and cold resume. Seven fresh sessions per mode under identical audit retention produced three actual fills each. Median wall time was 45.83 ms legacy, 42.06 ms sequential and 44.47 ms sealed on this tiny workload. This records conformance and cost for the fixed tape. |

| Open item | Status, owner and closing evidence |
| --- | --- |
| `OMA-06/registration/okx-exact-channel` | `BLOCKED_PROFILE/DATA`. OMA profile and Q121 producer owners need exact account/product and effective-revision evidence for standalone versus hedge-open registration. Close `OMA:TRG-02` with independent before/after holds, mode and child disposition on the selected channels. |
| `OMA-06/registration/binance-exact-service` | `BLOCKED_PROFILE/DATA`. OMA profile and Q121 producer owners need exact service/source authority. Close `OMA:TRG-03` with the same underfunded request across the named Basic Stop and Conditional channels including registration, hold and child readback. |
| `OMA-06/activation/venue-resize` | `BLOCKED_PROFILE/DATA`. OMA and Q121 need a qualified actual-size and native resize/retry mapping per venue and product. Close the exact subclaim of `OMA:TRG-06/07` by matching requested, normalized, accepted and actual values under asset/definition mutations. |
| `OMA-06/w6/full-minute-path` | `BLOCKED_SOURCE`. Q121 owns the eligible producer and OMA owns the declared path, source roles and schedule. Close on the applicable OMA-07/08/11 route with synthetic path/volume/ambiguity, installed callbacks and pending publication restore. |
| `OMA-06/feedback/parallel-owner` | `DEFERRED_INTEGRATION`. The latest read-only audit sees Q121 terminal-feedback `/121` at `c9c170f` and RI readback at `21e2e83`. Q121 retains producer ownership and RI retains archive projection. An authorized candidate integration requires rerunning exact detached receipt/cutoff, restore and consumer tests at the combined identity. |

The phase delivers the declared conditional scope, including the report and
physical provenance boundaries above. The approved matching phase can enter
its producer checks on the same base. Roll back future runs by selecting
the prior legacy feedback and pinned `/112` artifact. An opt-in stream keeps
its bound policy and receipts. Preserve its archive and any committed effects.
[Next OMA-07 gate](../../../upgrade/implement.md#oma-07)
