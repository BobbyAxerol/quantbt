# RI-R Phase 4 — Research dossier and public workflow

Status `SCOPED_COMPLETE`. The owner's advance approval covers steps 10–12.
[Admission and exit plan](../../../upgrade/implement.md#ri-research-phase-4) ·
[Public Python and CLI workflow](../../diagnostics/RI_RESEARCH_DOSSIER.md) ·
[Machine evidence and cleanup](ri-r-04-dossier.json)

The opt-in `QuantBTDiagnostics.research_dossier` takes the sealed
mechanism, parameter and Forward owner records. It keeps the source IDs,
available-as-of clocks and numeric support under each independently
declared cohort. JSON contains the owner records verbatim and the
Markdown reads their retained values. It exposes missing fields and
typed blockers alongside available results.

The CLI opens one caller-designated Research request with an externally
reviewed SHA-256. It verifies the manifest and every canonical JSON member
before assembly. The same atomic export owner writes the report members and
commits last. Input archives and existing output directories are protected.

**47 final source cases passed.** Python with in-memory and directory
sources and the public CLI produce byte-identical dossier, Markdown,
manifest and marker. Tests exercise checksum tampering, an unknown
request field, an unsupported component, sparse mechanism data, missing
panel prerequisites, an uncommitted partial write and export containment.
Quick and APF dossier regressions pass.

## Debt, gaps and next phase

The presenter preserves the earlier native, independent confirmation,
production path and capture gaps. Plots, other presets and validation
fields remain open outside this scoped workflow. Primary Q121
`2f9a985` and detached `f2636b3` retain native and capture ownership.
The Q121 plan hunks remain separate. RI-12 is next under advance approval
for exact core artifacts, isolated consumers and handoff.
