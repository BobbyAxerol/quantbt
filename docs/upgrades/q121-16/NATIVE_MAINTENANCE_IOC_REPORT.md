# Native modeled maintenance reduction through the actual IOC lifecycle

28 November 2026 UTC. [Admission](NATIVE_MAINTENANCE_IOC_ADMISSION.md),
[machine result](native_maintenance_ioc_result.json) and
[general requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

The existing native `event_driven` orders route accepts an explicit
`order_maintenance_ioc_v1` check. In native decision phase the check reads
committed gross risk. It binds the named physical position and authorizes
one bounded reduce-only limit IOC when maintenance is breached. The
ordinary arrival rechecks the mandate before admitting the order. Actual
liquidity, effective order rules, native settlement cash and venue-side
matcher decide the result. Each risk group supports one authored check
at a timestamp. An isolated strategy uses its own gross deficit. A cross
strategy uses its declared gross pool while settling in its own ledger.

| Witness | Actual result |
|---|---|
| Cross gross after the mark becomes 60 | Pool deficit 7 triggers one authorized 60 fill. A realizes −40, pays fee 1, keeps three lots and cash 183. B keeps its short and cash 39. Pool deficit is zero. |
| Missing immediate liquidity | The IOC is canceled, reserve 41 releases, and later liquidity adds zero closing fills. Positions remain +4 and −1 and deficit stays 7. |
| Healthy pool | Maintenance 250 and eligible collateral 263. The check produces zero orders. |
| Delayed mark | The check at 7 uses information available at 7 and emits zero orders. A later check at 9 has the committed mark and executes at 60. |
| Working close on the same position | The new check leaves the existing 21 reserve and order intact. The non-crossing price yields zero closing fills. |
| Isolated partials | A two-lot IOC takes one lot at 60 and cancels the remainder. A later authorized IOC takes one more. The two closes realize −80, pay two fees and bring A's isolated deficit to zero. B's inventory remains separate. |
| Stale FX in one member | The cross pool can still value maintenance at 150. Eligible collateral and deficit are unavailable, with zero submitted maintenance orders. On the isolated counterpart, A completes one close at 60 and keeps its own deficit result. |

## Local verification

Nine public cases per target passed on source, installed wheel and wheel
rebuilt from sdist. Twelve additional process stages cover six restores.
The exact prefix contains two inherited entries and the committed mark.
The fresh process restores the 1 MiB caller, appends a newly authorized
check and uses only the newly eligible suffix matches. Isolated has two
new suffix fills and cross has one. The open positions remain outside the
closed-action count. The cold reader joins all 39 books, 90 original fills
and 12 inherited fill observations to the actual matcher and native ledgers.

All three targets pass 3,192 strict pure tests. The Rust engine passes 1,035
tests with 12 marked ignored. The exact older native21 artifact refuses the
required capability in the component and envelope routes before owner
construction. The machine result links the exact successor core/native
artifacts and the two local builds.

The first public attempts exposed the native source-order merge guard. Each
stopped before account construction. The successor admits the exact check
variant and binds both native setup actions. It continues to refuse generated
order actions in external input. The first cross stale-FX oracle expected
maintenance to be unavailable along with collateral. The corrected reader
reused the original complete native book and independently computed 150
from the known mark, gross quantity and maintenance factor.

This qualifies a static, modeled, zero-submit-latency IOC on a physical
linear position. General asynchronous venue acknowledgment, cancellation
handoff, debt and cross-currency settlement, broader hedging and outcome/
restore stay OPEN. Old Rust evidence gaps remain recorded. Nautilus stays
opt-in owned stop and OHLC/OLHC are declared modeled paths.
CI, release, push and default promotion await separate approval.

## Terminal custody and scratch cleanup

The terminal host check removed only this run's inactive scratch.
Observed available space increased by 313,491,456 bytes. Exact current artifacts,
installed consumers, original books and offline tooling remain available.
The second full protected read matched 482,136 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `native-maintenance-ioc-40/exit-custody.json` links the receipt.

The inactive initial artifact extractions were removed. Their exact original archives remain available for reconstruction.
