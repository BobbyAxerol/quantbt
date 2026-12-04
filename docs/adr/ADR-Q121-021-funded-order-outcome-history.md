# ADR-Q121-021: Complete funded/order/corrected imported outcome history

Status: accepted implementation scope under the continuing outcome/execution
request. Source, finite original public controls, exact installed/cold and host
cleanup gates remain required. No CI/release/push/default matching promotion.

The existing outcome history accepts plain static native fills only. Extend the
same `with_outcome_history` surface with a distinct typed V2 history for complete
single-account/single-currency linear native lifetimes, including paid funding,
terminal order facts and committed corrections within each original owner.
Preserve V1 and the shared episode/funding reducers. No account, PnL pricing,
matching, strategy or financial replay is introduced at report time.

Normalize actual original/current committed native fill, fee and posting facts
through shared small fact readers. Reuse the revision lineage and native-count
cash validators. Complete history joins exact currency/rounding/instrument
definitions, seven-bucket Available-only scope, native lots/basis/cumulative
realization and nonoverlapping knowledge frontiers. First segment must supply
flat opening lifetime. Require stable unambiguous operation/event identities.
Missing prior facts, backdated import ambiguity and cross-owner corrections
without full native history remain unavailable. Imported f64 basis retains its
existing explicit request convention, not a new rational checkpoint claim.

Record actual order boundary facts before returning a history view. Unrestored
working orders, reservations, future events, unpaid funding and opaque carry/
product state cannot disappear at import. Use existing full-owner restore for
those states. Actual clock V2 selects same-availability funding membership for
current order roots; earlier source prefixes are already known at the verified
import frontier. Funding remains the original observed payment, with no new
rate/quantity PnL. Busted fees retain the existing non-episode policy; do not
invent a trade or silently change old fee allocation.

Project one complete lifetime through the existing episode kernel. Allocate
original funding to that lifetime's actual opening-operation owner and preserve
unallocated costs. Each native segment and whole history must conserve counts.
Current-scope closures retain complete lifetime costs. Full physical-account
actions remain their independent explicit contract.

Before any new financial call, freeze two distinct public prefix/suffix controls
per source/current wheel/sdist target: carried funded position with terminal
recorded add correction and close; and a funded bust of an addition to carried
inventory, retaining separate void fees. Forecast12root account calls/18physical
fills is NOT execution evidence. Save every original native book/clock/report
before oracles. Never rerun a completed account for a reader/receipt repair.
Product/FX/multiple physical-owner trade allocation, arbitrary hedge/margin/
partial/async execution and general restore remain required outside this slice.
