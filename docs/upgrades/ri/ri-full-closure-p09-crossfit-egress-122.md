# RI Phase 9 — Cross-fit output byte admission on Q121 /122

Both public cross-fit report schemas now enforce the canonical byte cap
as they append fields and retained rows or outer blocks. An over-budget
report raises the existing typed refusal before immutable Record validation.
A report that fits preserves canonical ordering, all fields and its identity.
The earlier multi-block training-ledger bound remains in force.

Two new red cases validate an entire Record at one byte below the required
cap on the preimage. Both pass after the change. The exact-cap and default
outputs match the preimage byte for byte for both schemas, including Unicode
and escaped text. The larger /81 fixed-bank control retains 20,288 training
statuses, 384 paired origins, and both eight-row deletion reports.

| Same 1,363,108-byte synthetic report | Before | After |
| --- | ---: | ---: |
| One-byte-short median wall time, three calls | 0.394 s | 0.353 s |
| One-byte-short peak traced Python allocation | 14,562,984 B | 6,455,342 B |
| Exact-cap peak traced Python allocation | 14,562,744 B | 14,563,176 B |
| Exact-cap median wall time, three calls | 0.399 s | 0.380 s |

The measured scope is the local synthetic public reader. Scores, uncertainty
and individual serialized chunks can still allocate before egress admission.
The exact cap bounds accumulated report bytes. The measurement covers the
selected workload and does not certify peak memory for arbitrary plans.

The final 79 focused cases pass. An earlier full diagnostics run returns
536 passes, seven skips and three failures. All three failures reproduce
after restoring both preimage modules. Two native tests refuse the tool
environment's 0.4.2 native pair before preparation. The endpoint hash
check uses a source profile that lacks the current checkout's endpoint
digest. The earlier broad run also retains the existing extreme-drawdown
warning. Failed helper attempts and original logs are retained.

Cleanup rechecks 41 protected hashes, reviews
171 host PIDs and leaves zero scratch. Observed
free space changes by +11,579,392 bytes.
RI owns the reader and Phase 12 installed verification. Q121 owns the
separate /123 custody attestation. The source lane includes zero private
market replays, optimizer runs and independent looks.
[Machine receipt](ri-full-closure-p09-crossfit-egress-122.json)
