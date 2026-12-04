# Recorded same-quantity correction while a native spot order is working

28 November 2026 UTC. [Admission](WORKING_RECORDED_CORRECTION_ADMISSION.md),
[machine result](working_recorded_correction_result.json) and
[general requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

The previous recorded-orders route stopped an authoritative same-quantity
fill correction while the original order still had two working lots.
The original state recorded one fill, available 697 and reserve 202.
The new path uses the existing native journal and order owner. It tests
the private correction preview before committing and requires exactly the
same live spot reservation. It retains the order's native identity, its
working quantity and all source report clocks.

| Original or resulting state | Verified values |
|---|---|
| First actual buy | One lot at 100, paid fee 1, available 697 and reserve 202. |
| Same-quantity correction | Revised price 97 and fee 2. Available cash 699 and reserve 202. Original audit still shows the single fill at 100. |
| Callback receipt | At 11 the original report presents cash 697. At 14 the correction presents cash 699. Both retain reserve 202 and one owned lot. |
| Subsequent fill and cancel | Entry at 98 and fee 1 leave 701 available and reserve 101. Effective cancel at 23 releases exactly 101. |
| Complete action | Exit two at 105, fee 2, cash 1,010. Gross +15, total fees 5, net +10. Three original fills and one correction. |
| Rejected working quantity change | One original fill, zero corrections, and unchanged 697 available and 202 reserved. |

The original native provider refuses the explicit additive capability
before construction. Current endpoint controls keep the physical
correction time, received report and executed-fill population separate.
The fresh recorded stream restores an exact 1 MiB caller. It inherits one
fill and records exactly two new physical fills. Both original and revised
price/cost audit records remain in their native journals.

The first terminal comparator lacked the authorized instrument price
bounds. Its incomplete book, two fills and already committed correction
stay retained. The revised comparator has an explicit bounded instrument
and closes. The first new restore harness read a convenience wrapper
attribute on the direct decision type and stopped before capture of its
checkpoint or native work. Its source evidence remains incomplete.
The restored successor uses the direct decision getters.

Source, wheel and wheel rebuilt from the sdist each pass 3,313 strict Python
tests. The current native engine passes 1,035 tests, with 12 ignored. Independent
cold readers use the original order adapter and the stored native books. They
agree on 16 books, 28 original physical fills, three inherited fill observations
and three fresh restores. The cold reader performs zero financial replays. The
first cold projection omitted the order route metadata. A retry encountered the
runner lock before reading any ledger. Both attempts remain recorded.

This scope covers ordinary spot recorded corrections with unchanged lots
and exact live reservation continuity. Working quantity changes, position
margin, shared-owner settlement, general async and durable outcome remain
OPEN. Nautilus stays opt-in owned stop. Legacy reproduction, missing old
Rust boundaries and declared OHLC/OLHC paths retain their scopes.
CI, release, push and default promotion await approval.

## Terminal custody and scratch cleanup

The terminal host check removed only this run's inactive scratch.
The removed inventory contained 449,457,268 logical bytes in
3,938 files. Filesystem-wide available space
changed by 400,527,360 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 499,037 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `working-recorded-correction-46/exit-custody.json` links the receipt.
