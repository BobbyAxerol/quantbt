# RI-P Step 1 — Allocation And Slot-Replay Prerequisites

The owner accepted the RI-09 inventory and authorized all five scoped RI-P
steps on 28 November 2026 UTC. This read-only inventory uses RI `c9a4c40`
on Q121 `353fa51`. The RI allocation plan can proceed. Slot execution keeps
its `PLAN_ONLY` disposition for the approved RI-P package.
[Package plan](../../../upgrade/implement.md#ri-apf-package-1) ·
[RI-09 evidence](ri-09-inventory-report.md) ·
[Machine evidence](ri-p-01-slot-inventory.json)

## Source bindings for the next steps

| Contract | Existing owner and usable scope |
| --- | --- |
| Common-capital screen | `PortfolioBaseline`, `APFMandate`, and the APF contribution owner bind RunKeys/lineages, incumbent capital, candidate cap, cash or proportional funding, replacement and reserve floor. `new_capital` gives a different capital question. Sleeve fees stay in net returns. |
| Causal allocator | `APFRecipe` and `allocation_groups.grouped_weights` implement equal-weight and inverse-volatility research. `training_keys` requires its own separately available vintage and compatible alpha/economics. Fixed baseline weights are separate from fitted weights. The new plan will retain effective time, cash/fallback, feasible limits and target turnover. |
| Supplied joint-path reader | `APFJointReplayPlan` and `APFJointReplayCase` require exact named cases, immutable RunKey/manifest and distinct request bindings, the same opening state, market snapshot and coordinator, and registered capital/role. The canonical reader compares complete qualified full-account paths with no external funding changes. It reports original supplied provenance and explicitly leaves execution verification false. |
| Original financial authority | The existing endpoint and `FinancialExecutionWitness` own explicit request/result capture. The APF reader consumes a stored account. Creating a new execution witness would run the endpoint and falls outside this package. |

[APF joint-replay contracts](../../diagnostics/APF_JOINT_REPLAY.md) ·
[APF allocation source](../../../src/quantbt/diagnostics/apf/allocation_groups.py) ·
[APF training clocks](../../../src/quantbt/diagnostics/apf/research_inputs.py)

## Slot evidence and coverage

| Gate | Verified evidence and remaining requirement |
| --- | --- |
| ALC-04 and INT-06 | The historical Q121-16.6 result binds five actual modeled shared accounts under fixed 20,000 USDT opening capital on the TA/carry model, from 1 January 2022 to 1 January 2024. The archive retains five distinct original request hashes and exact wheel and packet manifest identities. This proof is confined to the original comparisons and retrospective role. |
| ALC-05 | Order intent and GTD expiry have typed owners. A slot policy still needs an independently registered campaign/entry-opportunity roster, including rejected, missed and expired attempts and known-at clocks. An open position or a completed fill cannot substitute for that roster. |
| ALC-06 | Q121 owns reservation, actual partial fills, effective cancel acknowledgements, reversal and outstanding-obligation states. A slot replay needs stable joins across those transitions with the physical account and resource release. The historical packet roster lacks that joined RI slot-policy control. |
| ALC-07 | Protective/hedge outputs retain their scoped evidence. A comparison with full slots needs matched controls showing actual protective and reduce-risk handling. The parallel bracket protection work retains its own custody and release gate. |
| ALC-08 and INT-09 | FIFO/tilt, causally available scores, actual cost and resource displacement require a complete matched route and policy receipt. The observed cash-reserve profiles do not certify an arbitrary route or a slot priority comparison. |

The five archived accounts all retain 730 eligible daily endpoints and open
terminal lifecycle. Event valuation gaps and a failed original prefix stay
visible. The archived economics qualify the frozen historical comparisons
under their original roles. The future RI-P replay gate requires an exact
slot-policy identity and its authorized matched campaign and feedback
roster. A source-only async claim and separate package action receipts
cannot fill that gap. [Q121 scoped acceptance](../q121-16/PHASE_16_6_ACCEPTANCE_REPORT.md) ·
[Archived accounts](../q121-16/JOINT_FIVE_LONG_ACCOUNT_REPORT.md) ·
[Archived economics](../q121-16/JOINT_SHARED_ACCOUNT_ECONOMICS_REPORT.md)

## Verification, ownership and next step

The passive probe verified five historical account records and 31 exact
receipt/artifact hashes, including the original installed native candidate
and packet manifests. The first probe read an ELF digest as a mapping. The
successor used the original scalar field and retained the failed log.
**92 public cold tests passed.** They cover exact bindings, adverse population and
frozen-capital guards, archival immutability and the bridge's original-role
distinctions. No financial account, fresh replay or native installation ran.

Primary Q121 `ed410fe` and detached `f2636b3` retain original risk,
execution and work-capture ownership. RI owns its inventory and opt-in
read-side use. Requalify affected rights, slot and transport gates on the
accepted Q121 integration base when available. This phase qualifies its
read-only scope. Step 2 is already authorized and may proceed on the
pinned RI base.
