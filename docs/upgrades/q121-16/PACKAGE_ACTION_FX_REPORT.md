# Observed FX for native package outcomes

28 November 2026 UTC. [Admission](PACKAGE_ACTION_FX_ADMISSION.md),
[machine result](package_action_fx_result.json) and
[general requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

The original Rust orders endpoint returned eight correct fills and final
reporting cash of 1,531.60 and 1,452.40. The observed FX report refused the
before-execution package plan because its action segment supported V2
only. The new reader uses the original V3 package membership and terminal
actor knowledge. It traces each qualified package spot cost to the
original operation, owning native order and its actual exchange execution
dispatch. It checks the order's physical account and the dispatch's
economic and available timestamps. A missing or mismatched witness leaves
the cost basis unavailable.

The same original book now reads with two closed actions, net −16,
win rate 50% and allocated fee 18. The six original fee roots use the
observed rates before their exchange dispatch. Two buys per owner use 2.
The two exits charge 2.20 and 1.80 foreign currency at the observed rate
2.5. The later quote of 5 at 32 cannot reprice those fees. The original
book is read without an execution owner or fill replay.

| Scope or clock | Literal result |
|---|---|
| Account 7 | Final cash 1,531.60 against reporting opening value 1,500. Closed net +31.60 and allocated fees 9.50. |
| Account 8 | Final cash 1,452.40 against reporting opening value 1,500. Closed net −47.60 and allocated fees 8.50. |
| Physical conversion before client receipt | Both spot conversions are booked at 30. At the static horizon 31, the two actions remain open with zero closed outcomes and unavailable win rate. |
| Final actor knowledge | Client reports arrive at 33. Both owners are flat in foreign assets and all accounting buckets reconcile at the final horizon. |

Source, exact wheel and rebuilt sdist wheel each pass the endpoint and
fresh-process restore cases. The restore returns the full 1 MiB caller
and inherits eight fills. The new generation confirms two terminal reports
with zero physical fills added. Independent cold readers cover 13 original
books, 80 actual original fills and 24 inherited fill observations with
financial execution disabled. Each target passes 3,200 strict pure tests.
The unchanged native artifact carries its 1,035 passing engine tests and
12 ignored tests. One initial source gate used the wrong test module path
and the corrected command passed 85 focused tests. Both receipts remain.

The FX view is explicit. It needs the exact original request or the
ordered original request chain for a finalized stream. Imported static
action histories continue to require V2. General account-sharing strategy
and package allocation, cross-currency native liquidation and venue async
authority remain OPEN. Nautilus stays opt-in owned stop. Historical legacy
reproduction, missing Rust boundaries and declared OHLC/OLHC paths retain
their scope. CI, release, push and default promotion await approval.

## Terminal custody and scratch cleanup

The terminal host check removed only this run's inactive scratch.
The removed inventory contained 37,132,680 logical bytes in
3,502 files. Filesystem-wide available space
changed by 46,694,400 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 492,941 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `package-action-fx-43/exit-custody.json` links the receipt.
