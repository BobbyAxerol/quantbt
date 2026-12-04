# Detached delivery of terminal order reports

The `/120` pair refused an audited V6 handoff once the predecessor had
committed all fills and effective cancels but client order reports were
still pending. The current `recorded_orders` owner exports the terminal
orders' native report context and exact pending cash and lot effects. The
successor admits this packet through
`financial_imported_terminal_order_receipts_v1` with the native account
opening and the original order instrument definitions.

The successor uses the ordinary client feedback clock and restores its
received view from original effects. A cancel report at 17 masks the
accepted, filled, working, unfilled and cumulative lot counts until fill
detail arrives at 23. It then shows `(2, 1, 0, 1, 1)`. The received order
reports, lots, Available and Reserved match the uninterrupted owner in
isolated and pooled cross. The actions
close at 34 and 31, with total PnL 6, fees 6 and win rate 1/2. The original
financial journal already holds those operations.

| Receive time | Known lots A and B | A Available, base case / with funding | B Available | B Reserved |
| --- | --- | ---: | ---: | ---: |
| 17 | 2 and 1 | 100 / 100 | 90 | 10 |
| 18 | 2 and 1 | 100 / 100 | 90 | 10 |
| 23 | 1 and 1 | 108 / 107 | 90 | 10 |
| 31 | 1 and 0 | 108 / 107 | 92 | 0 |
| 34 | 0 and 0 | 114 / 113 | 92 | 0 |

An intermediate build put all three inherited fill reports into the
successor's local fill counter. The final build delivers those reports to
the strategy and records them in the causal receipt frontier. Its local
economic audit and activity counts include the successor's own trades.
The receipt-only successor has zero new fills and no monetary operations.
The successor that actually trades again has one local order fill and two
local position postings, from the raw opening trade and the order close.

The packet is tied to the original executed segment and original monetary
exit lineage. The owner rejects a changed payload, a changed price grid
and reuse of an archived order ID. The pooled cross control also mixes
funding with the delayed fill at 23 through a further detached owner.

## Local qualification

The same 138 regression cases passed on current source, the direct wheel and
the wheel rebuilt from the sdist. The ten focused controls are in that
roster. Four current checkpoints and one `/120` checkpoint restored in a
separate installed process. A current core paired with the `/120` native
wheel refused the terminal packet through both supported entry points.
The engine, product lifecycle and recorded-order Rust suites passed 1,094
tests, with 12 ignored. The module ownership and import-boundary gate passed.
Cleanup confirmed all 15 temporary roots were removed, checked 1,941
retained hashes twice and freed 2,375,680 bytes by deduplicating the
byte-identical core wheels. Historical custody remains incomplete.

## Remaining scope

The terminal feedback contract requires bounded complete native context and
an identical order instrument binding at the handoff. The /122 successor
covers bounded working orders with its own authority. Other unfinished
execution authority uses the full-state checkpoint.
[Working-order successor](IMPORTED_WORKING_ORDER_HANDOFF_REPORT.md). Live
product imports, cross-owner monetary correction, shared-account strategy
and package ownership, and general outcome, restore, margin, partial fills,
async, FX and hedging remain open. The historical Rust run still lacks
boundary evidence. Nautilus remains opt-in for owned stops. OHLC/OLHC remain
declared simulation paths. Q121-16.7 and 16.8 remain open. CI and release
await approval. [Structured result](imported_terminal_order_receipts_result.json).
