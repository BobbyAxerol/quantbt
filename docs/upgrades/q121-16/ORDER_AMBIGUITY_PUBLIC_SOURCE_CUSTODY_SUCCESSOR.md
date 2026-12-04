# Public Capture Source: Chronological Failure Custody

20 November 2026 UTC. After458current source nodes PASS, source review follows
the actual chronological static batch path. It already retains full native
batch/step packets on the adapter, but the new capture failure wrapper retained
only its legacy-step sidecar. Preserve the native owner explicitly on every
capture failure; on reactive failure preserve the adapter as partial owner and
reference its existing latest chronology step/batch without copying or replay.
Add assertions for both primary owner and original packets in the cold tests.

No financial source, accounting, matcher, clocks, retention or cap changes.
Conservatively requalify the full current source roster because the shared
adapter/consumer whole-file dependencies change; retain the458PASS proof as
historical, not fresh current coverage. Keep three original pure FAILs and all
costs. Same [source admission](ORDER_AMBIGUITY_PUBLIC_SOURCE_ADMISSION.md),
900commandseconds/16:30UTC stop, no compile/native/account/JIT/build/optimizer/
CIrelease; affected runtime and installed gates stay mandatory.
