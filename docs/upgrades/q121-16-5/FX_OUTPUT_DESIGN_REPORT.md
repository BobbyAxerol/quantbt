# Cold FX/Output Design Closeout

**Completed approved design; implementation/native tests NOT_RUN.**
[Contract](FX_INVALIDATION_AND_OUTPUT_DESIGN.md),
[admission](FX_OUTPUT_DESIGN_ADMISSION.md),
[metadata result](fx_output_design_result.json),
[planned witnesses](fx_output_design_cases.json),
[cleanup](../../maintenance/Q121_16_5_FX_OUTPUT_DESIGN_CLEANUP.md) and
[phase](../../../upgrade/implement.md#q121-16-5).

## Decisions And Limits

1. **FX transport:** specify opt-in `financial_fx_invalidation_v1` through the
   existing carry/envelope boundary. Explicit invalidation clears an FX value
   toNone, with provenance/tombstone retained. No zero price, fake refresh,
   implicit peg, money/posting change or new margin rule. Current wheel/requests
   are not activated for this feature by a design receipt.
2. **Output:** require an artifact/request/schema-bound, emitter-by-emitter
   byte certificate including all public fields, masks, aliases, retained
   liquidity, fees, optional history, strings, encoding overhead and bounded
   failure variants. Unknown term remainsHOLD_OUTPUT_BOUND; cap stays4MiB.
3. **Cold ledger:** legitimate principal and fee postings can share an operation/
   currency/bucket. Plan ordinal continuity plus independent principal/base/fee
   reconciliation, not a unique-bucket rule. No core-accounting fix is inferred.
4. **Other acceptance blockers:** account for the existing62-operation depth
   staging limit and absent source/liquidity validation in the money oracle.
   Neither a small input count nor moneyPASS replaces full execution proof.

### Contract Details For Implementation

Proposed reason-code registry:1reference unavailable/unconfirmed;2reference
stale;3source gap;4identity/source conflict;5explicit revocation. Preserve the
original raw reason text in provenance; do not retrospectively assign an exact
reason distribution to W0/W1 without inspecting the retained derived records.
Payload is exactly two integer values `(asset,reason_code)` (not booleans),
rate/reference strings`"0"`, law`per_period`, fees empty. Unknown asset/reason,
numeraire invalidation or nonzero unused fields reject before mutation.

For a source-group observation, cause is the exact closed group's last relevant
book event. For a declared closing/GAP boundary without a source row at that
timestamp, bind the last permitted source witness **and the declared boundary**;
do not invent a book row. Closing invalidation cannot create another decision
or order. Keep observation/execution/client-receive rights separate and test
same-timestamp ordering. Boundary variants belong to the F04/F05/F10 cases.

Cash-only validity means all relevant base native buckets are zero, not merely
offsetting asset/debt with net0. Any held inventory/liability requiring FX must
retain a missing-price issue/null NAV. Existing output validity masks, not a
numeric placeholder0, determine whether NAV is available. These requirements
reuse current valuation conventions rather than changing the estimator.

## What Was Verified Now

One plain-metadata verifier completed in **0.034722738s**, peak selfRSS
**19,562,496B**, with no payload open/decode, QuantBT/native import, account,
financial test, build or network. It reconciles29source/metadata pins including
24runtime/helper sources against the predecessor and the exact historical
normalized-read result. Current guards and all sixHELD descriptors are unchanged.

Independent expected-value checks establish:

- Cash500 +5base*100 =NAV1000 before revoke; nonzero held base requires null
  when FX is missing. This convention is specified for future runtime tests,
  not an executed native invalidation.
- Tiny fee example: quote100000counts, principal10000, fee4; ordered quote/
  base/quote postings end with quote89996/base1. This reproduces the false
  uniqueness premise mathematically without calling the cold financial reducer.
- Depth row storage24+1+40+1 =66bytes. Generic retained65536rows can require
  **4,325,376B**, larger than4MiB before other arrays. This is a possible generic
  upper case, **not an actual measured W0/W1 size or lower bound**.
- Packet reserve2*4194304+3*262144 =**9,175,040B**, unchanged. No inference
  of favorable compression or complete native output from scheduler estimates.

The register defines **17FX +8output +3ledger =28 future cases**, all
PLANNED_NOT_RUN. Metadata/arithmeticPASS is not runtime conformance. Current
observation_plan=None still means no NAV history. Arbitrary Python exceptions/
getters have no proven universal4MiB bound; unsupported completeness remains
explicit, not handled by truncating messages or arrays.

Independent read-only review confirmed output cardinality/retention/error
limitations; reviewer closed. No whole-packet byte certificate has been issued.

## Remaining Work And Next Approval

Recommend approval for **narrow source implementation and focused tests only**:
FX capability/transport/native observation action, exact cold posting-continuity
repair and output-certificate structure/guards. Preserve positive-only request
parity and current economics; no build/native invocation or actual pilot.

A later derived-checkpoint grant can inspect the two saved checkpoints with
12,367,908raw bytes total to export exact causes/key counts/density without
opening normalized/raw source again. That decode is **not executed or authorized
by this design**. Rust build/exact-wheel proofs and financial pilot grants remain
separate after source gates. Nothing is selected by favorable fills/outcomes.

Prior556.990146440/600commandseconds and1,806,944,841Bdecompression upper debit
stay unchanged; no new read intent or free retry. New evidence is compact
metadata with no scratch; no data/artifact/cache/environment deletion. Parent
task/fill/observed/calibration gates remain; Q121-16.5OPEN, no16.6/CI/release.
