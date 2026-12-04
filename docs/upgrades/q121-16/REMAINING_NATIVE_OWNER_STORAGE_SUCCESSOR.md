# Native Owner Source - Preimage Storage Successor

17 November 2026 UTC, before tests. Preserve the original preparation failure:
source archive plus other preimages allocated 71,692,288 bytes, above the 64 MiB
lane cap. Seal was not created. A following test-launch attempt consequently
failed on missing seal before starting any child. These are retained failures,
not successful admission or financial work.

Under the existing in-scope auto-approval, losslessly gzip the unsealed original
source archive, verify the decompressed byte SHA-256 and size against the exact
original, then remove only the redundant uncompressed representation after
host ownership checks. Retain the compressed archive, original compressed and
uncompressed identities, member inventory and failure record. No old source,
receipt, artifact or financial packet is removed. The preimage member contents
remain exactly recoverable; do not rebuild preimages from modified live source.

Correct the controller's archive inventory to include `.tar.gz` as well as
`.tar`. Source seal/pure tests may proceed only after resources pass. All old
costs count; no cap or 14:48:28 UTC hard stop increase. No native account,
wheel build, optimizer, network or CI/release. This storage issue makes the
earlier operation's resource outcome FAIL, not a retrospective PASS.
