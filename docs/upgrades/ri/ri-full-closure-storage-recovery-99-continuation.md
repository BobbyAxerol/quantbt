# RI Phase 12 — Additional storage recovery on Q121 /99

Twelve closed RI build pairs now share storage for their byte-identical
direct and sdist-rebuilt core wheels. The operation recovered
**30,785,536 available bytes (29.36 MiB)**, moving the filesystem from
5,367,943,168 to 5,398,728,704 free bytes. Available inodes rose from
5,641,012 to 5,641,023. This is a measured cleanup interval.

The preflight enumerated 24 ignored wheel paths. Each pair had the
same producer-recorded SHA-256, file mode, owner and size. The
539,456-path Q121 /99 custody index excluded the selected names.
The host scan checked 170 process entries for open handles or memory
mappings. The operation used one worker and peaked at 208,420,864
bytes of RSS. It preserved both artifact paths per pair and the
twelve original producer receipts. The exit rehashed all 36 files.
Both names for each pair should be treated as read-only.

RI owns this cleanup and its receipt. Q121 owns the in-flight funding
completion change in the shared financial-action receipt contract.
Integration order is Q121 terminal handoff, then RI affected source
and installed checks. The current /99 installed qualification and
the open original-evidence and independent acceptance gates are
recorded in the delivery register.

[Machine receipt](ri-full-closure-storage-recovery-99-continuation.json) ·
[Previous storage recovery](ri-full-closure-storage-recovery-99.md) ·
[Delivery register](ri-full-closure-p12-review-register-99.md)
