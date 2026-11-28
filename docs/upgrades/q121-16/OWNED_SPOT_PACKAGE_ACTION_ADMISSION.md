# Owned spot package outcome admission

The audited Rust orders endpoint already retains distinct package order and
receipt membership when multiple packages share one physical account. The
previous action plan requires one physical account per action. Its disjoint
comparator applies the entire carry clock's pending-event count to every
action. Two pending package deadline timers kept both actions open at 35
after the final economic fill at 21 and receipt at 24.

The candidate admits an explicit before-execution `FinancialActionPlanV4`
for sequential client-locus native spot packages. Each declared action owns
one package and its original orders. Each package names one actual account.
Distinct package actions may share an account or use separate accounts. The
profile requires reporting-currency cash at opening, markets quoted in
that currency and fees in the same currency. Original quantity, price, fee
and per-currency cash counts are reconciled against the native journal.

Completion requires qualified native package quantity and node state,
terminal orders, no attributable live reservations, zero package-owned
base inventory and the exact original fill receipts. The owner may still
have obligations belonging to other in-scope packages. Unsupported external
financial operations, positions, FX fees, correction ingress, capital transfers,
borrowing, risk management and package hedge remain outside this admission.
Physical buying power and order matching remain native-account operations.

## Exit evidence

Use separately sealed source, wheel and wheel rebuilt from sdist. Compare
shared and disjoint physical accounts against an independent fill and fee
oracle at 17, 19, 22 and 24. Include a package using another package's base
before acquiring its own and a partially filled exit. Validate original
cash counts and fee signs before reducing closed-action win rate. Restore
a checkpoint taken before the last client receipt into a fresh process and
prove no additional physical fill is booked when that receipt arrives.
Cold-read the retained journals with no owner or matcher execution. Record
actual scratch cleanup and preserved archive hashes. CI and release stay
out of this gate.
