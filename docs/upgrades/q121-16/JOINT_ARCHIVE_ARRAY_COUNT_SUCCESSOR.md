# Archive V2 - Writer/Reader Array Cardinality Reconciliation

The current pure roster has 107 PASS and architecture PASS. Independent review
found an additional concrete storage gap: empty arrays allocate logical IDs but
no array segments. The writer could COMMIT more array IDs than the reader's
existing `256 * emitted_segments` cardinality cap permits. V2 metadata itself
also consumes one logical ID. This is not a financial/accounting divergence,
but an unreadable successful archive must not be published.

Under continuing in-scope approval, add a writer guard before allocating beyond
the maximum logical count, and a final guard against the actual emitted segment
count before manifest/COMMIT. Keep the existing reader cap, schema, full capture
and all other limits unchanged. Do not silently drop arrays or loosen reader
validation. Test exact V1 256/257-empty-array and V2 511/512-empty-array boundaries
including V2's metadata array, with whole readback for allowed cases and retained
failure/no COMMIT for rejected cases.

Before changing pinned source, preserve the full current authored fixture tree
as a lossless tar with member/hash verification, copy source/controller/test
preimages and run host cleanup. These are synthetic codec fixtures, not new
accounts. Previous source-02 cleanup removed only reproducible synthetic test
scratch; its FAIL, logs, JUnit, source preimages and costs remain, but its removed
fixture files are not claimed retained. Preserve the current fixtures explicitly.

Seal source-04 with additive debit, recertify affected V1/V2 tests and run
architecture. Keep the same 22:21 UTC wall, 600 combined command seconds,
180 seconds per command, RSS512MiB, scratch64MiB and retained16MiB. No financial
replay, native import/build, economics/default change, CI or release.
