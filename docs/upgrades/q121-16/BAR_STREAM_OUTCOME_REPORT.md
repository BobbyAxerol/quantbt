# Closed trade outcomes after native chronological input restore

28 November 2026 UTC. [Admission](BAR_STREAM_OUTCOME_ADMISSION.md),
[machine result](bar_stream_outcome_result.json) and
[general requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

The prior callback API refused even a pristine stream with an owned
native outcome journal. The new path keeps the journal through append
and fresh-process restore. Reuse the original completed-result reducer
with the actual native fill, funding, fee and position facts. A distinct
outcome source binds those facts to the input root, admitted generation
chain, final tape and original-fill work counter.

Enable `capture_executed_outcomes` and declare the account currency on the
existing chronological Rust callback owner before `begin_bar_inputs`.
The ordinary audit result keeps the executed-outcome group unavailable
until all admitted inputs have been processed and input is finalized.
Its trade population uses completed position episodes. Closed actions
still require separate action membership and completion authority.

| Lifetime | Restored actual execution and accounting |
|---|---|
| V4 partial limit with funding | Buy 1 at 100 on bar 1, buy 1 at 90 on bar 3 and sell 2 at 120 on bar 4. Gross +50, fees 4.30, funding 1.10, closed trade +44.60 and equity 1,044.60. |
| V4 owned TP on OHLC | Entry 95 on bar 2 occurs after the bar's high 110. The first eligible TP is the next open at 105. Fees 2, closed trade +8 and equity 1,008. |
| V5 open close-ingress position on OLHC | Close entry 1 at 100 remains open through mark 120. Fee 1 and equity 1,019. Closed count zero and win rate unavailable. |

The first two controls each return one winning closed trade. The V5
control retains the open episode and its basis. Restore matches the exact
original native journal bytes before the suffix begins and returns the
full 1 MiB caller. Repeated input admission yields the same receipt.
Mutating the root, an older receipt, work counts or finalization cannot
qualify the original detached source. Report reconstruction does not
advance a matcher.

The source, wheel and rebuilt sdist wheel each process three prefixes and
three restored suffixes. The cold readers cover 18 original books, 18
original fills and six separately counted inherited fill observations.
Each target passes 3,311 strict pure tests including the complete detached
event outcome module. This uses the exact previously tested Rust artifact.
The initial test-module path, malformed-binding guard and strict collection
count failures are retained with their corrected receipts.

This qualification is for full start-zero V4/V5 with owned execution,
ordinary finite modeled candle capacity and memory audit reporting.
Nonzero callback windows, explicit liquidation-policy outcome restoration,
general carry-in and native async, FX, hedge and shared action authority
remain OPEN. Nautilus stays opt-in owned stop. Legacy reproduction,
the missing old Rust boundaries and declared OHLC/OLHC paths retain
their scope. CI, release, push and default promotion await approval.

## Terminal custody and scratch cleanup

The terminal host check removed only this run's inactive scratch.
The removed inventory contained 37,158,012 logical bytes in
3,502 files. Filesystem-wide available space
changed by -9,670,656 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 496,506 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `bar-stream-outcome-44/exit-custody.json` links the receipt.
