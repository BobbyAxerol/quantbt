# RI Phase 12 — Exact offline sdist for transfer FX /99

The original offline setuptools 82.0.1 backend built the source
distribution for composed candidate `2fbb357`. Git restored the
825 declared source identities and exact parents. All 823 packaged
source members match the candidate. Relative to /97, five owner
modules changed and the transfer module was added. The five
packaging metadata documents retained their hashes. The archive
check accepted regular members and directories from the expected
package root.

The 2,160,539-byte sdist has SHA-256
`27c94667bd165d0939fef5f2b62e2d755431cb82a0aa11eea52ae047410f3f24`.
Host-checked cleanup reverified 15 pinned files, reclaimed
13,295,616 bytes in its removal window, and left zero scratch. The
exact archive and both build logs remain available. RI owns the
archive and consumer qualification. Q121 owns the transfer and
FX semantics. The fresh direct and sdist-rebuilt wheel checks
and Parquet remain due. Mandatory originals, independent review,
CI, merge and release retain their separate gates.
[Artifact and cleanup receipt](ri-full-closure-p12-sdist-transfer-fx-99.json) ·
[Phase 12 plan](../../../upgrade/implement.md#ri-full-closure-p12-sdist-transfer-fx-99)
