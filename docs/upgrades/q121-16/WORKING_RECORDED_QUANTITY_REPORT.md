# Native quantity corrections while a spot order is working

28 November 2026 UTC. [Admission](WORKING_RECORDED_QUANTITY_ADMISSION.md),
[machine result](working_recorded_quantity_result.json) and
[general requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

The earlier provider refused any quantity-changing correction while an
ordinary spot order still worked. All three before-change controls retain
one original fill and its untouched hold. The current engine previews the
authoritative correction, then stages release and re-reservation at the
current correction boundary using the adjusted working quantities. It
commits money and order lifecycle only after the new hold passes native
spendability and the corresponding report passes preflight.

| Control | Native result |
|---|---|
| First fill increases from one lot at 100 to two at 97 | Available cash 602 and reserve 202, with two owned lots. A later one-lot fill, cancel and three-lot exit reconcile to cash 1,017, gross +23, fees 6 and net +17. |
| First fill is busted and its fee is reversed | Available cash 697 and reserve 303, with zero owned lots. A subsequent one-lot fill, cancel and exit reconcile to cash 1,005, gross +7, fees 2 and net +5. |
| Available plus released collateral is one unit short of the new reserve | Reject at native preview. The incomplete book retains available cash 0, reserve 202, one owned lot and zero corrections. |

The update keeps the original execution economic time at 5 and the
correction availability at 8. Both reserve operations post at 8. The
callback learns the original state at 11 and revised state at 14. A fresh
process restores one existing fill and the exact 1 MiB caller, then
records two new fills. The original audit keeps the one-lot fill while the
revised audit keeps its corrected quantity or bust.

The three exact targets agree on 24 stored native books, 42 physical
original fills, six inherited observations and six fresh restores. The
cold readback opens the existing ledgers with native execution disabled.
The maintained tests cover the increase, funded bust and unfunded bust.
The first test fixture omitted the mandatory empty operations tuple. A
wheel test then passed using repository Python imports. The successor
pins the wheel import root and reruns the tests. Both earlier receipts
remain available.

The audited ordinary spot scope uses explicit incremental source corrections.
Working position-margin, reduce-only and special-order quantity corrections,
general imported outcomes and shared-owner settlement stay OPEN. The old
Rust missing boundaries, optional Nautilus owned-stop scope and declared
OHLC/OLHC paths keep their existing evidence status.
CI, release, push and default promotion await approval.

## Terminal custody and scratch cleanup

The terminal check removed 449,443,525 logical bytes in
3,938 inactive scratch files. It also retired
6 superseded core-only extractions,
covering 50,596,870 logical bytes in
4,560 verified files. Their exact wheel
archives remain available for reinstalls. Filesystem-wide available space
changed by 580,263,936 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 498,104 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `working-recorded-quantity-47/exit-custody.json` links the receipt.
