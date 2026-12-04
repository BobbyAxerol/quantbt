# Accrued Claims, Spendability And Net Next-Leg Funds

23 November 2026 UTC. Existing Q121-16.8, not a new research phase.
[Source admission](CLAIM_NEXT_LEG_PREPARATION_ADMISSION.md),
[runtime admission](CLAIM_NEXT_LEG_RUNTIME_ADMISSION.md),
[source review reconciliation](CLAIM_SOURCE_REVIEW_RECONCILIATION.md),
[structured evidence](claim_next_leg_reconciliation.json),
[result and required custody](claim_next_leg_result.json).

**All14 registered short controls satisfy their scoped oracle:**12 completed
accounts and2 planned InsufficientSpendable prefixes. The prefixes are not
completed/valued accounts. Each public/native batch is invoked once; zero
optimizer, fit, build, account retry or change to production/default/version.
This is synthetic financial-contract qualification, not alpha profitability,
venue calibration, full-guide acceptance or a reason to reopen16.6studies.

## HDA-03: Income Once, Cash Only When Paid

The opening account owns10 receipt units, split4available/6locked, at ratio1
to BASE. BASE cash0.03 is offset by principal8 and interest0.05. A linear
short hedge is215lots of0.01BASE at basis/mark100. Currency quanta1e-6.
Opening finite principal capacity10 is not an automatic borrowing instruction;
no new borrow, interest accrual or funding event occurs in these controls.

At price100, whole NAV is198 QUOTE and whole delta is-0.17BASE. A declared
distribution0.02BASE per receipt explicitly includes locked custody, accruing
0.2BASE. Whole NAV rises to218 and delta to+0.03. Partial/final payment moves
that same entitlement from receivable to available cash, with no second income.

| Snapshot | BASE available | BASE reserved | BASE receivable | Whole NAV QUOTE | Whole delta BASE |
|---|---:|---:|---:|---:|---:|
|Before accrual |0.03 |0 |0 |198 |-0.17 |
|Accrued, unpaid |0.03 |0 |0.20 |218 |+0.03 |
|Payment0.08 |0.11 |0 |0.12 |218 |+0.03 |
|Final payment0.12 |0.23 |0 |0 |218 |+0.03 |
|Reserve0.10 after payment |0.13 |0.10 |0 |218 |+0.03 |

Every actual accrual/payment/reserve posting is joined by operation/source ID,
economic/available clock, account, currency, bucket and before/after counts.
Ordered atomic operation blocks are preserved; only bucket rows inside one
atomic operation may permute. Three full-revaluation bump pairs per snapshot
agree with the independent whole-wallet/debt/claim/hedge value. Receipt custody,
hedge quantity/basis and realized PnL do not change. Payments are not external
capital flows, and no extra yield/claim is inserted.

Two independently executed guard controls prove ownership is not spendability:

| Attempt at16 | Spendable | Other owned value | Expected actual outcome |
|---|---:|---:|---|
|Reserve0.10BASE before payment |0.03BASE |Receivable0.20BASE |InsufficientSpendable, operation3000 |
|Reserve5receipt units |4units |Locked6units |InsufficientSpendable, operation3001 |

Both retain the committed accrual and prior risk snapshot218/+0.03, with no
reservation/debit surviving the failure. Native status is INCOMPLETE, lifecycle
CARRY_INCOMPLETE; terminal NAV and valuation-derived account arrays remain
unavailable. The retained risk snapshot is **not** relabeled terminal NAV0/218.
Only after payment does reserve0.10BASE succeed. These are matched prefix
replays of one declared tape plus the full final journal, not a live-session
checkpoint/recovery or generic borrowing/margin certificate.

## LEG-06: Funds Passed To A Dependent Leg

The common prefix sells100A at2B/A and pays2B output fee: exactly198B, not
200B, is available for the next leg. Lot0.01, currency quantum0.0001; fixed
prices2/2/1 and fair FX A1/B0.5/C1/D1 are declared synthetic facts. The second
leg buys C with B, and the third sells actual net C back to A. All command,
report, fee, package, leg/resource and clock identities are checked.

