# P0 Shared Preparation And Retained Native Result

19 November 2026 UTC; baseline `3df5973`.
[Admission](EVENT_CHRONOLOGY_PREPARED_ADMISSION.md),
[machine index](event_chronology_prepared_result.json),
[approved correction plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## What This Changes

The existing bounded `NativeExecutionPreparationCache` now prepares immutable
chronological V2 templates, local windows and exact-expiry command requests.
The market, template and request tiers are shared with existing workloads; no
new cache or mutable account/order/RNG cache is introduced. Native FullSession
remains the sole financial owner. Creating or clearing a cache does not reset a
live account; a registered explicit runner reset creates independent state.

Every reuse checks the current capability/descriptor and native owner identity.
Keys include market, window, clock, model/economics, command content and output
profile. Present `-1ns` remains distinct from absent expiry. One-shot preparation
can skip only Python request-cache hashing, not native validation/fingerprinting.
Windows conservatively retain the full shared clock/model byte charge.

The new immutable consumer retains all original native MET V2 fields, terminal
slots, chronology and retention facts. It reuses the common scalar account
summary and snapshot storage/copy/pickle machinery. It does not manufacture the
per-bar rejection/cancellation columns missing from this native result to fit
RawEngineResult V1. Native `committed_fills` is not renamed closed-trade count,
and the legacy Python metric estimator is not replaced. A failed adaptation
keeps the committed output/request attached to the exception; no financial retry.

This is the prepared-input/retained-result connection, not certification of the
whole endpoint, WFO, multi-TP or venue profiles. Cold output export copies the
requested retained arrays; it is not a zero-copy or speedup claim.

## Executed Evidence

| Gate | Result And Meaning |
| --- | --- |
| Current source/pure roster | 642/642 PASS; exact collected/executed roster, no skipped nodes |
| Architecture | PASS; no threshold changed |
| Previous native outputs | All 20 decoded, copied and pickled losslessly; zero previous account reruns |
| Exact native artifact | Prior default 0.4.4 wheel reused; RECORD/origin/handshake PASS; zero producers |
| New prepared executions | 12 complete accounts, including one explicit reset control |
| Direct versus prepared | Seven complete packets equal their retained direct-native witnesses |
| Remaining controls | Five candidate/window/reset/one-shot executions with independent expected amounts |
| Current saved-packet readback | 12/12 PASS, no account replay |
| Financial reconciliation | Cold exit audit checks all 12 saved packets against the independent prior fill/fee/funding/MTM oracle; result and exact hashes are in the machine index |
| Optimizer / research reruns | Zero / zero |

The first pure attempt stopped after 267 PASS because a legacy-template negative
fixture accessed a missing fake opening field before the intended ingress guard.
That FAIL/log/cost remains unchanged. The fixture was corrected, and the current
642-node roster ran freshly after the source changes; the earlier 267 are not
counted again as current-source reuse.

Independent review additionally found ambiguous adjacent-scalar encoding in the
shared digest. The new V2 builders frame scalar groups, including the economic
pairs `(1.0, 23.0)` / `(1.02, 3.0)` and windows `(1, 234)` / `(12, 34)`, so they
cannot return the wrong cached account configuration or data range. Paired
collision tests now cover both. This lane does not silently change legacy cache
identities: the other shared digest callers still require review before closure.

Trace validation now rejects events assigned to the exclusive end of an earlier
phase, non-fill journal/event contradictions, rejected commands with accepted
submit evidence, and unaccounted missing bar headers. Cancel/amend/replace
acknowledgements keep their distinct native meaning; no raw packet is repaired.

## Financial And Lifetime Controls

All actual controls here are one-symbol, capital 1,000, multiplier 1, leverage 2,
fee 0.0004, slippage 0, with explicitly modeled OHLC/OLHC. They are not market
strategy studies or observed venue matching.

| Control | Expected / Actual Equity | Additional Check |
| --- | ---: | --- |
| Solvent opening exit, score and audit | 998.48 | Fee 1.52, two fills, flat; full output equals direct native |
| Expiry at open / close | 1,000 / 1,004.962 | Zero fills versus one fill; exact declared boundary |
| Funding before tied close fill | 989.92 | Funding 10, fee 0.08, actual residual quantity 2 |
| Parent after earlier high | 1,020.9156 | Child cannot use the earlier high; fee 0.0844, flat |
| Candidate quantity 1 / 2 | 999.96 / 999.92 | Different request identities; actual fees 0.04 / 0.08 and quantities 1 / 2 |
| Reset after cache clear | 999.96 | Explicit reset, prior detached output unchanged |
| One-shot request | 999.96 | Same economics without Python L4 request reuse |
| Local window | 999.92 | Local clocks 10..40, two fills, fee 0.08, flat |
| Audit limit zero | 1,004.918 | Fee 0.082, accounting retained; omitted trace explicitly incomplete |

Genuine opening maintenance/insolvency and solvent gap-exit controls remain in
the 20 reused prior packets and their original direct-native financial proof.
They were decoded again, not newly executed here. There is no new claim of
multi-symbol runtime parity, whole WFO continuity or venue-specific matching.

## Remaining Work And Cleanup

The prepared cache and immutable retained-result consumer are qualified in this
bounded scope. The public/planner/IR/WFO connection, native scoped cancellation,
compiled Numba chronology, public multi-TP, venue profiles, closed-outcome
reporting, original 16.7 performance/soak and final 16.8 artifacts remain open.
The legacy unframed scalar-cache-key finding is explicit remaining correctness
work, not an accepted waiver. No default, old registry, sampler or Ridge change.

Only this lane's registered inactive staging/test scratch is eligible for host
cleanup. Two protected-hash passes retain source/preimages, every packet, prior
wheel, all FAILs and logs. Actual bytes/RSS, accounting audit and host-owner
cleanup are recorded in the linked index and final custody receipt. Cleanup
does not turn the first FAIL into PASS. No CI, push or release is authorized.
