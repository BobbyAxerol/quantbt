# Public Financial Audit Controls

22 November 2026 UTC. Source `34beab0`; continuing Q121-16.7 EXM-04/06,
not a new phase or a release gate waiver. See
[admission](FINANCIAL_AUDIT_PUBLIC_CONTROLS_ADMISSION.md),
[qualified native artifact](FINANCIAL_AUDIT_PUBLIC_NATIVE_REPORT.md) and
[completion contract](COMPLETION_EXECUTION_CONTRACT.md).

## Verified Scope

**12 original financial invocations, 12 qualified controls, zero account reruns.**
Eleven use the static native path, one uses the actual feedback session with
four no-op Python callbacks. Ten public results and two expected original
exceptions are retained. All12 packets/pages were independently cold-read;
recovery/cold consumers created no account or native session. Current139 pure
tests and architecture PASS; earlier127/132/133 runs are historical, not added
to139. No core/Rust/financial change, build, optimizer, data download or CI.

The exact native0.4.4 wheel remains
`842aa2c950f91881c421ea73874ff02b040d1c2e318eab3191e64524b3d61f50`,
API0.4/ABI0.5/cap27. Fresh RECORD/origin/handshake verified before finance.
This source-core public proof is not installed-core or whole-phase certification.

## Accounting Results

Amounts below are declared native currency units, **not inferred USD**. Most
fixtures use `currency:0`, quantum0.01; A09 uses quantum0.000001. A06 uses
`currency:1` for settlement and has no qualified reporting-FX value. Do not sum
amounts across fixtures or currencies. These are arithmetic controls, not alpha
profitability or execution-calibration studies.

| Control | Actual result and qualification |
|---|---|
|A01/A02/A12: legacy/audited/score |Opening1000; gross realized20, fees0.08, net19.92, terminal NAV1019.92 in all three. Audit/score change retained data, not money.|
|A03: partial reduction |Gross realized12, fees0.05, cash increase11.95; two lots remain open at basis100, mark112, NAV1035.95. Positive realized PnL does not make the residual a closed trade.|
|A04: reversal then close |Two long lots reverse into one short, then close: gross25, fees0.06, net24.94, NAV1024.94. Three fills are not automatically three closed trades.|
|A05: correction |Corrected entry102 and entry fee0.07: effective gross16, effective total fees0.12, net15.88, NAV1015.88. Retains original/replacement fee vintages without charging both.|
|A06: missing FX |Settlement cash increases19.92 in `currency:1`; other currency unchanged. Accounting valid, financial status UNPRICEABLE, NAV null with MissingFx. No assumed peg, zero NAV or mixed-currency total.|
|A07/A08: static/no-op feedback |Opening20000 with two carried lots; add three, close five at95. Both gross-25, fees0.08, net-25.08, NAV19974.92. Both measured fill counters2; actual callback count4 for A08. Carry-in is not proof of a complete in-scope trade lifetime.|
|A09: funding |Actual entitlement is short3, not requested short10. Reference100/rate0.001 yields +0.3 once, terminal NAV1000.3; inventory remains short3. Zero fills does not mean zero funding economics.|
|A10: execution failure |DuplicateConflict preserves the first committed fill, cash999.97 and two open lots. Financial status INCOMPLETE/NAV null; retained-fact capture COMPLETE does not certify the full request.|
|A11: capture failure |Account arithmetic finishes at1019.92, but explicit audit row budget fails with Capacity. Original ValueError/native partial retained; audit PARTIAL, no invented complete-empty ledger or automatic replay.|

Across the original captures:40 retained native cash-posting rows and23 explicit
audit operation rows, including nested correction replacement. These are
different populations and not trade counts. Legacy/score have **null** for the
new audit fill counter, versus2 in the audited match. The monetary pair passes;
counter comparison is explicitly NOT_COMPARABLE, never coerced to zero or PASS.

## Output, Ownership And Failures

Every original native output, requested explicit audit page, input identity,
exception/partial, public metadata/report and ownership result was saved before
assertion. Pages reconcile exact section totals, cursor, owner/generation and
requested horizon. Returned dictionaries are detached; metadata/page mutation
does not alter the retained native owner. The capture-capacity case correctly
has no fabricated page identity. Reports and `show_metrics` agree on10 returns.
Largest financial report666bytes, within256KiB; all native/page caps unchanged.

Three harness FAILs remain, with their logs, source versions and costs:

1. Wrong top-level ELF hash lookup stopped metadata preflight before accounts.
   Fixed to the actual authenticated nested schema, with negative tests.
2. A01 receipt collided with the oracle's `status` key after output/ownership
   checks. Qualified by full cold recovery of the original packet, not a rerun;
   `control_status` and oracle disposition now stay separate.
3. Final pair check incorrectly demanded equality of a measured audit counter
   and legacy null. Corrected only the availability comparison, preserving every
   monetary/currency/fee predicate and the original failed cold receipt.

A separate publisher preflight FAIL also remains: plan-only source differences
were dispatched to the wrong reuse branch. The successor binds each actual
invoked function to its original receipt-matching preimage; no account replay
or financial/source waiver is used. Its debit and original failure stay separate.

Unchanged staging, architecture and completed account evidence are reused only
with original receipt-bound preimages, exact invoked functions/dependencies and
artifact identity. No original FAIL was rewritten into PASS.

## Resources And Exit

One worker/thread; original command wall115.670seconds through final cold,
observed maximum tree RSS184733696bytes (about176.18MiB), scratch about6.91MiB.
These include import/capture/test costs and **are not a native speed benchmark**.
Failed queue-controller wall is conservatively charged in addition and can
overlap child-command time; final custody reports the total charged budget
separately. No cap, trial, horizon, source accounting or method was relaxed.

Final exit requires the authenticated
`.maturin/q121-16-7/attempt-001/financial-audit-public-controls-01/publication/final-custody.json`:
publisher cold tests, two complete inherited hash passes, host PID/FD/maps checks
and exact inactive scratch unlink. Its hash binds this report/index. All source,
packets, FAILs, distributions, private data/alphas, environments and offline
dependencies remain protected. Filesystem free-space change is not net savings.

## What Remains

This qualifies **raw public audit capture**, not an automatic financial
executed-outcome producer or completed-action metric. Next reconcile native
realized postings, effective fee/correction currency and episode lifetime with
the existing shared reducers. Delayed funding and asynchronous package closure
need their own native authority; flat inventory/capture COMPLETE are not that
authority. Family-factory V2, R04/R05, remaining16.7 and final16.8 artifacts,
installed consumers, privacy/docs/handoff stay OPEN. No CI/release authorization.
