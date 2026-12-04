# Nautilus partial liquidity: source verification

26 November 2026 UTC. The explicit `NautilusCandleExecutionV2` profile extends
the existing orders facade and installed Nautilus1.230.0 owner. This source
candidate has not been built or qualified as a new installed core artifact.
See the [admission](NAUTILUS_PARTIAL_EXECUTION_ADMISSION.md) and
[machine result](nautilus_partial_execution_result.json). Exit requires the
lane's `closure/final-validation.json` and local checkpoint receipt.

One L2_MBP depth snapshot supplies separate immutable bid/ask quantities at
each declared candle vertex. Only a new snapshot replenishes native capacity;
settlement quote pulses do not. Source OHLCV volume does not imply executable
liquidity. Native fills, Money wallet changes, positions and cancellation ACKs
are authoritative; the added observer conserves integer lots and never prices
or generates a fill. The default V1 full-eligible profile remains available.

The installed native L1 engine includes synthetic exhausted-book remainder
fills. Reducing quote size alone therefore cannot establish partial liquidity.
V2 uses the native L2 path and retains a verifiable snapshot/consumption proof.

| Independent native control | Observed literal result |
|---|---|
| Resting .3limit with .1capacity per vertex | Three .1fills; fee.058; equity9999.942; .3open, no closed win |
| Long TP / SL, declared opposite paths | Net+2.9614 / -5.0351 |
| Short TP / SL, declared opposite paths | Net+2.9626 / -5.0369 |
| Partial long / short entry then full owned exit | Retire remaining entry and sibling; no unprotected reopening |
| Zero supply until close | One maker fill only when fresh close capacity arrives |
| Triggered stop-limit | Trigger first; later two actual .1fills at native limit1010 |
| Market IOC / insufficient FOK | One .1fill then cancel / zero fills |
| BTC+ETH shared wallet, separate capacity | Six fills; fees.138; equity9999.862; .3each |
| Partial TP then two stop fills | Six total fills; net-7.1128; flat; one losing closed episode |

There are16public invocations:14complete original returns and2guarded native
prefixes. Thirteen distinct complete cases are accepted. One complete original
execution failure is retained and superseded by one admitted corrected-case
invocation; eleven earlier successful expanded controls and the pilot were not
replayed. All14original returns and2prefixes pass current cold readback with
financial entry points and optional-native imports denied. Source gates cover
130distinct pure nodes:53native-profile/lifecycle and77outcome/assumption nodes.
Architecture passes. Setup failures and their costs remain recorded separately.

## Defect repaired

After a partial protective stop fill, the old controller canceled an unchanged
live stop and resubmitted it into exhausted liquidity. Native rejected that
replacement. The original saved return retains .1open inventory and equity
9992.9043; its cash accounting is faithful, but required stop protection is
missing. It is an execution FAIL, never a closed win.

The shared controller preserves unchanged native stop leaves and refuses a
settled frontier with missing, rejected, wrong-side or undersized required
protection. The unchanged six-fill oracle then passes the corrected successor:
equity9992.8872, flat inventory, one losing episode. Original FAIL/source/logs
remain immutable.

## Boundaries still open

Installed `execution/matching_core.pyx` retests STOP_MARKET triggers on every
market event. A partially executed stop whose price recovers therefore lacks
the persistent market-order authority required for a general stop contract.
V2 explicitly refuses that residual and a first crossing with exhausted
capacity but no execution witness. Two actual native prefixes verify those
guards, including their remaining inventory and wallet. They are not complete
successful backtests. MARKET entries require explicit IOC/FOK.

Persistent stop activation, arbitrary depth/queue priority, async acknowledgments
and general margin/liquidation are not certified. The installed risk engine
bypasses margin-account risk checks; V2 retains the existing predeclared fully
financed envelope. Neither strategy NETTING inventory nor two financial
physical accounts imply independent hedge/margin strategy accounts. Ordinary
portfolio allocation keeps its close-target contract. General imported-owner,
product/funding episode and durable restore work stays OPEN, as does new
wheel/sdist/installed qualification. No CI/release/default promotion occurred.
