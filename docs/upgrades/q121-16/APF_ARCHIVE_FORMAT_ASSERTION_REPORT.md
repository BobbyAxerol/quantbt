# APF Archive Format: Explicit Rejection Proof

23 November 2026 UTC. Existing Q121-16.8/API-04 completion.
[Admission](APF_ARCHIVE_FORMAT_ASSERTION_ADMISSION.md),
[structured result](apf_archive_format_assertion_result.json).

## Result

Five new source-layout tests PASS through the public DirectoryEvidenceSource:

| Input | Actual result |
|---|---|
| Pickle/parquet/npz descriptor, valid commit and table checksum | EvidenceError at descriptor validation; zero table reads and zero pickle.load/loads calls, three cases |
| Benign pickle payload falsely labeled JSON | Catalog metadata is admitted, but snapshot rejects the payload as JSON; zero pickle.load/loads calls |
| Valid committed JSON through the same reader | Exact original evidence identity is returned, with pickle decoders forbidden |

The tests use benign serialized data only, not a command-executing payload.
They do not add an object decoder, fallback, new archive format or sandbox.
They explicitly establish that unsupported-format rejection happens before
table access and that a forged format label does not activate pickle decoding.

## Source And Artifact Scope

No production module changed. The historical path/symlink tests remain
byte-identical and reusable within the scope recorded by the
[final join](FINAL_ACCEPTANCE_JOIN_REPORT.md). The new test lives in a separate
module, preserving those exact historical test-source pins.

Current 640-member core wheel/derived wheel `8eeb1d3f` and native `d8f8c07a`
remain unchanged. Reader bytes in the retained distributions match the tested
source. No rebuild or installed consumer is created. These five tests execute
source-layout SDK imports; they are not relabeled installed-wheel tests or a
claim that no Python/native module was imported. No financial execute,
account, optimizer proposal, model fit, network or native build is requested.

This closes the explicit source assertion gap for non-JSON/pickle input.
Final per-row installed/docs/dependency acceptance is still separate; it does
not promote all security properties or the whole 310-row matrix.

## Resources And Custody

The original command PASS is retained with its complete JUnit/log and source
pins. Observed process-tree peak was238,800,896 bytes; guarded command wall
9.799 seconds, including collection. This is a small correctness check, not
a speed benchmark. No successful test or financial account was rerun.

Pytest updated the existing shared node-ID cache outside the lane. Its complete
current bytes are retained as a compressed snapshot and conservatively included
in this lane's space inventory; the pre-run cache version was not captured.
The live shared cache is left in place, not treated as financial evidence or
silently removed. Subsequent commands in this lane do not run pytest again.
This disclosure changes no cap or correctness gate.

Final architecture/docs/privacy/source/artifact readback and host cleanup are
indexed by the result. Only the two admitted inactive scratch roots are removed
between two complete inherited protected hash reads. Source, exact artifacts,+original FAILs, data/alphas, environments and offline dependencies are preserved.
Q121-16.6 is not reopened;16.7/16.8 and final owner handoff remain open.
No CI, push or release.
