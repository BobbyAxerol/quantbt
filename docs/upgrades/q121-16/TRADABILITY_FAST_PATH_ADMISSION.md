# Zero-Stale Tradability - Source And Helper Qualification

15 November2026UTC. Under[16.7](../../../upgrade/implement.md#q121-16-7),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and the completion auto-approval. First hotspot read10:13:33UTC;
hardstop10:43:33UTC. The[six-account profile](MODE1_SCORER_PROFILE_REPORT.md)
measures inherited Python row-loop cost; it does not prove historical regression.

Change only`build_tradable_matrix`for max_stale=0 and the ordinary aligned2D
shape: conjunct the existing valuation-valid mask with finite positive raw
observations in NumPy. Preserve normalization/dedup/reindex, all zero/NaN/Inf
rules, fresh contiguous output, and the existing loop for nonzero staleness or
nonordinary shapes. No account, funding, fill, margin, sizing or metric changes.

Before runtime seal the exact prepatch function from commit6cb7767 and verify
its AST equals the published B0function. Pure independent-oracle checks cover
zero/nonzero/negative/bool staleness, empty/single/multiple symbols, gaps,
duplicates, reordered clocks, timezones/units, nonfinite/nonpositive prices,
bare Series/arrays/dict inputs, shape errors and input ownership. Account
profiles are reused, not rerun. Additional helper diagnosis:365/4096rows x
valid/gapped/four-symbol inputs,3warmups and20alternating old/new pairs each,
complete inputs/output masks retained losslessly and exact parity required.
These helper samples cannot replace a matched whole-public WFO benchmark.

Lane`.maturin/q121-16-7/attempt-001/tradability-source-01`.
Pure -> diagnostic -> architecture -> host cleanup; first failure retained,
no automatic retry. Source/cold<=300s combined/120s per command,1worker/thread,
RSS<=512MiB, retained<=16MiB,scratch<=32MiB, RAMavailable>=512MiB,
disk>=5GiB+remaining48MiB,>=10000inodes. Delete only registered inactive
pytest scratch after host ownership/hash checks; preserve source, previous
accounts/profiles/artifacts/allFAILs/logs/env/cache. No native/account/optimizer/
build/network/CI/release. Report current-source invalidation explicitly;16.7
legacy/full Carry/matched latency/soak and16.8remain mandatory.
