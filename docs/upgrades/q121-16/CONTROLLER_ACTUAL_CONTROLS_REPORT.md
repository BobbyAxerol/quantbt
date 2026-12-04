# Packet B - Eleven Actual Native Controller Controls

## Disposition

PASS for the eleven frozen, modeled fixed controls, not for the whole16.6phase
or observed venue execution. Public endpoint, exact new native wheel, full
output capture, independent accounting, history, retention, ownership and
future-prefix checks all qualified. No optimizer or long joint replay ran.

Exact wheel SHA256:
`c08dfe172fc6be3d0bebac4fa83b0cb3b4a4e32229f5fea236fe017afe0eea71`.
Result SHA256:
`f32fb24b05134439a013879073b76abcd7c90fbac9a1b99797511bf6ccc3934c`.
Receipt root: `.maturin/q121-16-6/attempt-001/completion-controls-05`.

There are eleven successful account invocations, ten distinct request hashes.
B10/B11 are separate isolation runs with identical prefix requests. The prior
failed B01 ingress attempt remains separately charged: twelve attempted public
financial calls in this completion package, not eleven attempts or twelve
successful accounts. No successfully executed account was rerun.

## Literal Economics

Opening capital is **20000 USDT, not 20000 USD**. The declared synthetic FX is
1.001 USD/USDT, hence opening NAV is20020 USD. The finite conversion exchanges
1000 USDT for1001 USD; only paid USD can fund TA. The instrument is explicitly
modeled USD/index-point, not an observed ETH/USD contract or an assumed peg.
Currency quantum is1e-8; displayed NAV rounds the native f64 to four decimals.

| Case | Behavior | Final Lots | Fees USD | Realized PnL USD | NAV USD |
|---|---|---:|---:|---:|---:|
| B01 | Paid USD, next-open entry | 1000 | 0.0400 | 0 | 20019.9600 |
| B02 | Unpaid conversion; receivable is not spendable cash | 0 | 0 | 0 | 20020.0000 |
| B03 | Only0.0001USD paid; insufficient to fund entry | 0 | 0 | 0 | 20020.0000 |
| B04 | Both protection levels touched; stop-first | 0 | 0.0760 | -10 | 20009.9240 |
| B05 | Partial reversal closes20of1000lots; no opposite entry | 980 | 0.0408 | 0 | 20019.9592 |
| B06 | Partial stop then residual exit | 0 | 0.0472 | -2 | 20017.9528 |
| B07 | Compact retention, same B01accounting | 1000 | 0.0400 | 0 | 20019.9600 |
| B08 | Score retention, same B01accounting | 1000 | 0.0400 | 0 | 20019.9600 |
| B09 | Mutated future signal, unchanged past | 1000 | 0.0400 | 0 | 20019.9600 |
| B10/B11 | Two cutoff accounts, no future action | 1000 | 0.0400 | 0 | 20019.9600 |

One thousand lots are one modeled instrument unit at the declared0.001quantum.
Positive NAV relative to20000does not indicate profit: the numeraire changed.
B01 loses exactly its0.04USD fee from the20020USD opening NAV. Outstanding
positions/receivables remain represented; no terminal flattening or hidden loan.

## What Was Verified

- Every audit control reconciles all currency buckets and complete posting
  chains. Filled reports join controller order IDs, actual times, lots, prices
  and side; fee rows join report IDs and USD currency. Position lot/basis changes
  join the same financial operation, with realized PnL minus fee matching cash.
- Native/public histories agree across all24buffers, masks and declared shapes,
  are complete, include opening/grid/closing, and reconcile terminal state.
  Captured histories span16--35snapshots, not a return-performance experiment.
- Compact/score preserve all retained financial state, fill/command counters,
  lifecycle, controller state and requested histories. Audit omission is explicit;
  each non-audit controller records exactly three suppressed detail rows.
- B05/B09 keep different full requests and different suffix outcomes. Their
  twenty actual pre-cutoff snapshots and four audit rows match; B10/B11 add only
  their declared closing rows and agree with the same cutoff state. No future
  suffix is removed from the full-run comparison or replaced with an oracle.
- Actual nonempty getter arrays have independent readonly storage; dictionaries
  and nested audit rows do not alias. Public snapshot deepcopy/pickle reseals
  immutable buffers, including rejecting write re-enablement.
- Whole native/metadata/history packets, ownership proof and complete public
  reports are saved before financial-oracle assertions. No accounting assertion
  was relaxed and no cold recovery or extra account was needed for these eleven.

## Output, Work And Cleanup

217source/cold nodes and architecturePASS before staging; exact RECORD/origin/
twenty-capability handshakePASS before finance. Lane05has16commands,99.976365s
new command time plus35.084613s carried from earlier control lanes. Maximum
observed owned RSS281628672B. These include process startup/report/oracle costs,
not a standalone matching latency benchmark or a speedup claim.

Maximum observed163arrays,47855Braw header,83199Bcombined raw packet payloads,
12315Bstored encoded payloads, within unchanged256arrays/256KiBheader/4MiB
packet caps. Financial/public JSON caps remain256KiB/2MiB. Measured sizes do not
prove a universal static bound for arbitrary exception graphs. Earlier static
HELD certificates stay unchanged; this uses the approved prospective measured
admission with overflow/failure custody and fail-closed accounting.

Host cleanup checked177PIDs/2252protected files, archived/read back321synthetic
fixture files, and removed only native staging/pytest. Actual free-space change
was+9011200B. Combined01--05retained11100160B/32MiB;20480Bempty scratch-parent
metadata remains. Exact account packets, reports, receipts, source snapshots,
JUnit and both native wheels remain. No active environment/service was touched.

## Remaining16.6Work

Actual TA/carry coordinator integration on one capital owner, lossless long
audit, five730-day joint accounts, registered economic inference and remaining
visual/preset proof remain mandatory. These controls do not supply their
economics, calibrate market execution, or close16.7/16.8/CI/release.
