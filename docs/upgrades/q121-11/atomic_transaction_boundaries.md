# Atomic Transaction Boundaries

Candidate local modeled scope; no cross-account or venue settlement guarantee.

`sim_account_atomic` stages a bounded same-account, same-snapshot set of fixed-lot
trade legs in an existing session checkpoint. It does not drain unrelated queued
market events. Financial admission, fees, reservations, liquidity consumption,
reports, command IDs, clocks and package state are staged together. Failure before
promotion discards that workspace and publishes an explicit rejection. Independent
fills already committed in the outer session remain immutable.

With configured risk, only the disposable workspace defers per-leg margin
comparison; exact native spendability and reservation checks still apply. Final
joint risk must be available and not worsen declared shortfalls before promotion.
This does not grant temporary unfunded spot credit. Unconfigured position-risk
increases keep their existing rejection gate.

`modeled_native_spread` and `modeled_rfq` use separately supplied firm quote
capacity, never independent public books or prints. Quote identity binds account,
package/profile, size, signed ratios, leg prices, expiry, revocation, fee inclusion
and signed net-currency count. Quote duplicate publication cannot replenish
consumed capacity. Client quote selection uses receipt time; exchange arrival
rechecks physical eligibility. Per-leg allocated prices/fees must reconcile exactly
to the signed quote and package net limit. Negative net credit is not made positive.

An eligible matched portion can commit atomically while the parent remains
incomplete. Parent FOK instead requires all remaining units. Currency conversion,
settlement finality and venue-native quote evidence are separate contracts.

Fault hooks are internal test state only. Precommit fault stages cover validation,
submission, admission/reservation, matching, signed-net validation and joint risk.
A post-promotion output failure retains committed money/fills and poisons the
session as audit-incomplete; it does not pretend to roll back execution.
