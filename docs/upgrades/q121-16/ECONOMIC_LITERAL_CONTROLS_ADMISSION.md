# Economic Literal Controls: Finite Completion Batch

24 November 2026 UTC. Under the standing
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[Q121-16.8](../../../upgrade/implement.md#q121-16-8), following the selected
[requirement decisions](REQUIREMENT_DECISION_COMPLETION_REPORT.md).
The owner requests automatic recommended action in scope; no expired grant,
deadline, failed receipt or completed study is renewed.

## Purpose And Frozen Cases

The nine reviewed E121 rows have exact setup/assertion or selected-dependency
remainders. Register one small public-Rust batch rather than rerunning WFO or
optimizer studies. Use existing unchanged native accounting/lifecycle APIs;
compile an external integration crate, not a new extension wheel. No production
or old test source edits. Source writers finish and requests/expected values
are sealed before any financial execution.

| Requirement | Additional fixed control and independent expected facts |
| --- | --- |
| E121-04 | Opening NAV100 quote units; borrow40 BASE at FX1 under finite100BASE principal limit. Available/principal each+40, NAV100, remaining capacity60; over-cap second draw rejected with state unchanged. |
| E121-05 | Draw100, accrue5 once; capitalization and payment are separate tests. NAV1000 before accrual,995 after; cap/pay does not recognize expense again, duplicate source fact does not double post. |
| E121-06 | Quote cash200 plus BASE available3/locked10/principal100/interest5, FX1. Repay budget20, interest-first/partial: spend only3, interest remains2/principal100/locked10; NAV108 unchanged. |
| E121-07 | Buy2BASE at100; separate quote fee1, base fee0.002, third-token fee0.5 at FX2 tests. Quote/base/third balances and full NAV reconcile; no second quote fee or requested-gross inventory substitution. |
| E121-08 | Cash1000, long1 basis100; mark110 gives1010. Cash variation resets basis110 without closing; mark105 and explicit close leave1005, no double settlement PnL. |
| E121-10 | Positive derivative settlement10 becomes receivable, not spendable cash. Before payment NAV1010/cash1000/claim10; an attempted spend1001 fails without mutation. Payment preserves1010 NAV and removes the claim. |
| E121-15 | Separate owners: rebase quantity10 to11 at50 versus shares10 with ratio1 to1.1 against underlying50. Both500 to550; no cash reward or double income. |
| E121-16 | Holding10 at5 plus cash50 starts NAV100. Marked reward claim5 gives105; full payout gives cash55/claim0/NAV105 with recipient/source lineage and no repeat payment. |
| E121-18 | A100/B0; transfer30 with explicit0.25quote fee. A69.75 plus in-transit30 totals99.75, B cannot spend before credit; after payment A69.75/B30/claim0 totals99.75, no double credit. |

There are twelve test functions: one each for04/06/08/10/15/16/18, two for05
and three fee-currency variants for07. Thirteen top-level engine owners are
source-derived if the full roster completes (the rebase/share case has two),
not an instrumented generic runtime census. Unexpected failure stops remaining
financial tests; preserve full output and diagnose before any successor.

## Units, Clocks And Capability Boundary

Three currencies use explicit0.001 native quanta; quote principal limit200,
BASE100 and third-token0 units. Linear instrument lot/multiplier1. Prices/FX
are explicit synthetic facts, revision1, available at0, maximum age1000 synthetic
nanoseconds; actions use increasing economic/available/source sequences. Each
case declares its own constant BASE/third FX and mark before valuation. No peg,
venue fee/margin tier, observed execution or market-data inference is claimed.

Use ModelProposal admission for resource-requiring actions. Repayment is the
existing interest-first partial Carry policy; settlement/rebase/reward/transfer
use their named existing owners. All assertions compare actual balances,
positions/claims and canonical NAV; log complete state after each boundary.
No manually synthesized financial return, zero-filled missing mark or tolerance
relaxation. Floating value checks use absolute1e-9 plus relative1e-12; integer
counts are exact. Keep execution facts and source-derived work counts distinct.

## Gated Resources And Cleanup

Opening read02:12:57UTC; hard stop03:12:57UTC. Source commands at most300seconds
combined (three disjoint writers reserve45seconds each, main165), at most60s
each. Source RSS512MiB. Compile offline, one job/thread, at most300seconds;
each exact native test at most30seconds, total compile/test commands900seconds.
Only run test i+1 after i returns a complete successful packet and cold checks.
No retry of successful or failed financial tests under the initial roster.

One native worker, RSS2GiB, RAM available512MiB, Cargo scratch512MiB, new retained
source/public/native evidence16MiB. Reserve5GiB disk plus1GiB whole forecast.
Full stdout64KiB per test, checked without stripping or truncation; public JSON
2MiB. No SDK/Python financial account, optimizer, research fit, wheel rebuild,
install, network, CI, release or private alpha/data.

Ignored lane:
`.maturin/q121-16-8/attempt-002/economic-literal-controls-01`.
After all writers finish, seal source/roster, qualify compile/binary origin,
then run only the bounded tests. Reuse still-valid original witnesses, not old
source-hash claims across a real dependency change. Cleanup only the isolated
target after inventory/host checks and full protected hash reads; preserve
original artifacts, environments, all failures and cumulative costs. Final
custody at most240seconds within the same hard stop; no blanket phase PASS.
