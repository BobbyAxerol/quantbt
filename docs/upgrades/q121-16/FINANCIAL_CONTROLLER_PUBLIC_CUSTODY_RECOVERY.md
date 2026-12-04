# Public Controller Custody History Recovery

20 November 2026 UTC. Finalizer stopped before inventory/deletion because the
new result paragraph changed `implement.md`, but its immediate admission-only
preimage was missing. The baseline archive predates that admission paragraph.
No cleanup, source mutation or financial work occurred in the failed finalizer.

Recover exactly the used plan bytes by removing only the new uniquely named
result block. Require equality with the original executed registration SHA256
before archiving. Preserve current plan and owner dirty hunk; do not claim
original stat metadata. Keep a separate failed-publication receipt and charge
its reported command time plus recovery time. Re-seal current files then repeat
only host custody/cleanup; no source tests/accounts/native/build are repeated.
This is a custody instrumentation recovery, not a waiver of either hash pass.
