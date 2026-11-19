# P0 Chronology: Exact Native Boundary

19 November 2026 UTC. **SCOPED_RAW_FFI_TYPED_STEP_PASS; FULL_P0_OPEN**.
[Admission](EVENT_CHRONOLOGY_FFI_ADMISSION.md),
[machine evidence](event_chronology_ffi_result.json),
[approved plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).
Baseline `352cde3`; no optimizer, network, CI or release.

## What This Fixes

The existing Rust account owner can now receive the explicit V4 clock/path
through `FullReactiveSessionCore.set_chronological_ohlc`, execute one committed
step with `step_chronological_v1`, and return a detached, versioned snapshot.
This is transport over the existing account, not a second financial simulator.

Opening maintenance still precedes ordinary opening exits. A solvent exit is
not rejected solely for negative free initial margin. Trigger, fill, funding
and pre-zero liquidation have separate typed records with exact insertion
offsets; integer IDs and nanosecond clocks never pass through float rows.
Legacy event counts and the additional semantic-event count remain distinct.

The V4 bundle SHA-256 stays
`3ce1a8cff2188f13a8f83576d5ea437e561fbae977b565057537032d4aa7d952`.
A separate canonical registry generates Python/Rust constants without changing
V2/V3 registries, their financial conventions or defaults. Old wheels cannot
claim the new descriptor. The descriptor advertises only typed-step transport,
not public-facade/static-batch/WFO support.

The decoder checks complete phase coverage, clocks, exact IDs, fill/event
lineage, retained-versus-omitted detail, monetary/status witnesses and global
cursors. Funding must match the committed posting; liquidation retains the
negative or positive pre-projection account witness instead of inventing an
exit fill. Score output retains counts/witnesses but does not fabricate empty
fill/event ledgers. Unsupported float active-order detail rejects before a
step; this limitation is explicit, not silently stripped output.

## Actual Evidence

| Gate | Result And Scope |
|---|---|
| Python source | 117 tests PASS: transport negatives/ownership/frozen identity plus49 arithmetic tests; no native/optimizer/JIT imports in this gate |
| Exact Rust binaries | 589 engine +67 execution +35 domain +143 FFI =834 named tests PASS; no ignored/filtered nodes |
| Default wheel | One offline release wheel; RECORD, hash, isolated origin, descriptor and class surface PASS |
| Direct native controls | 20 accounts,60 committed steps;60 complete input and60 complete output packets retained before oracle checks |
| Cold accounting | All20 saved accounts rechecked without financial replay |
| Source structure | Generator, scoped formatting and architecture PASS; not whole-workspace formatting certification |

The Rust unit gate executes synthetic accounts. Those internal test accounts
are separate from the20 direct-FFI accounts, not a zero-finance claim.

| Independent Control | Expected And Observed |
|---|---|
| Capital1,000;19contracts;fee0.0004;solvent exit before later wick | Equity998.48, both sides and both paths |
| Long opening gap80 | Equity618.632 |
| Short opening gap120 | Equity618.328 |
| Opening47.6long /151.9short | Positive pre-zero equity3.64 /13.14 is below maintenance; liquidation precedes exit |
| Opening40long /160short | Pre-zero equity-140.76 retained; no fabricated exit fill |
| Limit parent95 after earlier high120; child TP115 | Parent fills95; child waits until next open116; final equity1,021 |
| Carried1contract;close funding10;new close fill1 | Funding uses1, not2; equity990, final quantity2 |
| Same close order expires exactly at closing clock | Expiry precedes fill;funding10 retained;no fill |
| Score versus audit on identical market/commands | Money, counts, cursors and phase witnesses agree; detail omission explicit |

All20 owners also exercised detached getter repetition and reset invalidation.
IDs above `2**53` remain exact in actual native fills/events. Largest captured
output JSON was2,407bytes, within the unchanged256KiB header cap.

## Review Corrections And Failures

Independent pre-seal review found unguarded IR routes, post-commit cancellation
discarding completed output, and working buffers overwriting the previous
snapshot. All three IR routes now reject V4 before preparation. The existing
engine exposes the completed result alongside a closing-boundary error while
the legacy wrapper still raises that error. Typed output preserves the result,
attaches its snapshot to the error when encoding succeeds, and does not retry
the account. Separate working/committed storage prevents mixed snapshots.
The boundary-cancellation regression is in the engine unit suite.

Retained operational/source failures: an initialization preimage roster missed
the generator; the first pure fixture hit the earlier contiguous-span guard;
the binary-retention harness omitted a `Path` import. Exact preimages and all
FAILs/costs remain. [Fixture continuation](EVENT_CHRONOLOGY_FFI_FIXTURE_SUCCESSOR.md)
and [retention correction](EVENT_CHRONOLOGY_FFI_RETENTION_SUCCESSOR.md) reused
valid compiled evidence; no financial retry, extra wheel or old optimizer run.

Guarded commands consumed367.68seconds, including failed attempts; sampled peak
owned RSS was1,318,391,808bytes during compilation. These are operational costs,
not a speedup benchmark. Initial setup, mechanical formatting and final custody
have separate receipts. Exact binaries and wheel remain after host cleanup;
see the machine index for hashes, resource ledger and protected readbacks.

## Still Required

This proves the direct typed native boundary with source core and an isolated
native wheel. It does **not** yet qualify the public Rust facade, static batch,
compiled Numba, whole-run canonical/retention/export, WFO policy continuity or
the final installed core/native pair. Existing public V4 guards stay until
those routes are implemented and tested. Modelled OHLC/OLHC,last-price/full
eligible fills remain explicit assumptions, not observed exchange paths or
queue/liquidity calibration.

P1 shared multi-TP, P2 venue translation, P3 cross-route/reporting, original
16.7performance/telemetry/Carry/soak and final16.8 remain open. No automatic
default promotion, phase closure or release follows from this certificate.
