# MAC V0.5 P00 · Public API binding

Baseline `v1.3.0` is `9604f11ab6e327fa956bffac5a094eaefb986a54`.
The approved runtime is `d05872ddf5308893ba324caec8f381c9122dd4f3`.
MAC integration `867bbf1fc01cb12374bcb3983aaa14d4be6d7dd0` incorporates
the exact candidate runtime plus MAC's plan history.

The AST comparison records 50 public methods and zero added, removed or
changed method signatures or top-level exports across these checkpoints.
The installed shard separately checks route behavior for high-ID replay,
cost inputs and portfolio sizing and costs. [Source map](source_map.csv) ·
[Signature comparison](../../../../.maturin/mac-v05/p00/approved/endpoint-compatibility.json)

| Contract | Source binding and decision |
| --- | --- |
| `portfolio()`, conditional portfolio and native shared-target helper | Preserve each existing factory, sizing input, execution clock and account owner. Route-specific capability and refusal cells are in the [route map](route_binding.csv). |
| Prepared execution and replay | Reuse the existing market, plan and native descriptors. A different calendar, funding authority or account model requires the owning profile's checks. |
| `AlphaPortfolioSpec`, `alpha_portfolio()`, registry and allocation endpoints | Guide designs for P09–P11. P09 owns the private seam and single-alpha parity. P11 owns the public factory after Gate P and actual receipt coupling. |
| SDK examples and archive readback | P00 includes source-bound current-route witnesses and the independent reference results. Runnable MAC examples with a real joint session belong to P11 and P14. |

The product, backend, clock, data role and evidence boundaries for each located API
are recorded alongside the source and profile decisions. [Source bindings](source_binding.json) ·
[Resolved capabilities](resolved_capabilities.json) · [Scope](scope.json)
