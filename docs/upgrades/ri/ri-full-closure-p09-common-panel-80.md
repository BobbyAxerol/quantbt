# RI Phase 9 installed common candidate panel on Q121 /80

Three fresh processes used the exact qualified core wheel to call
`AlphaDiagnostics.qualify_regime_panel` with 256 frozen synthetic
candidates and a 64-interval continuous-account partition. The
read-only route retained all 257 trial attempts and 1,536 panel cells,
including one failed trial, one duplicate prune, one partially
observed unknown cell and a declared empty state. A separate
rank oracle checked all 1,020 comparable cells.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p09) ·
[Machine receipt](ri-full-closure-p09-common-panel-80.json)

| Measurement | Result |
| --- | ---: |
| Exact sealed input bytes | 1,360,973 |
| Retained path samples | 16,319 |
| Exact panel report bytes | 932,167 |
| Median catalog preparation | 37.2 ms |
| Median first public call | 320.6 ms |
| Median reused-catalog call with reversed observation order | 373.6 ms |
| Maximum process peak RSS | 194.9 MiB |

The report bytes and digest matched across all six public call
variants, including reversed observations over the same catalog.
The timings describe this host and input order. The byte guard
gave an explicit error when its cap was one byte below the complete
report. The reduced sample-and-cell budget also refused explicitly.
An immature cutoff refused before a catalog read. The retained
exact report can be checked against the machine receipt after cleanup.

This qualifies the named common-panel slice of Phase 9. RI-06 and
RI-12 still own wider current producer profiles and report resource
limits. WFO and Q121 still own the matched live Mode 1/4/5 and
reactive/native workload gates. The measurement ran zero financial
arms, optimizer calls or independent outcome reads.

Cleanup verified 21 protected paths and observed 12,496,896 additional
free bytes. Only the lane wheel installation, generated input copies
and cache were retired. Scratch is zero.
