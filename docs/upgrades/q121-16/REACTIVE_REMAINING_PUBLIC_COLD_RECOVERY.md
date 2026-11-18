# Remaining Public Controls - Cold-Only Batch Sidecar Recovery

18 November 2026 UTC, existing completion auto-approval. All six registered
financial calls completed and remain retained; no account is to be rerun.
The first cold check failed at `candidate_outputs[0].physical_work`, present
only with telemetry enabled. Keep that FAIL and its cost, not a PASS rewrite.

Rust `reactive_numeric.rs` serializes each candidate through its ordinary
output serializer (including opt-in physical work), then emits the batch owner
with ordered `candidate_work`. This is an explicit redundant telemetry sidecar,
not financial state. Source-bound successor oracle will require every child
sidecar to match that ordered parent entry exactly, then exclude only
`candidate_outputs[*].physical_work` from financial parity. Other nested fields,
including nested timing or financial fields, remain exact. Full source capture
audit and independent accounting remain mandatory.

Create a separate cold successor; do not edit original sealed harness/receipts
or raw outputs. Pin new files and all retained financial inputs before tests.
Run only new positive/negative sidecar tests, then cold-audit existing packets
and public results. Reuse the original 38 tests/98 subtests unchanged. The old
FAIL is admissible for closeout only with exact receipt identity, this recorded
diagnosis and a successful successor; any other failed command still blocks.
Use a successor finalizer, preserving the original one and all old source.

No staging/build/native execution/optimizer/model fit. Existing fresh lane's
deadline, 900-second cumulative commands, 180-second custody allowance,
16MiB retained/scratch and all output/accounting caps stay unchanged; no reset.
Native imports for trusted result-class restoration and exact origin checks
are allowed, but no new account. Any new mismatch is retained and diagnosed
cold; no financial retry. Final source/host cleanup and custody remain required.
