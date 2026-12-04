# Interactive Work - Compile Footprint Successor

17 November 2026 UTC. The first offline workspace compile stopped at disk guard
after 52.697025 seconds; zero Rust tests had started. Python 175 PASS and
architecture PASS remain valid. Source unchanged; all logs, seal and costs stay.
Observed scratch peak was 729,088,000 bytes; a later read showed 5,207,846,912
free bytes, below the 5 GiB reserve. This is a retained operational failure,
not a retrospective resource PASS. External free-space changes are unattributed.

Diagnosis: this harness omitted `CARGO_PROFILE_DEV_DEBUG=0` and
`CARGO_PROFILE_TEST_DEBUG=0` used by the prior qualified offline producer.
Unoptimized full debug workspace products used 604.7 MB in deps and 123.4 MB
in examples before the remaining compile finished. No financial study ran.

Prospective source-only recovery under continuing completion authority:

1. Host-owner/hash inventory the exact failed `scratch/cargo`, preserve all
   source/errors/logs and remove only those unqualified reproducible products.
   Keep Python test evidence and other protected artifacts. A failed compile
   with zero executed tests supplies no reusable PASS nodes.
2. Use debug-symbol-free **test** profiles, same source/default optimization,
   bounds checks and tests; no release wheel or financial flags change.
3. Admit scratch at 448 MiB, retained 64 MiB and unchanged 5 GiB reserve, only
   after the whole remaining forecast fits. The previous symbol-free source
   lane measured 298,090,496 bytes; 448 MiB includes extra workspace targets.
4. Reuse 175 Python/architecture PASS by exact dependency identity. Execute the
   still-unrun Rust targets; no optimizer/account retry. Before FFI, reforecast
   from actual footprint and reclaim only authenticated test scratch if needed.

The cleanup precedes the new seal; old controller preimage and old failed
receipt stay. Hard stop remains 17:11 UTC, commands 1,800 seconds cumulative,
one compiler/test worker, numeric threads 1, source RSS 512 MiB/native tests
2 GiB and all output/accounting gates unchanged. Source-only libpython linkage
is for the FFI **test binary**, not a release artifact or a new financial engine.
