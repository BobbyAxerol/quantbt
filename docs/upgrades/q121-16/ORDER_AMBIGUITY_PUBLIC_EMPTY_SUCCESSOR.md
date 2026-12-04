# Public Ambiguity: Cold Empty-History Recovery

20 November 2026 UTC. Within the original
[admission](ORDER_AMBIGUITY_PUBLIC_CONTROLS_ADMISSION.md), keep17:00UTC,
1800commandseconds,16total public calls and every resource/output cap.

All14expected successful public calls have complete original outputs. Group10
stopped after PA14returned: its complete available history has immutable empty
tuple `records=()`, while the new oracle asserted `records==[]`. The raw native
snapshot correctly has record_count0and a0x6int64matrix; account is flat20000.
Original FAIL/output/intent/cost remain; this is not a new financial retry grant.

Fix only cold schema handling: require the public immutable tuple population,
recognize exact empty tuple, and compare saved JSON history through canonical
JSON representation rather than falsely requiring JSON lists to remain tuples.
Native IDs/command coordinates/records keep their semantic values and public
tuple checks. Add positive and negative codec tests before cold recovery.

Audit PA14's original packet/snapshot, publish a separate recovery receipt, and
only after PASS continue the two unused capacity controls. No rerun of PA01--14,
production/Rust/build/money/clock/fee/tolerance change. The failed control receipt
is never rewritten; downstream predecessor gating names the cold recovery.
Historical PASSs are not added to the new current harness count. All wider
P0--P3/16.7/16.8obligations remain unchanged; noCI/release.
