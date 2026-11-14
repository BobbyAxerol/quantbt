# Packet B Fixed Public Controls - Conditional Next Admission

**NOT_READY_OUTPUT_CERTIFICATE / NO EXECUTION AUTHORITY.** This is the precise
finite pilot roster prepared under the owner's source/cold grant. Q121-16.6
stays open. It is not a financial grant and does not inherit expired grants.

## Fixed Requests And Literal Goldens

All requests start with 20,000 USDT and zero USD, exact quantum 1e-8, no debt,
USD-per-USDT 1.001 explicitly synthetic, conversion fee zero, finite conversion
1,000 USDT ->1,001 USD. TA budget100 USD, price100 index-points, lot0.001,
tick0.01, one-way fee0.0004. This is the modeled USD/index-point product, not
observed ETH/USD. Protection is stop90/take120 from actual native fill100.
IM10%/MM0.5% is a declared synthetic risk fixture, not a venue calibration or
replacement of the long-study risk recipe.

| Account | Retention | Expected USD available | Receivable | TA lots | Main question |
|---|---|---:|---:|---:|---|
| B01 paid_open | audit | 1000.9600 | 0 | 1000 | Payment precedes spending; entry fee0.04; terminal exposure retained. |
| B02 unpaid_open | audit | 0 | 1001 | 0 | Receivable is not fee-spendable USD; USDT collateral does not invent USD. |
| B03 insufficient_open | audit | 0.0001 | 1000.9999 | 0 | Partial payment below native fee demand cannot fund entry. |
| B04 dual_touch | audit | 990.9240 | 0 | 0 | Both boundaries touched: stop-first, realized -10, total fees0.076. |
| B05 partial_reversal | audit | 1000.9592 | 0 | 980 | Only20/1000 lots close; no opposite position, fees0.0408. |
| B06 residual_exit | audit | 998.9528 | 0 | 0 | Entry600, stop200, next-open residual400; PnL -2, fees0.0472. |
| B07/B08 paid_open | compact/score | as B01 | as B01 | as B01 | Same financial truth; requested observations retained, omitted audit explicit. |
| B09 partial_reversal mutated suffix | audit | separately reconciled | separately reconciled | no pre-claim | Future signal is +1 instead of -1; prefix must be unaffected. |
| B10/B11 original/mutated prefix | audit | as B01 | 0 | 1000 | Same cutoff2h+1ms, same exact prefix request hash and native committed state. |

Maximum **11 new accounts**, no replacement/retry. No optimizer proposals. B01
also checks actual getter isolation: mutate a fetched controller dict/deepcopy,
fetch again and compare the complete saved original; direct writes to declared
read-only arrays reject. Do not turn metadata-only descriptors into ownership
evidence. Different retention calls are new accounts and must be charged.

Opening source0; payment at4ms; first open economic1h, committed1h+2ms. Range
economic2h, committed2h+1ms. Reversal/residual open committed2h+2ms. No closing
flatten, no backdated range exit. B10/B11 must not read any suffix request row.

## Required Gates Before A Future Grant

1. Seal typed request, literal golden, source and artifact hashes; source/cold
   tests and architecture must PASS without native import.
2. Complete source-closed native/financial/controller/error/history capture
   certificate for these exact requests. Full public summary/financial JSON
   bounds must also fit. **This gate is still HELD**, not a measured overflow.
3. Pin exact wheel SHA256
   `6516330464a11e4921e35fd6136f9b6656b37dabcfd2a6404f70bf700d301cd0`;
   fresh staging, origin/RECORD/API/ABI/capabilities and no-account handshake.
4. Durable account intent and debit before call; complete output/error before
   assertions. All account balances, positions, postings, fees, realized PnL,
   observation clocks, outstanding obligations and NAV must reconcile cold.
   An exception/overflow is retained and stops the queue, not retried.

Tentative future budget, **not granted**: one worker/thread, RSS2GiB,
120seconds/account, <=1,800command seconds /45minutes wall, scratch256MiB,
retained64MiB, disk>=5GiB+320MiB, RAM available>=512MiB. Reforecast after the
source-closed complete-output certificate; do not reserve this by resetting an
old grant. Native caps stay256arrays/256KiB header/4MiB; financial JSON256KiB,
public JSON2MiB. No Packet A1MiB waiver or truncation.

## Explicitly Not Covered

Bindings0/1(carry) versus2(TA) have distinct identities, but no active carry
orders run in B01--B11. Actual-fill dynamic carry hedge/coordinator and all
five long P0/Pcash/Pnew accounts remain separate required work. These controls
cannot certify APF benefit, real FX execution, long audit, or rendered charts.

## Long Output Design Required Separately

The existing controller rejects requested full audit above16,384 rows before
mutation. Generic packet compression does not remove this native capacity
limit. A future versioned same-owner audit drain/checkpoint contract would need
monotone committed cursors, complete immutable chunks, exactly-once linkage,
retained carry/order/controller state, failure custody and full-versus-chunked
parity; it cannot be emulated by concatenating independent accounts. This is a
design option, not an implemented capability or permission to patch/build.
Do not drop audit, use compact instead of requested audit, reset accounts,
raise limits silently, or call the five long joint replays admitted.
