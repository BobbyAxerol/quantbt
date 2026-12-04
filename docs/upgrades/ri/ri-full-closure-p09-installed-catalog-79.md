# RI Phase 9 installed dossier catalog measurement on Q121 /79

The exact RI core wheel from candidate `1792140` reproduced this
Phase 9 diagnostic workload in six fresh processes. The two profiles
each use two registered 2 MiB synthetic sources, an eligible cutoff and
128 references through `EvidenceCatalog` and `Matrix.assemble`.
One profile stores its payload as a string. The other stores 48,000
records per source. Trailing JSON whitespace fixes the raw byte
length of each source. The matrix selects the same values, and each
profile keeps its own source identities. The qualified wheel, source
digests, fixture generator and individual measurements are retained.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p09) ·
[Machine receipt](ri-full-closure-p09-installed-catalog-79.json)

| Measurement | String payload | Record payload |
| --- | ---: | ---: |
| Aggregate input | 4 MiB | 4 MiB |
| Maximum process peak RSS | 181.2 MiB | 235.9 MiB |
| Median high-water increase at parse, above post-import baseline | 6.95 MiB | 29.18 MiB |
| Median high-water increase after two full detached reads | 6.95 MiB | 63.61 MiB |
| Median parse duration | 30.2 ms | 417.0 ms |
| Median duration of two full detached reads | 0.6 ms | 778.7 ms |
| Matrix bytes, fresh and repeated | 42,502 | 42,502 |

All six probes meet the 256 MiB process ceiling. Both raw cap controls
and the immature-cutoff control stop before the source reader. A
current-hash verification, both matrix publications and each complete
detached read pass exact digest or independent value checks. Mutating
a detached value leaves the catalog unchanged. Matrix digests repeat
within each profile and retain the distinct source identities across
profiles. The high-water values are cumulative within a process and
timings are observations on this host.

The first harness attempt failed because the installed dependency
chain loads the endpoint module during normal imports. Its failure
log is preserved. The verified harness checks that the import set
stays constant through the catalog calls. The workload uses no
financial execution, optimizer calls or independent outcome reads.

Step 41 now has exact installed resource evidence for these two
shapes. Parsed-memory and detached-output limits for wider inputs
remain open with the shared dossier and RI-12 owners. The open
duplicate-key and array-pointer contract, current matched
WFO/reactive/native workloads and external owner gates remain in the
unified plan. The 4 MiB raw input cap covers both profiles and their
memory costs differ.

Final cleanup reverified 28 protected paths and observed 19,509,248
additional free bytes. The disposable wheel installation, four
reproducible synthetic source copies and lane cache were removed.
