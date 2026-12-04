# Callback bar-input continuation admission

Continue the complete [requirements](GENERAL_COMPLETION_REQUIREMENTS.md) after
the31terminal custody/commit. Lane32 advances R1B/R2/R8/R10 through the existing
RustReactiveSessionAdapter, prepared market inputs and common result projection.
No second account, matcher, prepared cache or financial replay.

Implement explicit begin/append/status/finalize on the callback owner. Allocate
and validate replacement Python input/path projections before native admission;
publish them only after the exact native receipt agrees. Preserve pending orders,
source identities, per-bar history, strategy inventory and cumulative counters.
Append must not execute a financial bar. Failed native admission must leave the
old callback view usable. Input finalization cannot assert flat inventory, action
completion or automatic closed outcomes. Existing fixed-tape outcome identities
must not silently survive changed input.

The first controller contract is a full prepared source window starting at0.
Nonzero windows and durable Python callback/strategy/source-map restoration remain
required work, and must be explicitly refused by this new controller surface
until integrated. This restriction does not narrow the complete objective or
the existing fixed-tape window API. Caller alpha state remains caller-owned.

Freeze exact pure gates, actual account/command/oracle roster and artifacts before
execution. Opening admits implementation and zero-account checks only; financial
controls and one core wheel/sdist producer require prospective private rosters.
Reuse exact native16c and retain original returned boundaries before assertions.
Do not replay successful finance for capture, reader or packaging repairs.

Private32root `bar-controller-continuation-32`:512MiBretained,2GiBscratch,
5GiBreserve beyond remaining peak; one worker/numeric thread, sourceRSS512MiB,
installed2GiB, MemAvailable512MiB, source600s/command, native900s/command.
Only exact inactive32scratch is disposable. Retain31candidate,29ordinary pair,
all previous source/FAILs/artifacts, required27/06dependencies and compressed
history. Two full inherited SHA reads around host PID/FD/maps-reviewed cleanup
precede local acceptance/commit. Preserve the unrelated owner plan hunk/guide.
NoCI/release/push/default/main arbitrage/orderbook/FFI phase. All general outcome,
margin/partial/async/FX/hedge requirements and old missing Rust boundaries remain.
