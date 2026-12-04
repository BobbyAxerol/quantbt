# Detached recorded fill correction and expiry settlement

The `/122` installed pair refused four otherwise valid recorded corrections
at a detached V6 cut. The old guard treated a replacement for a pre-expiry
fill as new post-expiry trading. It also checked a later payment against the
pre-correction claim when the pending receivable became a payable.

The capability `financial_imported_correction_history_v1` binds the original
native operations and execution links to the sealed working-order handoff.
The existing correction code reads those facts in a private revised view,
then commits only the successor's actual correction and signed claim delta.
The predecessor keeps its original fill, booked funding, expiry fixing and
cash already paid. The cash and order audit links retain the original IDs.
The FX report prices the revised fee against the original fill's observed
fixing. The successor still receives the correction at 24 and the payment
at 28. The actions close at 32 and 33.

| Control under isolated and pooled cross | Outstanding claim at 21 | Outstanding claim at 23 | Settled claim total | Net PnL in reporting counts |
| --- | ---: | ---: | ---: | ---: |
| Initial receivable, 5 already paid | 11 | 3 receivable | 8 | -27 |
| Overpayment after revision, 8 already paid | 2 | 3 payable | 5 | -36 |

Both outcomes match the uninterrupted books at 35. Each records two closed
actions, allocated fees of 12, allocated funding cost of 14 and a win rate
of 50%. The new journal contains neither the predecessor's fill and expiry
nor its booked funding. Its two new nonzero fills are the actual conversion
operations. A correction with missing authority or a different fill target
leaves the append checkpoint and the outstanding claim unchanged. Payments
that follow an eligible correction are checked against the actual signed
claim as each payment dispatches.

## Local qualification

Six focused source cases passed. They and twelve same-owner settlement
regressions also passed together on source. The direct installed wheel
passed 155 cases. The independently built sdist wheel has the same bytes
and native pair. It was installed in a fresh target, all members and imports
were verified, and the full direct-wheel regression was linked by its exact
inputs. Fresh installed processes restored two corrected claim checkpoints
and one prior `/122` checkpoint. The `/122` native wheel refused the new
correction authority through both entry points. The Rust suites passed
1,095 tests, with 12 ignored. The module ownership gate passed.

The first candidate exposed a missing historical execution link in the
required audit after the money committed. The final candidate passed that
same audit. The package comparison initially omitted two packaged benchmark
files. The final comparison validated those files and reused the exact
existing wheel and sdist without rebuilding them. Both initial outcomes
remain in the evidence.

Cleanup confirmed 17 temporary roots absent, reclaimed
307,503,104 bytes of compiler scratch on tmpfs and
2,383,872 bytes from the identical wheels on disk. It
verified 1,947 retained hashes before and after cleanup.

## Scope

The detached proof covers the recorded V6 working-order authority for
incremental reduce-only positions, an expressly authorized historical fill
correction and a partially paid linear futures claim under both margin laws.
General correction authority for fully terminal histories and already settled
claims, arbitrary async/partial-liquidity execution, shared strategy/package
ownership, native margin, FX, hedge and durable outcome remain open. The old
Rust boundary remains missing evidence. Nautilus remains opt-in for owned
stops. OHLC/OLHC remain declared simulation paths. Q121-16.7 and 16.8 remain
open. CI and release await approval. [Structured result](imported_modeled_correction_result.json).

[Completed expiry correction successor](IMPORTED_COMPLETED_CORRECTION_REPORT.md).
