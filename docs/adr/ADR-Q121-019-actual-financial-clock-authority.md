# ADR-Q121-019: Actual financial dispatch authority for funded revisions

Status: accepted implementation scope under the owner's continuing request;
source/public/installed/cold qualification and exact cleanup remain required.
No CI/release/push/default matching promotion or unrelated arb/book/FFI phase.

The current reporter rejects order-generated corrected funding because timestamps
alone do not establish which fills/corrections were known at an entitlement.
CausalClock already persists actual dispatch ordinals. Expose bounded detached
read-only audit data from that same clock and financial owner. Add no account,
matcher, event scheduling rule or serialized checkpoint field.

An optional versioned audit sidecar binds owner/generation, complete executed
clock rows and the original financial fill/correction roots to their actual
clock dispatch. Raw financial roots bind their real input node; recorded reports
bind the actual ObservedReport event; generated roots require verified native
causation. Root ID collision with an unrelated event is not a valid binding.
Never infer order by sorting equal timestamps or taking correlation IDs without
source ownership. Missing/unmapped/over-budget data stays explicit unavailable.

The sidecar is detached only at report capture, bounded by the audit auxiliary
budget. Existing matching/accounting and score/default retention semantics stay
unchanged. Old wheels and old complete outputs keep their existing qualified
report scope. An exact capability/descriptor advertises the new evidence; the
new reader validates schemas, types, counts, monotone unique ordinals, root
membership and native owner/generation against the original execution binding.
All pre-execution required capabilities must survive order-route lowering.

Use a distinct funded revision source V2 for this authority. The financial
account's committed revised capture still supplies realized counts, quantities
and fees. Paid funding keeps its actual observed opening-operation owner at its
real entitlement dispatch: only financial facts already committed then, with
eligible economic clocks, may affect entitlement membership. The common episode
and funding reducers remain the numerical authority. Do not compute PnL from
prices, funding rates, equity or a second book.

Timely fixings use the actual dispatch ordinal. For a late fixing with a
same-clock cause, the optional `financial_funding_fixing_anchors_v1` result
binds the fixing event to its original native anchor on the same account
generation and horizon. An empty anchor roster proves boundary-first
membership for late fixings in that capture. Funded readback retains that
proof in the source identity and charges the existing audit budget. A legacy
capture with ambiguous same-tick membership needs the original evidence.

A busted canonical entry creates no invented trade. Any retained fee and observed
funding without a surviving episode remain explicit non-episode account/action
costs, reconciled once. Preserve the old V1 profile and its guards. Product/FX
lifecycle and imported-state requirements are not silently certified by this
order-funded source. The sidecar is a prerequisite for robust lifetime joins;
complete imported cost history and the current execution matrix remain work.

Independent source controls precede any financial account. Freeze a finite new
roster before execution: ordinary recorded funded correction; late recorded fill
and entitlement sharing availability with opposite actual microstep order; and
busted entry with retained funding/fees, empty closed-trade denominator and actual
closed-action loss. Source and both exact installed targets must save original
native clock/book/report data before their independent count oracles. Reuse all
1064 inherited original paths, unknown debits and the retained missing raw journal;
never rerun completed financial accounts for new evidence.
