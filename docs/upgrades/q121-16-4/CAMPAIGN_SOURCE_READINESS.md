# Q121-16.4 Campaign Source And Capacity Readiness

Status: SOURCE_CLOCKS_PASS / COMPLETE_CAPTURE_NOT_ADMITTED /
COMBINED_ORACLE_UNIT_QUALIFIED_NATIVE_TRADED_PROOF_PENDING.
Current successor:[combined/capture review](COMBINED_ORACLE_AND_CAPTURE_REVIEW.md)
adds21unit goldens and a conditional source lower bound beyond the cap.
The earlier pending statements below describe this report's source-only entry;
long-campaign approval and actual native traded-loan proof remain pending.
Date:9 November2026 (Asia/Saigon); data times UTC.
This is the registered[source-only followup](SOURCE_ONLY_FOLLOWUP.md),not a
new native run or a substitute for the[finite pilot](PILOT_REPORT.md).

## Actual Source Preflight

The first readback preserves a genuine missing-reference finding: funding at
2022-01-01 00:00:00.006needs the previous completed perpetual candle,not the
current candle or a fabricated zero. The loader originally selected only2022+.
The existing pack already contains December2021; read its final hour as
preload,without network or changing account opening/financial horizon. Keep
`campaign-source-preflight-01/receipt.json`with its BLOCKED source check.

Corrected receipt:`campaign-source-preflight-02/receipt.json` under
`.maturin/q121-16-4/attempt-001/`. It validates78retained archive/checksum pairs
and original decimals,including that one prior-year hour and the explicit
closing-source hour. No raw archive is copied,repaired or downloaded.

| Field | Result | Scope |
|---|---:|---|
| Complete scheduled weekly slots |103|First entry3January2022,last entry18December2023,last exit25December2023.|
| Omitted unclosable new entry |1|25Decemberentry would exit after the horizon; its closing-action slot remains.|
| Distinct action frontiers |104|Shared exit/next-entry clock,not independent simultaneous filled targets.|
| Valid spot / perpetual closes |17,518 /17,520|Both source spot gaps remain,not filled.|
| Funding facts |2,191|Opening+6msincluded; exact closing fact included,not a new order.|
| External base carry events |39,628|Excludes loan/package/order-internal nodes.|
| Missing input / off-grid / funding reference |0 /0 /0|Source-only,not execution or account PASS.|
| Conservative required-price age breaches |0|At candidate source sample times,with actual timestamps and2hlimit.|
| Maximum spot-source age |2h|At the exact declared limit; no timestamp refresh or tolerance widening.|

All103permitted views bind only their own cutoff,prior completed candles and
three available funding records. Future source/custody changes cannot change
these view identities. The first/last account calendar remains2022-01-01to
2024-01-01; preload is not an extra investment period or a retroactive feature.

The corrected source envelope has market identity
`63247d79d812abc424a1b676b390f49711eea909e76850a22c622389f036f1c0`,custody identity
`033378e72db6d03e2d781d9204299f92f2602e004cde3c8b73712133760e26b1`.
These do not replace any16.3or pilot identity. This original-decimal full-input
view is not itself a financial permission or a feature/RNG identity.

## Observation Capacity Is Not Yet Qualified

Current public[FinancialObservationPlan](../../../src/quantbt/core/financial_observations.py)
allows at most100,000snapshots. Existing native capture records dispatched
internal nodes as well as economic source events when`capture_events=True`.
Pilot buffer namespace counts reveal the extra package overhead:

| Fixed week | Source-namespace events | Internal namespace1 /2 | Boundaries | Total snapshots |
|---|---:|---:|---:|---:|
| Funding |394|5 /62|10|471|
| Inactive basis |394|5 /8|10|417|
| Inactive financed carry |404|5 /615|10|1,034|

The internal namespace labels identify stored IDs,not independently inferred
action types. Native source inspection shows package valuation feedback and
wake nodes contribute observations; it does not establish an exact two-year
count. Linear104-week screening gives48,984/43,368/107,536respectively.
The carry screen exceeds100,000,but is **not proof of an actual long-run count**
or a reason to declare a core failure. Active orders and different lifetimes
can change that count further.

Therefore`complete_capture_admitted=false`and exact long-event bound remains
NOT_YET_PROVEN. Do not launch assuming the new budget alone solves capacity;
do not silently truncate history,increase the public cap,drop event capture,
split a continuous account into independent years or call a linear projection
an observed benchmark. Any needed collector/core contract extension requires
separate review and qualification before finance.

## Independent Loan Reference, Not Yet A Traded Oracle

`campaign164_loan.py`adds pure immutable rational arithmetic for an explicitly
declared draw,noncapitalizing5%Actual/365event-rounded accrual,and one
interest-first repayment attempt. Actual available cash and budget cap payment;
partial/zero payment preserves unpaid principal/interest. It does not infer
cash from requested fills,create trading P&L or simulate a native account.

Twenty-eight hand-value tests PASS,including capacity rejection,half-even ties,
stale/nonmonotone clocks,cash/budget shortage,and uncapitalized interest.
Cold comparison`campaign-loan-cold-01.json`reuses the saved flat pilot: exact
interest95,890,410counts and closing cash1,999,904,109,590counts agree,0newfinance.
This is not a combined traded-debt reconciliation. The reference currently
supports one draw/one repayment attempt; repeated servicing is outside scope.

Source-clock guards add15distinct PASS cases,including the first-year reference,
late-ms funding,strict-prefix identity,off-grid opens and no as-of gap repair.
Do not add repeated14/15-case runs into a larger unique-test count.
One cold import failed before its body because`PYTHONPATH=src`was omitted;
`campaign-loan-cold-import-failure-01.json`retains that harness failure. Corrected
cold invocation does not reexecute any account.

## Cost, Pending Gate And Cleanup

Corrected source body takes1.3184seconds,observed RSS221,999,104bytes; cold loan
comparison0.0042seconds excludes interpreter/import. No new native execution,
network,optimizer,build,restoration or installation occurs. Loan math and source
preflight are not a speedup benchmark or economic strategy evidence.

Next:finish combined actual-fill/debt checkpoint oracle and exact observation/
output admission before launching any separately approved long campaign.
The nine-session/time/retention proposal remains unadmitted;16.5/16.6still wait.
Terminal cleanup removes only registered inactive pytest scratch after host
checks,preserves all source/raw/artifact/failed evidence,and is recorded in
the[cleanup handoff](../../maintenance/Q121_16_4_SOURCE_FOLLOWUP_CLEANUP.md).
