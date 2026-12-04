# RI Phase 9 — Catalog object-ordering allocations

The catalog now sorts the temporary list of JSON key-value pairs in
place before building its dictionary. The previous hook built an
intermediate dictionary and sorted its items. Stable key ordering
preserves sorted distinct keys and the existing last-value rule for
repeated keys. The public catalog retains its current pointer, cutoff,
hash, byte caps and detached read contracts.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p09) ·
[Machine receipt](ri-full-closure-p09-catalog-allocation-82.json)

The baseline source matches the exact Q121 /82 wheel. Twelve cold
processes cover both source versions and both input shapes with three
repetitions each. Each process reads two exact 2 MiB inputs. Peak growth
is the change in the process high-water mark from before parsing to the
parsed catalog.

| Shape | Peak growth before | Peak growth after | Median parse before | Median parse after |
| --- | ---: | ---: | ---: | ---: |
| 90,000 fields per wide object | 39.88 MiB | 32.49 MiB | 284 ms | 199 ms |
| 48,000 rows per dense array | 29.63 MiB | 29.65 MiB | 391 ms | 357 ms |

Both profiles retain 128 rows and reproduce their exact 42,246-byte
matrix. Full detached values match their canonical input digests.
An exact source, aggregate and immature-cutoff guard stops before
reading bytes on each run. The 90 source cases pass, including the
sorted duplicate-key regression. Whole-process median peak RSS
rises by 1.23 MiB on the dense profile. The measured gain applies
to wide-object parsing.

Cleanup inspected 177 process entries, reverified 49 paths and left
zero scratch. It observed 10,448,896 additional free bytes. No
financial run, optimizer or holdout access occurred.

The source change needs installed requalification on the next exact
RI/Q121 tuple. Wider parsed-memory and detached output limits remain
open. Production strict handling of keys and pointers remains an
owner decision. [Retained payload audit](ri-full-closure-p09-catalog-payload-82.md)
