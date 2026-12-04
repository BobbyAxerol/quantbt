# Typed Extraction Error Test Successor

21 November 2026 UTC. First FFI compilation stopped with18 instances of the
same authored-test error: PyO3 0.29 extraction returns `PyClassGuardError`, not
`PyErr`, so the test cannot call `is_instance_of` directly. The locked local
dependency provides `From<PyClassGuardError> for PyErr` in `src/pyclass/guard.rs`.
No test binary or new Python financial account executed.

Preserve original FAIL, complete compiler log, source bytes and75.261429seconds.
Convert only the new negative-test extraction errors through `PyErr::from`,
then keep the unchanged exact `PyTypeError` assertion. Add a source guard for
all18 conversions. Do not weaken to `is_err`, widen expected exceptions, alter
the five production annotations, original tests, amounts, schemas or economics.

Seal successor; rerun affected source/architecture gates before the next FFI
compile. Reuse unchanged dependency objects in the same registered compiler
scratch; no cache purge or blind producer retry. Native tests, one wheel and
surface qualification remain gated. All costs/caps and03:30UTC deadline remain;
no finance/optimizer/network/CI/release or phase promotion.
Source-audit output now uses the actual gate generation in its filename so the
new pure run cannot overwrite the original create-only source-delta receipt.
