# Packet A Whole Cold Cleanup Recovery

**PASS_APPROVED_METADATA_IMPORT_AND_HOST_CLEANUP / ORIGINAL_FAIL_RETAINED /
OUTPUT_ADMISSION_BLOCKED.**
[Registration](../upgrades/q121-16-5/PACKET_A_CLEANUP_METADATA_RECOVERY.md),
[report](../upgrades/q121-16-5/PACKET_A_WHOLE_COLD_REPORT.md),
[machine facts](../upgrades/q121-16-5/packet_a_whole_cold_result.json).

## Exact Change And Proof

Remove only the SimpleNamespace import from `whole_run.py` and replace
`p.__spec__ = SimpleNamespace(name=__spec__.name)` by `p.__spec__ = __spec__`.
The real existing ModuleSpec has the correct parent. Authenticated before-image
preserves the exact old source SHA and entry. Negative relative-import control
reproduces the old AttributeError; corrected actual call-chain import PASS.
The successor seals2509pins, including unchanged source, prior FAIL/log/JUnit,
new metadata guard and original source before-image. No pytest/financial test,
native import/account/stage/build/optimizer/network/CI/release or16.6.

## Custody And Removal

Host check inspects180PIDs and2512protected files, with no active scratch owner.
Only registered ignored inactive
`.maturin/q121-16-5/attempt-001/packet-a-whole-cold-01/scratch`
is removed; successor scratch stays absent. Earlier three scratch roots remain
absent, their lossless archives unchanged. No symlink traversal or service stop.

All25synthetic scratch files are archived losslessly and read-back hash verified
before removal. Archive
`.maturin/q121-16-5/attempt-001/packet-a-whole-cold-01/synthetic-scratch-custody.tar.gz`
SHA256`4c90b8b1a5b467262149e4c2d8451867a4aeab18afa856dae633917a553f5e2b`.
The original FAIL SHA remains
`46ce0d89c682e8eece4ad55978245167d3407bf7260ff862df9aa8f062c335fa`.
Cleanup receipt SHA
`ab04bedb6ae7fcee84b674244b4d8d81a6826b2d32f1559a92252c99d7dd39f3`.

Removed225280allocated file bytes; free disk10630770688->10631065600B,
observed window delta+294912B. Final sampled inodes6191739, scratch0,
combined retained5664768B/8MiB, phase nonraw83402752B/96MiB. These are samples,
not continuous host maxima or net savings for the whole project. Source/Git,
every PASS/FAIL, packet/log/JUnit, data, wheel, environment and cache preserved.

## Authority And Cost

Old source deadline23:45:13UTC remains expired. Owner approval is a distinct
cleanup-only recovery, first read23:45:38UTC; self-imposed wall10m/commands60s,
not a test/native-grant reset. Measured capture0.372935388s, import/seal
0.876558903s, cleanup1.041875736s plus15sconservative metadata allowance.
All original costs/failure debits retained separately. This closes only the
operational cleanup error, not G01/G02retry fixtures, complete G03task traces,
output/failure bounds, native admission or Q121-16.5.
