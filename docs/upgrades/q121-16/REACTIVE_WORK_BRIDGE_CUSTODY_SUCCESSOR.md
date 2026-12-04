# Reactive IPC Work - Bounded Scalar Custody Successor

17 November 2026 UTC; prospective completion-contract recovery after independent
read-only review. Current 251 pure nodes and architecture PASS remain historical
for seal04. No native/account/fork/build/benchmark executed.

The review found one P2: copying the entire worker response can invoke a user
strategy fingerprint's `__deepcopy__`, masking an existing remote failure or
breaking a successful score only when capture is enabled. Do not copy unrelated
score/witness/fingerprint/error-code objects into work custody.

Copy only the work sidecar and already checked primitive request/generation/kind
identity. Clone exact JSON scalar containers with explicit limits before JSON
serialization: <=512 nodes, depth<=8, <=64 members/container, <=2,048 characters
per string and <=64 KiB encoded packet. Valid single-owner schema is well below
this bound; this does not raise any financial/public/native output cap. Reject
custom objects without invoking their copy/serialization methods. Keep the raw
sidecar owner separately on failure; do not invent a truncated successful packet.
If work validation/custody fails on an error response, retain its reason and
preserve the existing remote error translation. A malformed success is rejected.

Add exact-body negative tests for hostile unrelated objects and hostile work
objects, both score/error responses. Rerun affected source suites and architecture
on seal05, retain original source/receipts/qualification and full command debit.
No account/process retry, economics/default/Rust change, budget/deadline reset.
Hard stop 19:00 UTC; all original 1,800s/512MiB/64MiB scratch/32MiB retained caps.
