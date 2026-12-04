# RI Phase 12 — OMA expiry guard portability on Q121 /129

OMA detached commit `e1842fa3db298be0bd66700a4f2263d7ae8a71b7` moves the existing
linear retirement authority check ahead of native dispatch. RI joined
that exact change to the sealed Q121 /129 module. The three-way preview
had one import and capability hunk in conflict. Its resolution keeps
Q121's existing order-capability expression and moves the same guard
after the cross-margin guard. Git records, original source and exact
patch bytes are pinned.

All 28 existing core/native pairings reproduce the adopted behavior.
The in-memory candidate function removes all **84** false admissions.
All **112** invalid bare-component cases refuse with the corresponding
typed and mapping reason. The **336** complete or legacy cases preserve
their exact dispositions, as do the **336** helper, typed and mapping
refusals. The installed path and bytes match the existing /129 wheel
throughout. The test stops before any financial dispatch.

Q121 owns adoption of the guard and downstream regression on its
exact successor. OMA owns the detached /122 composition. The audited
/129 installed coverage register retains its authority finding until
an adopted producer passes its own scope. OMA's installed, checkpoint,
profile and independent-review gates retain their original status.

Cleanup checks 28 named scratch inventories and preserves
171 output and input hashes. The retained proof reports all
tmpfs recovery and zero mounted or populated scratch roots.
[Machine receipt](ri-full-closure-p12-expiry-authority-portability-129.json) ·
[RI /129 installed receipt](ri-full-closure-p12-installed-direct-claim-corrections-129.md)
