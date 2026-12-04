# ADR-Q121-017: Native pending product claim revision

Status: accepted implementation contract under the owner's standing request to
finish accounting/outcome/restore correctness; qualification requires actual
source and installed evidence. No CI/release/default promotion.

Extend FinancialAccount and CarrySession with an opt-in, source-authorized
`claim_revision_v2` product event. It supplies a revised TOTAL native claim,
not an incremental cash payment. Existing V1 retain-observed cash adjustments
remain unchanged. Do not mix their ambiguous legacy claim-total lineage with
V2 claim remeasurement; reject that composition explicitly.

Let old claim total be A, signed remaining R, and actually settled amount P=A-R.
For supplied revised total B, new remaining is B-P. Delta B-A changes recognized
realized native settlement PnL exactly once. Reclassify only receivable/payable
buckets from signed R to signed B-P. Available cash, reserved/locked assets,
principal/interest, actual fill count, quantities and settlement/trade bases do
not change. An overpayment becomes the opposite signed obligation, never a
fabricated refund. Subsequent actual payment consumes that obligation normally.
Position realized counts change only when payout and instrument realization
currencies agree; retain foreign claim vectors without adding unlike currencies.

Use one first-class native journal operation with original settlement identity,
previous/revised total and remaining counts. Validate the identities and integer
relations before publishing a single atomic preview. Product claim metadata and
account effects publish together. Duplicate, stale, incompatible-scope,
overflow/capacity/faulted transactions cannot partly mutate cash or metadata.
Original operations and payment history remain immutable; current claim fields
and append-only revision operations provide the effective lineage.

This event is a supplied actual entitlement revision. It does not infer a new
official fixing from a candle or automatically authorize price/quantity fill
changes after settlement. Their dependent calculation and atomic composition
remain separate required work using this journal primitive. Unrelated matching,
funding, product payoff conventions and V1 requests remain unchanged.

The existing product bundle and bridge carry the versioned event; capability
and exact descriptor checks reject old native readers before execution. Append
enum variants without renumbering existing ones. Preserve the typed checkpoint
body layout for old variants; old readers must refuse unknown new variants
before restoring a target. Qualify new two-process continuation of revised
partly paid claims, and retain all failed prefixes rather than rerunning a
completed account to make receipts.

Native-count, Fraction and original posting oracles must cover positive and
negative claims, partial/fully paid/unpaid claims, sign reversals, repeated
revisions and payments, zero totals, multiple claims in one currency, coin
quanta, exact NAV/PnL conservation, admission refusal, and durable continuation.
No equity-derived trade winrate or blanket endpoint certification follows.
