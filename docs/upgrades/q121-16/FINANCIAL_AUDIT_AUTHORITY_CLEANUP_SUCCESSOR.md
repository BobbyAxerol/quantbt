# Foundation Cleanup: Internal Cargo Hardlinks

22 November 2026 UTC, before any host cleanup. All native tests remain PASS.
Read-only inventory found 13 Cargo hardlink groups; every inode's complete link
count is represented inside the admitted scratch. The reused source-only
cleanup helper requires link count 1, so it would reject normal compiler output.

Use a foundation-specific inventory that allows hardlinks only when every link
is named inside that exact ignored scratch and none is protected. Record device,
inode and link count, recheck the whole inventory after the second host-owner
scan, then unlink only the admitted names. External or unrepresented links
remain rejected; symlinks stay internal-only and are never followed. Report only
observed free-byte change, not summed hardlink sizes as reclaimed bytes.

Preserve the preflight inventory and genuine harness preimages. Add positive /
negative hardlink tests and requalify only affected cold custody tests; keep
source/native proof and exercised binaries without rerunning accounts or 1,133
Rust tests. All costs/caps and the 05:10 deadline remain unchanged. No financial,
production, artifact, output or default contract changes.
