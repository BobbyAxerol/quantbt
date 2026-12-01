# RI Phase 12 — Transfer FX fees on composed source

Candidate `2fbb357` has Q121 `2e93c71` as its first parent and RI
`191417c` as its second. The retained Git pack restored the tree
and both parents. The composition verified 825 source paths and
5,609 plan links with zero findings. The /97 source comparison
found five changed modules and one new transfer module. Q121
owns all six. RI owns report, APF and installed-consumer parity.

The exact source passed 276 RI/APF and 37 Q121 tests, including
both imported transfer cases and both fee-bearing transfer cases.
Two depth routes and five checkpoint controls passed. Eight cold
restores preserved direct receipts, carried FX, fee-free imported
transfers and fee-bearing imported transfers. The fee-bearing
restores delivered at 36, 40 and 41 and preserved the aggregate
580 reporting PnL and 18 units of total fees. APF's report and
index hashes match candidate `0a05460`.

The native wheel, RECORD and all six members verified. A sealed
anonymous descriptor held the exact 28 MB ELF during source
execution. Import origins and bytes matched the frozen sources and
the wheel. This is a native source regression. The standard wheel
and Parquet outcomes remain due for the candidate.

Each test or control ran under the 240-second and 768 MiB limits.
The serial orchestration took 258.94 seconds. Two host-checked
retirements freed 31,821,824 bytes across their respective windows
and left zero scratch. The receipt binds 44 retained files. One
JUnit record-property warning and one optional Parquet deselection
are recorded. No independent holdout look occurred. Mandatory
originals and 29 final signoffs remain open.
[Source qualification receipt](ri-full-closure-p12-source-transfer-fx-99.json) ·
[Phase 12 plan](../../../upgrade/implement.md#ri-full-closure-p12-source-transfer-fx-99)
