# Atomic Parent Wheel Receipt Cold Recovery

The single default release producer completed successfully and produced one
wheel. The controller then failed before saving `wheel-seal.json`: it looked
for the unsuffixed producer receipt instead of the actual
`commands/native-build-s4/receipt.json`. Keep the controller FAIL and successful
producer receipt separately. This is not a failed native build.

Under the unchanged [admission](ATOMIC_PARENT_NATIVE_ADMISSION.md), register a
separately pinned cold helper in `lane/terminal/recover_wheel.py`. Validate the
existing source/unit gate and exact successful producer command/source pins;
verify every wheel RECORD member and its single ELF, then save a new seal bound
to the actual producer receipt. No rebuild, reinstall, native import or account.
Only after this cold reconciliation PASS may the already admitted fresh
metadata-only surface run. Keep all original deadlines, budgets and failures.
