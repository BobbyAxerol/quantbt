# ADR-Q121-018: Explicit modeled settlement repricing after a fill revision

Status: accepted implementation contract under the owner's standing completion
request; source/public/installed/durable qualification remains required. No
CI/release/default promotion or unrelated arb/orderbook/FFI phase.

Existing V1 post-settlement price/quantity correction refuses. V2 supports an
explicit supplied entitlement TOTAL, retaining actual paid cash. Extend the
same account/preview with an opt-in V3 composition for engine-derived product
claims. Never silently reinterpret V1 or supplied actual rights as modeled data.

An explicit product authorization references one correction operation and must
be available/completed before it, at the same knowledge boundary; the financial
correction names that event as its cause. Missing, future, duplicate/conflicting
or incompatible authority refuses. This is input source authority, not a new
endpoint or an additional user approval step.

The existing native financial correction restatement exposes owner-checked
position snapshots immediately before original settlements. Use those exact
native quantities/bases and the same existing product payoff/rounding function
to derive the revised modeled TOTAL at each original official fixing. Do not
use the latest candle, recompute strategy/matching, or make another persistent
account engine. Original payout/payment operations remain immutable.

Stage the original fill correction and all derived claim adjustments in ONE
native financial preview. The V2 signed-claim journal law supplies receivable/
payable compensation and compatible native realization; no available-cash
settle/re-accrue pulse occurs. All dependent claims, fees, corrected inventory,
trade-basis metadata and received account effects publish only with that same
commit. Recorded order correction also reconciles its existing order owner;
raw financial facts cannot bypass P16's order-owned guard.

Financial restatement must retain old observed payout facts even for a corrected
zero-quantity/busted trade. A private V3 restatement context may accept that old
committed payout while rebuilding the view; ordinary new settlements still
require their original valid inventory. The derived modeled claim then becomes
zero and any previously paid amount becomes an outstanding refund obligation.
Do not retroactively shrink payment facts or invent a cash refund.

Explicit V2 supplied TOTAL authority takes precedence: retain it while correcting
the financial fill and trade basis. Already observed funding rights stay fixed;
later known quantities govern later entitlements. Legacy V1 append-cash lineage
without an unambiguous total authority remains refused rather than guessed.

Append a distinct V3 derived-claim operation and authorization enum variants,
without renumbering old durable variants. Reserve the unused carry-operation
slot15 for derived claims, allocating causal committed-prefix ordinals from
their canonical history; no new serialized counter/state or suffix-dependent
ID allocation is necessary. Values remain below i64::MAX for existing output
ID arrays. V3 admission must exclude external recorded financial operations
that collide with that reserved subspace. Input event IDs/financial IDs and
claim IDs retain their different typed roles.

Factor shared preview validation/extension and feedback commit, retaining old
default checks and transactional owner/generation/clock guards. Do not copy
spending, correction, rounding or payoff kernels into an endpoint. New audit
rows and metadata require exact source/reader/capability schemas before money
controls. Missing authority and unsupported direct settlements fail explicitly.

Independent controls must cover long/short/zero/reopened quantity, price and
fee corrections before/after variation/expiry, paid/partial/unpaid claims,
multiple settlements, supplied-right precedence, original funding versus later
entitlement, linear/inverse/premium/coin units, received-report latency, raw
versus authorized order paths, preview atomicity/refusal and process restore.
Reuse all original completed account outputs; never rerun one for receipts.

This contract does not itself complete general imported strategy/package
outcomes, arbitrary append restore or native general margin/partial/async/FX/
hedge. Keep those requirements explicit until their separate implementation.

Trade-basis refinement: native pre-settlement positions price each claim, while
native pre-fill positions feed the existing product trade-basis owner through
the canonical fill sequence. This preserves distinct bases when fills were added
or reversed after an earlier variation; taking only the earliest settlement
snapshot would lose later trade-basis changes. No new financial arithmetic owner.
