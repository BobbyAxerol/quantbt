# Reactive Output - Exact Python Export Successor

17 November 2026 UTC; producer surface FAIL retained, zero financial/account
execution. The one offline release build and its exact wheel remain valid Rust
artifacts. `reactive_numeric.rs` exports its output structs as
`ReactiveNumericRunOutputV1` and `ReactiveCandidateBatchRunOutputV1` through
explicit `#[pyclass(name=...)]`, not their Rust `...OutputCore` identifiers.

This is a real opt-in Python bridge preflight defect as well as a surface-harness
name error; the earlier doubles supplied the wrong names and missed it. Preserve
all earlier source qualifications as historical, not current for this binding.
Correct exactly the two lookup names in `backends/reactive_work.py`, make the
doubles expose only actual V1 names, and add a negative wrong-name-only witness.
No alias fallback, weakened type/schema check, changed account, fee, schedule,
callback, metric, native source or output shape. No financial retry.

Run affected current Python suites anew plus architecture before successor
surface qualification. Keep original registration/FAIL/logs/preimages/candidate
and output seals. Register successor core/harness source while proving every
Rust build input unchanged; reverify the exact existing staged wheel, no rebuild
or reinstall. Zero-account surface rerun is expressly authorized within the full
goal's recovery policy. New producer completion must bind the successor source,
not relabel the original all-source build manifest as unchanged.

All costs count in the existing1,800s/19:00UTC producer grant, not reset. Keep
256MiB scratch/64MiB retained/2GiB RSS (source512MiB),5GiB+forecast reserve.
No accounts/JIT/optimizer/real worker/benchmark/network/CI/release. Actual public
runtime/whole-WFO/soak and all other16.7/16.8requirements remain mandatory.
