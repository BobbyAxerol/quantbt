# Native modeled admission uses the tradable reserve price

The native event-driven matcher used a band cap of 103 in its reserve
preview after activating a tick increment of five. A sell limit of 100 could
execute only at 100 within that band. At the cap the preview could charge
52 per lot, beyond the actual fee of 50. The first two-lot maintenance IOC
was rejected. The same scenario with an aligned cap of 100 passed.

Native modeled admission now uses the last executable tick at or below
the reservation price bound. It applies the same tick to the quantity and
margin preview and the fee reserve. A band that contains no executable tick
rejects market admission with `NO_TRADABLE_PRICE_IN_BAND`.

| Control | Actual execution and accounting |
| --- | --- |
| Maintenance IOC, first order | Matches one lot at 100, pays 50 and cancels the remainder immediately. |
| Maintenance IOC, second order | Matches the last long lot at 100 and pays 50. Total realized trading PnL is zero. |
| Final physical books, either margin law | Long account is flat with zero settlement cash and reserve. Short account keeps one short lot and 35 settlement units. |
| Ordinary market buy | Matches one lot at 100 and pays 50 in the tradable band. A band from 101 to 103 with increment five has zero fills and zero fees. |
| Risk report after the FX update | The committed stream marks the short maintenance and eligible collateral at 135 using FX 3. The authored direct report uses its explicit FX 2 and reports 90. |

Restore should use an earlier checkpoint for a historical working order that
holds an off-grid reserve. Earlier pending submissions can reach admission on
the current executable grid. The runtime capability check identifies older
native wheels for affected definitions before constructing an account owner.

Cold readback restored two predecessor submissions with no inherited
position fills. Each then booked both authorized reductions. It also refused
two predecessor working states with the original off-grid reserve of 52.
The current core paired with the older native binary refused both typed
request routes before constructing a financial owner. Source passed 119
regressions. The direct and sdist-derived wheels each passed 10 controls.
The Rust engine passed 1,035 tests with 12 ignored. Product accounting passed
47 tests. The temporary paths are absent. The two verified wheel paths
retain identical bytes after reclaiming 2,363,392 duplicate disk bytes.

These controls cover native modeled linear maintenance with constrained
liquidity and two physical owners. General outcome, restore, native margin,
arbitrary partial liquidity, async, FX and hedge remain open. The historical
Rust boundary still lacks evidence. Nautilus remains opt-in for owned stops.
OHLC and OLHC are declared simulation paths. CI and release await approval.
[Structured result](native_modeled_price_grid_reserve_result.json)
