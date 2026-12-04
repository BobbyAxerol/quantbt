# U07 Successor: Owner-Approved One-Case Execution

11 November 2026, UTC. **OWNER_APPROVED_GATED_PACKAGE / Q121-16.4**.
The owner approves the [frozen one-pilot proposal](U07_SUCCESSOR_PILOT_ADMISSION.md):
one-case context and pure gates, then fresh exact-wheel staging/zero-account
handshake, then only after PASS at most one successor pilot, cold audit and
cleanup. No Rust/core/accounting/fee/risk/expected-value change, U04-U06rerun,
automatic retry,16.5, network/build, CI/push/release.
[Input proof](U07_FEE_BASELINE_SUCCESSOR_REPORT.md) and its linked
[risk/order detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-07)
and [order guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08)
govern unchanged equations, source clocks and committed-dispatch boundaries.

## Exact Grant And Source Boundary

Financial roster is only `U07-main-cancel-remainder`; financial cap1.
Manifest SHA `bea380c999654c808638e668cd3da0f85a9f33029f4900858e92bbbcb3b3ec39`;
request SHA `7bc2983007d200d7677c4b4904fc4ece830cff879fb9cbb3023aa68104158db3`;
unchanged expected SHA `580bbe10d80cf3adf69ef8708b0e2b8bf17bae7275054d6cdbf6551106c38b9c`.
Wheel SHA `b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b`,
extension SHA `196a2ebe2f9a4919bc8f2dbf5c6797c71435971c4142dca8efbc211e95d62626`.
Retain exact candidate/build/RECORD/303Rust pins and API0.4/ABI0.5/source-core
1.2.1/native0.4.4. No installed fallback or native rebuild.

Only three preexisting files may differ from the prior1262source entry:
`pilot164/successor_run.py` adds explicit owner/child-module/environment/preflight
hooks with unchanged legacy defaults; `pilot164/worker.py` adds cold case/index
hooks so saved accounts keep their original input/store bindings;
`pilot164/cleanup.py` adds an owner-specific terminal budget hook so the600second
additional cap includes cleanup and closing allowance. Legacy defaults remain.
Add focused
`u07.py`, `u07_guards.py`, `u07_run.py` and `test_u07_single_pilot.py` and this
admission. New entry records exact before/after hashes, not a broad exemption.
No financial oracle, packet writer, input builder or production source changes.

Legacy compatibility namespace is `Q121_U04_U07_CONTEXT=committed-dispatch-v1`
only for retained cold test imports. Actual one-case child authority separately
requires `Q121_U07_SUCCESSOR_CONTEXT=u07-fee-baseline-one-v1`, its distinct entry
schema and inherited single-owner FD/PID/inode/phase. Neither legacy roster nor
pure-only successor runner can gain a new account by default.

## Gate Sequence And Evidence

1. Seal current entry in `u07-fee-baseline-native-01` under the attempt root.
   Reuse the admission's historical pin base with an additive overlay. Verify
   prior costs, all62old intents, input/expected bytes and retained artifacts.
2. Contract-only child and monitored-parent pure gates must PASS on that entry.
   Run the177shared packet/oracle/request controls,16committed-dispatch controls,
   66input-successor controls and new one-case harness controls. The47historical
   spent four-case grant tests are not a qualification of this new identity;
   their original PASS receipts remain, not summed or silently relabelled.
   New controls cover singleton authority, source/manifest/expected/wheel drift,
   missing/failed/stale parent-child gates, spent/uncertain slots, fake scratch
   versus real intents, timing/forecast and saved packet provenance. Preserve
   full logs/JUnit. No native import/account in pure workers.
3. Only then RECORD-verified extraction into registered scratch and one actual
   zero-account identity/capability probe for the selected successor envelope.
   Check loaded source/native origins, versions/API/ABI and exact file hashes.
4. Only then one public `event_driven(input_mode="orders", backend="rust",
   profile="audit", accounting_backend="native_currency_v1")` simulate call.
   Create intent first, save full success/partial result before oracle. Any new
   failure stops the package. Unknown or spent intent cannot be retried.
5. On success, run the unchanged independent history/journal/fee/reserve/risk
   oracle. Then cold-join saved U04/U05/U06plus new U07, preserving all four
   input/source/store bindings; no old account execution. Preserve original
   U07INCOMPLETE/NAVnull failure separately. Never promote the whole phase.

Expected main terminal remains long1,available2400/reserved0/paidfee100counts,
NAV24,actual IM12/MM5,actual deficit0. Prospective rejected completion NAV22,
IM24/deficit2 is not actual terminal risk. Check each committed transition,
not final NAV alone. Integer fields exact; floating tolerances unchanged.

## Budgets And Cleanup

One worker/numeric thread; RSS<=2GiB, RAM available>=512MiB;120s/command,
<=600additional seconds and<=1200cumulative including failures/cleanup.
Carry forward219.41768475226127known seconds from the metadata admission;
do not reset prior214.02597347216215or its earlier evidence. Separate prior
build/qualification ledgers remain separate. Safety caps are not benchmarks.

New retained<=2MiB, whole phase<=128MiB unique-inode allocation, scratch<=64MiB;
disk>=5GiB+64MiB and>=10000free inodes. Qualify the new fixed graph forecast
(137padded snapshots,threecommands,twoopportunities) and retain full output;
the padding is an estimate, not observed history. The existing shared forecast
reserves256KiB packet plus512KiB failure metadata; entry/log/source overhead
must also fit2MiB. Unexpected growth stops, never truncates evidence.

Only disposable root:
`.maturin/q121-16-4/attempt-001/scratch/u07-fee-baseline-native-01`.
Keep all artifacts, source, data, original/successor inputs, packet blobs,
successful/failed logs/JUnit/receipts and environments. Host PID/cwd/fd/maps,
inactive ignored scratch and protected hashes precede removal; preserve any
unreconciled emergency packets first. Report actual free-byte change and final
source/counter custody. No service/kernel cleanup or broad cache deletion.

## Exit And Failure Disposition

One successor's native/accounting/cold gates plus cleanup may close this bounded
witness only. The other29original cases, D01/D02, phase-level acceptance and
16.5remain unactivated. On new failure retain actual partial/null/status,
stop without financial retry or changing oracle/source/expected values, and
report diagnosis and next approval separately. Source freeze precedes execution;
do not edit pinned files while commands run.
