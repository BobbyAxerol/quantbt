# Event-Only Cold Oracle Successor

20 November 2026 UTC. A01--A06 PASS; A07 executed exactly once and retained its
complete native/public/source packet before the oracle assertion failed.
Original NAV1000 USD, zero fills/commands and absent controller are unchanged.

The source contract in `native_work_snapshot.py` explicitly distinguishes
event-only `NOT_APPLICABLE` from controller `UNAVAILABLE` scored bars, both null.
The new oracle incorrectly demanded UNAVAILABLE for both. Correct only that
status/reason check, add eight positive/negative cases, and cold-audit original
A07. Keep its FAIL and debit; no financial rerun, core/Rust/fixture change.

Source/harness compilation boundaries are requalified. Reuse the byte-identical
exact staged wheel, verify every original RECORD member hash and create a new
source-identity config; fresh-process zero-account surface must PASS before the
only unused account A08. This is not reinstall/build or account continuation.
Caps/deadline/total costs remain the original admission. Closed completion
authority prospectively covers this bounded cold/instrumentation correction.
