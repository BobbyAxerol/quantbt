# RI Phase 9 — Opportunity output section budget

The opportunity reader serializes top-level sections in canonical
key order and applies the existing UTF-8 byte cap after each section.
A first view that has already exceeded the cap stops processing before
the reader builds the second view. For an admitted report, the existing
immutable Record validation still verifies the complete canonical bytes.

The regression retains 32 origins and non-ASCII account and regime text.
The source is 8,699 bytes and its first view is 30,760 bytes. A 30,000-byte
cap now refuses after one view. The 62,216-byte report at its exact cap
has the same canonical bytes and SHA-256 as the earlier reader.
The independent one-byte-low Record validation regression still passes.
Related source suites pass all 64 cases.

| Matched 1,500-origin source | Earlier reader | Current reader |
| --- | ---: | ---: |
| Views constructed on 1 MiB refusal | 2 | 1 |
| Refusal high-water RSS | 187,676 KiB | 179,336 KiB |
| Refusal wall time | 0.129 s | 0.071 s |
| Admitted high-water RSS | 189,308 KiB | 191,916 KiB |
| Admitted wall time | 0.252 s | 0.248 s |

Each cell is one fresh process observation. Both admitted output
identities match over 2,804,030 bytes. An individual view still requires
its own materialization, and admitted peak RSS was 2,608 KiB higher in
this run. The broader parsed-memory and installed workload gates stay
open. The source tests exercise retained and synthetic evidence only.
Cleanup rechecks 15 protected hashes and leaves zero scratch.
[Machine receipt](ri-full-closure-p09-opportunity-section-budget.json)
