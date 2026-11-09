# Q121-16.4 Exact Pilot Inputs

Status: REGISTERED_SOURCE_ONLY / FINANCIAL_ADMISSION_UNCHANGED.

This bounded readback prepares the input handoff for the proposed
[first pilot](PILOT_ADMISSION.md). It does not approve or execute that pilot.
No new requests, native staging/build, financial execution, optimizer or ML fit.

Freeze source scope at 1 January 2022 00:00 UTC through 11 January 2022 00:00 UTC
exclusive. Reuse the reviewed ETH spot/perpetual/funding January archives,
the current immutable loader and original decimal CSV rows. Retain source row,
archive/member hashes and exact funding milliseconds. This is not a new pack.

Inspect only the proposed fixed 3 January decision at 00:00 UTC plus 1 ns,
3 January 01:00 entry, and 10 January 01:00 exit inputs. A known close must be
the exact preceding completed hourly candle; no nearest lookup or gap repair.
The last three rate observations must have exact timestamps <= the decision
cutoff. Later rates, including an off-boundary record just after midnight,
cannot enter that view. Execution opens are separate facts and are not made
visible at the earlier decision. Preserve whether a price fits the proposed
0.01 grid; do not round an off-grid price to certify it.

Record exact inputs and a permitted-view digest independently of full-range
custody identity. A digest containing later observations must not be used as
past decision/RNG identity. This readback neither evaluates the recipes nor
counts source rates or rows as fills, payments or closed campaigns.

One source worker/numeric thread, 120-second command cap, RSS <=2 GiB,
retained lane <=64 MiB, incremental forecast16 MiB and >=5 GiB free beyond that,
>=512 MiB RAM available. No disposable consumer/native environment is created.
Any fixture scratch is limited to the existing registered ignored pytest root;
terminal cleanup still requires host ownership and protected-hash checks.

Actual output/receipt will be recorded below after execution. The financial
recipe, modeled capacity/credit/risk and option/receipt dispositions still need
the separate owner decisions already submitted; do not treat this as approval.
