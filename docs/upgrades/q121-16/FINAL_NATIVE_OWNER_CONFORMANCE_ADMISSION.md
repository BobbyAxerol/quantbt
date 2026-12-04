# Exact-Final Native Owner Conformance

23 November2026UTC. Existing Q121-16.8 A/B/C, under standing in-scope approval.
After completed final-applicability custody/commit `f0a08f7`, close only the
two source-invalidated conformance gaps. This is not a new phase or study.
First measured preparation clock20:55:46UTC; conservative wall starts20:55:00UTC,
hard stop21:35:00UTC.
Earlier analysis/costs/FAILs remain;120s of source budget is prospectively
charged for inherited fixture reading. No R05 waiver, CI or publication.

## Frozen Controls

R121-07: original `test_liquidation_reset_then_tiny_run_equals_fresh`, both
`step` and `step_typed`. Tape prices100/100/1/100, capital1000, multiplier1,
leverage5, fee0.001, maintenance0.005, slippage0, funding off, event contract3.
Enter19 then liquidate at bar2: equity0. Reset the same owner, require ready/
not-poisoned/no pending/flat state, run tiny1-lot and compare against a fresh
owner: equity999.9, IM20, same fee/funding/MM, not liquidated. Retained loss
output must not mutate. Do not claim RNG/funding-state coverage from zero
funding and a strategy with no RNG.

R121-05: original six-bar100+10*i reactive numeric fixture, same capital/
leverage/fees, lot step0.25/minimum0.5, contract3 and original context masks.
One callback stages a second order then raises its exact sentinel after a
committed fill: retain equity1009.89/position1/pending1, staged row discarded,
poisoned owner and expired callback handles. One explicitly registered dirty
run refusal must not invoke another callback; reset then compare idle output
with a fresh owner. The other control submits0.1 and1lot in the same successful
callback: accepted flags[false,true], one fill, fee0.11, final equity1039.89.
No batch-atomic reinterpretation or change to original economics/expected values.

Four once-only cases: R07-DICT/R07-TYPED/R05-EXCEPTION/R05-MIXED. Maximum seven
native owner constructions, ten logical run epochs, fourteen step calls,
five runner calls (including the required dirty refusal), three resets and
seven event-contract configurations. These are different populations; a reset
epoch is not another physical owner. There is no optimizer, fit or account retry
outside the fixed negative/reset contract. Debit before every native mutation.
The36 owner lifecycle/execution calls are not all Python/Rust crossings:
separately debit the existing five prepared-market constructions, six writer
attempts (one expired-handle rejection) and three output consumes. These50
debited operations add no case or engine run. Read-only getter traffic and
the registered NumPy immutability negatives are observed separately, not
misreported as zero work. Input/expected amounts and all resource caps stay fixed.

## Gates And Output

Keep original test/helper source unchanged. Prepare a small save-first harness,
literal oracle, input/negative tests and exact mutation census. Fresh-stage
core8eeb/native d8, full member/RECORD/origin checks and zero-account handshake
before any owner construction. Derived core is byte-identical, not a second
fake execution. Reuse the already qualified artifact, never rebuild/reinstall.

Persist complete actual step/typed/status/payload/callback/error output before
oracle assertions, including expected failure prefixes. Use the existing full
typed buffer codec. Native output<=4MiB/case, financial JSON<=256KiB/item and
public JSON<=2MiB/item; no field/audit truncation. Cold-recheck saved amounts,
statuses and prefix/reset equivalence without account replay. New unexpected
financial divergence stops the lane with full evidence; do not change expected
values or retry the account to obtain PASS.

## Resources And Cleanup

Lane `.maturin/q121-16-8/attempt-002/final-native-owner-01`. One financial/
numeric/Rayon worker, one thread. Source commands<=300s including120s reads;
staging/identity/cold<=120s, financial<=180s, final custody<=300s, combined<=900s;
each command<=120s except staging<=180s. RSS512MiB source/2GiB runtime,
retained<=32MiB, scratch/target<=128MiB, disk reserve5GiB+160MiB,
free RAM>=512MiB/free inodes>=10,000. No new dependencies or shared services.

Only disposable roots: lane `scratch` and
`/tmp/quantbt-final-native-owner-20261123-01`. Keep all outputs/FAILs/source/
artifacts/data/alphas/environments/offline tooling. Genuine current status/plan
preimages, stable owner lock, host cwd/fd/maps checks and two complete inherited
protected reads are mandatory. Parent delta SHA256
`b699f13bfad32b593762e8dc63ac754616242852461ebba34b9c832b76a3c147`.
Full310/734/96 adjudication and explicit R05 owner gate remain separate.
