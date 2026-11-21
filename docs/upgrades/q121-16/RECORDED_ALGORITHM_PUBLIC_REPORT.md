# Recorded-Algorithm Public Accounting And Information Frontiers

21 November 2026, baseline `1be353f`.
**TWELVE_PUBLIC_CONTROLS_SCOPED_QUALIFIED; P2/16.7/16.8_OPEN.**
[Admission](RECORDED_ALGORITHM_PUBLIC_ADMISSION.md),
[cold recovery](RECORDED_ALGORITHM_PUBLIC_COLD_RECOVERY.md),
[machine evidence](recorded_algorithm_public_result.json).

## Actual Results

The existing public `QuantBTEndpoint.event_driven(input_mode="orders",
accounting_backend="native_currency_v1", backend="rust")` executed the explicit
`RecordedAlgorithmOrderBundleV2` on exact local native wheel91e5aa78. One
financial owner; no separate fill/PnL simulation, new optimizer or native build.
These are TINY_DOMAIN synthetic-price/caller-recorded controls, not real venue
orders, strategy performance or authenticated observed execution.

| Control | Observed accounting / policy result |
|---|---|
| R01 incremental/native | 3@100 +2@110, actual VWAP104; TP2@114 then stop3@94; cash/NAV19,986, gross-10, fees4, net-14, flat |
| R02S cumulative/native | Cumulative3 then5 with incremental operations+3/+2; logical retry creates no extra fill, fee, inventory or anchor weight; same19,986 |
| R03 cumulative/client | Same finances; bracket activation25 rather than native21, following received rather than available clock |
| R04/R05 score/compact | Same19,986, actual entry/exit5/5 and4original fills, same anchor/quota/runner; optional audit details explicitly absent |
| R06, prefix13 | Quote19,699/base3/NAV19,999; known3, strict-full inactive |
| R07/R08, prefix23 | Both ledger quote19,478/base5/NAV19,978; native knows5/activates, client knows3/does not activate |
| R09, client prefix27 | Same ledger; second details received, knows5/activates at25 |
| R10, later exit prices+1 | Final19,991/net-9; commands through23 unchanged, not a retrospective re-selection |
| R11/R12, partial3 then cancel | Both quote19,699/base3/NAV19,999; strict-full inactive, terminal-with-fill activates18 on300/3, stop90/TP110, target1/runner2 |

Native child IDs100/101/102 and command IDs1000/1001/1002 follow the pinned
existing placement/action counters, not observed-output guessing. All four
original fills of the full controls retain exact signed units and economic /
available / received clocks. Entry actuals, not requested limit120, determine
VWAP and quantity. No campaign is silently flattened at a prefix or horizon.

Twelve completed accounts represent33aggregate original fills across distinct
controls:25rows retained in audit,8only aggregate-supported in score/compact.
Those8are not fabricated per-fill records. Full audit reconciles every wallet
bucket posting, ordered original fill and quote fee. Score/compact compare
terminal wallet/NAV, native counts/state and declared no-flow spot fee residual
with matched audit; they do not independently expose per-fill fee chronology.
The official full_report, show_metrics and cold rebuild agree. Return-panel
performance and closed-action winrate remain unavailable, not inferred from NAV.

## Verification And Failures

49current source/cold nodes:42fixture/source nodes plus7saved-packet oracle
positive/negative witnesses; four separate cold publication witnesses PASS.
Architecture, twelve constructors/capability
preflights, actual public controls and full cold readback PASS. Reported costs
include failed attempts; node repeats are not summed as distinct evidence.
Native257fresh/963reused unit qualification remains its separate earlier lane.

Thirteen financial invocations:12constructed/completed accounts and one R02
pre-account source-order rejection. Its report sequence12preceded later3/4;
the unchanged native guard correctly stopped batch admission before account
construction. A prospective R02S successor changes later sequences to13/14,
not amounts/clocks/accounting. Original input/exception/debit remain; no completed
account rerun. R04's account returned successfully but its audit-only oracle
failed; cold recovery uses that original packet, zero additional accounts.

Also retain initial exact-parent-status preflight failure, two source fixture
failures and zero-account profile-name failure. They are harness/fixture issues,
not deleted, relabeled historical PASS or reported as financial source defects.
Genuine pre-edit images and each narrow recovery are preserved in the lane.

No production/Rust change was needed. Complete native capture maxima125arrays,
45,108Bheader,70,934Brawpacket; full financial JSON maximum3,061B, all within
unchanged caps. Guarded peak RSS180,187,136B and staged scratch6,832,128B;
these are resource observations, not matched speedups. Before final publication,
31guarded commands cost122.95seconds including failures, plus charged metadata /
host closure and the0.776344second initial preflight. Final index records the
entire current ledger and actual host cleanup, without broad cache deletion.

## Scope Still Required

This qualifies the named original-fill/retry/activation/retention/prefix cases.
It does not certify all recorded errors/corrections, callback submissions,
delayed cancel/fill-race or partial TP branches of this V2route. Corrections,
nonzero spot-base fees, immediate/post-only input and unsupported component
combinations still fail closed under the source contract. Venue-attached
activation profiles/Close-All ownership, generic/financial/async action
completion, R04/R05work/performance and final16.8artifact/installed joins remain
mandatory. Generic modeled commands plus caller facts do not establish OKX /
Binance execution equivalence or live reconnect/queue fidelity.

Host PID/FD/maps twice, two inherited hash passes, exact inactive staging /
synthetic cleanup and local commit finish this lane. Preserve all packets,
failures, source, wheels, scientific data/private alphas/environments/offline
dependencies. No CI/push/tag/release/publication/default promotion.
