# Mode1 Regression - Read-Only Remeasurement Inventory

15 November2026UTC. Read-only sidecar review; no source patch, benchmark,
optimizer/account, build or network. This is not a runtime admission.

The regression is the complete `wfo_mode1` factory in
[public15_cases](../../../tools/q121_runtime/public15_cases.py), not the later
six fixed-profile accounts. It uses4,096synthetic daily BTCbars2020--2031,
global `mode_1_decay`,365Drolling IS/four semi-yearly folds,16legacy TPEattempts,
seed731, amplitude0.2/0.4/0.6/0.8and period5/10/20/40. Retain Rust targets,
`signal_notional`, execution/prepared reuse off, full trial ledger/compact finance,
capital20,000/leverage3/MM0.005/allocation1,000/fee0.0004/fee-rate0.0002/
slippage0.0001/funding and pyramiding. Contract SHA:
`7c23bd73502ee4e75d031e1633565db894de0ce9a3ac3f3d83b969f97ec7d596`.

Original B0/B1/B2p50:0.750992147/0.8387321035/0.831016788s. B2/B0ratio
1.1065585589938265,95%CI[1.0666042641018658,1.1532912881398423]; p95ratio
1.1166564445179743/RSS1.0107442306784753. Latency REGRESSION, overall
INCONCLUSIVE because callbacks/commands/fills were missing in all20pairs.
The[original report](N04_FINAL_PERFORMANCE_REPORT.md) remains unchanged.

Preserve[statistics](../../../tools/q121_runtime/night167_statistics.py): three
warmups,20measured warm and five fresh-process cold calls per arm; fixed
alternation, paired nonwrapping blocks4,16,384PCG64draws/seed731, linear quantiles,
two-sided95%per-cell CIs. Quantile ratios, not quantiles of individual ratios.
PASS needs p50point/upperCI<=1.05, p95<=1.10, maxRSS<=1.10and complete same-work
support; no trimming, threshold relaxation or post-outcome extra repeats.

Minimum prospective roster: B0published1.2.0/0.4.3, exact original ENTRY/B1source
plus e54cdfb1native, and fresh CURRENT plus1913a40native.84public calls/
1,344proposal slots, not a certified account-start count. Restore ENTRY only
from exact retained manifest/source identity; cleanup removed its staging.
The[zero-stale helper](TRADABILITY_FAST_PATH_REPORT.md) and
[profile controls](MODE1_SCORER_PROFILE_REPORT.md) are not new matched timings;
the latter used e18239bc native, not current1913a40.

Before admitting this cell, complete applicable physical-owner/whole-WFO work
joins and explicit B0same-work measurement support. The old extractor cannot
manufacture missing counters. A latency PASS alone cannot close the overall
gate. Reuse old artifact/source proofs where exact; never reuse old samples as
fresh matched pairs. A new controller must prospectively bind artifacts,
source/data/factory/statistics, resources/output/time, failure custody and cleanup;
old night-controller paths/clocks are expired. No benchmark is launched here.
