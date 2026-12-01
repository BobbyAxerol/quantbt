# RI-12 — Full core regression roster on the Q121 /94 catalog candidate

Candidate `02a6093` passed the same 209 named cases on synchronized
source, the direct wheel and the wheel rebuilt from sdist. Each run
matched the preceding /94 roster with zero failures or skips. The
disposable Git pack reproduced the exact candidate, tree and parent
identities. All 88 pinned test inputs matched the candidate, and all
434 imported core modules matched byte for byte across the three
consumers. Each isolated wheel installation matched 821 package
members. The prior 90-case catalog and allocation receipts retain
their own scope.
[Machine receipt](ri-full-closure-p12-catalog-core-roster-94.json) ·
[Catalog receipt](ri-full-closure-p12-catalog-buffer-package-94.md)

| Consumer | Passed | Wall seconds | Peak RSS |
| --- | ---: | ---: | ---: |
| Source | 209 | 72.12 | 265,700 KiB |
| Direct wheel | 209 | 69.36 | 265,164 KiB |
| sdist-rebuilt wheel | 209 | 70.23 | 264,644 KiB |

The first admission check stopped before staging. It compared historical
XML paths using the wrong path base. The next check verified each XML
against its role receipt. After the direct wheel, the available disk no
longer met the common 24 MiB forecast. The byte-identical sdist wheel
used a 23 MiB forecast derived from the previous installation and test
scratch. The 5 GiB reserve remained in force. Host-checked serial
cleanup left zero scratch, reverified 48 protected entries on the final
retirement, and observed 68,227,072 bytes freed across the three separate
cleanup intervals. Both installed consumers require fresh installation
before future runs.

Steps 56–58 gain an exact core regression receipt. The matrix validates
216 requirements, 94 receipts and 441 literal assertions. All three
runs used local regression fixtures and loaded zero native modules. The
native producer proof remains on candidate `45741bd`. The in-flight
Q121 /95 native liquidity and restore changes require their owner
terminal before RI reruns on that base. Broader public workloads,
external originals, independent review and the 29 final signoffs
remain open. No new research, optimizer, holdout, CI, merge or release
authorization was used.
[Full native /94 qualification](ri-full-closure-p12-installed-94.md) ·
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p12-catalog-core-roster-94)
