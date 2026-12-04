# Signal WFO - Exact Retention-Aware Fixture Successor

18 November 2026 UTC. The second batch command compiled and executed33units:
32PASS/oneFAIL,2.803731748seconds,53,329,920B scratch/243,957,760B peak RSS.
The exercised executable, complete compiler/test log and source pins are kept.
This is not a suite PASS; the failed test did execute tiny synthetic accounts.
No optimizer or completed research study ran.

The failing new selected-audit test used the same-profile row comparator
across score/audit. `quantbt-execution::fingerprint_request` explicitly hashes
`output as u8`; request identity must differ. The logged comparison shows
matching financial values and terminal hash, differing request hashes. Preserve
the original FAIL, do not alter the request identity or loosen runtime checks.

Change only that test body: normalize the declared retention-dependent request
field in a local row copy for exact comparison of every other financial/status/
terminal field; explicitly assert request hashes differ across profiles, and
join each score/audit capture to its own actual request hash. Keep the original
full-row comparator unchanged for same-profile off/on parity. No source input,
expected money, financial executor or output schema changes.

Seal registration3after exact fixture/private-harness preimages. Run current
harness/architecture and one full unfiltered33unit crate pass, rather than an
easy-case filter. The compiled test module changed; this small regression pass
requalifies the module, not a replay of old WFO/financial studies. Earlier32PASS
remain historical, not additive to the current33. FFI and the single wheel
producer are still unused. All prior costs remain within original1,800seconds/
01:30UTC18November and unchanged resource/output gates; no network/CI/release.
