# Native spot FX costs at original execution

28 November 2026 UTC. [Admission](NATIVE_SPOT_FX_ADMISSION.md),
[machine result](native_spot_fx_result.json) and
[general requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

The prior explicit FX view rejected ordinary Rust spot results that
already retained their exact executions and cash. The repair joins the
original native order/report operation link to its exchange dispatch.
Modeled fills verify their native order cause. Recorded spot facts verify
their exact authored order and report, committed amount, price, revision,
currency and fees. The earliest actual qualifying dispatch owns an
identical report retry. Native package completion keeps its own before-bound
authority and existing FX provenance.

| Actual original case | Verified result |
|---|---|
| Ordinary modeled spot | Eight fills and two complete foreign conversions. Closing cash 1,531.60 and 1,452.40. Net +31.60 and −47.60, allocated fees 18 and win rate 50%. |
| Ordinary recorded spot with fee correction | Eight original fills and one fee adjustment. The original quote for the 2.40 corrected fee is 2.5. Allocated fee for that fill 6. Final cash 1,531.20 and 1,452.40. Closed net −16.40, allocated fees 18.50 and win rate 50%. |
| Expired rate at an original fill | The eight fills and cash reconcile. The FX lens refuses the stale rate. A fresh quote observed afterward cannot change eligibility at the original exchange dispatch. |
| Fresh-process recorded restore | Six original fills and outstanding feedback at 24. Restore preserves cash, the original input chain and the exact 1 MiB caller. The suffix contributes two physical conversion fills and the fee correction. |

The explicit FX view is a reporting option on the existing audited
orders endpoint. It requires the exact original typed audited input or
complete original request chain for a finalized durable stream. The
matcher does not run to answer a cold reporting request. Report fee
valuation uses the observed quote at the financial root and the native
cash already reflects the paid fee. Closed action metrics follow whole
action settlement.

The source, exact wheel and rebuilt sdist wheel each read the three
unchanged original books. They also run and independently read three
new recorded lifetimes across the software targets. The complete
roster has nine books, 48 new original fills and 18 inherited fill
observations. Earlier package FX provenance still reconciles. Each
target passes 3,313 strict pure tests against the exact native
provider, with no native imports during cold readback.

The first stream harness chose the default modeled source mode, which
correctly rejected recorded ingress before a financial fill. The
successor explicitly declares `recorded_reports` at construction and
restore. The original refusal and all exact execution evidence remain.

Distinct shared strategy and package accounting, arbitrary imported
ownership, native margin/partial/async/FX/hedge and generalized restore
remain OPEN. Nautilus stays opt-in owned stop. Legacy reproduction, old
missing Rust boundaries and declared OHLC/OLHC paths retain their scope.
CI, release, push and default promotion await approval.

## Terminal custody and scratch cleanup

The terminal check removed 37,173,088 logical bytes in
3,502 inactive scratch files. It also retired
6 superseded core-only extractions,
covering 50,537,410 logical bytes in
4,560 verified files. Their exact wheel
archives remain available for reinstalls. Filesystem-wide available space
changed by 105,660,416 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 495,456 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `native-spot-cost-clock-45/exit-custody.json` links the receipt.
