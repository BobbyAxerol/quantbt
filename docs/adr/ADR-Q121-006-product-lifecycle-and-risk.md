# ADR-Q121-006: Product Lifecycle And Fixed-Actual-State Risk

Status: accepted implementation contract within owner-approved Q121-06;
qualification remains pending until actual receipts. No default promotion.

## Decision

Reuse `FinancialAccountV1` and the Q121-03/05 causal session. Product profiles,
fixings, settlement claims, calendar/trading status and trade-basis attribution
are bounded metadata beside that authority, never another balance book.

Supported target laws are linear variation settlement, positive-price fixed
quote-face inverse derivatives, and European cash-settled call/put profiles.
Options distinguish premium-paid and explicitly futures-style mark-to-market.
Linear quote and inverse/base payouts keep their actual premium and payout
currencies. American/early assignment, quanto, physical delivery and exchange-
native delivery instruments are unsupported unless separately qualified; a
generic hook or descriptive enum is not implementation evidence.

Inverse native value is signed quantity times face multiplier times
`(1/basis - 1/mark)`. Same-side average entry is harmonic in reciprocal price;
reductions/reversals use the same financial PnL law. Whole reporting value also
includes coin assets, liabilities, claims and conversion FX. It is not the
derivative of inverse UPL alone.

Variation moves UPL to available cash or a signed pending settlement claim and
resets settlement basis without creating a fill, changing contracts or starting
a new campaign. Trade-basis attribution is retained separately. Payment consumes
the recognized claim/payable, never recognizes the same income twice. Expiry
closes only the expired product; unrelated spot/perp hedge inventory remains.
Rates/fees/interest are independent actual financial events.

Last trading, fixing interval, publication, expiry and earliest settlement are
distinct. Exact supplied dated IDs are compiled bindings, not ticker parsing.
Unknown/missing fixing cannot use a last close or future mark. Roll and hedge
selection remain policy. Halt blocks modeled new fills while valuation/carry and
obligations continue. Unsupported corporate actions fail explicitly instead of
discarding positions, claims or basis.

## Risk And Pricing Boundary

Fixed-state Rust risk uses the same whole-account valuation as financial output.
It includes currency/debt/claim FX, inverse UPL FX and derivative mark sensitivity.
Price/volatility/time/FX factors have explicit units, freshness and source roles.
Analytic first/second derivatives and finite-shock scenarios preserve the actual
financial state. Non-differentiable/stale/unknown inputs produce unavailable
results, never zero risk. No strategy, rehedge or hidden surface fit runs in an
FD check.

The existing Python Black-76 model and its qualified mark/Greek conventions are
reused as an explicit cold-path source/provider and independent differential
reference, not reimplemented with a new approximation. Externally supplied
marks/derivatives/scenarios are equally valid when their roles and known-at
cutoffs are declared. Rust owns financial application, valuation and chain-rule
reduction; this does not claim an all-Rust option-pricing or observed-surface
calibration engine. Linear requests do not build option surfaces or model rows.
Theta/gamma/vega attribution is not a cash posting.

## Request, Output And Compatibility

Extend the existing typed financial replay request with an optional versioned
product bundle and risk request. Lower once at the existing native boundary;
do not add a phase-specific endpoint/bridge. The native product schema is checked
before execution. Existing request fields/defaults and legacy option endpoint
behavior remain compatible. Product metadata/output buffers are typed and
retention cannot alter financial semantics. Unsupported required profiles fail
at admission before a long run.

In-process checkpoint must include product calendars, fixings, pending claims,
basis metadata, trading status and causal cursors. It does not certify Python
strategy serialization, process recovery, whole-WFO carry, venue matching or
margin. Full mixed matching/risk/family integration remains07/08/11/12/15/16.

## Numeric And Evidence Policy

Use existing exact native counts and declared per-event rounding. Fraction/Decimal
oracles are independent. Inverse recurring fractions may leave a disclosed
quantization residual; do not loosen tolerances after seeing a failure. Smooth
FD uses at least three valid steps of the same valuation law; expiry kinks use
one-sided/undefined policy. Synthetic conformance, observed integration and
empirical calibration remain separate axes. No alpha profit condition applies.

## Rollback

Keep the new bundle/schema opt-in and original facts/artifacts immutable.
Rollback the product profile, not old scientific receipts or financial history.
No package version, public capability promotion, remote workflow or publication
is authorized by this ADR.
