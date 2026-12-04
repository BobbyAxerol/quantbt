# RI Phase 9 — Catalog memory by parsed shape on Q121 /120

Measured eight fresh children on candidate `ab2e8909e1ac210258141df5d5c02f3d2ee6199f`.
The synchronized source came from the verified candidate pack. The
installed consumer came from the exact direct wheel, byte-identical
to the sdist-derived wheel. Every imported QuantBT module matched
the candidate source map. The probes used the public catalog API
and synthetic JSON.

The table reports running process RSS high-water marks in MiB,
including the interpreter and imported dependencies. The report
column includes canonical output validation.

| Shape | Raw input | Source report | Installed parse | Installed detached read | Installed report |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long string | 1 MiB | 179.9 | 177.4 | 177.4 | 179.6 |
| Dense object list | 1 MiB | 252.7 | 200.1 | 224.3 | 251.5 |
| Long string | 4 MiB | 193.0 | 184.5 | 184.5 | 191.7 |
| Dense object list | 4 MiB | 480.3 | 283.5 | 374.4 | 482.9 |

The installed 4 MiB object roster has 524,286 objects and reaches
482.9 MiB during report validation. The equally sized string reaches
191.7 MiB. Rehashing either 4 MiB input adds no process high-water
mark after parsing. This comparison isolates the effect of shape on
the two named inputs. It records one observation per role and case.

Source and wheel produce identical normalized bytes and hashes for
each case. A detached result can be modified without changing the
catalog. All eight children refuse a source byte cap and an aggregate
byte cap exceeded by one byte before opening any source. There were
zero native imports, financial calls or independent reads.

The 48 MiB tmpfs lane reclaims 34,287,616
bytes and exits with zero scratch. Twelve protected inputs and all
eight child-log digests are reverified. RI and the shared
dossier/catalog owner still need an explicit parsed-memory and
retained-output envelope for wider routes and the default 64 MiB
catalog input policy. The existing duplicate-key and array-pointer
compatibility decisions stay with their owners.
[Machine receipt](ri-full-closure-p09-catalog-parsed-memory-120.json) ·
[Exact installed qualification](ri-full-closure-p12-installed-imported-cash-receipts-120.md)
