# Named-Path Intrabar Opening Precedence

18 November 2026 UTC. **SOURCE_REFERENCE_PASS / COMPILED_NATIVE_INSTALLED_PENDING**.
[Admission](INTRABAR_NAMED_OPEN_SOURCE_ADMISSION.md),
[machine evidence](intrabar_named_open_source_result.json),
[16.7 plan](../../../upgrade/implement.md#q121-16-7).
This fixes one demonstrated EXM-01 case family, not all native-event execution,
OCO, OKX conformance or closed-trade report migration.

## Reproduced On The Original Reference Route

Four new three-bar `run_intrabar_reference` accounts, each capital 20,000,
one contract entered at 100 on bar 1, protection carried into bar 2. Absolute
SL/TP levels, leverage 3, funding off, fee 0.0004, zero slippage and no terminal
flatten. Complete original results were saved before comparison; no optimizer
or completed research account was replayed.

| Position / named policy | O/H/L | SL / TP | Old exit | Corrected exit | Corrected terminal equity |
| --- | --- | --- | --- | --- | ---: |
| Long / OLHC |112/113/94|95/108|SL 95|TP 108|20,007.9168|
| Short / OHLC |88/106/87|105/92|SL 105|TP 92|20,007.9232|
| Long / OHLC |90/110/89|95/108|TP 108|SL 90|19,989.9240|
| Short / OLHC |110/111/90|105/92|TP 92|SL 110|19,989.9160|

These are literal deterministic execution controls, not alpha profitability.
For a completed one-contract episode,
`equity = 20,000 + side * (exit - 100) - 0.0004 * (100 + exit)`.
The four pre-patch accounts retain four counterexamples, not execution PASS.
Eight unique post-patch accounts check both conservative-TP and open-improvement
gap policies with exact fills, fees and equity; all are retained. Twelve total
reference accounts, no financial retry. Under open improvement the two TP
controls exit at 112/88, giving 20,011.9152/20,011.9248 respectively.

## Correction And Compatibility

Python reference, Numba source and Rust now let a **unique protection crossed
at O** precede later H/L touches, only for explicit `ohlc_path`/`olhc_path`.
Equality is crossed. Existing stop worse-open, market slippage, tick rounding,
TP conservative limit/open improvement, costs and quantities remain unchanged.
Neither/both-at-open retain the existing named-path fallback.

Default conservative/stop-first, explicit TP-first and reject-ambiguous policies
are unchanged. The ambiguity flag still means whole-bar dual touch; it is not
silently redefined as whether a chosen modeled path resolves the ordering.
See the [updated contract description](../../fast_intrabar.md).

This is a behavior correction for explicit named-path gaps. Older native
wheels and previously qualified source do not certify it. No new engine,
account, sampler, objective, Ridge model or venue profile was introduced.

## Actual Verification

| Evidence | Status / scope |
| --- | --- |
| Current source suite |88 PASS, no failures/errors/skips. Eight original reference accounts plus interpreted helper bodies; full results saved before assertions. |
| Matrix |Long/short, both TP gap conventions, opening equality, stop slippage/tick rounding, no-gap dual touches, missing levels/no hits and explicit-priority compatibility. |
| Numba |Helper source executed with JIT disabled; compiled whole-account/Numba-session parity **not yet qualified**. |
| Rust |Same narrow predicate changed; one new unit witness with eight account subcases authored. Rust tests/compile/build **NOT_RUN** in this lane. |
| Architecture / source formatting |PASS; actual workspace edition 2024. Formatting is not compilation. |
| Native imports/account/optimizer/build |Zero; no network/private alpha/CI/release. Python reference calls are reported separately, not described as zero financial arithmetic. |

No performance, economic edge, whole-WFO or venue fidelity claim follows from
these controls. In particular, they do not certify generic V2/V3 parent-child
ordering, waiting OCO cancellation, late attachment, pre-entry extrema or
stop-limit ambiguity retention.

## Operational Evidence And Custody

Guarded source/reproducer/format/architecture commands total 13.59620032319799
seconds; observed peak command-tree RSS 180,174,848 bytes. Separate finalizer
times are retained. No timing-speedup claim.

Keep all failures: initializer assumed a tracked doc was in the prior custody
map; two dependent prelaunch commands were incorrectly submitted and stopped
for absent initialization/registration. The correction compares newly protected
tracked docs to exact HEAD while retaining all prior protected hash checks.
The formatter also selected edition 2021 incorrectly; it now checks declared
workspace 2024. Failed source/seal/partial archives remain. These earlier errors
have a conservative 11-second debit; see [initialization recovery](INTRABAR_NAMED_OPEN_INIT_RECOVERY.md)
and [formatter recovery](INTRABAR_NAMED_OPEN_FORMAT_RECOVERY.md).

An initial cleanup stopped in the aggregate resource guard before mutation;
the individual failed value was not retained and remains UNKNOWN. A fresh host
read and one exact continuation are documented in
[cleanup continuation](INTRABAR_NAMED_OPEN_CLEANUP_CONTINUATION.md), with a
separate conservative 120-second debit. No resource cap was raised or financial
call retried. The index retains cleanup inventory, host ownership, full
protected hash readback and source/document preimages; final custody follows
publication. Preserve original artifacts and all prior science/FAILs.

Successful cleanup checked 190 host PIDs / 86,072 protected paths and read back
1,055,773,883 bytes. Only empty inactive scratch directories were removed;
zero files/links deleted, scratch zero, observed free-space delta +8,192 bytes
(not net task saving). Retained at that checkpoint 2,568,192 bytes / 32 MiB.

## Remaining Release Work

1. Qualify the changed specialized path on compiled Numba, Rust tests, exact
   native artifact and installed consumers before promoting it. Reuse only
   unaffected original-source proofs; do not certify new source with old wheel.
2. Continue EXM-02 original generic-event activation/OCO/ambiguity cases and
   realized-net-PnL closed-outcome producer/default-report integration. Order,
   fill, position episode and multi-leg action denominators remain distinct.
3. Keep original 16.7 physical/scored-bar/leaf authority, strict Mode1, Carry
   public-return/dependency/work and remaining owner lifetime obligations open.
   The prior mature-meta lane's missing first shadow public/RNG ledger stays.
4. Complete 16.8 final source/artifacts/installed/310-record/96-WP/docs/privacy/
   migration/cleanup/handoff, then report the aggregate state to the owner.
   CI/release/publication still require separate approval.
