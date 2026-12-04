# Native immediate orders match at their own execution event

An ordinary modeled IOC or FOK could use an observation-generated match at
the same timestamp before the match scheduled for its own arrival. A later
microstep could replace the quote, but the earlier event had already booked
the order and consumed shared capacity. This also affected native maintenance
reductions under isolated and pooled gross cross margin.

The matcher now gives an immediate order one opportunity to fill or cancel
at the execution event caused by its own arrival or declared acceptance.
At that event it reads the current eligible quote and shared remaining lots.
Standing orders continue to use the normal shared priority. Modeled reports
also respect the client receipt time of their cause. With a declared
acceptance effective at 4 and delivered at 7, the native action can settle
at 4 and the client receives its fill or cancellation at 7.

| Audited control | Result |
| --- | --- |
| Spot buy IOC/FOK limit 100, quote replaced by 101 | Zero fills, fees and reserve remaining |
| Same order, quote replaced by 99 | One lot at 99 and cash 19,901 |
| Native maintenance sell limit 48, quote replaced by 45 | Zero closing fills for the long. Four long lots and foreign cash 177 remain. |
| Native maintenance sell limit 48, quote replaced by 49 | One partial fill at 49, realized PnL −51, fee one and foreign cash 125. Three long lots remain. |
| Later independent short-side maintenance | Pooled cross closes one lot at 60, realizes 40 and ends with foreign cash 95. Isolated preserves the short and foreign cash 56. |
| Standing order with delayed quote receipt | Exchange fill at 4 and client receipt at 7. |

The preceding wheel fails 15 of the 19 controls. The current Rust binary
exposes `order_modeled_immediate_match_ownership_v1`. Incompatible binaries
are refused when opening the modeled opportunity route, including a stream
that can append its first opportunity. Restore verifies the actual execution
cause of a saved immediate fill or cancellation. Older bar-controller packets
can retain a private opportunity that was staged jointly with the child order
and matched in the same microstep.

The current source passed 237 selected tests. The direct wheel and the
wheel rebuilt from sdist each passed all 19 controls. The Rust engine
passed 1,035 tests with 12 ignored, and product accounting passed 47 tests.
Four predecessor checkpoints restored in fresh processes. They include
the funded isolated and cross prefixes before the maintenance check,
a spot order matched on its own event and a private bar-controller phase.
Two predecessors that filled on the wrong event failed the restore guard.
The artifact and scratch checks passed.

The broader audit kept 23 failures reproduced with the same messages on
the exact predecessor pair. Nineteen involve the recorded execution
suite's delayed cumulative report at the already filled timestamp.
Four involve historical business capability fixtures. These checks remain
open. The earlier prototype also retained six causal scheduling failures
from the delayed-acceptance controls.

The controls qualify the named synthetic opportunity and receipt contracts.
General imported outcomes, durable restore, margin, arbitrary partial
liquidity, external async, FX and hedge remain open. The historical Rust
boundary still lacks evidence. Nautilus remains opt-in for owned stops.
OHLC/OLHC remain declared simulation paths. CI and release await approval.
[Structured result](native_immediate_match_ownership_result.json)
