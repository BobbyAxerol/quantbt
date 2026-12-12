# Q121-09 Queue, Latency And Bar Limits

**Status: OWNER_APPROVED / LOCAL_CONTRACT_GATES_PASS / FINAL_CLEANUP_PENDING.**
Owner approved the recommended contract on2026-11-06 Asia/Saigon. No settings
here change the legacy default. This accompanies the versioned
[replenishment contract](liquidity_replenishment_contract.md).

## Conservative Queue Proposal

Use an explicit risk-averse estimate, not a claim of actual venue priority:
external displayed quantity at the eligible resting price starts ahead; simulated
orders at the same price use deterministic arrival priority. A price change or
size increase loses priority; same-price size reduction keeps priority under the
already versioned lifecycle policy. Accepted/pending-cancel quantity remains
working until its effective cancellation, including late fills.

Eligible aggressor prints remove estimated external queue first, then compete
among own orders against the one shared print budget. Unattributed cancellations
do not improve estimated queue position; a later valid reset explicitly
re-estimates it. Do not invent partial hidden queue rank from L1, `queue5`, a
touched candle or a quote size alone. Native venue policies require separate
historical profile evidence.

This can underfill relative to a live order. Report the assumption, known depth,
missing trade direction/order, reset and sensitivity; do not tune cancellation
allocation against the evaluation outcomes.

Qualify each print against its exact source observation and own-order priority
cutoff, then execute through the shared clock after cancel/expiry boundaries.
Later same-time arrivals cannot use that earlier print or receive ahead-credit
from it. A resting limit requires passive print evidence; only entry/reprice can
act as a new taker. Unsupported reset prices lose their queue estimate, not the
real working order/reservation; the valid new epoch can continue safely.

## Latency Proposal

Reuse the existing causal scheduler and nonnegative exact-ns submit, cancel,
amend and feedback latencies. Each profile declares fixed values or an explicitly
keyed scenario distribution; no random latency is silently introduced. Test
overflow/retrograde scheduling and exact source identity separately.

Actual execution time, exchange availability and client receipt remain distinct.
Zero configured latency does not permit a command before its cause or before
its source observation is known. Supplied recorded execution times retain their
recorded meaning; new modeled matches use actual execution frontiers.

## Bar And Synthetic Path Proposal

Keep the legacy deterministic bar contract explicitly versioned. For a new
participation-based finite-capacity profile, require a declared volume unit and
finite participation in `[0,1]`; zero/missing volume never uses an epsilon to
create fill capacity. Every accepted order shares the capacity for that bar.

Recommended first explicit bounded bar profile: end-of-bar evaluation using
only orders eligible before its close, with ex-post capacity labeled as such.
The final volume/high/low cannot become an earlier strategy observation. This
is not an intrabar queue/path reconstruction or a promise of early fill feedback.

If an explicit latent path is selected, distinguish two cases: a path conditioned
on final OHLC is `BAR_CONDITIONAL`, even if its event objects have timestamps;
a genuinely causal synthetic generator must be independent of unseen source
suffixes and pass the corresponding mutation tests. Do not choose high-first
versus low-first after seeing which benefits the strategy. No default path or
participation number is silently selected; each new profile must declare it.

Joint-factor/basis scenarios must declare shared shocks and actual leg signs;
independent high/low extrema remain stress bounds, not simultaneous realized
liquidation. Observed L1/L2, synthetic paths and OHLC cases retain separate
fidelity/calibration labels and cannot be forced into execution/policy parity.

## Calibration And Claims

Additional impact is off unless a declared profile provides its units,
coefficients, reference, fit cutoff and permitted cohort. Spread/depth already in
fill price is not charged again as flat slippage; native fees remain cashflows.
No live-impact coefficient or confidence claim is inferred from tiny synthetic
fixtures. The owner/data handoff remains required for the relevant qualification.

## Maker priority across fee tiers

A resting buy with a fee-inclusive budget of 202 at 100 can afford one
lot with a minimum fee of 3. If a sibling execution lowers the minimum
to 1, two lots fit. The depth matcher refreshes affected maker sizes
after the depth walk or print completes. An increase rejoins the queue
behind the existing orders and displayed depth at that price, including
when the trade crossed the fee threshold on another symbol in the same
account and quote currency. An unchanged size keeps its place.

A failed FOK adds no volume. A print qualified before the refresh cannot
spend the increased size. No extra snapshot is required before the next
eligible print. This refresh updates queue eligibility. Cash holds and
actual fee postings still follow the financial lifecycle of each order.
Re-run the original input tape when comparing old results across a fee
threshold. A saved historical fill ledger preserves the original fills.
