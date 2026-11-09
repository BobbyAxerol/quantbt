# Financial Undefined OOS Continuation

Status: FINAL_SOURCE_REGRESSION_PASS / CARRY_SUCCESSOR_COMPLETED.
This is not the whole Q121-16.3 exit receipt.
The [admission](CARRY_SUCCESSOR_ADMISSION.md) records the later operational
qualification and actual launch; the [exit map](EXIT_GATE_MAP.md) keeps the
remaining empirical and phase-level gates explicit.

## Failure And Diagnosis

Queue v2 stopped after eight applied folds had advanced and the ninth observer
revision had been archived. Its September2022native anchor was trial28,
`funding_lookback=57, entry_bps=0.2`. Observer output was NO_VARIANCE with
30daily observations and no fills; subsequent applied OOS scoring raised
FinancialWfoMeasurementError. Nine revisions are not nine completed applied
folds or a persisted sampler/account checkpoint.

The retained nine eligible pools contain679candidates; the144observer outcomes
are86VALID/58NO_VARIANCE. The original command log records1,152attempts,
679COMPLETE/473PRUNED, but does not replace a complete structured trial ledger.
All original files/failures stay unchanged. The owner approved a fresh Carry-only
successor, preserving all prior cost and keeping completed TA optimizers intact.

## Approved Behavior

See [the amendment](undefined_oos_amendment.md). Default behavior still raises.
The opt-in retains financially valid but mathematically undefined outer-OOS
measurements only after causal selection. It is not IS pruning or a new
objective. Fold/account/params, native NAV, reason, clocks and identities remain;
unavailable public metrics are null. Original financial meta observations retain
NO_VARIANCE/INSUFFICIENT_SAMPLE and generate no valid Ridge training row.
Reports expose full fold denominators and missing-pair statuses rather than
silently treating a reduced paired sample as the entire study.

No account engine, Rust binary, fee, funding rule, TPE, Ridge, selector or trial
budget changes. The new option binds compatibility/provenance, not strategy RNG.
Invalid samples, nonpositive capital, bankruptcy, malformed source/clock evidence,
missing marks/FX and untyped errors remain fail-closed.

## Evidence

| Witness | Result | Scope |
|---|---|---|
| `undefined-oos-unit-01` |206PASS,12.10s pytest |Policy/context/status/identity gates; valid-only RNG/selection; strict JSON evidence and full support denominators. |
| `undefined-oos-native-01` |4PASS,22.98s pytest |Actual native accounts across off/shadow/active;25monthly folds retain one flat origin; no label from that origin; mature history, future mutation and continuous-account replay. |
| `undefined-oos-real-controls-01` |PASS,6original executions,0optimizer attempts |Exact retained ETH public pack, independent wallet/fill/funding oracle, score/audit parity and scorer output at fixed origins0/8. |
| `undefined-oos-final-regression-01` |1,786PASS,0fail/error/skip,15Optuna experimental warnings;425.99s pytest |All financial-WFO tests plus carry/package/orders, transport/observations, sampler continuation, missing-support/runner and intrabar/event mature meta regressions on the final production source. |

These bounded fixtures are not the new28-fold Carry study or a demonstration
of model economic superiority. Native synthetic income facts are explicitly
test controls, not tradable alpha returns. The final broad regression binds
1,653source/test/tool members, SHA256
`e7971f7b29316196cc16521cf9c3856d9988d7beb12df00cd83d90fb6df2337a`,
including the additional exact source-witness guard. It rechecks earlier bounded
unit/native tests, so these counts are not added together as unique coverage.
Earlier receipt/source hashes remain historical rather than silently updated.

The first real control has12fills,31daily observations, finalNAV19997.04019543,
raw daily Sharpe-2.283447980814936 and independent maximum NAV error
3.637978807091713e-12. The failed-origin control has0fills,30daily observations,
NAV20000at every close, no fees/funding and maximum NAV error0. Its Sharpe is
null/NO_VARIANCE, not0; no corruption or missing valuation was found in this
fixed replay. No inference is made about other candidates from that one control.

## Remaining Exit Work

Final architecture/docs-anchor/privacy gates PASS on the same1,653-member
source set (`undefined-oos-final-gates-01`). Host cleanup checks150PIDs and
5,656protected files, with0mismatch/busy owner; removes only registered native
staging/pytest/Numba scratch and observes13,762,560bytes recovered. Source,
artifacts, data, every passing/failed receipt and current environment remain.
Native staging/CMAdependency staging need exact restoration before another run.
See [cleanup](../../maintenance/Q121_16_3_UNDEFINED_OOS_CLEANUP.md).

These admission-time pending tasks are now complete in their approved scope:
source-bound successor admission, fresh Carry Mode4and first Carry Mode5,
full account/readback/support/R/Q synthesis and host cleanup. See the
[phase disposition](phase_report.md). Original failures remain retained; no
automatic retries or full-WFO recovery are inferred.16.4may now proceed to its
separately approved discovery/recipe admission. No remote/publication runs.