| Case | Second-leg actual funds/debit | C passed to leg3 | Remaining custody | Final NAV in A |
|---|---|---:|---|---:|
|Output fee0.99C |198B trade |98.01C |None outside A |98.01 |
|Input fee1.9602B, lot demand |196.02B trade +1.9602B fee |98.01C |0.0198B |98.0199 |
|Third-currency fee0.99D |198B trade; D paid separately |99C |9.01D |108.01 |
|Fee-inclusive quote budget197.9802B |196.02B trade +1.9602B fee |98.01C |0.0198B |98.0199 |
|Minimum notional200B |Second leg rejected |0 |198B |99 |
|Minimum10000lots vs affordable9900 |Second leg rejected |0 |198B |99 |
|Positive resource rounds below1lot |No second order/fee/debit |0 |198B |99 |

All cases start with100A, except the third-currency case also starts with10D
(initial NAV110A). Therefore108.01 is **not** a gain relative to the other
100A controls; its loss1.99A reconciles to the declared fees. Fees are already
in physical wallets/NAV and are not subtracted again from the report.

Allocation and physical spend differ. The input-fee lot case allocates198B
but debits197.9802B; the remainder0.0198B is owned custody, not swept A cash.
The zero-after-rounding case allocates1B count, but spends0 and emits no order
or fee. Dependent node3 remains WAITING. Both minimum refusals preserve the
committed prefix and never charge an unfilled second leg. Residual B/D keeps
sweep/lifecycle incomplete even where requested quantities are fully filled.
No resource shrinking, hidden top-up, cross-wallet funding or retry is used.

## Proof And Preserved Failures

Before outcomes: seven rational claim baselines/59adversaries; seven LEG
literal cases/seven fabricated decoder baselines/39adversaries; AST/no-SDK,
review and architecture gates PASS. Initial42-negative claim receipt is retained
as the narrower predecessor, not another42distinct final controls. A test-local
NameError during review expansion is retained with its source hash/error/cost.

Independent source review corrected three real oracle issues before execution:
partial valuation arrays, required completion headers, and global sorting that
could hide operation reordering. The suggested JSON newline bug was disproved
by actual parse/AST/byte readback and withdrawn by the reviewer; no fabricated
production fix. A reviewer discovery search exceeded its32MiBread allowance;
that original operational gate stays NOT_CERTIFIED, with bounded follow-up and
all costs retained. No financial correctness gate is waived by this exception.

Exact636member core wheel19ff11cb/native d8f8c07a with463Rust source pins are
reused. Fresh outside-checkout RECORD/origin/ELF/capability and14typed-input
metadata-only handshakes PASS before finance. Complete returns or exceptions/
partial owners are saved before assertions. Native/financial/public output caps
are unchanged; no audit field is dropped. Full cold reconstruction checks86
saved manifests and catches87mutations of actual packets with zero account replay.
An independent stdlib consumer verifies101manifest pairs including identity,
actual raw arrays and all14semantic outcomes, with no open correctness finding.
It reuses the inspected semantic oracles, not a second account execution, and
does not independently rerun the87mutations. Required final host custody is
linked by the index; a missing terminal receipt is not cleanup PASS.

Every14intent/native debit, source/old/new test cost, cap/RSS measurement and
retained outcome is indexed. Only registered inactive scratch/extracted target
is disposable, after host-owner checks and two inherited protected reads. Raw
evidence, source, artifacts, data/private alphas, environments and offline
dependencies remain. No claimed speedup or economic inference from these tiny
controls; no network, CI/push/merge/tag/release/default promotion.

## Remaining Acceptance

HDA-03 and LEG-06 now have bounded current public composition witnesses,
not whole-row PASSs. Of19 inherited follow-ups,12have bounded current witnesses,
5historical witnesses still need applicability joins,1has an existing unsupported
boundary, and1concrete composition remains open: A121-21 authoritative sleeve/
capital/cost assignment and unallocated residual. Previously recovered fees/
funding/wallet/NAV do not establish zero attribution residual or netting savings.
Do not rerun the five saved shared accounts to manufacture that attribution.

Broader310-ID/96-WP current dependencies, routes/presets/privacy/migration/handoff
remain; R04UNKNOWN/R05INCONCLUSIVE and accepted observed-data/lifecycle limits
are preserved. Q121-16.8/full acceptance remain OPEN, not release-ready.
