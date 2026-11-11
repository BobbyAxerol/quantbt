# U04-U07 Committed-Dispatch Cold Recovery And Three-Pilot Admission

11 November 2026, UTC. **OWNER_APPROVED_GATED_RECOVERY**. Still Q121-16.4.
The owner approves correcting only cold oracle/tests for committed dispatch,
auditing the saved cash20account without rerun, then exact-wheel restoration/
one zero-account handshake and at most three unspent pilots only after PASS.
[Retained failed successor](U04_U07_FOUR_PILOT_SUCCESSOR_REPORT.md),
[prior admission](U04_U07_FOUR_PILOT_EXECUTION_ADMISSION.md),
[frozen inputs](U04_U07_FOUR_PILOT_SUCCESSOR_ADMISSION.md),
[supplement contracts](SUPPLEMENT_CONTRACTS.md) remain authoritative.
Detailed guide: [account](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-04),
[carry](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-05),
[product](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-06),
[risk](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-07), T58/T64.

## Narrow Oracle Contract Before Tests

An external opportunity is an input, not a fill. For the frozen one-fill,
zero-latency graphs, it schedules the next generated exchange match; position
must remain unchanged at the opportunity snapshot and change only at that
committed dispatch. The rejected cash19fixture never changes position.

Use existing order-event namespace from `orders/scheduling.rs` and the
protected source, not fixed generated IDs from a saved outcome. Verify the
relative opportunity-to-next-match ordinal and exact clocks for these bounded
graphs; earlier allocation holes due to future package deadlines are not
missing history. No competing order allocation occurs at the registered target
opportunity in these fixtures. This is not a general arbitrary scheduler oracle.
Literal goldens now explicitly separate external observation from generated
mutation, including reservation commits and source/received clocks.

Continue all independent literal/Fraction cash, fee, debt, position, posting,
NAV/risk, reservation, lifecycle, mask/schema and source-coverage checks. Do not
relax risk tolerances or accept both pre/post position indiscriminately at one
bar. Tests include early/late/missing/duplicate commit, missing opportunity,
wrong journal despite correct terminal state and arbitrary generated-ID offsets.
Never edit raw evidence or rerun a financial account to repair an oracle.

## Source And Evidence Rights

New explicit context `Q121_U04_U07_CONTEXT=committed-dispatch-v1` has retained
root `.maturin/q121-16-4/attempt-001/u04-u07-native-03` and a distinct entry
schema. Prior `native-02` entry SHA
`1e16b7140d7d32e1e05812a9b34ae06ac68936967494149c60d167b80532b898`,
failed guard SHA
`17220b42dea549cbcb7ef82f3d7bdc8a24cc93847abc2c236a4cf65923237ee4`
and saved cash20manifest SHA
`351bee43bc7e343b35a73c37795b6b198c3527070ed6411cd293244427fa61fd`
must remain unchanged. Reconciliation is a new cold receipt; original FAIL
stays FAIL, and its account remains spent.

Only preexisting source changes allowed against the pinned prior1254source
entry: `pilot164/oracle.py`, `successor.py`, `successor_run.py`, `worker.py`,
`cleanup.py`, `tests/tools/u04_u07_literal.py` and
`tests/tools/test_u04_u07_successor.py`. Add focused dispatch/recovery modules
and tests explicitly. No Rust/core/account authority changes, new native build,
request/expectation/fee/price/sizing/clock/measurement/tolerance changes.
All303Rust inputs and original34manifest requests/expectations remain pinned.

Use a hash-bound historical base plus additive pin overlay, not another copy
of financial arrays/source snapshots. Source/old failure/packet/cleanup hashes
and all59existing intents are checked before entry. Exact wheel remains
`b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b`;
build seal, RECORD, source and actual loaded core/native/API/ABI are required.

## Gate Sequence And Call Limits

1. Pure tests through fail-sticky contract-only boundary; no native import,
   account, process, HTTP or optimizer inside the pure worker.
2. Separate `recover` cold command audits only saved cash20packet on the new
   oracle. Both child and monitored-parent receipts must PASS on current entry.
3. Only then exact RECORD-verified staging and one zero-account capability/
   origin probe. No installed fallback or reused cleaned staging.
4. Run manifest5 `U05-partial-one-lot`,10 `U06-quota-grace-daily`,28
   `U07-main-cancel-remainder`, in that order, once each. Cash19/cash20 cannot
   enter the financial roster. Intent precedes public simulate; full success/
   partial output precedes oracle. Fresh independent account per new case.
5. Final cold gate joins the original cash20packet with the three new packets,
   preserving each source entry/store/hash rather than rebinding old output.

Any new failure stops remaining work without automatic retry. Missing,
uncertain, deleted or duplicate intents cannot recreate a spent slot. Prior
four-case handshakes may still be checked, but only three accounts are newly
authorized; final four-packet proof is not four new accounts.

## Budget, Inventory And Cleanup

Keep the existing ceilings: one worker/numeric thread, RSS<=2GiB, RAM
available>=512MiB,120seconds/command,1200seconds cumulative. Include the
prior58.929098876193166charged seconds; do not reset previous costs.
Combined `native-02` plus new retained allocation<=3MiB, whole phase<=128MiB;
scratch<=64MiB, disk>=5GiB+64MiB,>=10000free inodes. Forecast complete four-
packet evidence1.5MiB remains conservative, not a measured worst case; the old
packet is referenced, never copied or truncated to fit. Guard current elapsed
and process-tree RSS, disk/RAM/retained/scratch while running.

Only disposable root is
`.maturin/q121-16-4/attempt-001/scratch/u04-u07-native-03`.
Host PID/cwd/fd/maps ownership and protected-hash checks precede removal;
emergency financial outputs must be preserved. Retain all wheels, failed/
successful receipts, logs/JUnit, original packet/blobs, data and environments.
Record actual resources and cleanup even if the queue stops. No network,
build/install, optimizer, CI/push/release or Q121-16.5 activation.
