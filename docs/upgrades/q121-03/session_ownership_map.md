# Session Ownership

| State | Owner / lifetime | Reuse rule |
|---|---|---|
| Market OHLCV/funding tape | Arc FullMarketData / prepared lifetime | Shared immutable allocation; no market clone per step or checkpoint |
| Orders, aliases, arena generations, lifecycle indexes | FullSession / scenario | Existing canonical authority; reset logical state and invalidate old handles |
| Positions, equity, liquidation, liquidity consumption | FullSession / scenario | Never shared between trials; later debt/claims/reservations extend this state |
| Margin and derived-account caches | FullSession / scenario | Existing version invalidation and full-recompute oracle retained |
| Optional causal queue, actor frontiers, source edges | FullSession / scenario | Captured by the existing mutable checkpoint; reset clears knowledge/cursors |
| Cancellation and deadline | SessionRuntimeV1 / run epoch | Reset rotates token allocation; old token cannot cancel new candidate |
| Scalar/sparse/block command staging and feedback | ReactiveNumericRunnerCore / run | Reset valid length per callback; failed unsubmitted batch discarded |
| Numeric candidate state | One FullSession per candidate | Batch delivery shares no account/order/liquidity state |
| Python feature/model/strategy state | User strategy / declared lifecycle | Not retried or automatically pickled after callback failure |
| Native reducer/output buffers | Existing run driver | Not falsely included in a session-only checkpoint |
| Immutable callback arrays | Python-owned snapshot | Never overwritten by reset or another candidate |

No process-global account mutex or new pool is added. Existing prepared workers
run pure Rust bindings and do not request Python callbacks. Their receiver lock
is released before execution; result wait is inside PyO3 detach, and joins do
not hold sender/worker-handle guards. Interactive callbacks use an exclusive
PyO3 runner borrow, with context/writer borrows released before Python calls.

`held_for_session` intentionally prevents unrelated Python bytecode from running
during an uninterrupted native gap. `release_between_callbacks` permits control
threads while native work is detached. No claim is made that Rayon or native
workers parallelize arbitrary Python strategy code. No fork-after-native-pool
assumption is introduced; the existing process transport guards remain.
