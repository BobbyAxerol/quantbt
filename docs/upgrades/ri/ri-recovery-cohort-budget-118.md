# RI Phase 9 — Recovery cohort row and report budgets

The public `QuantBTDiagnostics.analyze_regime_mechanism` recovery path
checks the aggregate episode, campaign and mark lengths before visiting
individual mark values. The existing total-byte budget also bounds the
canonical recovery report. The exact-fit report retains the same bytes and
schema. Raw source parsing still follows the existing catalog byte gate.

| Public control | Observed on the baseline | Observed on the candidate |
| --- | --- | --- |
| Oversized aggregate roster with a malformed first mark | Validation entered the first mark and raised a field error. | The row budget refused first. At the exact row limit, the malformed mark retained its field error. |
| 256 sparse campaigns and 27,767 input bytes | Published the 81,402-byte report even with a 27,767-byte cap. | Refused at 27,767 and 81,401 bytes and admitted at 81,402 bytes with the same report hash. |
| 1,347 rows with observed and censored marks | Published 116,616 report bytes. | Preserved every byte. Five whole-reader samples per variant give medians of 10.32 and 10.02 ms on this host. |

The scoped baseline preserves seven passes and two budget failures. The
candidate passes all nine. The first baseline also selected a native
transition integration test. Core 1.2.1 and the resident native 0.4.2
pair refused during planning, before account preparation. That failure
is retained separately. The scoped comparison uses the read-only recovery
suite and a pure competing-terminal control.

The timings describe this synthetic reader. They carry no general
performance verdict. The implementation checks exact output bytes after
serialization and before making a retained record. Q121 continues to own
the native account and receipt producer. RI owns this reader and the
affected installed verification. Original campaign/observer authority,
matched live workloads and independent evidence retain their own gates.

Cleanup rehashed 34 protected lane files and verified 286,720 bytes
reclaimed from the registered private tmpfs mounts, with all mounts
inactive on exit. [Machine receipt](ri-recovery-cohort-budget-118.json)
