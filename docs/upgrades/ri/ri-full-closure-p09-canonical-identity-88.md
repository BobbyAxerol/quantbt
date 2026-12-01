# RI Phase 9 — Canonical record identity on the /88 source baseline

Plain `Record` instances with built-in strings now hash the payload
verified during construction. Record subclasses and specialized
strings use the existing decoded-data digest. Canonical-input validation
and copy and pickle round trips retain their behavior.
[Source](../../../src/quantbt/mode5/dossier/records.py) ·
[Machine receipt](ri-full-closure-p09-canonical-identity-88.json)

Both retained synthetic workloads reproduce their original report
bytes and SHA-256 through the public cross-fit entry point.

| Report | Payload bytes | Identity median before | Identity median now | Peak traced identity allocation before | Peak now |
| --- | ---: | ---: | ---: | ---: | ---: |
| Short | 27,185 | 0.962 ms | 0.079 ms | 156,012 bytes | 27,250 bytes |
| Many-block | 434,376 | 14.608 ms | 1.234 ms | 3,263,325 bytes | 434,441 bytes |

The timing covers identity calls on reports already in memory.
Alternating samples measure both implementations in the same process.
The comparison preserves the canonical payload and includes five
identity compatibility controls and four invalid-payload controls.
The current source passed the exact 209-case RI roster. Cleanup
reverified 19 files and observed 11,194,368 additional free bytes.
No scratch remains. The run used zero financial executions, optimizer
calls and independent looks.
[Existing cross-fit fixtures](ri-full-closure-p09-crossfit-refit-allocation-85.md) ·
[Qualified /88 installed baseline](ri-full-closure-p12-installed-88.md)

Steps 41 and 45 qualify this source optimization within its named
profiles. RI-12 will carry the exact source change into the next
eligible installed candidate. Wider output bounds and runtime
qualification retain their own gates. Q121 owns the in-flight /89
recorded-order and restore contracts.
[Installed identity qualification](ri-full-closure-p12-canonical-identity-package-88.md) ·
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p09)
