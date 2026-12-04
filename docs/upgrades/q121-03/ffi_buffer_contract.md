# FFI Buffer And Failure Contract

PyO3/numpy are the actual locked0.29 crates. The implementation uses `Python::detach`
only around native execution, not callback invocation. No dependency bump,
free-threaded-Python assumption or new bridge is introduced.

## Views And Staging

Scalar context/writer proxies are callback-epoch checked. A raw ndarray already
escaped cannot be protected by that token alone: batch arrays transfer copied
Vec storage to a Python-owned slice container and are made nonwriteable. Generic
NativeStrategyContext seals only visible rows into immutable bytes-backed arrays,
including deepcopy/pickle restoration. Source market mutation/reset cannot
overwrite them; callers can still request their own independent writable copy.

Writers clear staged valid length before callbacks. Callback exceptions, malformed
return/envelope and structural conversion failures discard unsubmitted rows.
Batch callbacks validate their candidate envelopes before applying staged rows.
An explicitly candidate-local error may reject that candidate without erasing a
peer. A successful callback with an ordinary margin/quantity business rejection
does not invent all-or-none execution for otherwise independent commands.

## Error Reporting

The first failure is retained. Runtime status identifies committed_bar, next_bar,
tentative_bar, uncertain_bar, pending orders and failure category. An inner-step
invariant/panic can leave partial current-bar state; uncertain_bar prohibits
treating it as a clean replay boundary. It is not a successful artifact.

Reactive exceptions preserve their original type/traceback and attach
`quantbt_session_diagnostics` when possible. Diagnostics retain actual equity,
positions and scheduled-command counts; releasing spare capacity does not delete
outstanding commands. Callback-owned Python state is marked dirty, not silently
retried. Clearing cancellation alone does not unpoison a failed run.

The private existing NativeFeedbackSessionCore exposes an opaque in-process
checkpoint with bounded explicit caller-codec bytes. Restore requires a pristine
compatible target and exactly the same immutable tape/economic contract. It does
not serialize arbitrary Python, driver reducers or an entire WFO procedure.
Portable/durable serialization fails explicitly. No existing endpoint signature
or default changes, and no native capability is promoted from this local build.
