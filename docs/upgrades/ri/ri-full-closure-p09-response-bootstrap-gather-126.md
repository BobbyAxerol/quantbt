# RI Phase 9 — Bounded response bootstrap gathers on Q121 /126

Steps 41 and 45 exercise V12-59 through the public development response
reader. Its fixed-fit paired bootstrap uses the existing seeded index
generator and work cap. The previous reducer gathered all three loss
contrasts for every sampled group and draw in one temporary array.
The dedicated regression measured one 23,040,000-byte gather with
40,000 draws and 24 evaluation groups.

The reducer now gathers contiguous batches of draws, with at most 2 MiB
per gather under the registered support limits. It writes each per-draw
mean to its original row in the draw-means array. The final quantiles
use the same complete draw roster. The bootstrap methodology, order of
draws, loss contrasts, precision, targets and report fields are
unchanged.

| Matched public profile | Exact retained result | Traced peak before | Traced peak after |
| --- | --- | ---: | ---: |
| Response v1, 256 draws and 24 groups | 11,491 bytes, identical | 1,767,578 B | 1,803,455 B |
| Response v2, 87,381 draws and 24 groups | 20,290 bytes, identical | 69,479,771 B | 21,883,254 B |

The larger case uses 2,097,144 index cells, a partial final block
and nonconstant paired losses. Whole-process peak RSS in that matched
run fell from 250,736 to 204,540 KiB. The small profile adds a
35,877-byte traced allocation. The full index matrix and per-draw
means remain bounded by the existing work cap and contribute to the
overall peak. The 2 MiB figure applies to the temporary gather.

The new regression checks the gather ceiling and coverage of every
registered draw. All 45 tests passed across response, similarity,
provider, APF bootstrap and cross-fit. The first trial of the
instrumented test counted two unrelated quantile accesses, which the
final meter excludes by recording three-dimensional gathers. Both
failure records and the exact baseline bytes are retained.

Cleanup reverified 32 digests and observed 1,294,336 bytes freed after
checking host ownership, with zero scratch remaining. RI owns the
read-only reducer and its installed rerun. Q121 retains the separate
producer receipt and account gates.
[Machine receipt](ri-full-closure-p09-response-bootstrap-gather-126.json) ·
[Previous installed candidate](ri-full-closure-p12-installed-cumulative-forward-126.md)
