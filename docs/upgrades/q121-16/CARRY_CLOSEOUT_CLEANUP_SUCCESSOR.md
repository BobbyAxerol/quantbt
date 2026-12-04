# Carry Closeout: Exact Document Archive Reader

18 November 2026 UTC. The first host cleanup failed before deletion because its
archive glob included the empty retained archive from the earlier inverse-
preimage setup failure. Preserve that archive, empty cleanup directory, failure
record and 0.706192782 seconds. No file/account was changed by cleanup.

Restrict document-transition lookup to exactly `document-preimages.tar.gz`,
already source-pinned and containing the four original document preimages.
Never silently skip a corrupt required archive. Test exact selection, required
archive corruption/missing/symlink and retained unrelated corrupt archive.
Store the new cleanup in `cleanup-5`; leave the failed output intact.

Reseal only the cleanup/controller source changes and new tests. Reuse the
completed ledger, audit and qualification; their money, inputs, reducer and
source-audit bodies are unchanged. Run the affected cleanup tests and current
architecture before host deletion. Same 600 seconds, resource caps, two full
custody-pass allowance and 11:00 UTC stop; no finance/native/build/optimizer.
