# Native corrected fills and owned reduce-only integrity

The incumbent accepted a recorded correction that enlarged an earlier
reduce-only execution from one lot to two after an independent order had
closed the remaining lot. The revised account ran the later reduce-only
execution from zero inventory and opened a position of the opposite sign.
This occurred on long and short positions under isolated and pooled cross
margin. The original valid cases had no intervening second reduction.

The core uses the native position immediately before each affected fill in
the temporary revised financial journal. The linked original order retains
reduce-only authority. An incompatible revised quantity stops the operation
before the correction changes the native account, order or client reports.
The shared commit path also checks a direct correction of an independent
opening fill when the revision would invalidate a later owned reduction.
No numerical work beyond the existing correction restatement is needed to
decide the inventory of these affected fills.

| Case | Native result |
| --- | --- |
| Accepted correction without a later competing exit | Two closed actions at client times 34 and 31, net PnL 1, fees 6, win rate 50% |
| Correction invalidates a later reduce-only execution | Correction refused, both positions flat, available cash 114 and 92, original costs preserved |
| Historical corrected QBTFC002 checkpoint | Valid book restores without new fills. Invalid revised posting stops before publication. |

Shared package, arbitrary historical/venue conflict resolution and general
funding/product/margin/hedge combinations remain OPEN. Original tapes and
checkpoint bytes remain available for audit. CI and release await approval.

The Rust, native integration and strict regressions pass 1,035, 121
and 3,319 cases respectively. The Python suites pass on each of the
three artifacts. Local build and test scratch was reclaimed.
