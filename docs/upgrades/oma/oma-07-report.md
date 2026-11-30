# OMA-07 matching and market constraints

**Entry.** `APPROVED / IN_PROGRESS` after the OMA-06 scoped exit at
`edd0b50`. Keep Q121 `/112` source `320cc4a80213502a13287531f893ad76754d2fe2`
with the sealed OMA feedback native wheel and both exact core roles. The
Q121-08 role/fee witness and Q121-09 local report qualify their existing
producer scopes. The quote-FOK residual and definition-epoch receipts pin
the inherited source and ABI checks. The separate historical observed
receipt covers one already captured Binance Spot ETHUSDT taker-book slice.
It retains its original instrument, source vintage and claim.
[Approval and detailed guide](../../../upgrade/QUANTBT_OMA_06_08_GOAL_APPROVAL_V1_2_VI.md#goi-oma-07) · [Unified plan](../../../upgrade/implement.md#oma-07) · [OMA-06 closeout](oma-06-closeout.json) · [Q121-08 fees](../q121-08/fee_liquidity_role_tests.json) · [Q121-09](../q121-09/phase-report.json) · [Observed scope](../q121-09/observed_mini_slice_qualification.json)

| WP and guide | Public route and source | Owner, clock and capability | Existing evidence and exit | Gap at entry |
| --- | --- | --- | --- | --- |
| W1, MTX-01/02/03/07 | Native orders/callback `simulate`, `OrderExecutionBundle`, `liquidity.rs::match_liquidity`, `depth_fills.rs::fill_depth_order` | Q121 owns eligible depth, fee/asset accounting and effective admission. OMA pins policy and price/quantity lattice at arrival. | Exact asks 100×2, 101×3, 103×4. Rest or cancel one lot, failed FOK consumes zero, follow-up FOK uses the preserved five, post-only control and role/fees. | Venue-specific protective behavior stays profile-gated. |
| W2, MTX-04/05 | `LiquidityExecutionBundle`, native book/queue overlay and `LiquidityExecutionProfile` | Q121 owns source sequence, market receipt and consumption. OMA owns fidelity and declared source rights. | Existing duplicate, absolute replenish, stale/gap/new epoch and L1 depth cap. Recheck BBO-level refusal and shared consumption under this exact native. | Observed authority is bounded by the original spot slice; queue/impact claims need independent evidence. |
| W3, MTX-06 | Effective definition, order and revision reports on the existing native route | Q121 owns `replace_order_definition`, working state, reservation and effective cancel. OMA owns the price/time trace. | Check pending and effective cancel, rejected amend keeping old revision and holds, book priority and actual fees. | Clone the exact affected working/cancel states into the new regression roster. |
| W4, MTX-07/08 | Book/source guards, order expiry and recorded feedback/restore | Q121 owns expiry, ack and financial lifecycle; OMA qualifies halt/stale and reconciliation status by route. | Native no-liquidity/stale controls, expiry receipt and cutoff state. Preserve carry while match unavailable. | Gate exact rate limits, unsupported halt policy and unresolved report producer by tuple. |
| W5, VAL-01/03 | Public results and installed artifacts, independent literal tapes | OMA compares cash, quantities, clocks, and first divergence. Q121 owns producer and RI owns downstream readback. | Rerun independent expected arithmetic on source and both core roles. Qualify only the recorded observed-slice claims supported by the inherited receipt. | Nautilus and queue calibration retain the separate approvals. |
| W6, EX1-01…06 and COR-09…11 | `bar_conditional` or explicit phased synthetic opportunities into the same matcher | Q121 owns eligible moment and shared capacity. OMA declares synthetic path, ambiguity and participation rights. | Arrival budget three out of 100, immediate IOC/FOK and later GTC; repeated shared budget five; two predeclared ambiguous paths. | Bind full BAR1M producer separately from an explicit tape or close-capacity path. |
| W7, COR-05/06 and PAK-07 | Native own-order guard, depth precommit, `matching.rs::would_self_trade` and stream checkpoint | Q121 owns matcher and actual settlement. OMA qualifies STP policy. RI reads signed report population. | Existing guard is same physical account with `STP_CANCEL_TAKER`. Exit needs external2/own2/external3 interaction, policy-specific precommit/rollback, resource and checkpoint controls. | Explicit STP group/mode interaction is open. Shared margin and custody identity stay separate. |

Initial tests use synthetic one-symbol spot books in audit retention with
integer ticks/lots, quote fees and one native owner. Keep static input,
admission, match, publication and observation identities. Benchmarks and
later requalification use matched retention and declared workload scope.
The first lane admits one worker, 2 GiB RSS, 256 MiB scratch with 5 GiB
reserve, and known exact native/core artifacts. Its cleanup inventory
contains only that lane's site, temp, cache and pytest roots. Source and two
installed consumers retain separate cold preflight and rollback evidence.

Q121 `/121` terminal-receipt work and the RI `/121` installed consumer
receipt are context for owner coordination. The matching edit stays on the
approved `/112` source line. The live journal pins both sibling HEADs, their
working paths, the merge bases and the scoped Q121 producer receipts. Before
changes to matching or transport, reread file, symbol, scope, clock and
capability overlap and record the affected business/restore/reader controls.

## Three-level limit, FOK and post-only source evidence

With asks 100×2, 101×3 and 103×4, a buy limit 101 for six fills two lots at
100 and three at 101. The exact VWAP is 503/5, or 100.6. Both are taker fills
with one quote fee count each and receipt three clocks after the economic
fill. Total quote is 19,495 and actual base is five. The GTC remains
`PartiallyFilled` with one working lot. The IOC is terminal with zero working
lots and no retained hold. Oversized FOK and crossing post-only controls
consume zero liquidity and fees and leave 20,000 quote unreserved. A later
five-lot FOK consumes the preserved book once at the same two prices.

The source lane passed 120 nodes on the exact OMA native candidate. It
retains the first failed fixture, which expected the coarser `Working`
state. The test collector reported one JUnit record-property compatibility
warning on an inherited replenishment test and the test passed. Cleanup
rechecked 658 files and 169 host processes and observed +28,553,216
available bytes. W2–W7 and the OMA-07 installed roles remain open.
[Source and cleanup receipt](oma-07-literal-book-source.json)

## Finite L1 and synthetic within-minute capacity

A one-level test fixture shapes its book as L1. Level one creates a
five-lot child and fill at 100. The corresponding level-five request
creates zero accepted commands, fills or holds. This is a shape and
capability test under synthetic authorship. The original observed slice
continues to carry the observed claim for its own source.

A synthetic minute assigns three lots to arrival at 10 seconds and 97 to
a later eligible trade at 40 seconds. An IOC request for 10 fills three
and retires seven, FOK fills zero, and GTC fills three at arrival and its
remaining seven at the later print. A separate same-clock pair requests
four each against a common five lots and fills four plus one. Both tapes
use the same native book and preserve the source's `synthetic` identity.
Path ambiguity, full BAR1M producer binding and the STP transaction matrix
remain open.

The source suite passed 126 nodes with the inherited exact native module.
The lane used JUnit xunit1 for the existing property witness and reported
zero collector warnings. Cleanup rechecked 659 files and 187 host
processes and observed +28,553,216 free bytes. [Source receipt](oma-07-minute-depth-source.json)

## Current STP behavior and the group transaction gap

The controlled book has external asks 100×2 and 102×3 and an independent
resting maker with two lots at 101. With the same physical account, the
existing IOC and FOK each report `STP_CANCEL_TAKER` before external depth
consumption. The maker retains both held base lots. With a different
physical account, both versions consume the five external lots and leave
the maker's holds in its own account. The buyer ends with 19,494 quote and
five base. This pins the compatibility behavior of the existing admission
and matcher on the exact native candidate.

`OMA-07/stp/group-transaction` is open for `OMA:COR-05/06`. The matcher
currently compares `account` inside `would_self_trade`. The guide's scoped
synthetic model needs separate STP groups, execution up to own priority,
mode-specific effective cancellation and atomic precommit for FOK. Q121
owns the physical book and ledger path. OMA owns the optional policy and
literal external2/own2/external3 oracle. A passing extension must preserve
this default control and show explicit group-separated custody, allowed
side effects, unchanged failed-preview resources and exact cold restore.

The full source cohort passed 130 nodes. Cleanup checked 168 host
processes and 660 protected files and observed +28,553,216 free bytes.
[Current STP and cleanup receipt](oma-07-stp-baseline-source.json)

## Synthetic group STP and the FOK transaction

On the existing native `simulate` and financial stream routes, use
`SyntheticDepthStpBundleV1` in `OrderExecutionBundle.liquidity_bundle`.
Declare one `SyntheticStpAccountV1` per physical account, in account order.
Its group determines own-order eligibility and its mode determines the
taker action. The result carries the account-to-group mapping, the explicit
own-before-external tie convention and atomic rollback for cancel-maker FOK.
This capability covers declared synthetic depth with ordinary lots and fixed
fees. Unsupported order shapes are refused before matching. The original
bundle retains the established physical-account STP and quote-FOK contract.

The independent external2 / own2 / external3 oracle gives IOC and GTC
cancel-taker two external lots before the taker remainder cancellation.
FOK cancel-taker gives zero. Cancel-both IOC consumes the first two and
releases only the affected maker hold. Cancel-both FOK is rejected before
acceptance. Cancel-maker IOC and FOK consume the five external lots while
releasing the reached maker. A distinct group or fully fillable better
prefix leaves that maker unchanged. Post-only rejects a crossing same-group
maker even when the external ask is higher.

An undersized cancel-maker FOK preserves the original maker hold and leaves
the original book available to an unrelated group's later request. A native
operation-capacity fault after the maker release is staged preserves the
original hold and zero committed fills. The staged work uses the existing
ledger, clock and book, followed by one successful publication. This small
group-interaction path incurs a native workspace fork. Core default matching
keeps its established path. The cold restore reproduces the successful maker
cancellation and both fills; the first failed checkpoint attempt remains
retained with its unregistered diagnostic label. The codec now carries the
finite STP labels, retaining the prior default action indices.

Source passed 393 cases on the offline native candidate. Three exact
predecessor controls validated the unchanged default and refusal before
public or stream execution for explicit groups. The successful native build
took 109.012 seconds and peaked at 322,404,352 allocated scratch bytes.
Build and source cleanup reverified 660 and 674 hashes, respectively. The
group matching and checkpoint evidence closes the synthetic source part of
`OMA-07/stp/group-transaction`. Installed roles and any exact venue-specific
priority and FOK side-effect claims retain their qualification scope.
[Native, source and predecessor receipt](oma-07-stp-transaction-source.json)

## Order revision, market lifecycle and within-minute paths

The declared synthetic halt enters at exchange availability 4 and reaches
the client at 8. A working GTD buy keeps its 200 quote hold through clock 6
and expires at 7. New IOC and FOK placements receive `ORDER_MARKET_HALTED`
at 5 and 9. The old epoch print and snapshot supply zero fills. An explicit
epoch reset at 10 permits the new FOK to buy two at 102. Final available quote
is 19,796 with zero reserved. Cold continuation through the halt reproduces
those outcomes. A halt received after the newer reset keeps the newly
published client book. The exchange gate and the delayed source projection
use the same declared event with their own frontiers. The active halt index
is reconstructed from retained source identities on restore.

An identified `place_rate_limited` response takes effect at 5 and reports
at 8. At strategy decisions 3 and 7 the rejection is still unknown. Order 10
has zero fills and the later FOK buys the original two lots. The explicit
response preserves canonical command and report identity. Calibrated gateway
limits, missing acknowledgements from an external source and automatic
timeout/reconciliation need the corresponding venue and producer authority.

The partial maker fills two at 100 before an amend crosses the book.
`POST_ONLY_WOULD_TAKE` preserves revision 1, the two working lots, queue
eligibility and the control account's holds. A later print fills the last
two at 100. Two fee counts post, leaving 19,598 quote and zero held.
Two separately declared one-minute paths have the same OHLC
100/110/99/107. High-first triggers a five-lot trailing exit at 104.
Low-first keeps the position open. The fixed path results carry synthetic
fidelity, and the execution owner only sees the ordered eligibility tape.

The first built candidate passed 489 source cases and failed both late-halt
cases at the source frontier. The corrected candidate passed 492 distinct
source cases and all three predecessor controls. The first failed XML and
native artifact remain in custody. Exact build, scratch cleanup, source
roster and literal outcomes are bound in the phase receipt. Installed core
roles remain at the next gate. [Machine receipt](oma-07-market-state-source.json)

Q121 `/122` and the RI installed working-order receipt now cover the
producer's detached recorded-order handoff. Q121 owns reserve and order
identity, clock/codec and transport. OMA owns the explicit synthetic halt,
STP and rate-limit oracles on `/112`. RI owns reader lineage. A future
integration must preserve request negotiation, inherited versus new fills,
resting reserves, halt rejection, FOK rollback and both cold continuations.
[Parallel checkpoint and affected roster](oma-07-market-state-source.json)

## Scoped exit and exact handoff

`COMPLETE_SCOPED_WITH_DEFERRED_EVIDENCE` on OMA source `9f09c4a`,
Q121 base `/112` and the sealed local native delta. Source, direct core
wheel and sdist-derived core wheel each passed the same 492 unique cases.
The two clean installed roles each passed three predecessor controls and
sealed the import origins, ABI 0.5, native API 0.4 and exact native ELF.
The synthetic STP, halt and rate-response paths preserved ledger and
restore behavior alongside existing default and quote-FOK cases.

| Scenario | Eligible and actual evidence |
| --- | --- |
| Ordinary limit 101, demand 6 | 2 at 100 and 3 at 101, two fees, one working or canceled lot as declared. |
| FOK demand 6 then 5 | First rejection has zero fills, fees and liquidity debit. The second matches the original five. |
| Partial maker and rejected amend | Two at 100 before reject, two after, revision 1 retained, two fees. |
| Synthetic halt and rate response | GTD holds until effective expiry. The new epoch allows two at 102. Rate-limit receipt is observed at 8 after effect at 5. |
| Finite minute opportunities and ambiguity | Only 3 of the 100-lot tape are eligible at arrival. Two orders share a 5-lot budget. Equal OHLC paths give different trailing outcomes. |
| Group STP and rollback | The external2/own2/external3 mode table, maker hold release and rollback apply at the declared priority. No tentative cash or depth survives a failed precommit. |

The two historical Q121-09 proof files and the qualification receipt match
the original SHA-256 values. The single Binance Spot ETHUSDT displayed
taker-book slice has a 131,917-lot fill and one unfilled lot at the bounded
ten-level edge. That evidence keeps its original producer, data rights and
date. The current phase uses synthetic inputs and inherited recorded
controls. Exact OKX or Binance halt, STP, timeout and reconciliation need
authority for the instrument, status/ACK feeds and policies.

For the ordinary IOC fixture, prior and current native candidates had
identical fills, fees, balances, depth work and report clocks on each
installed role. The direct-wheel median was 3.012 → 2.991 ms with a fresh
request and 2.751 → 2.657 ms reusing the immutable request. The
sdist-derived wheel gave 3.077 → 3.121 ms and 2.699 → 2.596 ms respectively.
Each cell has 12 measured samples after a warm run. The existing fixture
route has no native prepared execution owner. The receipt contains separate
halt measurements and process RSS.

All 13 attempt scratch inventories were discharged. The final installed
lane checked 179 host processes and 2,725 protected files, with an observed
increase of 285,016,064 free bytes. The phase retained 43,364,352 allocated
bytes. Original failures, source and exact core/native/sdist artifacts remain
hash-verifiable. Fresh installation is required for another installed run.

| Open item | Owner and exit evidence |
| --- | --- |
| `OMA-07/venue/exact-market-eligibility` | OMA and Q121 venue owner bind exact OKX or Binance version, status and response authority, then run scoped halt/reopen, unknown/timeout, STP cancellation and FOK atomicity. |
| `OMA-07/market/priority-calibration` | Q121 market-data and OMA qualification owners bind a causal granted tape, then check queue priority, impact and gateway latency with the approved reference. |
| `OMA-07/minute/full-producer` | Q121 endpoint, OMA clock and data owners bind a complete lower-bar producer, price-role manifest and execution/client feedback clocks, then run affected EX1 and END gates. |

Shared `/122` working-order handoff evidence is for impact review. The
scope and rollback remain tied to the exact `/112` candidate and the
predecessor handshake. OMA-08 may enter under the existing goal with this
receipt and the applicable Q121-10/11 producer evidence. [Closeout, roster and artifacts](oma-07-closeout.json)
