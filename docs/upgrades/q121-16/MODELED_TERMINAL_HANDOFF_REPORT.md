# Modeled terminal receipt handoff /135

The opt-in native Rust V6 stream transfers already-booked terminal
order receipts to a new owner. It carries the native report context,
owner, exchange and client clocks, and position and cash effects.
The successor restores the last client-known balance and position
separately from the committed financial opening. A receipt can change
client knowledge without booking a trade or changing the physical cash.

## Reproduction and repair

The exact /134 pair had already booked Alpha's final spot fill by 25.
Two receipts remained due at 26 and 28. Detaching either margin profile
failed before the successor could consume those receipts. The new
capability captures the native terminal order reports and adds their
original client effects to the sealed opening. The opening-frontier
guard admits the live V2 risk configuration when all setup clocks equal
that opening. New financial or matching activity remains outside this
receipt-only contract. The report ledger is retained after the final
receipt so a further handoff preserves its original history.

## Accounting and continuity

| Case | Final reporting cash | Net PnL | Fees | Win rate |
| --- | --- | ---: | ---: | ---: |
| Fixed reporting-currency conversion fee | Alpha 158, Beta 199 | −183 | 19 | 50% |
| Fixed foreign-currency conversion fee | Alpha 150, Beta 198 | −192 | 25 | 50% |
| Linear exit and delayed amendment | Alpha 36, Beta 105 | −134 | 6 | 50% |

The spot cases cover isolated and pooled cross margin. Beta closes at
23. At the first detached boundary, Alpha's cash is already settled and
both spot receipts remain pending. After receipt 26, Alpha stays open
until receipt 28. The terminal report context and action metrics remain
available through a further sealed handoff. For the linear case, the
receipt at 21 owns its position exit and the amendment receipt at 22
is a separate obligation. The case closes at 22 under both margin laws.

Client report histories and both currency balances match an uninterrupted
owner at receipts 26 and 28 in four installed controls. At receipt 26,
the foreign-fee case has one base unit available and 14 reserved. The
reserve funds seven one-lot partitions and their minimum fees. The detached
successors create zero new original fills or accounting operations.
The guards reject an altered FX opening, forged receipt lineage,
new matching input and an attempt to detach with a working order.

## Local qualification

- 18 focused source cases and
  638 installed cases passed.
  The installed roster includes 20
  controls for /94 FOK and /95 depth rule changes.
- Four cold restores passed. Three use a detached modeled checkpoint
  at different receipt cutoffs or fee currencies. The fourth resumes the
  retained /134 full-state checkpoint on the current wheel pair.
- The changed Rust engine passed 1,095 fresh
  tests with 12 ignored. Intermediate qualification failures remain recorded. The first compilation caught a shadowed
  configuration variable. The first financial control caught the
  imported-opening risk setup gap. A fixture that read the native roster in
  report ID order was corrected to check its actual receive times.
- The direct and sdist-derived core wheels matched byte for byte. The
  derived wheel's fresh offline install checked RECORD and imports in
  6.34 seconds and joined the same
  installed regression.
- Architecture and documentation checks passed. Cleanup reclaimed
  311,906,304 filesystem bytes.

## Remaining scope

Working modeled order handoff still requires the original full-state
checkpoint. A detached working owner needs the original matcher liquidity
and remaining quantities, native reserves and pending business actions. General outcome, restore, native margin, partial liquidity,
async, FX and hedge and phases 16.7 and 16.8 remain open. The historical
Rust case still lacks boundary evidence. Nautilus stays opt-in for owned
stops. OHLC and OLHC are declared model paths. CI and release await approval.

[Machine-readable result](modeled_terminal_handoff_result.json).
