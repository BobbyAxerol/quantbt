# RI Phase 2 — Q121 /136 retained custody projection

Steps 9–10 reconstruct the exact 543,657-path projection through
/135. Q121 `b6454b9` adds 196 paths and updates 31. The separate
`48eab26` tooling commit updates three and preserves the financial
source. Both overlays have zero removals. The result has 543,853
paths and SHA-256 `816075fabacadd80f88d3628aad99242af827eb32052f80da9da02ce80631a56`.

RI verified the 226-entry owner seal, Git preimages, the owned plan
hunk and the tooling overlay. None of the 15,988 missing or three
changed paths was affected. Both scans retain the expected historical
hashes. The repository index has no usable exact alias for those
gaps. Q121 owns producer-wide custody beyond /124. Original
custodians own the missing bytes and signed dispositions.

The verifier rehashed 215 paths with zero scratch, workstation
payload reads or independent looks.
[Machine receipt](ri-full-closure-p02-custody-retained-projection-136.json) ·
[Owner handoff](ri-full-closure-p01-handoff-modeled-working-orders-136.md)
