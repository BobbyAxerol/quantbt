# Event Clock Contract

Native event execution is explicitly versioned. An execution result records the
clock contract so that a historical run is not silently replayed under a new
fill-time interpretation.

| Contract | Market entry timing | Intended use |
|---|---|---|
| `event_lifecycle_v2_next_bar_close` | Next bar close | Legacy-compatible replay |
| `event_lifecycle_v3_next_open` | Next bar open | Historical result and trace identity |
| `event_lifecycle_v4_chronological` | Eligible opening commands at the modeled open | Explicit ChronologicalOHLCV1 execution |

Public V3 execution and planning requests raise `EVENT_V3_RETIRED`.
For a supported next-open route, explicitly select V4 with verified
`opening_ns` aligned to the close-labeled bars and a declared joint `OHLC`
or `OLHC` path. See [OHLCV execution](../ohlcv_execution.md).

For limit and stop orders, OHLC is an approximation of intrabar reachability.
The chosen contract also controls gap handling and the trace event vocabulary.
It does not claim L2 queue position or exchange matching-engine priority.

Funding uses the selected contract's phase order. V2 and historical V3 apply
close funding in the legacy risk phase before reviewing the effective
commands. V4 applies close funding at the end of its modeled price path.
Each route requires the declared timestamp convention to identify the
eligible position at that boundary.

The canonical lifecycle codes and transition table are generated from
`contracts/native_event_contract_registry.json`. Run
`python tools/generate_native_event_contracts.py --check` before changing a
clock or transition.
