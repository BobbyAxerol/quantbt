# Arbitrage Capability And Account-Profile Reconciliation

17 November 2026 UTC. **SOURCE_METADATA_PASS / INSTALLED_CORE_PENDING /
Q121-16.7_AND_16.8_OPEN**.
[Admission](ARBITRAGE_CAPABILITY_RECONCILIATION_ADMISSION.md),
[machine index](arbitrage_capability_reconciliation_result.json),
[cleanup](../../maintenance/Q121_16_7_ARBITRAGE_CAPABILITY_CLEANUP.md).

## Finding And Correction

The actual routed controls correctly rejected a valid `SpotPerpCashCarrySpec`:
it requires a spot leg, which the legacy linear account cannot execute. The
public capability matrix and adjacent documentation nevertheless advertised
legacy event/vectorized execution. This was a metadata defect, not permission
to substitute linear exposure for spot or bypass native-currency accounting.

The matrix now labels that legacy spec `schema_only`, names the existing explicit
`native_currency_v1` `FamilyExecutionSpec` route, and states that no automatic
translation occurs. Five supported legacy rows explicitly require linear legs
and zero borrow/yield. Nautilus validation is not venue execution; calendar
expiry metadata is not native settlement. README, endpoint guide and factory
docstring agree with those limits. Public row names and unaffected statuses are
preserved; changing one returned matrix cannot mutate later results.

Only the matrix body and `arbitrage` docstring changed in package source. An
independent whole-endpoint AST exclusion hash matches the original baseline:
`98b656fd9d9d5d2037f9cc97bf3d701f9af93ebad914311b98acc5fccf6786db`.
Execution/account validation, defaults, clocks, sizing, fees, lifecycle,
samplers, selectors and Ridge remain unchanged.

## Verification And Retained Failures

- Actual public red witness failed on old `supported` versus required
  `schema_only`, as intended; its FAIL receipt is retained.
- 19 valid source nodes: 13 public contracts, two documentation checks, original
  preimage/row-roster checks and two existing public matrix tests. The successor
  reused 15 unchanged PASS and ran four remaining nodes; no skipped nodes.
- Architecture and scoped qualification PASS. Existing valid spot schema and
  exact native-currency/borrow/yield rejection code, field and details remain
  unchanged. These tests prohibit financial execution and disable JIT.
- Two helper failures exposed missing documentation pins, not financial drift.
  All seven original preimages now bind to inherited authority or three exact
  audited Git documentation blobs. Source/plan/evidence have no Git fallback.
- Initial host cleanup refused an overlapping additions/change delta before
  deletion. A private cleanup-only successor fixed that merge, preserved FAIL,
  rebound the 19 nodes without rerunning them and passed fresh host custody.

The prior 876 routed accounts and 146 profile rejects are reused only within
their unchanged execution-source/declared metadata-only scope. They are not new
executions or a whole-WFO certificate. This lane made **zero financial, native,
JIT, optimizer, fit, build or benchmark calls**; no timing speedup is claimed.

## Resources And Next Gate

Guarded commands including failed helpers: 18.916192 seconds; maximum sampled
RSS 205,492,224 B. Failed cleanup command adds 7.467507 seconds, rebind 0.730441
seconds and successful cleanup 13.159096 seconds. Publication/final verification
and control reads are additionally booked within the original 600-second cap;
no reset or retrospective PASS. Retained before publication: 6,279,168 B /32 MiB.

Host cleanup checked 163 PIDs and 61,460 protected files, with two authorized
source/plan transitions. Only empty synthetic test directories were removed:
zero files/links, scratch zero. Observed free delta was **-172,032 B**, not a
positive recovery; final free 5,862,961,152 B and 5,875,214 inodes. This is separate
from the earlier owner-approved 429-group historical dedup.

Changed package metadata invalidates carrying the old core wheel's certificate
forward as current source. Final core wheel/sdist/installed consumers belong to
16.8. Rust/artifact inputs are unchanged, so no native rebuild is warranted for
this correction alone. Remaining owner lifetimes, full-WFO/scoring joins,
cancel/reset/soak and strict matched-performance gates remain open. No push, CI,
release, capability-fidelity promotion or phase completion is authorized here.
