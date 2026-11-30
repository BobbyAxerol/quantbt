# RI Phase 9 — Detached catalog read allocation

The dossier catalog copies only dictionaries and lists when returning
a detached JSON value. The decoder supplies built-in JSON trees, so
readers still get independent mutable containers, immutable scalar
values and deterministic dictionary order.

Twelve fresh processes used identical generated inputs, a fixed cutoff
and a 128-row matrix. The sparse profile has two 2 MiB sources. The
nested profile has two 4 MiB sources with 48,000 records per source.

| Measurement | Previous | Candidate |
| --- | ---: | ---: |
| Median traced peak for one nested detached read | 33,408,208 B | 22,273,848 B |
| Maximum process RSS across nested runs | 297,590,784 B | 274,366,464 B |
| Median traced peak for one sparse detached read | 2,200 B | 592 B |

Each profile reproduced the detached JSON and matrix hashes in all
six processes. Matrix sizes remain 41,810 and 44,004 bytes. The nested
profile's median live traced allocation was about 22.27 MB in both
versions. The change removes temporary allocation while returning
the same object tree. Nine source tests passed, including nested
mutation isolation, last duplicate value and source-access refusals.
The synthetic probes also retained the current array pointer aliases.

The host review covered 172 process entries. Cleanup rehashed 22
files, including source, test logs, the producer terminal and native
binary. It recovered 12,689,408 observed bytes and left zero scratch.

**Phase status.** The Phase 9 steps 41 and 45 detached-read slice
is source-qualified. The shared dossier and RI owners own the
change. The Q121 imported-funding follow-up is on a separate
provider contract. Both independently installed core wheel roles
passed the nine catalog tests on the /101 composed candidate.
Wider parse and output caps, duplicate-key and pointer policy,
and matched WFO/reactive/native workloads remain open with their
recorded owners.

[Machine receipt](ri-full-closure-p09-catalog-detached-copy-100.json) ·
[Installed catalog receipt](ri-full-closure-p12-wheels-catalog-101.json) ·
[Phase 9](../../../upgrade/implement.md#ri-full-closure-p09) ·
[Earlier catalog limit measurement](ri-full-closure-p09-installed-catalog-79.md)
