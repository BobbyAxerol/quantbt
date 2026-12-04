# RI Phase 12 — Installed working-order handoff compatibility on Q121 /122

Candidate `9f66fd4436ad88f8d69ab0e5c34d38b8d6b6ad5c` composes authenticated Q121 `fd80034017df2cdc9c6a6cc721689429118810aa`
and RI `3617690b46fd0ed386877f07ffd62ff9efb755d7`. The producer changes ten packaged
Python modules and 23 Rust paths. RI carries the representability check
for pre- and post-funding unit NAV. Both offline wheels have 829
package members and 834 RECORD rows with SHA-256 `f730c71850ed2df93ea0e20d765d9e497191d289299b317afcbbb35d2facced0`.

Source, direct wheel and sdist-derived wheel pass the same 228 reader
cases. They preserve the earlier 225 cases and add three Quick/APF
controls for positive overflow, deficit overflow and positive underflow.
The new cases preserve physical NAV, the earlier valid return and the
drawdown prefix. All 43 carried fixtures retain their bytes. The added
Quick fixture is pinned separately. The first static preflight expected
this fixture in the earlier roster. The corrected preflight and roster
retain that failed assumption and verify the exact addition.
Each role retains one overflow warning from the separate physical
drawdown calculation in the deficit control.

Fourteen core/native pairings exercise the historical pre-session roster
with 744 admissions and 12 expected refusals. Imported working-order
negotiation admits 14 empty envelopes and two pending envelopes.
The other twelve pending envelopes require a newer native capability.
The synthetic witness binds working order 20 and scheduled identity
(104, 20, 1), and verifies the separate legacy terminal identity.
Detached claim, product, cash and terminal receipt negotiations retain
their own capability frontiers.

Q121 owns the bare-component expiry guard observed in 42 invalid
admissions. Cleanup verifies 163 hashes, 686,333,952 observed
reclaimed tmpfs bytes and inactive scratch. The installed boundary
probes open zero financial sessions or checkpoints. RI performed no
holdout booking or outcome read. Custody gaps, independent confirmation,
final integrated acceptance and delivery approvals retain their gates.
[Machine receipt](ri-full-closure-p12-installed-imported-working-order-handoff-122.json)
