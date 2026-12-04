# Atomic Parent: Cold Posting Provenance Recovery

Registered under the unchanged [installed admission](ATOMIC_PARENT_INSTALLED_QUALIFICATION_ADMISSION.md)
before edits/continuation. C01 completed its account and retained every requested
output without capture errors. The raw oracle then failed: it incorrectly
compared posting `source_event_id` directly with the package atomic event ID.
No C02--C18 account has started. Preserve the FAIL and single C01 debit.

## Authoritative Cause And Correct Join

`CarrySessionV1::order_operation` in `orders/metadata.rs` assigns a separate
order-financial operation ID in `[2^61,2^62)`, sets `source_event_id` to that ID,
and puts the atomic event in causation/correlation internally. The retained
seven-column posting matrix exports operation/source IDs, not those internal
causation fields. Package match IDs are a different event namespace. Equality
between them is not the contract.

The fixed requests contain no external operations, carry actions or unrelated
orders. Successful atomic commits have distinct clocks. Join each actual
order-financial operation to its unique committed clock, require operation ID
equals its exported source ID in the reserved namespace, consistent grouping
and the frozen six-operations-per-two-leg transaction. Reconcile every posting
before/after chain, all seven balance buckets, actual fill/fee rows and position
journal deltas to the same native final state. Do not change a monetary value,
fee, risk/margin predicate, clock, request, tolerance or output cap.

This is **source-constrained namespace/clock/accounting provenance**, not a
claim that raw posting matrices export a direct atomic causation ID. Preserve
that limitation explicitly; richer arbitrary same-clock flows would need the
appropriate independently qualified audit interface.

## Exact Recovery

Add separately sealed cold/worker helpers below `lane/recovery01`; leave the
original entry, source helpers, installed targets, artifacts and FAIL untouched.
Correct the synthetic posting fixtures to the actual reserved operation
namespace and test positive joins plus false source, clock, bucket continuity,
fee/quantity and duplicate operation mutations. Then cold-audit the saved C01
packet and public summary, **without an account rerun**. Its ownership assertion
was not reached and stays NOT_RUN for that case; existing FFI and subsequent
actual public snapshot witnesses must be reported separately, not fabricated.

Only after source/negative/architecture/target-hash and cold-C01 gates PASS may
a separately sealed successor worker execute C02--C18 once each. Keep full
capture before assertions and unchanged public calls. Reuse both exact installed
identity/request proofs because no production, artifact or request changed;
check all target members before continuing. APF consumers remain unrun.

The original08:04:18UTC deadline,18total account slots,600s source/4500s whole,
RSS/scratch/retained/disk caps remain. All old/new costs count, no automatic
financial retry, rebuild, reinstall, HTTP, CI/release or scope promotion.
