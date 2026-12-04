# Direct Target Lifetime Pure Successor

20 November 2026 UTC, within the unchanged
[RC01 admission](DIRECT_TARGET_LIFETIME_ADMISSION.md). Original pure gate retained
218 PASS/one FAIL, before any native staging/account execution.

The harness AST test incorrectly classified inert `json.loads` as executable
unpickling. Restrict its matcher to `pickle.load/loads`, keep direct execution
forbidden, and add positive/negative matcher controls. No production validation
or financial behavior changes.

Pre-finance source inspection also confirms `validate_datetime` normalizes to
UTC nanoseconds. The independent path oracle must compare the same instants
after explicit ns normalization and test a canonical-ns result; a shifted
timestamp still rejects. Preserve original timestamp dtypes in full custody.

Keep source preimages and the original FAIL/cost. Requalify the affected pure
roster and previously unrun checks under a fresh seal, then architecture; native
accounts remain forbidden until all gates PASS. Enforce the separately admitted
600-second source ceiling as well as the 1,800-second combined ceiling. No reset
of caps/deadline, build, financial retry or expansion beyond twelve accounts.
