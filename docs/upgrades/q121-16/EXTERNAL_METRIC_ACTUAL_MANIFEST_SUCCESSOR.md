# Actual Metric Manifest Source Successor

20 November 2026 UTC; same [admission](EXTERNAL_METRIC_ACTUAL_ADMISSION.md),
07:00 UTC hard stop and all work/resource/output caps. Owner completion
auto-approval covers this source-only harness recovery; no native retry.

Initial pure collection had 192 nodes. Twelve passed, then the manifest helper
called `q.pins()`, which tries a Git subprocess inside the explicitly no-process
cold worker. The guard rejected it before process creation. Preserve that FAIL,
its log/registration/source preimages and full cost. No staging or account ran.

Split manifest derivation into a pure function of sealed source pins. The
controller derives/stores the revision at seal; the worker reads and validates
that same immutable registration instead of spawning Git. Runtime origin/current
source verification remains separate; do not skip any pin or file check.

The first twelve nodes did not call the changed manifest function and their
test/runtime bodies are unchanged. Save exact node IDs and source hashes, reuse
them explicitly; run the repaired manifest node and all previously unexecuted
nodes under a new source seal. Retain the original no-process guard, not a
special subprocess exception. Pure/architecture gates still precede native.
