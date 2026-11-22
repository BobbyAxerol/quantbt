# Current Core Artifact Qualification

22 November 2026 UTC; baseline `358d085`, existing Q121-16.8 A/B/E/F.
**Local producer/source/RECORD/privacy PASS, not installed or release-ready.**
[Admission](FINAL_CORE_ARTIFACT_ADMISSION.md),
[machine index](final_core_artifact_result.json),
[scope lock](COMPLETION_SCOPE_RECONCILIATION.md).
No SDK/Rust/default/alpha/methodology change, financial execution, proposal,
optimizer, remote CI, index upload or publication in this lane.

## Exact Source And Artifacts

The historical N05core has487package source/resource members. The current
inventory has632:145added,77changed,410unchanged,0removed. The old wheel and
its receipts are not renewed. README/CHANGELOG are changed package metadata;
pyproject, MANIFEST and LICENSE bytes match that historical producer. Rebuilding
the core is justified; all457Rust pins still match the selected native build,
so no native rebuild is justified.

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| Current core1.2.1wheel |`3d7fce69c364742c11151752c7a8ac23818e8cbc8bcb3ad76d1138993e30041f`|2,027,824|
| Current core1.2.1sdist |`a64374d76444466cfd685b17c615b420bdecafc57d960b023fa960da5576b081`|1,725,159|
| Wheel rebuilt once from that sdist |`3d7fce69c364742c11151752c7a8ac23818e8cbc8bcb3ad76d1138993e30041f`|2,027,824|
| Reused native0.4.4 |`315fd984ec4b5c9bf869c65d21dbf182e22f2cd2d4d25e30edc33d8512af3fee`|Existing protected distribution|

One producer sequence only: source wheel, source sdist and exactly one rebuild
from that sdist. Both wheel ZIPs, including RECORD, are byte-identical.
Builds used the existing setuptools82.0.1/wheel0.46.3 copied by hash to owned
scratch:439read-only offline input files,3,462,842bytes before staging. The
historical helper's fixed SOURCE_DATE_EPOCH is reproducibility input, not the
actual build date. No new environment or package download was needed.

Actual metadata is core1.2.1, Python>=3.11,<3.14, exact platform-marked native
0.4.4dependency. The core tag is `py3-none-any`; the selected native artifact is
local CPython3.12/manylinux2_34/x86_64. Those metadata constraints do not prove
remote3.11/3.13, other glibc/OS combinations or public-index installation.

Two registered official PyPI JSON GETs returned404,24bytes each, before build.
This records absence **at those checks**, not a lasting reservation or permission
to publish. Request/response hashes and UTC are retained; no retry/credentials/
artifact download. Publication still requires separate approval and revalidation.

## What Was Verified

- Final source/resources and five package metadata inputs were sealed before
  producer work. All632members match both wheels and sdist exactly.
- Whole member rosters, safe paths, source bytes, METADATA and every wheel
  RECORD row/hash/size/ownership were checked, then independently cold-read.
- Sdist metadata/allowlist and the rebuilt wheel match; neither a source-path
  fallback nor an installed package was used as a substitute for archive proof.
- Privacy checks cover allowed package paths, credential-like content and an
  exact-payload denylist from26local alpha files. Zero matches; code/names stay
  local. This is not a semantic proof that arbitrary transformed private code
  could never leak. No private alpha or research data entered the archives.
- Existing native successful default offline build/output seal, all457source
  pins, native RECORD and exact wheel bytes match. No runtime/session was called.
- Fifteen named harness checks and27pytest package/metadata negatives PASS;
  architecture, docs/anchors and whitespace PASS. These are not42financial or
  installed capability tests. No skipped/failed pytest node is counted PASS.

Independent review of the actual archives/source/native pins found no blocker
in this producer-only scope. Its diagnostic output also exceeded its4KiBcap;
retain that procedural exception, not an old-cap PASS or new runtime test.
The main cold command separately has an enforced512MiBRSS/180second guard.
Terminal host custody is required by the machine index. A correctly built
artifact alone does not close public/installed/observed/empirical requirements.

## Documentation Corrections

README/changelog/migration no longer say all native-currency WFO is unsupported.
The separate `FinancialWfoProviderV1` route builds actual native requests with
explicit opening/closing/daily-grid/economics identity and versioned scoring.
Independent diagnostic accounts and carried deployment remain distinct.
Ordinary financial envelopes do not activate WFO; Mode2financial execution and
diagnostics-first financial Mode5 remain unsupported. No terminal-NAV Sharpe,
fabricated price/FX, implicit flattening or automatic recipe promotion is added.

The README also links the qualified modeled multi-TP/runner and separate
actual-fill/Close-All profiles without claiming partial-book execution or whole
venue equivalence. This lane does not change their implementation or replay
their already-completed accounts.

## Coverage Is Not Inferred From Packaging

The retained310-ID sets agree. The detailed guide provides96distinct original
WP IDs, six per phase; both rosters are now joined to immutable source hashes.
The old overlay's157rows with named witnesses and153other rows are **not**
310requirement PASSes. No whole-requirement status is promoted by this producer.
The five manifests, source/applicability joins, accepted profile dispositions
and affected installed proof remain separate final acceptance work.

The read-only metadata sidecar initially repeated the old blanket unsupported
financial-WFO statement, then withdrew it after checking the current provider
scope. Its first inspection exceeded its output allowance; retain that review
exception, not a runtime/benchmark PASS. Current claims here rely on source and
actual artifacts, not that stale statement.

## Cleanup And Next Required Work

Only the registered ignored disjoint build/test scratch is disposable after
host PID/FD/maps and two full inherited protected-hash passes. Keep all three
current core artifacts, native distribution, source/preimages, full producer
logs/receipts, denylist hashes, old FAILs, data and active offline tooling.
Terminal custody reports actual reclaimed free bytes and retained/inode counts;
the source artifact receipt does not certify a removed environment as installed.

Next within the existing16.8scope: two isolated outside-checkout consumers from
wheel and sdist-built wheel with exact native origins; affected public routes,
non-null JSONL/typed Parquet, financial WFO, Mode4/5/report/APF/CLI/plots; then
310-record/96-WP/five-manifest reconciliation and owner handoff. Reuse unaffected
long-study evidence; no P-TA/P-EXEC/Carry optimizer replay or new research.
Keep historical INCONCLUSIVE/UNKNOWN/unsupported fidelity visible. No whole
phase, portability, release-ready, CI, tag or publication claim.
