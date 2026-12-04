# Literal Execution And APF Account Qualification

24 November 2026 UTC. **Seven selected original profiles qualified;
Q121-16.7/16.8 and release handoff remain OPEN.**
[Result](literal_execution_apf_result.json),
[register](effective_requirement_register_literal_execution_apf.json),
[plan](../../../upgrade/implement.md#q121-16-8).

## Three Original Native Controls

The exact unchanged core1.2.1 `5fd2a1ea` and native0.4.4 `d8f8c07a` were staged
fresh outside the checkout, with complete RECORD/source/origin/handshake checks.
All requests were sealed before outcomes: quote20,000/base0, integer price/lot/
currency quanta, audit retention, explicit event clocks, no fees, carry terms,
margin proxy, callbacks, packages or observed venue claim.

| Control | Independent Condition | Actual Result |
|---|---|---|
|FOK limit|BUY5 limit100; asks2at100plus3at101: displayed5but eligible2|No fill/depletion; reason FOK_INSUFFICIENT_ELIGIBLE_QUANTITY; remainder5.|
|Chase deadline|Passive BUY5at99, bid99/ask101; deadline12|Cancel at12, DEADLINE_INCOMPLETE, actual/known INCOMPLETE, remainder5.|
|Chase distance|Reference moves99to104; maxdistance2, deadline90/end20|Cancel at7before deadline; MAXIMUM_DISTANCE, actual/known INCOMPLETE, remainder5.|

Every account finishes with NAV20,000, unchanged cash/base, no position or
remaining reserve. Each has four balanced reserve/release postings. Commands
are limit/post-only entry and explicit cancellation, never implicit market
escalation. Root COMPLETE is account execution/valuation, not Chase task success.
The full packets have123/133/133native buffers; all buffers, masks, schemas,
posting chains, clocks, actual/known task quantities and raw/public copies are
checked independently before adoption. No originally successful account reruns.

Two initial pytest outcomes failed in the new oracle, not the engine: visited
counts FX/order work too, and pending_events is the whole scheduler queue, not
outstanding financing. Distance leaves one pending clock entry at end20; its
opaque identity is not inferred, and all actual/known working quantities and
financial obligations remain zero. Cold audit also corrected an assumption
that replaced snapshot prices vanish: old99/101remain zero/invalid audit rows,
while104/106are active. All original rows remain in custody and assertions.

FOK and both Chase accounts ran exactly once. Their original FAILs stay; the
corrected full assertions and independent stdlib oracle certify the saved
outputs without replay. Four current pytest nodes cover one prospective input
test and three explicitly cold packet checks. They are not four new accounts.

## Account Reporting And Capital

The current public return-only APF service receives synthetic ACCOUNT/
ACCOUNT_ONLY evidence1000->1100->1045. It reports +10%/-5%, net PnL100/-55,
total return4.5%, and no fabricated sleeve PnL or trade/action statistics. The
same unreconciled SLEEVE is BLOCKED/ATTRIBUTION_UNAVAILABLE with null return
metrics; its supplied native equity remains visible rather than replaced by0.
Full JSON/public JSON/Markdown and current source/installed outputs agree.

Before/after APF assembly, the actual named WFO scalar-score function and
capital-weight functions keep the same source, inputs, bytes and outputs.
Fixed capital100/200/cash700over1000gives weights0.1/0.2/cash0.7. Explicit10%
proportional insertion gives0.09/0.18/0.1/cash0.63, with matched cash control
0.09/0.18/0/cash0.73. The independent algebra and score vector agree. Main
authenticates producer-pinned preimages, reached helpers and six historical
named outcomes; unchanged whole walkforward.py or every score is not claimed.

## Real Retained Borrowing Facts

An existing audited flat-loan account supplies actual snapshots/postings, not
a new borrowing run or externally invented debt-adjusted NAV. Public APF
assembly is retrospective, with current assembly availability and original
economic clocks/provenance kept distinct. Native/account versions unknown in
the old fact manifest stay null; this is not a fresh current-native certificate.

| Boundary | Available Cash | Principal | Interest | Net NAV | APF Return |
|---|---:|---:|---:|---:|---:|
|Before borrow|20,000|0|0|20,000|Opening|
|After borrow|21,000|1,000|0|20,000|0|
|First accrued interest|21,000|1,000|0.13127854|19,999.86872146|-0.000006563927000047265|

BORROW_PRINCIPAL and INTEREST are financing economics, not external investor
flows. Both APF intervals have external_flow0; borrowing is neutral while
interest remains negative. Exact pre/post observations share their genuine
event time; an earlier actual mark supplies the nonzero return interval, not
an invented nanosecond. Stdlib NPY decoding independently joins snapshots and
posting rows, checks asset-minus-debt NAV and Actual/365 rounded interest.
This proves two finite normalization intervals, not inference, trading edge,
repayment neutrality or a venue-calibrated loan model. No finance/fit replay.

## Scope, Work And Custody

T26/T38/E121-35/API-11/API-27/API-34adopt only the declared controls. ACC-03
separately joins an actual retained mini-reader test, all seven unchanged
source/test/data pins, producer log and JUnit: non-flat opening modes are
explicitly refused, not silently reset. This is not successful restoration.
The other20reviewed ECO/ACC records retain their exact gaps; reviewer proposals
are not automatically adopted.

Counts are **161 selected /3 accepted limits /146 OPEN**, preserving all310
records/734fields/96workpackages/five original manifests. Three new original
native calls, one fresh target, six APF normalizations across source/installed/
retained-loan controls; zero optimizer proposals, model fits, builds or network.
The sidecar seal race, oracle failures and source-join metadata failure remain
with original costs/preimages. No FAIL was relabeled PASS or output truncated.

Host ownership checks, two complete inherited protected reads, exact target/
scratch cleanup and final byte/inode/resource receipts are required by the
result index before lane exit. Production/artifacts remain unchanged. R05
stays numerical INCONCLUSIVE,16.6is not reopened, and remaining dispositions,
five-manifest/docs/privacy/migration/handoff precede any CI/release request.
