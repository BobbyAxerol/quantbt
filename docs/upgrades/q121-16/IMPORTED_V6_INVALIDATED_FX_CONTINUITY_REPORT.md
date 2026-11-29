# Imported V6 terminal FX invalidation and recovery

The prior installed wheel preserved an invalidated quote across full-state
durable restore, then accepted a causally later quote from the same source.
A detached V6 successor with the same native cash and the FX quote absent
could not carry that invalidation state.

The new native import carries the predecessor's recorded invalidation code,
event and source IDs, sequence, revision and clocks while the numerical
quote remains absent. An input may recover the quote through the original
native source rules. An opening replacement quote, wrong source, or recovery
at the invalidation's economic time is rejected. The checks retain the
original risk quote-coverage policy so eligible native valuations resume
when the new quote is actually available.

Both isolated and pooled cross controls retain the invalidation at time 34.
The legitimate recovery is economically effective at 35 and available to
the native owner at 38 before the order's admission. The fee at fill time 40 converts from 1 foreign unit
to 2 reporting units. Terminal cash is [1269, 0, 1104, 0], total allocated
fees are 14, closed PnL is −27 and the two-action win rate is 50%. A report
whose opening foreign cash lacks a quote before recovery stays unavailable.
After recovery, the before-exit scope opening equity is 2404.

Cold restore preserves the same result across the four current packets.
Pending packets process four real suffix fills. Processed packets add zero.
Use a native wheel advertising `financial_imported_fx_invalidation_boundary_v1`
for this detached path. The committed opening FX value remains absent until
recovery.

General outcome, durable restore, margin, partial liquidity, FX source
changes, hedging and asynchronous authority remain open. The old Rust
missing boundary, opt-in Nautilus owned stop and modeled OHLC/OLHC paths
retain their documented scope. CI, release, push and default promotion were
outside this run.

[Main plan](../../../upgrade/implement.md#q121-16-8) ·
[General completion requirements](GENERAL_COMPLETION_REQUIREMENTS.md)

The source and both installed roles each passed 69 affected native tests. The source passed 3319 strict tests. The current native roster recorded 1035 unit and 47 product passes, with twelve unit tests ignored. The final cleanup inspected 170 host processes and left zero bytes in lane scratch. Available disk increased by 24576 bytes.
