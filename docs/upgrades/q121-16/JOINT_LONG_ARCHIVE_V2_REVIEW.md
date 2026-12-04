# Joint Long Archive V2 Independent Source Review

Review boundary: worktree changes relative to `d809979`, with the parent's
subsequent private-reader compatibility recovery observed during review. This is
static source inspection only. No import, test, decode, financial invocation,
native call, build or network request was performed by this reviewer.

Disposition: ONE INDEPENDENT P2 FINDING; NO LONG-OUTPUT OR RSS ADMISSION.
The parent's collection-import and private `_Reader` schema recoveries are
already owned and are not counted as new findings below. Their qualification
results must come from the parent's receipts, not this review.

## 1. Independent Finding

### P2 - Writer Can Commit More Logical Arrays Than Its Reader Accepts

Locations:

- `tools/q121_runtime/joint166_archive.py:142`: every logical array increments
  `array_count`, including an empty array with no segments.
- `tools/q121_runtime/joint166_archive.py:145`: an empty array publishes no
  chunk, so `max_segments` does not bound the number of logical empty arrays.
- `tools/q121_runtime/joint166_archive.py:234`: the writer stores that count
  and can publish COMMIT without applying the reader's logical-array ceiling.
- `tools/q121_runtime/joint166_archive.py:368`: the reader requires
  `array_count <= ARRAY_CAP * limits.max_segments`.
- `tools/q121_runtime/joint166_archive_v2.py:28`: the metadata envelope itself
  adds one more logical array, independently of arrays described inside it.

Concrete small source-derived case to register as a pure test, NOT executed here:

```python
value = SimpleNamespace(
    native=SimpleNamespace(empties=[np.empty(0, dtype="uint8") for _ in range(512)]),
    metadata={},
    observation_history=None,
)
limits = v2.Limits(max_segments=2)
```

The 512 original arrays have zero chunks. Their fixed, shallow descriptors fit
in a single default 1 MiB metadata chunk; that chunk and the root consume the
two allowed segments. Metadata adds logical array ID 512, producing
`array_count=513`, while the reader allows only `256*2=512`. The writer has no
corresponding count guard before manifest/COMMIT publication. Consequently,
otherwise complete, small, bounded custody can be returned by the writer and
then rejected by the required cold readback at the roster check.

This is not a demonstrated financial false-PASS: cold readback rejects it. It
is a supported-input writer/reader mismatch that can unnecessarily strand a
completed result in uncertified custody. V2's larger metadata representation
makes segment-free descriptor growth more practical; it must not be assumed
that a per-packet array cap automatically bounds all logical views.

Minimal recommendation: align writer admission with the existing reader ceiling,
including the V2 metadata array, before COMMIT. Prefer an early count check where
possible so failure custody is available without creating an unreadable success.
Do not weaken orphan/reuse validation or silently drop empty arrays. An alternative
explicit logical-array budget would need its own versioned contract, not an
unreviewed relaxation of the existing reader.

Focused boundary tests: 511 empty source arrays plus one metadata array must
round-trip at the current ceiling; 512 plus metadata must either round-trip
under an explicitly compatible contract or fail before COMMIT with preserved
intent/error custody. Assert exact counts and segment count, not just an error
message. Use synthetic provenance; no financial account is needed.

## 2. V1/V2 Separation

The reviewed public boundary is explicit rather than heuristic:

- V1 `write_output/read_output` fix V1 schema and exact `Limits` type:
  `joint166_archive.py:191` and `:343`.
- V2 entry points fix V2 schema, exact V2 limits and the metadata codec:
  `joint166_archive_v2.py:52` and `:58`.
- The shared reader validates the manifest schema and exact limits-key roster
  before constructing limits, then checks the canonical intent bytes and
  matching schema/manifest COMMIT: `joint166_archive.py:358`, `:364`, `:378`.
- Segment and array tags use the selected dialect, not a permissive cross-version
  match: `joint166_archive.py:276` and `:328`.

The parent's recovery restores a V1 default only on the PRIVATE `_Reader`
constructor used for partial-custody inspection. The public `_read_output` passes
its already validated schema explicitly at `joint166_archive.py:383`. That is not
a public unknown-schema fallback. Retain the cross-reader negative tests.

## 3. Metadata And Numeric Losslessness

V2 stores the already captured complete tree, not a projection or alternate
financial result. Capture, audit columns and native/public history traversal
remain shared. `joint166_archive.py:226` captures and depth-checks the original
tree; `:229` serializes it, then V2 wraps those exact bytes.

`joint166_archive_v2.py:26` checks the separate decoded metadata limit and emits
uint8 chunks. Its root descriptor declares schema, encoding and byte count.
At `:32`, the reader checks the exact wrapper roster, byte count, dtype, shape
and C-order before shared hash/length-checked array reconstruction. At `:47`,
strict JSON rejects duplicate keys, non-finite JSON constants and non-object
roots, and canonical re-encoding must reproduce the original bytes. The shared
tree depth/tag/error/audit validation then still runs.

This preserves lists of issues/reasons, nulls, scalar types supported by the
existing tree codec, future controller budget fields and both history views.
Numeric buffers retain dtype, endian, shape, ordering and exact bytes; nullable
int128 remains the existing 16-byte column representation. No int64 narrowing or
new object/pickle encoding was found. Existing tuple/list normalization belongs
to the original capture contract; V2 does not newly promise Python object-graph
identity preservation. Non-finite scalar JSON remains unsupported as before;
NaN payloads inside numeric arrays are a different, byte-preserved case.

## 4. Custody, References And Ownership

No independent relaxation was found in these source paths:

