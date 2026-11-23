# Five Fixed-State Risk And Physical-Account Controls

Within existing Q121-16.8 and the owner-authorized
[completion contract](COMPLETION_EXECUTION_CONTRACT.md), after the
[source preparation](RISK_LEG_COMPOSITION_PREPARATION_ADMISSION.md).
Not a new phase, research study, strategy or venue-fidelity claim.

## Prospective Exact Roster

| Case | Actual endpoint work | Independent expectation |
|---|---|---|
| INV_PRE | One public fill replay, as-of9 | Inverse short wallet1BASE/basis100; whole quote NAV100/delta0/gamma0. |
| INV_POST | Same declared tape, as-of11 | Actual variation at110 debits90,909,090,909counts at1e-12BASE; wallet909,090,909,091; basis110; nonzero delta1/(11e12), not idealized zero. |
| CALL_KINK | One public fixed-state payoff-mark replay | Long2calls at strike100; left/right slopes0/2; unique Greeks unavailable. |
| PUT_KINK | One public fixed-state payoff-mark replay | Short3puts; left/right slopes3/0; unique Greeks unavailable. |
| LEG09 | One order/package replay, two physical account IDs | A buys1base for200quote counts, retains800; cashless B explicitly rejects despite A's surplus; no global rollback. |

Risk cases contain three registered bump pairs each. Kink marks are supplied
payoff laws before expiry, not Black76 or post-fixing spot Greeks. Exact rational
goldens precede outcomes; small-h FD has declared float64 cancellation limits.
The post-settlement analytic residual is checked separately with tight tolerance.
One mixed-strategy ingress negative must reject before native execution; this
and the fixed-state typed ABI establish the no-policy-rerun boundary. An unused
sentinel alone is not evidence of internal execution. Native entry counters and
preserved wallet/lots/basis complement the source-owned risk path.

## Gates And Artifacts

Source rational/negative and architecture receipts PASS before this admission.
Seal new runtime helpers/inputs and source-only tests before staging. Reuse exact
core wheel19ff11cb946c18c1c6a2e1f2348c1c3417584f9d2f8b0ded9afd1e0852099309
and native wheel d8f8c07a5393602cd45a7e644aedc67264738b176b8a3b129ae9ce0c6416d50c.
Match current636core members/463Rust pins and RECORD; extract once to fresh
`/tmp/quantbt-risk-leg-20261123-01/site`. No dependency installation or rebuild.
Zero-account identity/handshake and five typed input serializations precede
finance; each request hash is checked again before its once-only debit.

Save full result/native/metadata/summary before oracle assertions; retain all
available exception fields on failure. Aggregate native limits256arrays,
256KiBheader/4MiBnumeric; financial JSON256KiB, public JSON2MiB. Fixed finite
forecast plus complete actual caps, not a universal static-bound certificate.
No dropping audit fields/truncation. Overflow/failure stops; cold recovery from
saved packet is preferred, never rerun a completed account to repair an oracle.

## Budget And Custody

At most5public financial calls/5native batch calls,6physical account partitions,
zerooptimizer/model/policy replays. One worker/thread,120s/control or identity,
runtime commands<=900s; all source/runtime/host custody<=1,800s. Keep original
09:16:54UTC23November2026 hard stop. Source grant600s still includes480booked
main/reviewer seconds and all actual receipts; runtime does not renew it.
RSS<=2GiB(runtime)/512MiB(source), RAMavailable>=512MiB, scratch<=128MiB,
retained<=32MiB, disk>=5GiB+160MiBforecast and10,000free inodes.

Only registered lane scratch and the fresh extracted target are disposable.
Retain all source, artifacts, input/output, FAIL/cost evidence and prior custody.
Host-owner inspection and two protected hash passes precede cleanup/commit.
Unrelated owner edits remain untouched. HDA-03/LEG-06/A121-21 and broader310/96
joins remain separate; no full-guide PASS from these five controls. No network,
CI/push/release/default/version change or16.6reopening.
