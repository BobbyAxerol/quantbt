# RI Phase 12 — Composed direct receipts, carried FX and Quick growth

The exact source, direct wheel and sdist-derived wheel passed on RI
candidate `0a05460`, built from Q121 `dc38f79` and RI `90d6e28`.
The two offline wheels have the same SHA-256. Their 822 package
members include eight changed or added modules and 814 unchanged
members relative to `56e41d3`. Source metadata and the Q121 native
wheel retained their exact identities. The composed documentation
gate checked 5,593 local links and 1,856 anchors.

| Gate | Source | Direct wheel | Sdist-derived wheel |
| --- | ---: | ---: | ---: |
| RI and APF pytest cases | 276 | 276 | 276 |
| Q121 pytest cases | 33 | 33 | 33 |
| Exact direct and FX predecessor restores | 4 | 4 | 4 |
| Depth routes and archived checkpoint cases | 2 + 5 | 2 + 5 | 2 + 5 |

The roles have identical selected cases and canonical APF report
and index hashes. Direct receipts restore the original deliveries
at 20 and 31 with zero new fills. The imported FX cases deliver at
29, 31 and 33, use original quote event 603, and retain aggregate
closed PnL −9, fees 14, and 50% win rate. The Quick source and both
installed roles exercise selected-interval compounding, unknown
states, terminal loss and stale FX. A Q121 depth test emitted its
JUnit metadata warning. Its independently checked depth receipt
matches in all three roles.

The first pack step needed a byte-identical copy of the synchronized
source manifest at the consumer's expected path. The first terminal
verifier tried to read its own unfinished timing line. The corrected
pack and verifier succeeded and both original failed logs remain
retained. Seven host-checked retirements returned 138,326,016
observed bytes across the build and consumer intervals, including
11,489,280 from early retirement of completed sdist fixtures. Final
scratch is empty. Exact artifacts, source pack, logs and receipts
remain available for fresh installation.

RI-12 owns this core qualification. Q121 transfer-receipt checkpoint
`0ef8357` arrived during the two installed runs and changes the
same receipt and partition contracts. The admitted Q121 plan hash
was reconstructed from its commit and exact preexisting one-line
delta, and the later live plan hash is recorded separately. A
successor composition is required for the changed account scope.
The current Parquet rerun requires additional disk headroom. Its
prior exact qualification remains on `56e41d3`. Originals, wider
native/FX scope, RI-F and 29 release signoffs retain their gates and
owners. Further approvals apply to the gated operations in the plan.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p12-installed-direct-fx-growth-97) ·
[Machine receipt](ri-full-closure-p12-installed-direct-fx-growth-97.json) ·
[Phase 1 producer handoff](ri-full-closure-p01-handoff-direct-and-fx-97.md)
