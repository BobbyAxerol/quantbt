# RI Phase 1 — Q121 direct receipts and carried FX fixing

RI authenticated two consecutive Q121 producer handoffs on the 1.2.1
development line. The prior qualified composed RI consumer is
`56e41d3`. The workspace comparison found one shared file,
`upgrade/implement.md`, with disjoint changes. Q121 owns the
native V6 receipt, cash and FX fixing semantics. RI owns checks
through the canonical account and dossier consumers. The isolated
Phase 12 composition applies Q121 first and RI second.

| Producer | Verified owner evidence |
| --- | --- |
| `049f39e` | 72 source, 8 direct-wheel and 8 sdist-derived-wheel cases. Two predecessor packets recovered the original deliveries at 20 and 31 with zero new fills. The direct position receipt extends the synthetic evidence beside A04. |
| `dc38f79` | 40 source, 4 direct-wheel and 4 sdist-derived-wheel cases. Both restored predecessor histories retain quote event 603, fee conversion counts 4, 2 and 6, scoped opening cash 598 and aggregate PnL −9. They deliver at 29, 31 and 33 and add two conversion fills and zero position fills. |

Both core wheel pairs and their sdists match the exact published
local source bindings. The same native wheel and ELF serve both
checkpoints. The two custody deltas extend 539,110 keys to 539,195
and 539,283 keys, with zero removals. Reconciliation preserved all
15,991 external gap keys and reverified 192 selected hashes. Scratch
was absent, and peak verifier RSS was 285,085,696 bytes.

The Phase 1 producer recheck is locally complete. The composed
candidate still needs affected RI, native and installed checks in
Phase 12. A01, A04 and A06 retain their original-evidence gates.
The archive and Q121 owners have 15,988 missing originals and
three changed paths to resolve. The broader native flow and FX
coverage remains open with Q121 and RI-04/05. All 29 release
signoffs and the existing separate approvals remain open.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p01-handoff-direct-and-fx-97) ·
[Machine receipt](ri-full-closure-p01-handoff-direct-and-fx-97.json) ·
[Q121 direct receipt](../q121-16/DIRECT_POSITION_ACTION_RECEIPT_REPORT.md) ·
[Q121 carried FX](../q121-16/IMPORTED_V6_FX_FIXING_LINEAGE_REPORT.md)
