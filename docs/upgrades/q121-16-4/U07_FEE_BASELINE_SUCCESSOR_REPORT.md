# U07 Explicit Initial Fee Schedule: Pure Successor Qualification

11 November 2026, UTC. **PURE_SUCCESSOR_QUALIFIED / NATIVE_NOT_RUN /
Q121-16.4_OPEN / NOT_FULL_GUIDE_PASS**.
[Owner-approved scope](U07_FEE_BASELINE_SUCCESSOR_ADMISSION.md),
[machine result](u07_fee_baseline_successor_result.json),
[historical native failure](U04_U07_COMMITTED_RECOVERY_REPORT.md#u07-input-gap-not-a-new-core-fix),
[cleanup](../../maintenance/Q121_16_4_U07_FEE_BASELINE_SUCCESSOR_CLEANUP.md).
Follow the admission's risk/order guide links and
[unchanged U07 equations](SUPPLEMENT_CONTRACTS.md#u07---independent-admission-reservations-and-profile-changes).

## Implemented Delta

New research-only `tools/q121_runtime/u07164.py` builds a separate versioned
thirteen-case successor. The original `request164/u07.py`,34-case manifest,
all original requests/expectations and failed native packets remain unchanged.
The only input delta is an explicit zero-base fee tier in currency0:

| Schedule | Effective | Available | Maker/Taker Fee | Meaning |
|---|---|---|---|---|
| Added revision1 |0|0|1 native currency unit/lot|100 counts/lot at money quantum0.01; not1% |
| Original revision2 |6|6|2 native units/lot|Unchanged main and fee-only forks |
| Original revision2, future fork |6|12|2 native units/lot|Not eligible at cutoffs6/7/8 |

Only the initial schedule is prepended. Order/package IDs, original commands,
amendments, opportunities, prices, reserve rules, risk revisions, profile ages,
opening state, observation clocks, expected amounts and exact/tolerance policy
are identical after removing that one schedule. No Rust/core/API or cold
financial oracle changes, fallback rule changes or artifact rebuild.

This is a bounded fixture availability validator, not a new general fee engine:
it checks opening, declared input/package and closing integer frontiers for
these frozen graphs. Production schedule selection remains native authority.
No implied arbitrary-microstep or general competing-order certificate.

## Test And Seal Results

Current entry:
`.maturin/q121-16-4/attempt-001/u07-fee-baseline-successor-02/entry.json`.
SHA256: `11ca75226e3764c9cae6cddb0feae0c26efd5e631680fd2fd0d9d5dfb25190fc`.

| Gate | Actual Result |
|---|---|
| Source/custody entry |PASS;1262source pins,3283historical files,62unchanged spent intents |
| Pure suite |306PASS,0failures/errors/skips; contract-only boundary0violations |
| Current-source seal |13/13typed requests validated, rebuilt and losslessly read back |
| Expected values |Byte-identical historical expectations; zero expected blobs copied |
| New compressed request data |23025bytes total; no duplicated account tapes |
| Native staging/handshake/accounts |NOT_AUTHORIZED / NOT_RUN; zero native imports |
| Host cleanup |PASS; both registered scratch roots removed, all protected hashes intact |

The306cases comprise240shared packet/oracle/custody tests plus66new U07input,
temporal, seal and pure-harness controls. Do not add the historical305-test run
to claim611independent tests. Tests explicitly cover:

- Independent literal baseline fields: revision/time/tier, both role fee counts,
  native-per-lot basis, currency0, rate1and minimum0. Not merely comparison to
  the same constructor used by the builder.
- Exact allowed delta for all13cases, including four unchanged unavailable-risk
  negatives; existing independent Fraction equations and expectations unchanged.
- Revision1eligible at0/1/2/3/5; revision2only when effective and available.
  Future availability12or future effectiveness12does not change earlier selection.
- Missing baseline, late-effective baseline and late-available baseline rejected
  despite the static binding declaring fee1. No fee fallback to hide missing data.
- Immutable nested typed inputs; altered cash/risk/expectations/comparison/later
  revision/horizon rejected by exact-delta validation.
- Lossless deterministic seals; old hash/blob corruption rejected; final-readback
  failure injection leaves no success-labelled manifest. Publication occurs only
  after final verification; partial blobs can remain as failure evidence.
- Seal requires matching current-entry pure PASS; native/staging/build roles are
  absent. Source modification/symlink rejected; disposable fake intents excluded
  while real financial-intent modifications remain detectable.

One read-only reviewer identified manifest-publication ordering and constructor-
self-comparison gaps before the first test entry. Both were fixed and tested;
bounded static recheck found no remaining issue in those fixes. Reviewer closed.

## Historical Pure Wrapper Failure, Retained Separately

The first pure entry has305PASS/0errors/failures/skips and boundary0violations,
but its terminal wrapper is FAIL_RETAINED: the recursive intent inventory also
counted23synthetic files created by tests inside registered scratch. None is a
financial account; all62real intent hashes and packets still match.

The failed receipt, JUnit and exact four additive source files are retained in
`u07-fee-baseline-successor-01/source-before-inventory-repair/`, using compressed
blobs. Only the pure harness inventory domain was corrected, with a regression.
The distinct02entry retains/pins all01evidence and costs and reruns the suite.
The old wrapper FAIL is not relabelled PASS, nor is this a financial retry.

## Sealed Identity And Financial Limits

New manifest:
`.maturin/q121-16-4/attempt-001/u07-fee-baseline-successor-02/commands/seal/sealed/case-manifest.json`.
SHA256: `bea380c999654c808638e668cd3da0f85a9f33029f4900858e92bbbcb3b3ec39`.

Original manifest SHA stays
`b5a7afc5acdb24d6726795cc2876542589b78cb97a0a4f49a55dd711ac8af6cd`.
For `U07-main-cancel-remainder` (original number28):

| Identity | SHA256 |
|---|---|
| Original request |`d97f80134439c4a456c67726a17ca532680fedcb0deac2be8371f87369540a9f` |
| New successor request |`7bc2983007d200d7677c4b4904fc4ece830cff879fb9cbb3023aa68104158db3` |
| Unchanged expected JSON |`580bbe10d80cf3adf69ef8708b0e2b8bf17bae7275054d6cdbf6551106c38b9c` |

Expected main terminal state remains long1, available2400/reserved0/paidfee100
counts, NAV24, IM12/MM5, remaining order cancelled before another fill. These
are **unchanged expectations, not new observed native results**. The prior native
packet stays INCOMPLETE/NAVnull/0fills/0postings. U04/U05/U06are not rerun or
rebound to the new input source. Every successor native outcome is NOT_RUN.

The unchanged retained native wheel SHA remains
`b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b`.
Historical artifact/source hashes match, but no fresh loaded handshake or
installed/native certification is claimed for these new inputs.

## Resources And Next Decision

Both pure attempts plus entry/seal/cleanup charge26.593980806seconds; keeping
prior157.431992666seconds and the explicit30second cold-metadata allowance gives
214.025973472/1200seconds. This is a guarded work ledger, not conversation wall
time, a benchmark or speedup evidence. Maximum process high-water RSS140832KiB;
combined scratch3174400bytes, combined retained1769472bytes at cleanup capture;
whole-phase retained120311808bytes below128MiB. Metadata added after cleanup
is checked separately; no large environment/cache created.

Final `metadata-closeout.json` verifies1262source/3283historical/303Rustpins,
all thirteen input/expected blob hashes, both JUnit dispositions, four failed-
entry source snapshots, AST/JSON and local links/anchors across all five touched
Markdown files, including the full unified plan. Post-metadata retained capture
is1781760bytes/phase120324096bytes, still within2/128MiB; scratch absent.
This readback does not rerun tests/accounts or refresh a native handshake.

Host cleanup checks151PIDs/1262source pins/3283historical files/23current
evidence files,0busy/mismatch. Observed free bytes increase5279744; disk after
13038452736bytes. Preserve all artifacts, packets, input seals, JUnit/logs,
FAILs, private data and environments. No service/kernel stopped.

**Next, separate approval required:** prepare admission for one new successor
`U07-main-cancel-remainder` pilot against the exact existing wheel, requiring
current-source pure/custody gates, fresh staging and zero-account handshake
before that single native session. Keep full output before independent cold
accounting/history/risk audit. No U04-U06reruns or automatic retry. Final
four-valid-packet synthesis remains pending that witness. The other29original
cases, D01/D02 and phase-level disposition remain separate; no16.5/CI/push/release.
