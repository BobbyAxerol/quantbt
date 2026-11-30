# Recorded cumulative confirmation after a filled order

On the public native recorded-orders route, a report repeated the already
filled total with a higher cumulative sequence. The original execution was
at 12. The confirmation was available at 13 and reached the client at 15.
The incumbent engine refused it as a new execution tied with the Filled
boundary. The same case affected the audit, compact and score profiles.

The native owner now records a confirmation when the sequence advances,
the report repeats the positive and fully filled total of the current
revision, and the source supplies no financial operation. It publishes one
zero-delta receipt and preserves the original Filled boundary. The receipt
keeps its exact source identity and client clock. A repeat of that identity
deduplicates. A report that changes the filled amount or supplies a financial
fact must still satisfy the existing execution guards.

A confirmation retains what the client was told at that point. A later
authorized correction still targets the latest actual execution and updates
the financial journal. The current core and native parser admit this typed
terminal cumulative correction. A confirmation itself cannot authorize a
correction. Cumulative corrections of working orders and corrections of an
older economic snapshot remain outside the admitted scope.

| Audited control | Verified result |
| --- | --- |
| Three spot fills, late confirmation and exact retry | Three fills, zero new fees, zero reserved balance and one confirmation. Native counts are 96,970 quote and 300 base. |
| Correction of the last actual fill after the confirmation | Three original fills and one correction. Native counts become 97,980 quote and 200 base. The report reverses 10 fee counts. The original fee rows remain available. |
| Smaller/larger total or financial fact attached at an ambiguous Filled timestamp | Reject with the original money and quantities intact. |
| New correction that points to the confirmation | Reject while preserving the three original fills and their fee and cash effects. |

The active public candidate advertises `order_recorded_cumulative_confirmation_v1`.
Durable restore joins each confirmation to the original no-posting source
event and the retained zero-delta receipt, including the earlier execution
details needed by the client. The installed controls restore the predecessor
prefix before confirmation and current prefixes before receipt and after
correction.

The predecessor pair failed six of the nine controls. Current source, the
direct wheel and the wheel rebuilt from sdist each pass 230 selected tests.
All 23 previously failing rows in the /106 broad audit pass on each target.
They cover 19 recorded-order rows and four business negotiation fixtures.
The business fixtures now exercise the current spot capability and the
legacy linear compatibility boundary. Fresh checkpoint processes verify
three inherited fills per packet and zero new original fills in each suffix.
The pending receipt resumes at 15 and the correction reaches the client at
22. The already corrected packet has no suffix receipts or replay.
Rust engine regression passed 1,035 tests with 12 ignored. Product
accounting passed 47 tests. The architecture, artifact and cleanup checks
passed.

General outcome, restore, margin, partial execution, external async, FX and
hedge remain open. The older Rust boundary still lacks evidence. Nautilus
remains opt-in for owned stops. OHLC and OLHC are declared simulated paths.
CI and release await approval.
[Structured result](recorded_cumulative_confirmation_result.json)
