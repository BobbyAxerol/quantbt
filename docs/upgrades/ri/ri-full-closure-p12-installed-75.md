# RI-12 installed successor on Q121 /75

Local candidate `6a6c0a6` combines RI `2c280d8` and terminal Q121 /75
`a94fd36`. The unified plan is the only shared tracked path and its
hunks are disjoint. Q121 owns spot correction, actual base, fees,
reservation and recorded-checkpoint authority. RI/APF owns the
evidence and capture consumers. The only changed core members from
/74 are the financial stream adapter and the financial replay boundary.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p12) ·
[Machine receipt](ri-full-closure-p12-installed-75.json)

The /75 terminal proof, 25 original seals and four owner window controls
were reverified. The window results match across owner source, direct
wheel and sdist-rebuilt wheel. The cold evidence preserves six candidate
static books, three valid restores and three refusals with their original
clocks. Its authority covers the named funded spot correction path.
General spot borrowing, cross-product debt and matched RI policy effects
retain their own evidence requirements.

| Consumer | Result |
| --- | --- |
| Synchronized source | 204 passed |
| Offline direct wheel and exact /75 native | 204 passed |
| Offline sdist-rebuilt wheel and exact /75 native | 204 passed |

The two wheels are byte-identical with 819 verified core members.
Both installs loaded the exact /75 native 0.4.4 ELF and verified
checkpoint, recorded and revised reduce-only capabilities, including
the spot-specific capabilities. Both admitted the typed recorded-spot
request with the complete descriptor. Removing only
`order_revised_spot_reduce_integrity_v1` from the same descriptor
produced `MISSING_NATIVE_CAPABILITY` before financial execution.

The same 204 case identities run in every consumer. Legacy dossier,
response and disabled WFO settings remain matched to the exact offline
rollback. Quick retains the same 7,170 bytes, one normalization and
eleven warm cache hits. This verification records zero new financial
runs, optimizer runs or independent looks.

Cleanup reverified 156 protected paths and left zero scratch. Observed
free space increased by 50,737,152 bytes at the final cleanup.

The /75 local package gate is qualified. Original RI evidence, live
workload parity, independent pilot review and RI-F remain open.
Custody retains 15,988 missing paths and three changed paths. The
final owner freeze, CI, merge and release remain separately gated.
The /74 artifacts and receipts are preserved. [Prior /74 proof](ri-full-closure-p12-installed-74.md) ·
[Proposed owner closure sequence](../../../upgrade/implement.md#ri-owner-closure-22)
