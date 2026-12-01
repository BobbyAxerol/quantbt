# RI Phase 3 — Percentile provider budget and sparse delivery

The public percentile provider used a dense pair count to preflight
every score history. Three authorized fixtures reproduced false
refusals at their exact output size. They contain sparse intervals,
missing scores, and valid observations delivered in reverse effective
order, respectively. Each registers 96 rows and retains zero prior
references.

The provider now searches only valid scores inside the effective
window and earlier delivery frontier, in the original effective
order. The index skips ranges beyond the frontier. The lower bound
charges each real history reference before storing it. The exact
combined byte check still applies to the sealed tape and audit. The
accepted oracle passes at its exact size and refuses one byte below.
The dense reference control refuses before tape serialization.

| Profile | Rows | Prior references | Combined bytes | Baseline / corrected |
| --- | ---: | ---: | ---: | ---: |
| Dense | 640 | 15,060 | 2,868,276 | 425.2 / 315.0 ms |
| Mixed sparse, missing and delayed | 712 | 14,492 | 2,843,637 | 449.9 / 339.9 ms |
| Reverse delivery | 2,048 | 0 | 1,669,166 | 837.9 / 310.0 ms |
| Sparse intervals | 512 | 0 | 423,542 | 84.2 / 67.2 ms |

Both code revisions match independent per-origin reference and rank
checks. Each profile preserves both report hashes exactly. The
timings are single serial fixture measurements, and the whole profile
process reached 198,820 KiB baseline and 200,976 KiB corrected peak
RSS. The source regression suite passed 57 cases. The initial three
failures and both profiles remain available. Cleanup retired 69
reviewed entries, reverified 26 retained hashes and returned 462,848
observed bytes with zero scratch at exit.

Steps 12 and 15 gain scoped source evidence. RI owns the provider
and Phase 12 owns both offline consumers. Q121 /96 retains the /95
packaged code and owns native ingress. The shared plan hunks are
disjoint. Absolute memory bounds for broader retention and wider
provider populations remain open. The audit used zero new finance,
optimizer runs and holdout looks. The existing Phase 12 approval
covers the affected offline distribution recheck.
[Machine receipt](ri-full-closure-p03-percentile-budget-95.json) ·
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p03-percentile-budget-95)
