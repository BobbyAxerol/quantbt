# Independent native order risk scope

28 November 2026 UTC. This local checkpoint advances R4, R5, R6, R7, R8 and
R10 from the [stream-action checkpoint](STREAM_ACTION_OWNERSHIP_REPORT.md).
See the [complete requirements](GENERAL_COMPLETION_REQUIREMENTS.md).

The live committed-price V2 configuration uses independent native gross risk
profiles. Each candidate fill touches one physical account. Its pending
completions, available collateral, obligations and reduce-only checks must
refer to that account. The same-account eight-packet bound remains in force.
Product definitions, causal price reads, fee reservations and the native
matcher retain their existing authority.

| Control | Native evidence required |
|---|---|
| Independent pending order sets | Account A keeps eight one-lot GTC limits and eight units of fees reserved. A's ninth order is refused. B buys two lots at 100 on the declared opportunity. B pays one unit of actual fees and ends with 499 available and zero reserved. |
| Account-specific stale collateral | A uses foreign collateral with an expired FX observation. A's own order is refused. B has USD funding and independently buys two lots at 100 without consuming A's currency. |

Preserve both original books under native17c. Read their actual reports, fills
and cash to establish the counterexamples. Compare one new local development
native wheel under exact source, core wheel and rebuilt sdist wheel inputs.
The 754-file core package and its retained archives are reused. Test broader
Rust risk regressions, native compilation and literal order/cash/position
readback. Save the original financial result before any assertion.

Budgets are one numeric worker, 256 MiB retained, 1,152 MiB scratch and a 5 GiB
disk reserve beyond the admitted peak. Maximum native RSS is 2 GiB and each
command is bounded to 600 seconds. The only disposable root is the reviewed
inactive scratch under `native-margin-pool-36`. Preserve exact archives, native
consumers, offline tooling, original books and failed or interrupted receipts.
Terminal custody and cleanup are measured separately.

This work advances the isolated-account side of the margin comparison.
The user request still includes cross collateral with independent long and
short inventory, general liquidation and arbitrary async/FX/hedge combinations.
No CI, release, push, default promotion or main arbitrage/orderbook/FFI work is
included here.
