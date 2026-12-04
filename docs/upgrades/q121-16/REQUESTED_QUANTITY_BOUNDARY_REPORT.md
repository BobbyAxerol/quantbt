# Requested quantity correctness and current artifact acceptance

27November2026UTC. [Admission](REQUESTED_QUANTITY_BOUNDARY_ADMISSION.md),
[ADR25](../../adr/ADR-Q121-025-requested-quantity-boundary.md),
[machine result](requested_quantity_boundary_result.json). This is a scoped
correctness repair. Final25exit-custody is required; the whole requested
program is still OPEN. NoCI/release/push/default promotion.

## Confirmed defects and repair

Native12target sizing accepted one lot from0.9999999999999/lot1. A complete
original account paid0.1fee and finished999.9 instead of1000. Chronological
native intrabar also entered that ineligible lot and took TP, paid0.2005fees
and finished1000.2995. Both original numeric FAILs and full raw authority remain. Exact original
request packets were executed once on the changed native13owner: both now
produce zero fills and NAV1000 with their original3bar inputs and fees.

A shared bounded-ULP request floor now distinguishes decimal representation
noise from a materially smaller request, across Python/Numba/Rust, PLACE/REPLACE
preparation, callbacks, owned target sizing and opt-in Nautilus candle command
preparation. It bounds noise by8ULPs and a small lot fraction, refuses counts
outside exact f64 integers and preserves explicit zero-step continuous amounts.
The legacy public quantizer and frozen legacy execution branches remain for
reproduction. This does not infer observed intrabar order from OHLC candles.

Two source preflights previously hid changed quantities with an absolute
1e-12comparison. Every effective quantity change is now retained alongside its
original request. Real typed portfolio targets defer placeholder quantities
until their owner's price/NAV frontier: dummy1does not invalidate target20
on lot10. Plain metadata cannot claim that authority. Prepared signatures,
module descriptors and actual cached-core getters bind the current numeric law;
stale native owners or request cores refuse. The change uses existing owners,
not a separate matcher/account engine. Price tick rules are unchanged.

Pending target units can encode the earlier rounding law. New FullSession
packets therefore useQBTSC002/quantbt.full_session_checkpoint.v2; oldQBTSC001
bytes refuse before mutation even with a valid SHA. Old exact wheels remain
available for historical restoration. Same-current-ABI committed restore remains
unit-qualified; arbitrary append/general durable restore is not certified.

## Results and evidence

2527strict nonfinancial checks/source and each current installed target PASS;
architecture PASS.990engine/166execution/47product/6recorded/12session safety
Rust units PASS. Twelve actual compiled Numba scalar rows and full account
kernels confirm the new law; JIT-disabled Python tests are not Numba proof.

| Control | Literal outcome |
|---|---|
|V4/V5 Python/Rust target below1lot|No entry/protection fill; NAV1000, fee0|
|Target20/dummy1/lot10|20@100 then TP20@105; fees4.1, NAV10095.9|
|Requested0.29999999999999/lot0.1limit|0.2@99 then TP103.95; fees0.04059, NAV1000.94941|
|Callback notional99.99999999999at100/lot1|Sizer returns0; no accepted order|
|Reference/real Numba/Rust chronological bracket|Both signed sub-lot requests refuse; canonical0.3admits3lots, materially smaller admits2|
|V5funding-only capacity liquidation|Funding20at08UTC triggers1@100then1@90; fees1.9, trade net−31.9, separate final credit1.9, final cash0|

Forty-two public attempts comprise38accepted returns/42account passes, two retained
complete numerical counterexamples and two0-owner callback-input fixture
refusals. Accepted public returns hold48fills; four extra fills belong to real
Numba audit passes, giving52accepted pass fills. The original counterexamples
add3. One target observer failed after a complete return because a regular
account ledger lacks the liquidation-policy-only column; its report is repaired
cold and the original failure remains. No successful public account is replayed.
Five direct-reference unit accounts/10fills are separate, all ten packets saved.

The [evidence erratum](REFERENCE_UNIT_EVIDENCE_ERRATUM.md) corrects older24“pure”
labels and records unavailable original reference-unit blobs. Missing evidence
is not reconstructed or turned into a PASS. All inherited unknowns, earlier
missing full book and the24missing return/native outcome header remain.
Each current reader checks38new returns, two original numeric counterexamples,
five retained reference units,39old returns plus the separate4step/3fill cash
witness,52old action views,6joined histories,6foreign authority views and12FX
views. There are1647retained original paths. Readers deny financial execution
and native imports; reports do not regenerate matching or cash.

## Current installation and migration

Core wheel/sdist-derived wheel SHA256 `9311c81de36056fbbcd7a63eb12cc3988a1d79240c04b9e40b0dafbbeff35827`.
Native13wheel SHA256 `f101d2da963f0f1732b1529ea952b399c4b023279f6e4f27f340e6d0211189d7`.
The machine result holds full artifact/ELF hashes and both isolated targets.
Exactly one offline native build and one core wheel/sdist producer plus one
sdist-wheel rebuild were used. There are736Python sources/515Rust inputs.
Use the exact paired artifacts; version numbers alone do not identify the ABI.
Reprepare cached requests after upgrading. Do not restore native12checkpoint
bytes in native13. No shared environment or package default is silently promoted.

Nautilus invalid under-lot place/amend is tested before native owner creation;
no new Nautilus money account ran and its existing opt-in owned-stop envelope
is unchanged. Existing isolated/cross physical-account controls are reused.
Ordinary portfolio allocation still targets at close. Frozen V2/V3/DCA remain
historical estimators. General carry/corrected product/action/FX outcomes,
arbitrary append/durable restore, and general native margin/partial/async/FX/
hedge remain required. Event AMEND quantity mutations still require a separate audit; this lane does
not certify their lot admission. No finite regression proves absence of every future bug.

Final cleanup requires two full inherited SHA reads around host PID/FD/maps
review and exact inactive25scratch/superseded24consumer retirement. Preserve
current25consumers,06financial dependency, exact artifacts/raw/source/private
strategies/offline cache/protected Codex archive. Actual recovery and final
free bytes are recorded in25closure/cleanup.json after the terminal gate.
