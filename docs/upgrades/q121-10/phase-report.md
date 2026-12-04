# Q121-10 Phase Report

Status: **LOCAL_SCOPED_PHASE_PASS**, conditional on the accompanying terminal
documentation receipt being PASS. No capability/version/publication promotion.
Exact source/artifact hashes and all receipts are in `phase-report.json`.

## Delivered

- Six executable generic policies: level-k BBO, chase, visible slicing, TWAP,
  bracket/OCO and ordered-observation trailing, on the existing Rust financial
  order session. No policy-owned account, fill generator or Python per-quote loop.
- Client received and modeled native-local frontiers stay distinct. Entry demand,
  gross fill lots, exit budgets, pending cancels and actual task completion are
  separate. No implicit market remainder or child-terminal package completion.
- Readonly typed SoA outputs, validity masks and JSON-safe cold summary;
  [view-data specification](view-data-spec.md) and [public examples](policy_examples.md).

## Verification

| Gate | Actual result |
| --- | --- |
| Rust oracle/affected unit integration | 356 passed, zero ignored |
| Public policy/affected Python regression | 1637 passed, zero skipped/errors/failures |
| Source-to-wheel binding | Exact pinned source and retained local CPython3.12 native candidate |
| Retention/input-preparation pilot | 36 matched public cells; actual accounting/task counters agree |
| Observed facts | One retained Q121-09 public slice; BBO and visible slicing only |
| Architecture | Ownership/import boundary gate PASS, no threshold increase |

Historical failures are retained, not rewritten. Review found and closed external
cancel report identity, Definition wakes, catch-up frontiers, canonical rejection
lineage and mandatory wake/match capacity. Rejections before financial commit
preserve account and operation counts. Corrected fixture mistakes are explicitly
identified in the [work journal](work-journal.md).

## Local Cost

One warm-up plus nine samples per cell; six policies x three retention levels x
fresh/reused immutable Python requests. Public p50 spans
**0.698–1.849 ms** on tiny fixtures.
This is descriptive, not a historical speedup/no-regression claim. Per-run cold
lowering still occurs; input reuse is not native prepared-session reuse. Parent
loops require one native batch call/run and no user callback on these static
fixtures. Arbitrary reactive user callbacks remain Python and unchanged.

## Boundaries

Generic native locus is **not** an effective-dated venue-native order API.
No empirical queue/impact/latency calibration or live execution claim. Visible
slicing is not hidden reserve. Spot protection is long-only and nonzero base-fee
protection is guarded; position-short protection has actual-account controls.
Fill-OCO stop protection can wait behind working TP commitments; this gap is
reported, not hidden. Bounded audit truncation is explicit. Entry completion is
not protection flatness, settled assets or package/account lifecycle completion.

Q121-11/12 package/family work, Q121-15/16 installed/render/remote certification
and release are not run or promoted here. Published versions remain untouched.

## Cleanup

Host PID1 `systemd`; 162 processes checked,
zero busy owners, 1177 protected files, zero hash mismatches.
Registered inactive scratch removed; observed free-space delta
**667.76 MiB**. Available disk afterward
**14.68 GiB**; retained lane
**10.34 MiB** before these small terminal reports, below64MiB.
Wheels, failed receipts, source, offline dependencies, primary environment,
private data and unrelated services preserved. Candidate reload requires fresh
extraction from the exact retained wheel; no installed-consumer claim.
