# Packet A Public Source Review Continuation

**APPROVED_PREPARATION_SCOPE / SAME_GRANT / NO_NEW_RUNTIME_AUTHORITY.**
Continue the [source-only preparation](PACKET_A_PUBLIC_PREPARATION_REGISTRATION.md)
within its original22:45:13--23:45:13UTC/600command-second budget. The first
98pure tests and architecture PASS remain historical results for their sealed
source, not automatically certification of reviewed source. No failed command
is retried and no account/native/build execution is added.

Pre-run source review found two assumptions not justified by the emitter:
received wallet projection can lag native state at a post-native-report
frontier, and corrective-dispatch frontiers need not have their own report ID.
The current source at
`rust/crates/quantbt-engine/src/account/carry/orders/frontiers.rs` is authority;
do not change clocks, emitter or accounting to fit an oracle. Bind report and
corrective frontiers separately, retain their order and actual event identities.
Also verify all child/terminal/reservation joins and strengthen positive/negative
checks before proposing pilot. Source review is not native failure evidence.

Capture the initial four pre-edit source files in create-only
`packet-a-public-preparation-01/review-source-before.json`, with exact hashes
and bytes, plus the codec and affected-test bytes in separate authenticated
before-images. A separately sealed `packet-a-public-preparation-02` carries prior
command costs and qualified artifact pins. Rerun the affected shared cold roster
with review controls; report distinct tests separately from repeated executions.
Both source test roots are the only cleanup inventory. Retain their complete
synthetic scratch packets as lossless archives before host-verified removal.

All original caps stay unchanged: one source-test worker/thread,RSS512MiB,
64MiB scratch/8MiB retained combined, phase nonraw96MiB, reserve5GiB+72MiB,
600command seconds total including the first round, metadata and cleanup.
No reset of the original hard stop. No production/Rust/economics change,
staging, account, optimizer, build, network, CI/release or16.6. Conservative
full-output bounds remain HOLD, not a reason to raise caps or omit audit.
