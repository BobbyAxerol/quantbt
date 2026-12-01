# RI-11 Quick dossier charts

The public Quick dossier now plots retained state net PnL and mean
simple return per period through the existing headless domain renderer.
The in-memory result and a committed export supply the same values.
The cold reader verifies the commit marker, member sizes and hashes,
and dossier and analysis identities. The plot preserves original units,
opening availability, negative values, unavailable states and
eligible/total support. Plotted data are tied to the qualified table
references in the dossier.
[Unified plan](../../../upgrade/implement.md#ri-quick-headless-phase) ·
[Usage](../../diagnostics/RI_QUICK_DOSSIER.md#headless-charts)

The source, direct core wheel and sdist-rebuilt wheel each passed 87
tests, including the APF size controls on Q121 /48 `170a598`.
Reading the prior sealed example and its CLI export produced two
identical chart tables across all three targets and retained one PNG
page per target. It performed zero normalizations, optimizer calls
or account work. The retained values include −22 USD and +18.80 USD
for the two states. The planned controls also cover terminal
missingness, publication refusal, protected sources and pagination.
The first build invocation omitted its mode argument. Its failure
log is retained, and the bounded successor built the exact candidate.

Cleanup removed 122,314,752 allocated scratch bytes and verified
84 protected paths, including the exact artifacts, plots and
original dossiers. Observed free space rose by 122,306,560 bytes.
The peak test RSS was 298,288 KiB.

RI owns the Quick projection and export reader. Q121 owns the shared
renderer, native clocks, execution and custody. Broader Research/APF
plots, full multi-axis coverage, real-alpha pilots and final release
acceptance stay open. The plotting scope is limited to 32 states
per panel, with up to 128 characters per label. Use the dossier for
full tables or omit the opt-in plot call to use existing reports alone.
[Machine receipt](ri-quick-headless.json)
