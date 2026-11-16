# Pending Carry - Exact Producer-Log Custody Reconciliation

16 November 2026 UTC, same21:58:18 stop/600 s aggregate budget and resource caps.
The first pending cleanup stopped before inventory/deletion because the prior
poststate manifest pinned its own stdout file while still empty. After that
manifest, the producer printed its final result and closed the log; its existing
terminal receipt correctly binds the completed1,505-byte log. This is not an
unexplained financial/source drift or permission to repair arbitrary hashes.

Allow exactly this path:
`source-owner-proof/carry-sampler-prefix-cleanup-poststate-01/command.log`.
Original expected SHA is the empty-file digest `e3b0c442...b855`; current SHA
`ef4d811bea04509f04e2aa9198bd7b64802aca7dfa04852b41b9b9a1091757e0`
equals that producer's already-saved PASS receipt. Preserve its original empty
preimage, current log, old manifest/receipt and the new stopped-cleanup FAIL.
The successor manifest records an explicit authorized metadata transition;
it does not rewrite any old receipt, log or manifest. All other pins still must
match. Exclude no evidence and relax no hash/resource/accounting condition.

Use a fresh streaming host-cleanup root to finish the same empty-directory-only
inventory after all checks. The operator is not wrapped in a self-captured log,
so it does not repeat the active-file seal race. No financial/optimizer/native/
model/account execution, new data read, artifact change, build, CI or release.
