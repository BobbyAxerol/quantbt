# Q121-16.6 - FX And Input Continuation Cleanup

## Scope

Owner approved F0, then F1 separately, plus source continuation in16.6. No
expired source/night grant was restarted. Current
[report](../upgrades/q121-16/PACKET_B_FX_AND_INPUT_REPORT.md) and
[facts](../upgrades/q121-16/packet_b_fx_input_result.json) separate actual HTTP,
source tests, native schedule projection and unexecuted financial work.

## Prospective Inventory And Actual Custody

F0:4MiB retained/8MiB scratch,512MiB RSS,5GiB disk reserve+12MiB forecast.
F1:16MiB retained/64MiB scratch,512MiB RSS,5GiB+80MiB forecast. Raw/normalized
reference evidence stays retained, not a temporary market pack slated for
deletion. Source/pure continuations use at most1MiB per named result root and
8MiB synthetic scratch, one numeric worker. Bounded read-only sidecars inspected
independent source/input questions; all agents are closed at exit.

Seven exact cleanup roots under
`.maturin/q121-16-6/attempt-001/` were reviewed:

- `packet-b-fx-f0-preflight-01/scratch`
- `packet-b-fx-f1-preflight-01/scratch`
- `packet-b-input-admission-01/scratch`
- `packet-b-input-admission-01/scratch-successor`
- `packet-b-input-admission-01/scratch-provenance`
- `packet-b-input-admission-01/scratch-funding`
- `packet-b-input-final-01/scratch`

Only three existed at cleanup; tests not requesting temporary fixtures had
not created the others. Eleven pytest `*current` links were checked to point
inside their own synthetic root; removal unlinks them without following.
No guard failure or external symlink deletion occurred.

Host PID/FD/maps inspection checked170PIDs,0busy. All1,152protected source,
raw/normalized input, original study projection and exact-wheel pins matched
before and after cleanup. Removed360,448allocated scratch bytes; observed free
space changed+352,256B (not claimed equal to reclaimable allocation). Free
after cleanup10,815,799,296B; scratch0. Per-lane retained bytes including
directories are in the full receipt; F1held6,823,936B before that receipt and
F0held532,480B, both comfortably inside their own caps.

Receipt:
`.maturin/q121-16-6/attempt-001/packet-b-input-final-01/host-cleanup.json`.
Its source/data pin manifest and pre-delete inventory remain beside it.
No environment, dependency/build cache, service, prior figure, raw source,
financial evidence or exact artifact was deleted. Retained failure
transcriptions/source snapshots are explicit about their provenance; they
are not original stderr files or relabeled PASS receipts.

## Verification And Remaining Limits

Initial70-parent combined input-source suitePASS, architecturePASS, child peak
87,994,368B/512MiB. Historical overlapping iterations are not summed into the
current count or an economic sample size. F0/F1spent66requests total, no
automatic retries, no native imports/accounts, optimizer, build or new renders.
The cold APF check uses actual source functions, not eager installed-facade
qualification. All production `src`/`rust` files remain unchanged.

No whole16.6/16.7/release readiness follows. Four FX gaps, native USD conversion
execution/risk integration, TA bridge/grid choice, coordinator/five accounts
and remaining visual witnesses stay explicit. Cleanup does not waive them.

## Terminal-Status Hardening Successor

One further cold review finding required explicit rejection of a failed capture
summary or non-null capture error. Source and negative tests were hardened;
no financial or HTTP retry. Final74parentsPASS, architecturePASS, measured
child87,965,696B. Both earlier cold receipt versions/source snapshots remain;
`cold-admission-v3.json` is current. This source-only successor completed before
the self-imposed20minute input-runtime boundary; subsequent work is metadata.

`packet-b-input-final-02/host-cleanup.json` records166hostPIDs/0busy,
1,156protected pins unchanged,135,168allocatedB removed, observedfree+135,168B,
scratch0 and free10,813,497,344B. Only the new final02synthetic scratch was
removed, with the same within-root/no-follow pytest-link checks. Its retained
allocation before receipt323,584B; F1retained6,836,224B/16MiB. Earlier cleanup
receipt is not rewritten and none of its reclaimed bytes is counted twice.
