# Zero-Stale Tradability Fast Path

15 November2026UTC. **PASS_SOURCE_ORACLE_AND_HELPER_PARITY**;
not a whole-WFO performance certificate.
[Admission](TRADABILITY_FAST_PATH_ADMISSION.md),
[complete evidence](tradability_fast_path_result.json),
[preceding original-account profiles](MODE1_SCORER_PROFILE_REPORT.md).

## Change And Correctness

Only the ordinary aligned2D NumPy path at`max_stale_bars=0`is vectorized.
Normalization, timezone conversion, first-duplicate retention and reindexing
are unchanged. A bar is executable exactly when its carried valuation and
raw observation are both finite and positive. At zero permitted stale bars,
the old stale counter is zero iff the current observation is valid, so this
conjunction is identical without a Python row loop or future information.
Array subclasses, irregular shapes and nonzero staleness retain the old loop.

**132current pure tests PASS**, including an independent last-valid-age oracle,
empty/single/multiple symbols, gaps, NaN/Inf/nonpositive raw AND valuation
prices, duplicate/reordered/timezone/us clocks, ndarray/Series/dict inputs,
negative/bool/huge staleness, invalid-input behavior, masked/strided/Fortran/
read-only market inputs and raw-input ownership. Before sealing, independent
review caught and fixed the interpreter absolute-pin bug and missing invalid
valuation witness. No source/test/runtime failure occurred in this lane.
An additional[cold floating-policy review](TRADABILITY_NUMERIC_REVIEW.md)
retains four signaling-NaN/strict-invalid observations with equal masks and
no exception/source change; these are not added to the132suite-node count.

The exact prepatch function from6cb7767 has the same AST as the published B0
wheel function. All six retained diagnostic masks match it exactly. Full
inputs/outputs were read back using the existing bounded lossless array codec.
No account, fee/funding/margin/metric, alpha, sampler, selector or RNG change;
no account/optimizer/native/build/network execution in this lane.

## Helper Measurements

Three warmups per arm, then20alternating old/new pairs for each cell; all240
timed calls and36warmups are charged, no adaptive repeats or removed samples.
Medians in milliseconds:

| Input | Previous | Current | Previous/current |
|---|---:|---:|---:|
|365rows, valid single symbol |0.9743 |0.3291 |2.96x |
|365rows, gapped single symbol |0.9873 |0.3451 |2.86x |
|365rows, four symbols |4.3439 |1.3083 |3.32x |
|4096rows, valid single symbol |6.9954 |0.6237 |11.22x |
|4096rows, gapped single symbol |7.5163 |0.7601 |9.89x |
|4096rows, four symbols |30.7233 |2.3690 |12.97x |

These are bounded helper observations in one process, not uncertainty-qualified
full-public latency/RSS ratios. They do not establish the cause of historical
Mode1+10.66%, close its threshold gate, or predict Carry whole-study runtime.
No historical test totals are combined:132is this current mask suite; the
preceding27profile-harness nodes are a different scope.

## Resources And Source Invalidation

Pure/diagnostic/architecture PASS in8.328310s combined; cleanup0.721911s.
Peak owned RSS168,292,352B, scratch8,192B. Host164PIDs/2441protected files PASS;
only an empty registered pytest root removed, observed free delta0B, final
free9,427,828,736B. Retained3,284,992B/16MiB at cleanup, empty scratchparent4096B.
All source, original accounts/profiles, artifacts, masks/raw samples/logs/env/
offline cache preserved. Later docs/index writes create no scratch/deletion.

The source change invalidates affected final-core installed/performance proofs;
it does not rewrite earlier receipts into final-source certification. Native
source/wheel is unchanged and must not be rebuilt merely for this patch.
Required next gates remain authoritative legacy counters, affected matched
Mode1measurement, current full Carry/writer/phase costs, reset/cancel/soak and
16.8final artifacts/installed consumers. No16.7/releasePASS or CI authority.
