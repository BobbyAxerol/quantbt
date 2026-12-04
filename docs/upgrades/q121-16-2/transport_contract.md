# Financial Envelope And Recorded Reports V1

Owner-approved local continuation,2026-11-08 (Asia/Saigon). This closes the
remaining Q121-16.2 contract freeze, not financial WFO or release activation.

## One Execution Authority

`FinancialExecutionRequestV1` wraps an existing typed `FinancialReplayRequest`
and `BoundaryHandshakeV1` under the canonical Q121 request schema. The native
reader declares its actual schemas/API0.4/ABI0.5 and financial-only capabilities.
Other Q121 workloads are not granted a reader merely by sharing the schema name.
Known legacy component requests remain accepted with their existing semantics.

The public financial keyword accepts the typed envelope or a strict top-level
mapping with exactly schema_version/handshake/financial. The financial component
must already be a typed record; this is not a general JSON deserializer or an
alpha importer. Unknown fields, schema/capabilities or untyped mutable payloads
fail before account construction. Direct native ingress independently negotiates
the envelope; Python cannot fabricate a native descriptor. No silent downgrade.

## Narrow Recorded Facts

`OrderExecutionRecordedReport` supplies explicit event/source/sequence and
economic/available/received clocks, order/report/revision identity and either:

- Incremental: fill ID, quantity and integer price ticks; corrections explicitly
  reference the previous logical report and actual financial correction fact.
- Cumulative: source sequence and cumulative quantity; a quantity increase still
  requires the actual incremental financial operation. A repeated total may have
  no operation. Cumulative quantity alone never fabricates price, fee or cash.

These records lower to the existing native `ObservedReport` action. Original
and authorized-correction admission retain core policy; authorization is a caller
assertion, not authentication of an external venue. Logical retries keep their
entire report/financial fact unchanged; a different transport event ID is not a
new fill. Native code assigns economic ordinals and reservation remainder.
TOTAL amendments remain TOTAL:10->8 after3filled leaves5, not8additional units.

This initial report adapter is lots-based. Recorded quote budgets, working-order
correction reserve reconciliation and recorded fee-volume/definition revisions
remain explicitly unsupported by the existing core. New report inputs cannot
mix synthetic opportunities, depth matching, algorithms or package coordination;
those existing synthetic routes remain separate and unchanged. Client callbacks
may act on genuinely received reports, never exchange-side future truth.

## Retention And Ownership

Score retains required account/order/obligation state and requested NAV inputs,
but omits optional posting/report audit rows. Compact/audit must produce identical
financial outcomes and declared scalar inputs. Missing measurements remain
unavailable with reasons; terminal NAV is not converted into Sharpe or TWR.

Each run has fresh native mutable owners; prepared immutable inputs may be reused.
Checkpoints preserve native clock/account/report/history identity and reject stale
tokens or poisoned sessions under existing contracts. Copy/pickle of immutable
input/result snapshots must not introduce writable aliases. No durable whole-run
restore, account reset at arbitrary live boundaries or RNG policy is added.

Static requests lower once and cross Python/Rust once; callback runs retain their
existing intentional decision/command boundaries. No Python matching, report
normalization, account replay or default audit rerun is introduced.

## Acceptance

Independent tiny public examples cover cumulative1/2/3+retry=3, TOTAL amend,
late cancel/correction, source mismatch, quantity-only failure without phantom
fills, fee/hedge nonduplication, known legacy/envelope equivalence, all retentions,
future-prefix mutation, owner/reset/copy isolation and exact artifact negotiation.
Source-frozen offline native and staged-consumer proofs use the registered budget;
old receipts/artifacts stay immutable and scratch is reclaimed after completion.
