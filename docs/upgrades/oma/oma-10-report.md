# OMA-10 — Risk actions and terminal accounting

The approved goal admits bounded modeled risk work on Q121 `/112`
(`320cc4a80213502a13287531f893ad76754d2fe2`). The OMA-09 modeled package,
custody and ledger witness is sealed at `2e3afad`. Venue finality and Original
shared replay remain with their named owners. This lane uses independent
synthetic position, mark, fee and funding fixtures. Maintenance uses the
existing native model-proposal owner and a declared local limit; a mark
breach alone does not publish a fill. The OMA-03/04/05 and OMA-06–08 receipts
retain their precise account, risk and execution scopes.

[Unified plan](../../../upgrade/implement.md#oma-10) ·
[W1–W7 and exit](../../../upgrade/QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md#goi-oma-10) ·
[Detailed guide](../../../upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma-10--risk-actions-forced-repayment-liquidation-terminal) ·
[OMA-09 handoff](oma-09-closeout.json) · [OMA-03](oma-03-closeout.json) ·
[OMA-04](oma-04-closeout.json) · [OMA-05](oma-05-closeout.json) ·
[OMA-06–08](oma-06-08-goal-closeout.json)

| Guide | Public route and source | Owner, clock and capability | Evidence, exit test and open scope |
| --- | --- | --- | --- |
| W1, LIQ-02/03/04 | `QuantBTEndpoint.event_driven(...).simulate`, `RiskRequest`, native `assess_risk_v1`, carry funding and marks | Q121 owns marks, funding postings and risk. The risk snapshot identifies its mark basis and clock. | Long 10 at 100 with 200 equity before loss and 1% MM. Check root 8000/99, snapshots at 80/81, cash entitlement once and haircut versus NAV. Exact account rules retain the profile gate. |
| W2, LIQ-01, INT-04 | Native order command arrival, order cancel-effective handler, received feedback | Q121 owns reserve/release and reports. OMA owns action-aware recovery oracle. | Open-order and cancel tests cover effective/receipt semantics. A full trace must show two useful releases during breach and durable recovery without premature resource release. |
| W3, LIQ-05/06 | `maintenance_check`, `CarrySessionV1::check_maintenance_ioc`, native match and posting | Declare `order_maintenance_ioc_v1`. The attempt has a native decision clock. Arrival, execution, posting and receipt keep their own identities. | Close 10 against depth 4. Verify actual signed lot and fee, remaining six and recomputed risk. Debt repayment or conversion requires eligible native currency and an authorized producer channel. |
| W4, LIQ-08 | `financial_audit_page`, current risk report, `LiquidationCloseoutV1` for its own qualified event result | Q121 owns terminal money and liability state. OMA publishes scoped channel and unsupported dispositions. | Verify missing depth, negative equity, no duplicate charge, carried liability and exact restore applicability. Takeover, insurance and special settlement require their own authority. |
| W5, LIQ-07, INT-08 | Native `RiskRequest` joint scenario and actual risk assessment | OMA binds scenarios. Q121 owns risks of actual fills, margin pools and collateral. | Recheck hedge worsening, approved sparse events and coherent marks. Exact venue PM ordering and the joined haircut/planner/residual case keep separate dispositions. |
| W6, R1M-06…08, COR-13/14 | Existing fixed-fact observation plan and native maintenance route | Q121 owns committed postings and availability, endpoint owns preparation, OMA owns normalized valuation controls. | Compare 80/81, gap 75 and payment at 81. Fixed-fact sampling and actual eligible matching have separate witnesses. |
| W7, COR-07/08 | Native maintenance IOC and existing event outcome liquidation audit | Authorized channel defines what can actually post. Fees and later settlement use their binding on the declared product/profile. | Check matcher-driven, cancel-only, stalled/incomplete and retained adverse outcomes. Exact takeover, forced conversion, special fees and async FX require the registered authority and the closing test. |

The first source lane uses the exact native ELF from the OMA-09 installed
candidate. The approved phase permits one sequential worker, 2 GiB test RSS,
4 GiB offline build RSS, 2 GiB incremental scratch and 128 MiB newly retained
evidence within six hours. Each admitted lane records a narrower envelope,
the exact synthetic source files and scratch inventory with at least 5 GiB
free reserve. Keep original failures, current artifacts and logs by hash.
[Gap register, group 6](../../../upgrade/QUANTBT_OMA_09_12_COMPLETION_GOAL_APPROVAL_V1_2_VI.md#register-10-nhóm-gap) ·
[Cleanup gate](../../BUILD_TEST_CLEANUP.md#before-a-run)

## Funded actual maintenance slice

The `/112` predecessor refused the ten-lot maintenance IOC before matching.
Its full-close funding preview returned `INSUFFICIENT_NATIVE_CURRENCY`, while
the fixture had only four executable lots and 200 available quote counts.
This source correction keeps the native maintenance authority and the
quote-opportunity arrival frontier. When only the whole-close funds preview
fails, the authorized IOC can reach its existing matcher. The matcher
previews actual fill risk, fees and spendability before posting. With depth
four, it matched four at 76, realized −96, posted a fee of two and retained
six lots. Equity moved from −50 to −48 and maintenance shortfall from 57.5 to
52.5. No eligible quote and an unfunded actual ten-lot slice both left the
position and cash intact. Cold restore reproduced the fresh run from before
arrival and from after the partial fill while its receipt was pending.

The literal funding case posted −50 once at an unchanged mark. Equity fell
from 1,000 to 950 against maintenance 970. The separate mark-81 case moved
health from 1.9 to −0.1 with a funding debit of two. The exact source run
passed 1,305 OMA-09/10 cases. The two exact predecessor controls retain the
original refusal and the previously funded maintenance route. All scratch
for the failure, build and successful run was removed with hash verification.

[Source, failure, restore and cleanup receipt](oma-10-maintenance-actual-slice-source.json)

## Cancel-effective recovery, collateral and native debt

Two working orders used 80 and 30 of initial margin at the fixed mark of 50.
The native funding debit of 110 knocked signed free initial margin to −100.
The first effective cancellation released 80 and was valid with −20 still
remaining. The second released 30, restoring +10. The signed witness uses the
native eligible collateral, actual initial margin and audited live leaves.
Native admission refused a one-lot increase until both cancellations were
effective. The cancellations committed at 9 and 14 and their reports became
available to the client at 12 and 17. A repeated cancel command produced no
second release. Cold continuation across the first pending cancel preserved
the full report sequence and terminal state.

The paired 0.8 and 0.5 collateral policies used identical marks, debt and
positions. Economic NAV stayed at 350 before recovery while eligible
collateral fell from 150 to −150. Under the stressed policy the declared
IOC matched four, retained six and ended with NAV 352 and a 152.5 margin
shortfall. The recall and repayment attempt each reported a shortfall for
the same unpaid 600 principal. Quote proceeds and recognized collateral
stayed in their native currencies. Eleven source cases passed. Original
fixture errors and both cleanup receipts remain pinned.

The haircut case uses paired declared profiles. The exact account-effective
transition and venue takeover, forced conversion, settlement and async-FX
claims retain the producer and venue gates.
[Clock, margin and debt receipt](oma-10-cancel-haircut-debt-source.json)

## Exact installed roles and local handoff

The source and both fresh offline wheel roles passed the same 1,383 node IDs
on the qualified `/112` native ELF. Each wheel verified the bytes and origins
of 485 loaded core modules and passed two exact predecessor controls. The core
producer receipts remain applicable because the Python package tree is identical
to the earlier packaged source. The new recall checkpoints before and after
the attempted repayment reproduced the same native carry trace, 600-count debt,
four-lot fill, fees and terminal state as the fresh run.

The three roles emitted identical economic, clock and ledger traces. The
atomic spot transaction posted quote debit 100 and base credit 100 with NAV
200 at every retained observation. On a separate fixed-fact account, the
finer path 100/110/80/95/98 had 27.27% drawdown and the coarse path 100/98
had 2%. Both paths retained the same execution identity. Cleanup inspected
the installed targets, rehashed 1,472 protected files and observed 239,063,040
additional free bytes. Consumer reruns require fresh installation.

The local handoff supports the independent OMA-11 SDK, fixed-fact and research
reader lanes. The full OMA-10 claim retains its exact venue and profile gates.
[Local handoff and installed receipts](oma-10-closeout.json) ·
[Risk action profiles](oma-10-evidence/risk_action_profiles.md) ·
[Liquidation and cash checkpoints](oma-10-evidence/liquidation_state_table.md) ·
[Acceptance and authority register](oma-10-evidence/risk_action_limitations.json)
