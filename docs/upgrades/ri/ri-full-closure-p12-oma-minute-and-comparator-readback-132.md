# RI Phase 7/12 — OMA minute and comparator-side readback

Steps 34 and 56–57 verify retained OMA source and both installed roles
on `e1842fa3db298be0bd66700a4f2263d7ae8a71b7`. OMA keeps the approved Q121 /122 and RI input pins.
RI rechecks 137 file digests, including sixteen qualified manifest
and row files, five cleanup inventories and two initial nonpassing
harness logs. The readback uses zero scratch and zero fresh financial runs.

| Archived minute case | Finite modeled fills | Fixed-fact economic NAV |
| --- | --- | --- |
| Baseline | 10 lots in minute one, then 5 | 1,000 · unavailable · 990 · 990 |
| Zero trade volume | 5 lots in minute two | 1,000 · unavailable · 990 · 990 |
| Revised late mark | 10 lots, then 5 | 1,000 · unavailable · 980 · 980 |
| On-time mark | 10 lots, then 5 | 1,000 · 990 · 990 · 990 |

All three roles reproduce eight inherited controls and all four fixture
variants. The client-visible baseline and zero-volume prefixes match
through the last clock before receipt. Each fill reaches the client 20 ns
after its economic event. Trade, mark, index, FX and unqualified debt
keep their separate roles. The retained parent close stays at 110 and its
volume is 150 versus 50 in the zero-volume variant. The harness forwards
only the two execution rows into the finite callback route. This scope
supports the prepared-minute and finite-consumer controls. INT-09's
end-to-end parent-signal, order, portfolio, arbitrage and option tuples
remain open.

Late marks preserve an unavailable first-minute value and drawdown. An
on-time mark yields 1% drawdown. The dense native grid and terminal rows
at the same final clock are distinct. Live change of the grid refuses
before the generation or prefix moves. Stable-grid append verifies the
two-generation request chain and matches its static control. The fixed-fact
reader returns `VALUATION_EXECUTION_BINDING_REQUIRED` for both native
V2 stream views.

The comparator tape independently reconciles two IOC fills with zero
gross PnL, two fees of 0.018 USDT and a terminal flat position, zero holds
and NAV 999.964 USDT. All three QuantBT roles match their full retained
order and wallet traces. The historical Nautilus receipt has 1,591 indexed
pins, including seven comparator identities. The exact comparator wheel,
upstream identity, reuse approval and independent reviewer remain with
their owners. No Nautilus or independent workload was executed.

Q121 and Endpoint own legal observation-grid evolution and timing.
OMA owns minute preparation and profile evidence. Metrics and RI own typed
readback of the sealed V2 observation lineage and claims. The next eligible
route must keep parent signal and sampler cutoffs explicit, preserve
availability and output phases across restore and reconcile exact installed
supported-profile outcomes and unsupported capability refusals. Group 7,
INT-09 and final review remain open.
[Machine receipt](ri-full-closure-p12-oma-minute-and-comparator-readback-132.json) ·
[Phase 7 acceptance](../../../upgrade/implement.md#ri-full-closure-p07)
