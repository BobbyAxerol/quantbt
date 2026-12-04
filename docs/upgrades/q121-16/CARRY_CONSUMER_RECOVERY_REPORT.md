# Carry Consumer Recovery And Audit

As of 2026-11-24. This report supplements, rather than replaces, the original
overflow receipt and the earlier cold-preparation checkpoint.

## Authority And Scope

The owner approved financial JSON up to 1 MiB for exactly the two registered
Carry consumers, then a successor window ending at 00:25 UTC. Cumulative custody
is limited to 500 seconds within the unchanged 780-second combined budget.
Native caps remain 256 arrays, 256 KiB header and 4 MiB numeric payload. No
rebuild, optimizer, model fit, network, CI or release is part of this recovery.

## Actual Results

The original score account was not rerun. Its complete saved outputs were
cold-validated under the approved cap; its original FAIL_RETAINED overflow
receipt remains unchanged. Only the previously unused audit account was run.
There are two cumulative public account attempts and zero account retries.

| Measurement | Result |
| --- | --- |
| Original fills | 4 |
| Terminal NAV | 19,997.0012 |
| Fees | 3.19872 quote units |
| Net funding credit | 0.19992 quote units |
| Terminal spot and perpetual exposure | Both zero |
| Independently checked daily grids | 6 |
| Maximum daily NAV absolute error | 0 |
| Audit native arrays / header / numeric bytes | 139 / 33,951 / 154,164 |
| Saved score endpoint / public JSON bytes | 401,574 / 437,795 |

The independent actual-fill oracle passed. Score and audit match on native
account projections, complete NAV history, all 18 measurement fields, physical
observations and validity. Request retention identities were checked separately,
not assumed identical. Observation and execution provenance remain
`committed_carry_prices_v1` and
`COMMITTED_CARRY_PRICES_COMPLETION_ENVELOPE_V1`.

Eighteen new source guard tests passed; seventeen unaffected predecessor tests
were reused with their original evidence. The ECO-09 field decision is bounded
to its exact original roles. The R121 review sidecar is review input, not final
acceptance of every original requirement.

## Acceptance Boundary

The Carry composition remainder Q121-16-W03 is discharged within this fixture.
The resulting work-package tally is 89 literal witnesses and seven exact owner
boundaries, not blanket acceptance of 310 records or 734 fields. Final original
requirement/manifest reconciliation and handoff remain open. Q121-16.6 is not
reopened. R05 remains INCONCLUSIVE with its accepted conditional local exception.

The machine-readable index is `carry_consumer_recovery_result.json`. Final
architecture, documentation, privacy and host custody receipts are retained in
the lane identified there. Host cleanup is certified only by the terminal
`closure/final-validation.json`, not by the successful accounting result alone.
No CI, release or default promotion is authorized by this report.

## Terminal Cold Successor

The original 00:25 UTC hard stop interrupted the second protected read. Its
FAIL_RETAINED receipt remains immutable; it is not relabeled as a successful
execution. The owner separately approved a ten-minute cold-only continuation,
at most 15 seconds source work and 110 seconds custody within the original
780-second combined and 500-second custody caps.

The original seal was unchanged, allowing reuse of the complete first read.
The full second read passed over 271,351 files and 4,712,457,632 bytes, matching
the first. Host checks confirm the already removed scratch/staging roots remain
absent. New custody took 83.508726981 seconds: cumulative custody is
467.076307599 seconds and combined booked work is 743.775012920 seconds,
including all interrupted work and the 15-second source reservation.

[Cold-closeout report](CARRY_CONSUMER_COLD_CLOSEOUT_REPORT.md) links the terminal
receipt and the remaining acceptance boundary. This successor ran no account,
optimizer, build or network operation. The earlier accounting PASS is unchanged.
