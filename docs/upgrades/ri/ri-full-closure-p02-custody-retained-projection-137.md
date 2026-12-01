# RI Phase 2 — Q121 /137 retained custody projection

Steps 9–10 reconstruct the 543,853-path /136 projection, including
tooling bridge `48eab26`. The /137 `fb8e8ba` owned overlay adds 62 paths,
changes ten and removes zero. It verifies the 71-entry producer seal,
all 13 committed Git paths and the owned plan preimages. The result
has 543,915 paths and SHA-256
`74137235ce7b245f9e8195efdb5ee0381c9062eac8dce735d00dd74bee8e76cb`.

Both scans preserve the expected digests for 15,988 missing and three
changed historical paths. Repository metadata supplies zero exact aliases.
The first receipt carried the /135 count of 281 readers instead of the
/136 count of 285. The corrected scan reads the locked predecessor receipt
and repeats the same index, overlay and gap checks.

The retained verifier rehashes 83 inputs at peak RSS 269,716 KiB, ends
with zero scratch and records zero original payload reads and zero
RI-F looks. Q121 owns the producer-wide index beyond /124. Original
custodians own recovery or a signed disposition for all 15,991 gaps.
RI owns the exact /137 installed rerun. The recorded parallel preview
keeps the Q121 and RI plan hunks disjoint and retains OMA's separate tuple.
[Machine receipt](ri-full-closure-p02-custody-retained-projection-137.json) ·
[Q121 handoff](ri-full-closure-p01-handoff-modeled-placement-137.md) ·
[Prior projection and tooling bridge](ri-full-closure-p02-custody-retained-projection-136.md)
