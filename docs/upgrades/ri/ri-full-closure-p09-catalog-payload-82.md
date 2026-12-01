# RI Phase 9 — Catalog compatibility on retained payloads

On Q121 /82 candidate `25cae83`, the independent strict reader and
the existing catalog JSON helpers produced identical canonical values
for all 91 admitted JSON paths. The auditor executes the exact four
helpers from the qualified /82 wheel and checks those source modules
against RI Git. There are 82 distinct payload digests.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p09) ·
[Machine receipt](ri-full-closure-p09-catalog-payload-82.json)

| Exact corpus | Paths passing |
| --- | ---: |
| Retained Research wheel fixtures | 61 |
| Retained APF wheel fixtures | 20 |
| Phase 2 named development originals | 4 |
| Phase 6 named native checkpoint observations | 6 |

All 20 distinct retained refs in this corpus resolve to the exact
payload bytes. They use the root pointer. The earlier /80 audit
checked 74 metadata files and recorded 24 root refs without opening
their targets. [Earlier metadata audit](ri-full-closure-p09-catalog-compatibility-80.md)

The 44 derived canonical array paths produce identical results from
both readers. Another 44 derived paths use array aliases such as
`-1` or `01`. The current reader resolves them, and the strict
reader refuses them. Literal numeric dictionary keys and escaped
segments still resolve in both readers. The duplicate-key control
also confirms the current reader keeps the last value. These
derived controls exercise parsing and pointer semantics over admitted
payloads. The retained references provide exact root-resolution
evidence.

The audit reverified 103 input pins, read 5,056,170 bytes and left zero
scratch. No policy, grant, original archive or report bytes were
changed. The catalog and dossier owners still own the production
policy decision, including reads outside this corpus and any
compatibility transition. Steps 41, 45 and 58 have local comparison
evidence. No new financial or optimizer run or independent look
was opened.
