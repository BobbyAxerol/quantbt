# RI Phase 9 — APF bootstrap index budget on Q121 /94

The APF paired moving-block bootstrap now writes directly into the
requested index array. The previous implementation retained the padded
last block through a NumPy view. A near-limit request for 8,184 draws
over 1,025 observations at block size 1,024 retained 134,086,656 bytes.
The same request now retains 67,108,800 bytes. The existing 64 MiB
requested-index limit and typed refusal are preserved. Temporary
storage for the random starts and NumPy's working buffers still
contributes to peak memory.
[Machine receipt](ri-full-closure-p09-apf-index-budget-94.json)

| Recorded control | Result |
| --- | --- |
| Index values and ordering | All 8,388,600 indices match the previous SHA-256, with seed 731 and identical draw order. |
| Public APF parity | The 2,538,750-byte contribution report is byte-identical. The registered paired interval is valid. |
| Peak traced allocation during index construction | 134,360,014 bytes before and 67,447,910 after. |
| APF source regression | 27 passed, including the new partial-block regression. The first run retained 27 passes and one export failure because the tooling environment lacks optional `pyarrow`. The repeat deselected that exact export case. |

The original baseline probe stopped at an assertion on the wrong public
status field. It was repeated against the actual bootstrap interval
status. The uncompressed `pyarrow` installation would require more
space than the available budget above the 5 GiB reserve. Both initial
logs and the failing XML were retained. The final cleanup receipt
records preserved source, reports and logs, and zero remaining scratch.

Steps 41 and 45 gain source evidence for this APF resource fix. RI
owns the installed regression rerun. Q121 owns the pending /95 native
liquidity boundary, which is independent of the APF reducer. The
affected native and installed successor, optional Parquet export
rerun and broader public WFO/reactive workloads remain open. No
external original, fresh financial study, optimizer or holdout was
opened.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p09-apf-index-budget-94)
