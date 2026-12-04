# Public Capture Source: Static Score Reducer Review

20 November 2026 UTC. Independent read-only Python review found a real source
regression before runtime: `_reactive_session_score_result` is a staticmethod,
but the new branch reads `self.config`. Any direct score reaching that branch
would raise NameError after execution even when capture is disabled. The first
458source tests did not exercise this method-level positive path; do not call
their scope sufficient to qualify the actual public route.

Read capture configuration from the actual session, preserving the static
signature and class-level callers. Public result projection likewise uses its
actual owner declaration; legacy synthetic/missing optional declarations remain
disabled. Add direct dense/scalar off/on reducer witnesses and the existing pure
window-projection/chronology-metric regression suites. These are cold reductions
from declared observations, not financial execution or native-account evidence.

Archive exact used backend/test/driver source. Recollect the expanded roster
and requalify current source, strict FFI-window format, architecture and authored
Rust inventory. The two disjoint source writers and both read-only reviewers
are closed before the final seal. All earlier failures,458-node versions and
costs remain; no account/optimizer rerun, default metric or accounting change.
Same [admission](ORDER_AMBIGUITY_PUBLIC_SOURCE_ADMISSION.md), caps and16:30UTC
hardstop; no compile/native/account/JIT/build/network/CIrelease.
