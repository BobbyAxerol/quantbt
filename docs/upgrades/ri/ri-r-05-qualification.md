# RI-R Phase 5 — Local qualification and handoff

**All five phases and 15 approved steps are complete.** The local Research
candidate binds production source to `649c06d` on RI's pinned Q121 base
`353fa51`. Python and CLI export the same retained mechanism, parameter
panel and Forward development-label records. Each keeps its own cohort,
source references, permissions and cutoff.

[Approved package](../../../upgrade/implement.md#ri-research-five-phases) ·
[Public Python and CLI workflow](../../diagnostics/RI_RESEARCH_DOSSIER.md) ·
[Machine results, artifact paths and cleanup](ri-r-05-qualification.json)

## Verified exits

| Phase | Final gate and scope |
| --- | --- |
| RI-05 · `60e75e8` | 104 cases. Exact account and scope binding, opportunity and fill counts, realized duration, signed fee and carry, retained sparse archive and loss preservation. |
| RI-06 · `c2cebd8` | 153 cases. One frozen continuous candidate bank, explicit support, ties, rank reversal, zero, terminal loss, missing fields and current access. |
| RI-07/08 · `4e41f3c` | 107 cases. Original Mode 4 decision/revision readback, paired label arithmetic, grouped overlap, purge/embargo, future mutation and cold/warm refusal. |
| RI-11 · `649c06d` | 47 cases. Sealed three-section dossier, Python/directory/frames and CLI byte parity, unsupported fields, tamper and commit-last failed-write controls. |
| RI-12 · this closeout | 781 applicable targeted source cases. Separate source and two installed consumers verify the independent calculation oracles, exact Research export and the retained default Quick/APF bytes. |

The first final-source run passed 781 cases and failed one inherited source
fingerprint assertion tied to historical Q121 `952c0dd`. The exact three
endpoint, result and type files match both `649c06d` and `353fa51` byte
for byte, with the same 1, 4 and 1 report accessors respectively. The
applicable rerun passed 781 with the one historical fingerprint case
deselected. Both logs and the replacement hash and AST control are retained.

The first consumer probe rejected the ambient SciPy import. The import trace
shows Numba's existing optional installed-dependency check imports SciPy
when present. A minimal-consumer probe simulated SciPy, native, optimizer,
ML and plotting packages absent and passed on all three exact targets.
The failed probe, import trace and corrected probes are retained.

## Exact artifacts and matched workload

Linux CPython 3.12.13. The direct wheel and the wheel rebuilt offline from
the sdist are byte-identical and were installed into separate isolated
targets. Both wheel RECORDs verify. The 767 QuantBT package members in
all three artifacts match the committed source. The installed targets
verify the same Python and CLI bytes already retained at RI-11, including
the dossier, Markdown, manifest and marker.

| Artifact | SHA-256 |
| --- | --- |
| Direct and sdist-rebuilt core wheel | `eb8756557e9f1f2aea8f5600c0ef7053318bc17ae57bb103078f8af0a8c677b4` |
| Core sdist | `e14236ea82169d8b1acd5e4d7814cc035afce5ad44e98ea6f53ddf2afcc7271e` |
| Research dossier | `0dbda9a50077aecf1185d6b70c149b4c390cc2117ffe6ae0cda82e597084c511` |

The benchmark uses the same sealed three-section dossier and identical
43,415-byte CLI stdout on every target and repetition. Three fresh
processes per target measure import plus first request. Each process
also verifies five repeated renders in the same process. Peak RSS is
the process high-water mark. Measurements are local to this workload.

| Target | Cold median | Warm median | Peak RSS |
| --- | ---: | ---: | ---: |
| Source | 1,861.43 ms | 11.11 ms | 164,388 KiB |
| Direct wheel | 2,618.44 ms | 10.86 ms | 175,052 KiB |
| Sdist-rebuilt wheel | 2,590.05 ms | 10.70 ms | 174,640 KiB |

## Debt, integration and rollback

| Owner | Open evidence and impact |
| --- | --- |
| RI-05 and Q121 | Exact native opportunity, fill, realized exposure and recognition evidence. The result covers one synthetic economic profile. |
| RI-06 and capture owner | Production per-state retained paths, Q121-to-diagnostics candidate ID mapping and additional channels. The ranks describe the frozen synthetic bank. |
| RI-07/08, observer and independent review | Actual observer receipts, activation, policy outcomes and independent confirmation. Forward measures matched development-label differences. |
| RI-11 and RI-12 | Broader outputs, real-alpha pilots and applicability beyond the tested core target. The installed candidate is qualified for the scoped local Research workflow. |

Q121 advanced to `12daf01` and the detached capture owner remains at
`f2636b3`. The /36 report records scoped native margin and local scratch
custody complete, with inherited custody still open. Review found no
primary source edits to diagnostics or metrics since `353fa51`. The
parallel work shares physical evidence, capture lineage and the unified
plan. The plan hunks remain separate. Adopt an accepted synchronized
Q121 candidate first and rerun the affected RI source and installed gates
against it.

To roll back the workflow, omit the Research dossier call or CLI option
and use the existing Quick/APF routes. For source rollback, revert the
feature commits in reverse order on the RI branch with their respective
tests. Keep original evidence, inherited receipts and both artifact
generations. Push, merge, release and wider acceptance need their own
authorization. Scratch and protected-path hash results are recorded in
the machine receipt.
