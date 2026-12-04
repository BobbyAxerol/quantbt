# Venue Profile Modeled Financial Acceptance

19 November 2026 UTC. **12/12 unique native controls PASS, full cold readback
PASS; full P2/P3 and 16.7/16.8 remain open.**
[Admission](VENUE_PROFILE_NATIVE_ADMISSION.md),
[source/clock proof](VENUE_PROFILE_CLOCK_REPORT.md) and
[machine-readable result](venue_profile_native_result.json) separate these
claims. This is synthetic software conformance, not an alpha-economic study.

## What Actually Ran

Existing public `QuantBTEndpoint.event_driven(input_mode="orders",backend="rust")`,
explicit chronological OLHC and the same typed mapping/config/calendar. One
original native account per call; 12 calls total, zero optimizer/research reruns,
zero wheel builds. Exact native 0.4.4 SHA-256:
`9cea3280d758012d6143560461bc860744e1e9ce41ad5a264f807c6b41127e15`.
RECORD, origin, capability and all 12 sealed requests passed before first debit.
Each account had its own external 120-second guard. Main environment unchanged.

Both venues express exactly 1 ETH underlying: Binance 1.000 base unit; OKX 10 contracts
with multiplier 0.1. Opening 20,000 USDT, leverage 1, one-way fee 0.0004, slippage 0,
funding off. No USD/USDT conversion or peg is inferred. Instrument grids are
illustrative and rule knowledge is explicitly current-rules-counterfactual,
not a purported historical venue vintage.

| Control | Gross PnL | Total Fee | Terminal Equity | Result |
| --- | ---: | ---: | ---: | --- |
| Long 2000 to 2010, each venue |10.000 |1.604 |20,008.396 |Flat, native/accounting/source identity PASS |
| Short 2000 to 1990, each venue |10.000 |1.596 |20,008.404 |Flat, native/accounting/source identity PASS |
| Buy stop-market 2010, exit 2020, each venue |10.000 |1.612 |20,008.388 |Trigger and actual fill distinct, PASS |
| Buy stop-limit trigger 2010/limit 1990, each venue |0 |0 |20,000.000 |Earlier low cannot become a later fill, trigger retained, PASS |
| Binance GTD closing-boundary expiry |10.000 |1.604 |20,008.396 |Eligible opening fill before expiry, PASS |

The remaining three controls are long-score for each venue and Binance future
mutation after flat. Audit/score equity, positions, fees, funding and margin
paths match. Future mutation preserves the original source prefix, commands,
full fills/lifecycle and all financial paths. Cross-venue matched equity/cost/
funding/margin paths agree; position denominations intentionally differ.

## Capture, Tests And Recovery

All 12 original native batch outputs were saved before decoding/assertions;
all 12 original public returns and full reports were retained before oracle
assertions. Native maximum header 9,267 bytes, 0 array bytes; maximum public complete
capture 36,677 bytes. No output caps were raised or requested audit removed.
Cold readback checked hashes, complete captures and literal fees/equity/exposure
without executing accounts again.

Current harness 24 pure/negative tests and architecture PASS, separate from the
492 production/source cases. Earlier 22-case harness passes are not added
again. One failed pure fixture used `score` instead of high-level `optimize`;
the original FAIL/cost/source remains. Before finance, metadata review fixed
the harness vintage declaration and independent review tightened literal wheel,
all-request admission, live case timeouts and full-path mutation checks.
Production economics, Rust, gate thresholds and defaults were unchanged.

The linked result requires host-visible inactive scratch/consumer cleanup and
two protected hash passes. The cleaned consumer is not claimed still installed;
future runs need fresh staging from the retained exact wheel.

## What Is Not Certified

Payload compatibility plus modeled financial acceptance is not exchange book
matching, true queue/latency, partial fills, venue-native attached activation,
Close-All execution or recorded-report/algorithm composition. Unsupported
lowerings still reject. These controls add no generic native closed-trade
cost-basis authority or new official win-rate definition. Full P0/P1/P2/P3,
performance/soak, remaining 16.7 and final 16.8 artifacts remain required. No
default promotion, CI, push, release or publication occurred.
