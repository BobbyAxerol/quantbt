# Relative Stop Expiry And Retention Qualification

21 November 2026. Baseline `4a035ab`; three once-only public financial accounts
on exact native wheel `060028d629ea8792624c71628a7bb4d0e4218caceb4964bc5b4e9adc3c9b45e7`.
This closes the named actual-relative stop-expiry/retention witness, not all
P0--P3,16.7,16.8 or venue-native lifecycle claims.
[Admission](FILL_BRACKET_EXPIRY_ADMISSION.md),
[cold recovery](FILL_BRACKET_EXPIRY_COLD_RECOVERY.md),
[machine evidence](fill_bracket_expiry_result.json),
[plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## Actual Result

| Field | Audit | Score | Compact |
|---|---:|---:|---:|
| Public facade profile | audit | optimize | research |
| Native accounts / original entry fills | 1 / 1 | 1 / 1 | 1 / 1 |
| Closing quote / base | 1,000 / 10 | 1,000 / 10 | 1,000 / 10 |
| Closing NAV | 2,000 | 2,000 | 2,000 |
| Requested NAV snapshots | 76 | 76 | 76 |
| Full report frontiers / last time | 54 / 100 | 54 / 100 | 54 / 100 |
| Actual policy action count / limit | 15 / 16 | 15 / 16 | 15 / 16 |
| Full financial JSON bytes | 349,545 | 349,568 | 349,568 |

The complete requested history buffers match native/public dtype, shape and
bytes, and match across all three retentions. Every requested frontier field
also matches across retentions. Audit retains the fill/journal evidence;
score/compact omit optional audit details, not requested NAV/frontiers.
No performance/Sharpe or closed-action result is invented from terminal NAV.

## Expiry And Termination Are Different

The physical request is the registered G02 successor: entry10at100/time1,
TP4at110, stop6triggered by last90/time4 with limit94 and no sell liquidity.
At the first native-report frontier at5, the stop has expired, TP4 remains
working/reserved, open10, pending stop10 and allocatable6. The TP request's
own GTD remains100; stop expiry does not expire the sibling.

Subsequent same-clock retries still carry stop expiry5 and are rejected.
The existing bounded policy reaches `MAXIMUM_ACTIONS`, explicitly cancels TP
at5 and remains incomplete through horizon100 with ten base units still held.
This is not a terminal TP-expiry or successful fully protected campaign. The
observed cancellation cause, protection deficit and open inventory are retained.
An expired stop is not automatically rearmed with a future expiry.

The initial E01 oracle incorrectly required terminal TP `Expired` at100.
Its full packet was saved before that assertion failed. Source/trace review
proved the explicit maximum-actions cancellation above; six focused negative
tests now distinguish those causes. E01 was cold-audited in place, not executed
again. The original `FAIL_RETAINED_NO_RETRY` receipt remains unchanged. E02/E03
were executed only once, after the corrected oracle passed.

## Coverage, Cost And Limits

Sixteen current source/negative tests and architecture PASS; original ten tests
are a historical subset, not additional distinct coverage. Fresh exact staging,
all-three zero-account capability/constructor gates and full cold comparison
PASS. Three accounts, three original fills,228NAV snapshots and162frontiers;
zero account retries, optimizer proposals, production edits, JIT or builds.

Maxima:169native arrays,57,873Bheader,38,370Barray archive and96,243Bwhole
native payload; full JSON349,568B. The prospective financial1MiB allowance
applies only to these three identities; default256KiB and native caps remain
unchanged. Complete output is retained, without truncation. Native/public
histories and all frontier fields were compared, not merely final equity.

Measured guarded commands before publication45.446851s, including the original
failure and cold recovery; publication tests, metadata and host custody add
cost and are recorded separately in the final index. Timing is not a speedup
claim. Four publication checks, host PID/FD/maps twice, two inherited hash
passes and exact inactive scratch cleanup are required before local commit.
See [cleanup](../../maintenance/Q121_16_7_FILL_BRACKET_EXPIRY_CLEANUP.md).

Venue-attached activation/recorded-report combinations, generic asynchronous
closed-action authority, final P0 supported-matrix reconciliation, R04/R05 and
16.8 remain open. The accepted observed queue/latency/calibration/RFQ limits
are unchanged. No CI, push, release, publication or default promotion.
