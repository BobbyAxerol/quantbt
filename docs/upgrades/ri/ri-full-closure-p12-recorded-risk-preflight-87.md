# RI-12 — Q121 /87 recorded risk and collateral preflight

The revised Q121 /87 direct wheel and offline sdist rebuild match byte
for byte. The preflight verifies every wheel and sdist member against
the producer seals and binds the package to the revised source freeze.
Two Python modules change from /86. The new native ELF binds to the
single Rust change in the committed-price risk report.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p12) ·
[Machine receipt](ri-full-closure-p12-recorded-risk-preflight-87.json)

| Scope | Verified producer evidence |
| --- | --- |
| Prior /86 comparator | The changed profile raises maintenance per account from 10 to 40 and pooled maintenance from 20 to 80. The two policies keep identical cash, inventory and version rows, with zero new fills. |
| Four original checkpoint packets | Source, direct wheel and offline sdist wheel each restore the two valid packets with zero new fills. Each refuses the two changed-policy packets before restore. The roles match the original packet and predecessor digests. |
| Direct native risk report | Isolated and pooled-cross each retain two physical fills and terminal cash `[423, 0, 201, 0]`. The report rolls the elapsed horizons to `[35, 45]` and retains the seven-unit future liability. |

The first RI runner stopped on Python 3.10 before reading producer
artifacts. The next stopped because Q121 had since published a revised
source freeze. The Python 3.12 rerun used the separately retained revised
artifacts and the matching role receipts. The two earlier Q121 smoke
failures and the first focused source failure retain distinct receipts.

A separate typed fixture exercises the actual opening validator from
verified wheel members. Both versions preserve mark, FX and derived
authority errors and accept elapsed horizons normalized to `[7, 10]`.
The /86 control admits changed margin. The revised /87 wheel refuses
nine policy, horizon, obligation, price-mask, collateral and missing
authority changes. Direct ZIP import stopped at Numba's cache locator.
Isolated extraction used the same verified members, made no installs
or financial calls, and cleanup reverified 22 pins and reclaimed
20,725,760 observed free bytes.

The actual native extensions expose identical Q121 boundary and financial
stream descriptors. Their ELF hashes differ. The installed /87 comparison
must bind the exact native ELF to the producer receipt. Capability presence
alone leaves the /86 native eligible at that metadata boundary. The Python
policy guard and native report behavior retain separate evidence. The
descriptor check started zero accounts and its cleanup verified nine pins,
with 55,627,776 observed bytes reclaimed and zero scratch.

The readback reverified 48 pins with zero scratch and zero installations,
new financial runs, optimizer runs or independent looks. The Q121
terminal was absent at close. Q121 owns the continuity rules and the
native report. RI-12 owns the affected installed verification after
terminal admission. The /86 RI package qualification remains current.
[Qualified /86 candidate](ri-full-closure-p12-installed-86.md)
