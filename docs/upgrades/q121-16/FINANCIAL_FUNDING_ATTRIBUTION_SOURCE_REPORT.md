# Funding Attribution: Source Foundation

22 November 2026 UTC, baseline `bf973b0`, existing Q121-16.7 EXM-04/05.
[Admission](FINANCIAL_FUNDING_ATTRIBUTION_SOURCE_ADMISSION.md),
[index](financial_funding_attribution_source_result.json),
[qualified public parent](FINANCIAL_OUTCOME_PUBLIC_CONTROLS_REPORT.md).

**This is source/fact-projection qualification, not a current public funded
report or a new financial execution witness.** The new focused module is not
yet connected to the shared endpoint producer. Existing static/order source,
registry, reducers, accounting, Rust, APIs and defaults remain unchanged.

## Implemented Data Contract

`FinancialCarryChronologyV1` retains the complete declared nine-column native
trace, visited count and observation horizon as immutable integers with a
content digest. Signed native counts stay signed. Original u64 event-ID bits
are decoded separately from amounts; missing/truncated populations never become
zero funding. Unique event IDs, availability order, explicit ownership,
dispositions and economic/availability clocks are checked. The foundation has
a200,000-row resource limit; an excess is unavailable, not a truncated account.

`attribute_financial_funding` joins actual native fill/posting/fee facts and the
existing exact-count episode projection to paid entitlements and final native
payment vintages. Eligible exposure uses economic time strictly before the
entitlement boundary and availability no later than its cutoff. Equal-time
funding precedes entry/reversal/exit. Prefix queries use sorted per-position
indexes, not a scan of every fill for every entitlement.

Funding cash joins the carry event through the explicitly recorded native
`correlation_id`; financial `source_event_id` identifies the resulting financial
operation and is not guessed to be the carry event. Original nonzero payments
need their cash operation; duplicate cash-event attribution, future revisions,
wrong ownership, currency, quantity, amount or clocks are invalid. Complete
Funding-channel cash operations and their Available postings reconcile to the
sum of native final payment amounts. Reserve/release is not funding or PnL.

Amounts come from committed integer facts, never rate-times-price or candle
PnL. A credit is positive and a debit negative. Aggregated exact counts need
not fit one i64 cell; no floating-point conversion occurs in this foundation.
Frozen chronology and attribution retain identity through copy/deepcopy/pickle.
Unknown source errors propagate rather than yielding zero or partial success.

## Literal Controls And Meaning

| Authored Control | Verified Attribution |
|---|---|
| Long lifetime, native payment +17 / -19 / 0 counts | Signed native amount assigned once to that episode; realized gross/fee projection untouched |
| Partial exit, two lots remaining, requested quantity9,000 | Funding -23counts belongs to the open original episode using actual2lots |
| Reversal, long2then short1 | Long entitlement +17and short entitlement -9retain distinct original episodes; total+8 |
| Payment at80after closing and reopening | +31belongs to the earlier closed long episode; later short receives0 |
| Entitlement economic15, available30after reversal | -31belongs to the long entitled at15, not the position present at30 |
| Boundary exactly entry/reversal/exit | Entry-time exposure0; reversal boundary still long2; exit boundary still short1 |

These are authored synthetic source facts, not additional accounts, independent
economic studies or evidence of venue execution. The function projects Funding
contributions only; it does not certify full account net, NAV or return panels.

## Current Evidence

| Test Root | Current PASS |
|---|---:|
| New funding attribution | 164 |
| Existing audit pages | 168 |
| Existing native-count position episodes | 198 |
| Existing static projection | 192 |
| Existing order projection | 110 |
| **Total distinct current source nodes** | **832** |

Architecture and cold readback pass. Two original pure FAILs remain retained:
fixtures used nullable correlation where the native page schema requires an
unsigned value. One expectation now checks Invalid at ingress; the separate
missing-link control uses schema-valid correlation0 and still requires
Unavailable without guessing source-ID linkage. No guard or production code
was relaxed. Historical50/52PASS overlap and are not added to832. A separate
read-only header inspection error is retained with elapsed time explicitly
unmeasured, not silently recorded as zero or a qualified gate.

Archived actual A09 retains native funding300,000counts with quantum0.000001,
credit0.3, actual short3rather than requested10, and two complete carry-trace
rows. Its opening position is already short3and it contains no opening fill.
The new projector therefore correctly remains
`UNAVAILABLE_CARRY_IN_LIFETIME`; no missing lifetime is manufactured and no old
account is rerun or retroactively attached to a before-execution witness.

## Remaining Integration And Exit

Final native payment records provide as-of corrected amounts. Individual
correction-event-to-payment targets are not emitted in this trace, so metadata
explicitly does not claim per-correction-event membership. Full fill-restatement
lineage is also outside this increment. Pending entitlements, event fees without
cost membership, other cash channels, incomplete lifetime and ambiguous rights
stay unavailable; known contradictions are invalid. Missing facts are not zero.

The next required work is a bound funded source and common producer integration,
then current public/native controls on that changed path. A helper test or this
archived carry-in disposition cannot replace those controls. Economic action
completion, wider correction authority, remaining16.7and final16.8remain OPEN.

The index requires final publisher tests, two full inherited hashes, two host
PID/FD/maps checks and exact ignored inactive scratch cleanup. Preserve all
source/artifacts/evidence/FAILs/owner plan hunk, with actual free-byte accounting.
This lane executes no native/account/JIT/optimizer/fit/build/network/private
alpha, CI or release. Execution uses the stricter inherited600-second combined
guard inside the admitted1,200-second maximum, not a reset of any earlier cost.
