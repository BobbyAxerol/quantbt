# RI Phase 5/12 — OMA joined hedge, fee and funding readback

RI authenticates OMA `e9a9db8f26a6c77762fd16fbfa961b153d0c22f6` on its separate
approved candidate `e1842fa3db298be0bd66700a4f2263d7ae8a71b7`. The 26 raw snapshots
match across source and both installed wheels, with 290 verified
core origins per role. Each of the three fee profiles retains eight
cutoffs and the base-fee profile has two funding mutation controls.

RI derives each hedge position from the original fill reports, then
reconciles it to the signed position, cash buckets and both residuals.
The spot fill is 30,000 lots. The base fee debits 300 lots and the
replacement finishes the hedge at 29,700. The quote fee debits
3,000 quote counts and preserves a 30,000-lot hedge.

| Event | Economic and available clocks | Receipt or scope |
| --- | --- | --- |
| Funding entitlement | 21 | Uses the actual short 20,000 lots |
| Partial hedge fill | 22 | Client receives it at 24 |
| Funding posting | 23 | Books 20,000 quote counts. Funding receipt 26 is a declared source input |
| Hedge cancellation | 24 | Client receives it at 26 |
| Replacement acceptance | 26 | Client receives it at 28 |
| Replacement fill | 28 | Client receives it at 30 |
| Later original spot cancellation | 94 | Client receives it at 96 |

At 23, 25,000 lots have filled and the client knows 20,000. The
base-fee residual is 0.47 actual and 0.97 client-known. Doubling
the future paid rate preserves the earlier raw snapshot and raises
the final booked payment to 40,000 without changing orders or lots.

This scoped joined synthetic receipt extends the V12-63 critical-pair
evidence. The original RI-05 account/observer population and V11-16
grid proof still require the producer, observer and strategy owners.
The funding input declaration, external venue authority, durable
continuation and independent review retain their distinct scopes.

RI retains OMA's stopped audit-page probe. RI's first two reads
used an unqualified wheel path and counted only the hedge cancel.
The corrected verifier binds the repository-native path and both
cancel reports. It rechecks 57 pins with zero scratch, new account
executions or holdout looks.
[Machine receipt](ri-full-closure-p12-oma-joined-hedge-readback-134.json) ·
[OMA inherited regression readback](ri-full-closure-p12-oma-inherited-regression-readback-134.md)
