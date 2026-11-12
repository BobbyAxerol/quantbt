# Q121-16.5 - Source Bound Breakdown Result

## Current Disposition

**Seven declared wire domains fit; qualification remains incomplete.**
The [approved proposal](COMBINED_BOUND_DIAGNOSIS_PROPOSAL.md),
[registration](COMBINED_BOUND_REGISTRATION.md) and
[source/math proof](COMBINED_BOUND_SOURCE_PROOF.md) keep every output cap and
audit field. The owner separately approved retained evidence **2.25 MiB**;
this is not a change to 256 arrays / 256 KiB header / 4 MiB output limits.

No native/account, market-payload decode, build, network, optimizer, CI, release
or phase 16.6 ran. Accounting, risk gates, fees and public endpoints are
unchanged. See [machine facts](combined_bound_result.json) and
[host cleanup](../../maintenance/Q121_16_5_COMBINED_BOUND_CLEANUP.md).

## Measured Source-Domain Bounds

Both guarded diagnostic commands completed and retained full per-field JSON
tables, losslessly gzip-compressed, before any capture test. Baseline table
835,687 bytes is retained in 72,915 gzip bytes. Nested rows overlap; table
columns distinguish standalone subtree bounds from additive sibling counts.
These numbers are **upper bounds**, not observed native output sizes or runtime
speedups.

| Case | Old header upper | Refined header upper | Headroom below 262,144 |
|---|---:|---:|---:|
| D01N | 261,173 | 201,610 | 60,534 |
| D04 | 329,109 | 239,670 | 22,474 |
| D05 | 329,109 | 239,670 | 22,474 |
| D06 | 307,962 | 249,258 | 12,886 |
| D07 | 310,474 | 251,006 | 11,138 |
| D08 | 370,812 | 253,800 | 8,344 |
| D09 | 378,812 | 258,736 | 3,408 |

All seven keep 200 arrays; array/NPY/archive/encoded byte and depth constraints
also fit. Refinements are the exact existing indent=2 JSON overhead, a checked
two-escape Debug-text domain, the proven 36-byte early-rejection catalog and
null trace-reason items only in exact trade-only non-atomic plans. Every trace
row remains. `carry_outstanding` remains present with its original count bound;
pending positions/reservations are not erased.

The static audit found a **65-byte** report rejection reason, disproving a
blanket 64-byte assumption. Report/atomic reasons retain 128 and the transitive
source closure is explicitly **unproven**. Seven provisional certificates have
`declared_output_bound=true`, `actual_source_certified=false`,
`complete_output_bound=false` and native unauthorized. Declared fit is not
actual-emitter/native conformance. See the named obligation in machine facts.

## Interrupted Pure Qualification

Source seal and collection PASS; **167 cases collected**, with 138 previously
passed cases admitted for explicit reuse. The pure process hit its remaining
**10.586602-second** time guard; RSS was below its limit (247,996,416 bytes /
512 MiB). The failed receipt records SIGKILL/returncode -9 and 11.381889 seconds
through shutdown/final accounting. This is an operational time-budget stop,
not a reported assertion or account divergence.

The log has progress markers but the command did not finish JUnit or its final
case-result artifact. Therefore **no new cases from that interrupted command
are promoted to certified PASS**. The 167 cases remain unqualified for this
attempt; positive full-packet D04, final certificates and architecture are not
completed. All old failure receipts remain unchanged; no automatic retry.

Budget accounting retains the guard/shutdown overrun: final source-stage cost
with the 30-second allowance is 51.795287 seconds versus its 51-second planned
grant. Original 180-second allocation upper remains 179.832957 seconds; total
source upper is **766.527373 / 900 seconds**, native debit unchanged at
577.6772434144054 seconds. No failed gate is reclassified as PASS.

## Next Decision

Final read-only metadata/syntax checks reconcile all 1,278 source pins, 15
source-lane evidence hashes and the lossless baseline table. Scoped Markdown
links/anchors and `git diff --check` PASS. These checks do not execute domain
tests, certify interrupted cases or replace architecture qualification. The
unrelated pre-existing owner edit in the unified plan remains outside staging.

The owner was asked for a [separate bounded successor](COMBINED_BOUND_QUALIFICATION_SUCCESSOR_PROPOSAL.md): durable per-node report
custody, source-matched collection/evidence reuse, remaining qualification and
architecture/cleanup, at most 90 additional seconds inside the existing
900-second total source cap. At this report's initial publication that grant
is pending, not automatically activated. It must preserve this failed attempt,
retained/output caps and zero native/account scope. A plain progress-dot count
is not a substitute for durable node receipts.

Q121-16.5 remains **OPEN**; reason-source closure and actual combined native
conformance remain separate from synthetic packet proof even if pure later passes.