| Obligation | Reviewed source |
| --- | --- |
| Create-only intent and immutable binding/provenance snapshot before getters | `joint166_archive.py:217`; `limited165/packets.py:79` |
| Exact actual-native root required, including rejecting missing owner | `joint166_archive.py:62` and `:225` |
| Per-segment hash, predecessor chain, index and payload roster | `joint166_archive.py:266` |
| Per-chunk dtype/size/raw hash and whole-array byte hash | `joint166_archive.py:307` |
| Metadata array cannot silently reuse another logical array ID | Shared reader `array_ids`, then `joint166_archive.py:400` |
| Complete segment/array consumption and no orphan files/blobs | `joint166_archive.py:400` through `:404` |
| Readonly primitive storage and no pickle/object decoding | `joint166_archive.py:338`; `cold164/packets.py:30` |
| No symlink/path traversal through archive/store readers | `joint166_archive.py:50`; `campaign164_store.py:50` |
| Supplied exceptions/getter errors cannot claim complete output | `joint166_archive.py:238` and `:396` |
| Writer failure markers dominate surviving manifest/COMMIT | `joint166_archive.py:156` and `:350` |

The metadata array and ordinary arrays use the same unique-reference tracking,
so adding metadata does not inherently bypass orphan or reused-reference checks.
Identical encoded blobs may still share a physical content-addressed file, but
logical arrays remain separate and are charged separately. Immutable byte-backed
arrays do not imply immutable dictionaries/lists in the reconstructed cold tree;
that was not the pre-existing output-object contract.

Actual-native class spelling and writer origin are not financial proof. In
particular, the saved-packet repack test correctly uses `synthetic_test` with a
source-manifest pin rather than claiming its cold namespace is a new native owner.

## 5. Caps And Failure-Path Limits

V2's 512 MiB value is an OPT-IN decoded account-aggregate ceiling, not a new
default: it inherits the 128 MiB default. Encoded aggregate/store remain at most
128 MiB; original shared per-blob constants remain 192/128 MiB. The 256-array,
256 KiB combined header and 4 MiB packet checks are still shared. Global
intent/manifest/root-descriptor/COMMIT remain under 256 KiB. Large decoded JSON
has a separate explicit limit, at most 64 MiB; it is not being represented as a
256 KiB decoded header. Metadata chunk bytes and their records are charged to
the aggregate alongside ordinary arrays.

Resource caveats, NOT additional findings of successful unsafe acceptance:

- The complete captured tree is serialized before `_encode_tree` checks its
  metadata size (`joint166_archive.py:229`; V2 `:27`). The reader reconstructs,
  copies, parses and canonicalizes it (`joint166_archive_v2.py:45`). Neither
  storage ceiling proves peak RSS; 64 MiB of JSON can expand substantially.
- Both histories and full audit-row reconstruction remain present. V2 is not
  immutable-view dedup or a streaming native getter API.
- `max_metadata_bytes` bounds successful V2 tree payloads. Shared failure custody
  at `joint166_archive.py:163` can retain a larger partial tree, inline or as
  separate bounded arrays, while requiring the original owner and denying
  complete output. Its receipt files are not the successful manifest's D/E
  ledger. Admission must reserve explicit failure-sidecar/partial-custody space;
  do not claim the success ledger is an absolute all-files failure footprint.
- A post-publication fsync exception can leave COMMIT present. Safety is the
  dominating failure marker and rejected readback, not an unconditional promise
  that COMMIT can never exist on a failed write. Preserve that existing test.

No complete five-account raw/encoded/header/segment/RSS bound is certified here.
The larger decoded ceiling alone does not prove that long output fits, that
compression keeps encoded output below 128 MiB, or that native snapshot/cell
budgets admit all requested observations.

## 6. Focused Test Recommendations

The inspected new test file already authors parity/layouts, growing metadata,
above-old-ceiling aggregate readback, cross-reader/type rejection, malformed
metadata descriptors/JSON, metadata overflow, getter/exception retention,
create-only/orphan-root checks, global binding budget and four saved V1 repacks.
These are authored controls, not reviewer-run PASS claims.

Prioritize the following small source/cold additions after the sealed lane stops:

1. Logical-array writer/reader boundary from finding 1, counting metadata itself.
2. A metadata payload spanning at least two chunks, with exact full-field
   round-trip and a positive unchanged baseline. Then independently remove,
   corrupt, reorder or reuse a later metadata segment and require fail-closed
   readback. Small declared chunk sizes avoid a large fixture allocation.
3. Re-signed metadata descriptor aliasing an ordinary array ID, self-reference,
   and removed ordinary array descriptors leaving orphan data. Keep all other
   hashes/counts/rosters internally consistent until the intended rejection.
4. V2-specific missing COMMIT, orphan blob/segment and unsafe-path checks. The
   test named `test_create_only_and_missing_commit_or_orphan_fail_closed` at
   `test_joint166_archive_v2.py:184` currently tests create-only and an orphan
   root file, not removal of COMMIT. V1 coverage is useful but not that V2 case.
5. Interrupted metadata-chunk publication and post-COMMIT publication failure:
   retained segment refs, original-owner requirement, failure dominance, no
   successful cold qualification and explicit failure-storage debit.
6. V2 exact actual-root/missing-owner negatives and nested supplied/getter-error
   attributes containing arrays. Reuse unchanged shared-code proof where valid,
   but exercise the metadata wrapper for its new custody path.

None requires an optimizer, account replay, native rebuild or changes to
financial semantics. Keep the parent's historical failures/costs and current
receipts separate; do not rerun successful finance just to refresh storage proof.

## 7. Handoff And Write Boundary

Only this unpinned, disjoint review document was written. No source, test,
harness, pinned contract or runtime evidence was edited. No scratch, environment
or consumer was created and no cleanup/delete action was needed. Writes stop at
handoff. The parent owns fixes, successor registration, qualification and any
future long-account admission.
