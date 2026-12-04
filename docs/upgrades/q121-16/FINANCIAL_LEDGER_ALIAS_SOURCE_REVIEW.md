# Financial Ledger Reuse Source Review

20November2026UTC, baseline `fcd4c7c`; independent read-only source review, not
executed counterexamples or a native-account finding. These remain R04 work;
the new physical-only [financial metric caller](FINANCIAL_METRIC_NATIVE_ADMISSION.md)
does not exercise or certify reused-task rosters.

Three legacy `FinancialWorkLedgerV1._reconcile_snapshots` gaps remain relative to
the qualified shared source validator:

1. Nonempty generation IDs require `generations_bound` only for physical tasks,
   not ALIAS/CACHE_HIT. Production allocator sets it for all dispositions; the
   old positive `shared()` test fixture omits it on reuse rows.
2. Optional supplied ALIAS execution key/attempt reference and reuse request
   identities are not checked for contradictions with the actual origin.
   Ordinary omitted optional fields must remain valid.
3. Duplicate present physical execution-attempt IDs are not rejected by this
   cold reader, although the production allocator rejects duplicate attempts.

The metric view validates observed metric task origins, not every task in the
underlying roster. Do not call the full legacy roster qualified from a green
metric join. Next source-only work must first retain finite original-helper
counterexamples, strengthen these checks without accounting/scheduler changes,
correct only positive fixture binding declarations, and test invalid/absent/
duplicate identities and valid saved-source parity. No optimizer/account rerun
is justified by this review. Native/public/Python metric proof stays separate.
