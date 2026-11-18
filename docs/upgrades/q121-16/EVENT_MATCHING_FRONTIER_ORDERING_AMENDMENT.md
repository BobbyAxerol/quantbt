# Matching Frontier: Executed Fill Order

18 November 2026 UTC, after twelve original controls, before production patch.
Ten controls disagree with the registered literal matching expectations.
Original static outputs also expose a reporting defect: fill tuples/compact
ledger iterate command slots, not actual execution order. A child can be shown
before its earlier-filled parent, or appear first at a later timestamp.

Recommended in-scope correction: V2/V3 static fill tuples and compact fill
ledger use the complete canonical FILL-event command order. Validate one-to-one
coverage, uniqueness, matching event/fill bar and indices; missing/inconsistent
events must fail clearly, not guess a same-bar sequence. Keep per-command
terminal arrays/report in command order. No fill quantity/price/fee is changed
by adaptation. The legacy V1 adapter, which has no lifecycle-event ledger,
uses stable fill-bar order and existing same-bar command priority.

Implement a focused pure array helper rather than growing a new lifecycle or
account engine. Add cold malformed/missing/duplicate/reordered-bar proofs and
public parent-first fill/compact-ledger checks. Preserve all original objects,
reports and before-source archive. This is required by the already registered
literal fill-sequence tests and supports the later closed-outcome producer;
it does not itself implement trade matching or win-rate migration.

Keep the existing 2h/900-second command budget, 256 public-call limit, one
worker/thread, 512 MiB RSS, 64 MiB retained/64 MiB scratch/8 MiB publication and
5 GiB reserve plus forecast. No native/JIT/build/optimizer/network/CI/release.
