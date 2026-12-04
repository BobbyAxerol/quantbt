# RI Phase 9 — Stream verification of retained dossier Markdown

Steps 41 and 45 and Phase 10 step 46 cover the shared cold dossier
reader. It used to retain both `dossier.json` and the complete
`report.md` payload, although only the JSON was returned. Quick
and Research now verify Markdown incrementally through the same
descriptor-relative reader. File length, SHA-256, no-follow, archive
mutation checks and the full aggregate byte debit apply to the whole
member in both readers. JSON parsing and the returned dossier use
the same canonical identity and manifest contract.

The bounded synthetic Quick fixture contains 20 MiB of Markdown and
20,976,495 total committed bytes. Three fresh
processes per arm use the same dossier ID, manifest hash and input.
Median peak RSS falls from 214,244 to 179,632 KiB, a reduction of
34,612 KiB. Median measured read time is 0.119 s before
and 0.062 s after in this fixture. The benchmark isolates
the Markdown verification cost. Large parsed JSON and representative
full-workload timing retain their separate limits.

The regression initially reproduces the unwanted Markdown payload
read. It then passes at the exact byte budget and refuses the
one-byte-short budget, bad content and linked root. All 60 affected
source cases pass across Quick, Research, publication and archive
readers. Cleanup verifies 18 paths and reclaims 26,787,840 observed
bytes from the exact scratch root.

RI owns the dossier reduction. Q121 at `fb8e8ba` owns placement and
native restore. OMA at `a00cc82` owns its own policy and runtime checks.
Their committed and working source changes are disjoint from the three
affected RI paths. The exact installed application on Q121 /137
is pending. The duplicate-key and array-pointer decisions remain
with the shared catalog owners.
[Machine receipt](ri-full-closure-p09-dossier-report-stream-137.json) ·
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p09-dossier-report-stream-137)
