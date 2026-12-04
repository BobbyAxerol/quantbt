# Imported direct position receipts

The `/126` candidate refused a sealed V6 owner handoff while the client
was still waiting for a direct position fill. The audited opening book
already held 3 and 1 lots. The uninterrupted client view held 4 and 0 at
time 7 and 4 and 1 at time 8. This reproduced at cuts 6 and 7 under
isolated and pooled cross margin.

The successor binds each pending receipt to the original audited
position posting, exact cash effects and original receive clock. Native
accounting opens from the predecessor's actual book. The client view
opens from that book minus the effects of all pending receipts and
applies those effects in their original delivery order. The successor
records zero copies of the already booked fill. Older native wheels
must refuse the new `financial_imported_position_receipts_v1` capability.

| Control | Accounting and delivery result |
| --- | --- |
| Delayed openings with cumulative order correction | Both margin profiles finish with cash counts 92 and 105, fees 6, net PnL −3 and win rate 50%. Action receipt times are 32 and 31. |
| Delayed direct exit across two detached owners | The book credits 9 at the fill. The client sees 100 before the exit receipt and 109 at receipt time 10. Both margin profiles finish with net PnL 1, fees 5 and win rate 50%. Action receipt times are 10 and 31. |
| Altered position posting | The sealed predecessor refuses a receipt whose resulting lots differ from the native posting. |

## Local qualification

Seven focused source cases and all 204 direct wheel cases passed.
The direct and rebuilt sdist wheels have identical bytes. The rebuilt
wheel's separate offline installation, RECORD checks and isolated import
took 6.80 seconds. The regression
used one sealed installation with two workers. Separate processes
restored two current checkpoints, one `/126` checkpoint and two `/120`
cash checkpoints, including offsetting funding and fees. The adapter
and native factory rejected the new receipt authority with the older
native wheel. Rust passed 1,095 tests with 12 ignored. The module
ownership check passed.

Cleanup confirmed 12 temporary roots absent
and verified 1,928 retained hashes.
The native compiler scratch used 301,277,184 bytes.
The two identical wheel paths share one copy and recovered
2,383,872 bytes of duplicate allocation.

## Scope

This qualification covers direct native financial position fills used by
the recorded V6 profile. It advances the sealed async receipt boundary
for the exercised isolated and pooled cross accounts. General
outcome lineage, restore, partial liquidity, margin, async, FX and hedge
composition remain open. Older Rust execution still lacks historical
boundary evidence. Nautilus is opt-in for owned stops. OHLC/OLHC are
declared simulation paths. Q121-16.7 and 16.8 remain open. CI and release
await approval.
[Structured result](imported_position_receipts_result.json).
