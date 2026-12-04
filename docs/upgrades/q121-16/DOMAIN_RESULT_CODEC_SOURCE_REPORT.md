# Public Result Codec - Source Qualification

15 November 2026 UTC. **80_PURE_NODES_ARCHITECTURE_AND_HOST_CLEANUP_PASS**.
This is transport qualification for the two missing intrabar/options inputs,
not native execution, accounting, actual producer output or visual proof.

The closed decoder supports the four explicitly named public result/fill
records and three enums. Pure goldens preserve all 17 base / 30 options fields,
typed fills, exact numeric bytes (including signed zero and NaN payloads),
integer clocks, ns/us/ms/s units, naive versus UTC indexes, mutable graph aliases
and independent repeated decodes. It neither imports a class named by input
nor calls result normalization, post-init repair, report reduction or execution.

Source inspection showed raw FullCodec lacks empty/nonunit RangeIndex parameters
and index frequency. The versioned capture wrapper records these original facts
in an ID-bound custody sidecar; values, counts and clocks must reconcile. It
also supports the timezone-aware temporal columns used by actual intrabar fill
tables. Missing/extra/wrong custody, unsafe references/classes/fields, malformed
dtype/hash/gzip, incomplete capture and resource violations reject explicitly.

**Limits:** restored state is the captured wire state and its declared sidecar,
not uncaptured physical memory strides/writeability or storage aliases between
distinct objects. Scalar ISO leaves do not recover an unrecorded timezone class.
Other unsupported extension dtypes remain rejected. Transport restores original
fields without post-init repair; it does not certify economic validity of them.

Independent read-only review found no scoped actionable defect. It did not
rerun the tests or certify native/runtime/accounting. The actual pure receipt
has 80 PASS, no native/execution/I/O/Matplotlib boundary activity; architecture
and host cleanup PASS. No new account, packet from an account, optimizer,
Figure, native import, build or network operation.

Evidence: `.maturin/q121-16-6/attempt-001/domain166-codec-source-01` contains
sealed source/roster, `commands/{pure,architecture}/receipt.json`, every node,
JUnit/boundary and `cleanup/receipt.json`. Guarded commands 11.481400838 s;
cleanup 0.735036268 s; peak owned RSS 126,656,512 B. A separate 60 s conservative
preparation reservation is not a measured cost. Host 166 PIDs/1,716 protected
pins checked; retained 1,593,344 B, empty scratch parent 4,096 B, observed free
delta 0 B. All source, artifacts, earlier outputs and receipts remain.

Next qualify the [save-first writer and bounded reader](DOMAIN_RESULT_WRITER_SOURCE_ADMISSION.md),
then register exact-wheel staging/handshake and the two minimal public producer
calls with output/cost/accounting admission. Do not rerun completed finance or
graphics to obtain these genuinely missing inputs. 16.6 remains open; so do
16.7 performance/Carry and 16.8 final-source/installed acceptance.
