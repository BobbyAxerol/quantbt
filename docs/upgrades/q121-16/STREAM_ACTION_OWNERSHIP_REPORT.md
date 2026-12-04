# Financial stream action ownership and closed-action accounting

28 November 2026 UTC. [Admission](STREAM_ACTION_OWNERSHIP_ADMISSION.md),
[requirements](GENERAL_COMPLETION_REQUIREMENTS.md) and
[migration](migration.md). The scoped software tests and local scratch cleanup are complete.

## Order reserves belong to the order's action

`FinancialActionPlanV2` already partitions physical accounts. The report checked
every native order reserve for every action. With two separate owners it could
mark a completed action as open because the other owner still had a limit order
working.

The original native event-driven book reproduces this. Account 0 bought 2 at
100 and sold 2 at 110. Cash moved from 1,000 to 1,018 after fees and the
position was flat. Account 1's unfilled order 103 held 2 in reserve and had
998 available. The original report gave both actions the same reserve
obligation and omitted the actual closed win.

The current reader joins the reserve's order ID, reservation ID, currency and
native amount to the exact order's physical owner. An unknown order, conflicting
reservation ID, invalid mask or incomplete resource rows makes the evidence
invalid. Present order state without the order schema cannot prove closure.
The new reserve witness participates in report identity when reserve rows are
present. On the original book, account 0 is now one closed action with net
PnL +18 and win rate 100%. Account 1's order and reserve still keep it open.
The matcher, fee reserve policy, native ledger and original book retain their
previous bytes.

## Action membership across input admission and restore

Pass an existing `FinancialActionPlanV1`, `FinancialActionPlanV2` or
`FinancialActionPlanV3` as `outcome_plan` when constructing the opt-in
`NativeFinancialStreamSessionV2`. It records the exact typed plan in the native
root admission witness. Suffix callers cannot add a replacement plan.
Use the original root and the same plan to restore, along with the full
checkpoint SHA and the caller schema. Append keeps the existing input-generation
and operation-clock rules. The ordinary stream without an action plan retains its
original wire identity.

Call `result(finalize=True)` to report action outcomes after all required input
has been admitted. The report still checks cash, inventory, orders, reserve,
claims and received knowledge. A healthy chunk before finalization cannot
claim a closed-action population. Action reporting uses the existing native
money reducer and does not convert marked equity into closed trade PnL.

| Original control | Native result |
|---|---|
| Two recorded linear accounts, paid funding revision and later quantity/basis correction | Four actual fills. Account 0 closes 2 at 115 against corrected entry 90, gross +50. The original entitlement used 4 lots and its paid amount revises to −40. After fees the actions are +8 and −22. The combined report shows two closed actions, one win and net −14. |
| Two sequential client spot packages, newly admitted exit liquidity | Four entry fills and two exits. At horizon 27 both physical books were flat and four events were pending. Exit fills at 25 and 26 are received at 28 and 29. The final report shows two closed actions, one win and net +9 after fees of 7.50 and 3.50. |

Both source lifetimes restored the full 1 MiB caller payload and continued
without replaying the prefix. The first restore test for each lifetime stopped
in a test reader that indexed a typed native work witness as a mapping. The
saved work shows zero suffix fills before either failure. The later runs use
those same original prefix checkpoints. The original reserve oracle also
underestimated the two-partial-fill fee bound and is preserved with its failure.

## Source and installed verification

All 544 native inputs match the exact prior native17c source registry. The
core candidate has 754 package inputs. Source, wheel and wheel rebuilt from
sdist each pass 3,174 strict pure tests. The original wheel and rebuilt wheel
have SHA-256 `29d2d9a2c0e5b31215da34f27f27dad7c259ff2b6e95b1686a9365ca78d7dca5`. The sdist has SHA-256 `a943173ca10bf67af14ef0f7585ca08e8e05747d3b661f49cbc93aca4d45eba0`.

The six stream lifetimes produced 30 original fills. The static reserve book
adds two more fills. 15 native owner
constructions include the two pre-append failures.
8 restores preserve the measured inherited
and physical suffix counts. The current readers check all 16 original returns
on all three software targets. The current installed historical reader also
checks 51 original books and 153 checkpoint views. Nine earlier stream
outcome reports remain exact and 18 earlier package reports satisfy the
existing V5 monetary migration.

The first pure receipt is retained because an auxiliary reader changed while
it ran. A fresh exact-pinned test run passed. The first sdist-wheel rebuild
was stopped by a temporary-file scan race in the supervisor. Only the missing
wheel was rebuilt from the exact original sdist, with no replay of financial
owners. The earlier test, prelaunch and interrupted passive read receipts are
preserved in the [machine result](stream_action_ownership_result.json).

## Terminal custody and scratch cleanup

The terminal host check removed only this run's inactive scratch.
Observed available space increased by 60,792,832 bytes. Exact current artifacts,
installed consumers, original books and offline tooling remain available.
The second full protected read matched 468,699 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `stream-action-ownership-35/exit-custody.json` links the receipt.

## Remaining scope

The physical account partition and the existing V3 client package scope
govern these tests. Shared physical-account strategy/package attribution,
independent hedge inventory with cross collateral, general native margin and
liquidation, deep imported ownership/product lineage and broader FX/async
composition remain open. Python/Numba and other endpoint-specific automatic
closed-outcome sources still require their own evidence.

CI, release, push and default promotion remain pending approval. Legacy V2/V3
reproduction keeps its historical results, Nautilus remains opt-in owned stop,
and OHLC/OLHC are declared simulated price paths.
