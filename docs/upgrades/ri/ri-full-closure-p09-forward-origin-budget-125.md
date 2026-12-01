# RI Phase 9 — Retained Forward comparison byte limit on Q121 /125

Steps 41 and 45 exercise V12-59 through the existing
`ResearchDecisionReport.compare_forward_origins` method. The previous
reader could verify every retained origin before rejecting an oversized
report. The regression reproduced five additional qualifications after
the first two rows were sufficient to prove the cap would be exceeded.

The reader now counts the UTF-8 byte contribution of each canonical
origin row and its array delimiter before retaining it. It refuses
an over-budget array before reading another origin. A second check
applies the exact cap to the completed JSON before immutable record
validation. The accepted schema, origin order, access checks, label
values and public exception are preserved. The regression accepts the
exact cap and refuses a cap one byte below it.

| Registered reader profile | Baseline | Candidate |
| --- | ---: | ---: |
| Full report origins qualified | 128 | 128 |
| Full report canonical bytes | 363,937 | 363,937 |
| 32 KiB cap, origins qualified before refusal | 128 | 12 |
| 32 KiB cap, traced peak Python allocations | 3,026,993 B | 264,055 B |

Both full outputs are identical by byte comparison and SHA-256. Both
budgeted runs return the same refusal on the same input, cutoff and
origin order. The traced peak covers public comparison after opening
the synthetic catalog. Whole-process peak RSS includes fixture
construction and was approximately 176 MiB in both budgeted runs.
The initial benchmark recipe mixed calendar quarters of unequal length.
Its rejected attempt was preserved and the matched recipe uses
128 equal-length quarters.

The nine-module source suite passed 182 tests and failed one Q121
historical-source sentinel. The sentinel expects `endpoint.py` from
the older sealed `952c0dd` transport profile. The checked files are
byte-identical to the RI parent. The cause and hashes are retained,
and the same roster with that test deselected passed all 182 tests.
Q121 owns the disposition of the historical-source check. RI owns the
next exact installed Forward reader qualification and the remaining
matched public workload checks.

Cleanup validated 37 protected digests, confirmed no live owners of
the eight scratch directories, and observed 22,843,392 bytes and
4,787 inodes freed. The first inventory stopped at a pytest symlink.
The completed cleanup checked that each such link resolved inside
its own scratch root. Financial runs and independent holdout looks
remain at zero in this lane.
[Machine receipt](ri-full-closure-p09-forward-origin-budget-125.json) ·
[Q121 /125 installed baseline](ri-full-closure-p12-installed-settlement-dispatch-crossfit-125.md)
