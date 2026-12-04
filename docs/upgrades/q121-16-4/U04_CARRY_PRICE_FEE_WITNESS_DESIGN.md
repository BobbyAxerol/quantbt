# U04 Carry Price/Fee Completion Witness Contract

11 November 2026, Asia/Saigon. **APPROVED_SOURCE_ONLY / EXECUTION_NOT_AUTHORIZED**.
Still Q121-16.4. This successor addresses the existing carry regression in
[the retained qualification](U04_RISK_PRICE_NATIVE_REPORT.md); that failure,
its unsealed held wheel, and the original pilot failure remain unchanged.
Authority: [approved price contract](U04_RISK_PRICE_DIAGNOSIS_AND_DESIGN.md#proposed-contract-for-separate-approval),
[guide risk contract](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-07)
and [phase plan](../../../upgrade/implement.md#q121-16-4).

## Narrow Design

For a fixed-lot linear SELL with a finite execution interval, the lower price
is adverse for execution PnL; the upper price is adverse for positive
quote-notional fees. Neither real endpoint alone bounds both collateral and
native spendable cash. Keep these distinct from the reservation-cost price.

Add a private typed **preview-only conservative projection**, not an execution
fact: construct the fill at the existing lower price witness, and use each
fee's maximum signed native count from canonical lower/upper `fill_operation`
calculations. Same static rule ordinal/currency must match. Positive fees use
their upper bound; rebates use the smaller credit. No second position leg,
duplicate commitment, synthetic trade report, actual fee or posting is created.
The mixed projection need not be a feasible market fill and must never be
presented as one or sent to the live financial commit path.

Support is deliberately narrow: fixed unrounded lot count over the entire
declared tick lattice, linear product, static binding fees, same-quote
price-dependent fees, configured gross risk and an unbounded unit-factor quote
collateral tier. Price-independent native/base fees retain their own currency.
Dynamic fee overrides, variable lot sizing, price-dependent third-currency
fees and unproved collateral/scenario cases keep explicit unsupported results.
Premium/spot witnesses retain their existing supported single-price contract.
This is not a universal two-real-endpoint or arbitrary nonlinear proof.

This projection covers the existing fixed-packet, fixed-sequence completion
subsets, not arbitrary execution permutations or partial-fill partitions. For
example, Ceiling rounding with a one-unit money quantum can charge fee1 on an
aggregate two-lot fill but fee2 on two one-lot fills. The existing split-fee
reservation bound and actual-fill risk rechecks remain essential; admission is
not a promise that every possible partition will ultimately fill completely.

## Safety Obligations

1. For each supported price and the same lots, the projection must not have
   more native spendable quote cash or eligible collateral than that real
   completion. Gross margin requirements depend on unchanged final lots and
   frozen marks, not a hypothetical notional cash credit. Static canonical
   fee rounding/minimums are bounded per rule, not recomputed with floats.
2. Candidate place/amend and accepted pending completions share the same
   builder. Pending orders retain one logical slot/bit each, reservation
   ownership and the existing eight-packet limit/no-op dust contract.
3. Keep the existing deficit-free before-mask guard for repriced pending
   orders. A better real pending price can remove an old deficit and change
   the unchanged transition predicate; component dominance alone is not a
   certificate in that case. No margin/liquidity predicate or tolerance change.
4. Actual fill preflight/commit still uses the actual price, canonical actual
   fees and its actual reservation release/remainder. Resources, funding,
   ledger, clocks, dependency validation and existing accounting stay unchanged.
5. The existing carry fixture retains its broad band, 1% fees, funding,
   actual-fill sizing and literal **99,200-count** oracle. No recipe or expected
   outcome is weakened to make the regression disappear.

For the new supported branch, write `F_i(p)` for each signed native fee count.
Static exact-decimal rules with their declared rounding and minimums are
monotone in price (or constant), hence `F_i(p) <= max(F_i(L), F_i(U))`.
SELL execution at `L` gives no more realized quote cash and no better remaining
linear basis than any `p >= L`. This order persists through the same subsequent
fixed packets. Gross requirements are equal for equal final lots/frozen marks;
unit quote collateral therefore cannot be overstated. Every projection still
passes through canonical account preview/spendability and the unchanged risk
predicate. Unsupported arithmetic or failed preview rejects, not clamps.

The independent source reviewer found no extra economic guard necessary under
these assumptions, and explicitly retained the before-mask, partition and
permutation limits. This is a read-only design review, not executed proof.

The new branch builds at most two canonical fill packets per logical
completion, then keeps one bounded projection. It does not add a Cartesian
price grid, another completion bit or a separate financial simulator. The
existing subset bound stays eight logical packets. No speedup or latency
measurement is claimed in this source-only round.

## Source Gate And Inventory

This grant permits design, focused Rust implementation and test source only.
Rust execution, native build/staging/import/qualification and financial pilots
remain separately approved. No HTTP, optimizer, CI/push/release or16.5.
Static syntax/format/diff/link and metadata custody checks are permitted; these
cannot certify runtime or accounting. New test functions must be reported
NOT_RUN. Existing artifacts/receipts/source history/private data are preserved.

No build/test/consumer scratch or new environment is needed: cleanup inventory
is empty, no deletion planned. Forecast additive source/docs/metadata under
1 MiB; retained phase cap128MiB remains, disk reserve5GiB. Entry disk available
13,156,286,464bytes; free inodes6,207,398. Keep the dependency cache and all held
wheels. Record exit custody/free bytes and actual source changes; a new source
revision does not inherit the previous wheel's qualification.
