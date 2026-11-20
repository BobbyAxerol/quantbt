# Financial Reuse Validation Seal Successor

20 November 2026 UTC, within the unchanged
[source-only admission](FINANCIAL_REUSE_VALIDATION_ADMISSION.md).

The post-patch seal invocation incorrectly reused the original exclusive-create
registration filename. It failed with `FileExistsError` before any test or
financial execution. The original registration and ten counterexamples remain
unchanged. This was a controller invocation error, not a financial result.

Use a new `registration-s01.json` through the existing explicit registration
environment variable. No guard, source, output cap, deadline or budget changes;
retain the failed invocation and its measured 0.320754 seconds. Run the admitted
pure/regression/cold gates only after the successor seal succeeds.
