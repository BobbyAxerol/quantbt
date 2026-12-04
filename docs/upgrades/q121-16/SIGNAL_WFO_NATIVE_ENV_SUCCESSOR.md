# Signal WFO - Existing FFI Binary, Correct Embedded Python Environment

18 November 2026 UTC. Full FFI command compiled and executed99units, retaining
89PASS/10FAIL;112.887631849seconds/264,949,760Bscratch/745,979,904Bpeak RSS.
All ten failures report missingNumPy in the embedded interpreter. Existing
reactive tests and new signal tests are both affected; no Rust/financial
regression is inferred from an import failure. Internal account counts remain
unknown where failure occurred after entering a test; do not manufacture zero.

The venv contains NumPy. The prior successful reactive-FFI admission explicitly
included `.venv/lib/python3.12/site-packages` in `PYTHONPATH`; this new harness
reused its older parent environment without that addition. Keep the exact
executed FFI binary and all logs/source pins. Correct only the FFI environment
using the current venv interpreter's `sysconfig` purelib path, verify NumPy
origin and exact saved binary hash, then execute that same binary directly.
No Cargo recompile, Rust/core/source or expected-value change.

Seal registration4and test the environment/binary-selection contract. Keep the
already-qualified33batch units/binary by exact Rust-source identity; no batch
replay. The FFI interpreter context changed, so run the complete99unit binary
unfiltered once in the corrected environment;89earlierPASS remain historical,
not additive. The single wheel producer remains unused and gated after PASS.

All previous FAILs/debit remain within1,800command seconds/01:30UTC18November,
source600seconds/2GiB runtime and unchanged disk/retained/output caps. No package
install/network/new environment, financial optimizer/study, default/accounting
change or CI/release. New failure is retained before another scoped diagnosis.
