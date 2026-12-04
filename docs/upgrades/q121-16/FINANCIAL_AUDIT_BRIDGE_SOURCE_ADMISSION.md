# Financial Audit Bridge: Explicit Input And Native Lineage

22 November 2026 UTC, baseline `0a0102e`; registered before source edits.
Continues [EXM-04/05](../../../upgrade/implement.md#q121-16-7-execution-p0-p3)
and [Q121-16.7](../../../upgrade/implement.md#q121-16-7), under the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[guide Q121-15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
Q121-16.6 stays scoped complete; this is not CI/release authorization.

## Contract And Source Work

1. Preserve the exact legacy financial-request fields, identity and defaults.
   Add a separate frozen V2 audited request with an explicit V1 audit plan:
   opening clock, positive operation/posting/state/auxiliary budgets and bounded
   page rows/cells. Require `financial_outcome_audit_v1` before native mutation.
   Existing wheels must reject it; do not advertise the native capability before
   every native path is wired and qualified. The outer V1 envelope is unchanged.
2. Add read-only bounded capture of CarrySession dependencies: actual borrow,
   entitlement/payment, claim/redemption/product state and exact execution
   report-to-operation links. Preserve physical and knowledge frontiers. Capture
   must be explicit, detached, budgeted before copying and retention-aware;
   omission is not an empty complete population. No new balance authority,
   replay, inferred funding or action completion. Legacy output stays unchanged.
3. Author a lossless native operation-page codec for the captured account
   journal, including nested correction replacements, fees and reservation
   resources. Exact decimals are strings and IDs/counts are integer values,
   never float or debug-string payloads. Fixed typed rows, explicit sections and
   checked cursors/cell budgets; no truncation or repeated whole-journal scan.
   This internal codec alone does not enable the public capture capability.

The next integration must connect these contracts to successful and partial
native owners, capture opening/terminal/account/plan facts and carry dependencies,
and build the executed-outcome producer/shared report. Those remain required;
source-only proof is not native/runtime/account qualification. Complete capture
means complete retained committed facts, not request success or action closure.

## Verification And Resources

Read AGENTS, ownership ADRs, linked guide and cleanup runbook before editing.
Save genuine existing-file preimages first; independent writers have disjoint
write sets. Freeze only after all writers finish. Source/negative tests cover
legacy identity, exact types, tampering, schema/capability rejection, uint64
extremes, correction/fee/resource lineage, retention, capacity, future clocks,
detached snapshots and no default invocation. Rust tests are authored here;
compile/execute requires a separate prospective native admission. Do not count
Python source guards as executed Rust semantics.

Start 03:47 UTC; hard stop 06:10 UTC. One test worker/numeric thread,
source RSS <=512 MiB, <=600 command seconds total and <=180 seconds/command;
scratch <=64 MiB, retained <=64 MiB plus16 MiB publication. Keep available RAM
>=512 MiB, disk >=5 GiB plus192 MiB whole remaining forecast, >=10,000 inodes.
Zero native imports/accounts/builds/optimizer/JIT/network. No old study rerun,
default promotion, CI or release. All failures and costs stay in the ledger.

Cleanup inventory is only the new ignored lane's `scratch/`. Protect the prior
foundation terminal manifest, source, artifacts, every old receipt, private data,
alphas, environments and offline dependencies. Two host PID/FD/maps checks and
two inherited hash checks precede exact inactive cleanup, receipt and local
commit. Preserve the owner's unrelated plan hunk. A fresh bounded native lane
and public once-only controls are required after source integration.
