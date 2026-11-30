# Recorded cumulative corrections on working orders

The public Rust recorded-orders route now applies authoritative corrections
to working cumulative orders in the admitted spot and linear reduction
profiles. The native transaction adjusts the true position or inventory,
the correction fee delta and the live reserve together. It derives the
required reserve from the remaining executable lots and the declared order
terms. If the reserve cannot be funded, the original state remains in effect.

A later cumulative observation with the same positive total and no financial
operation publishes one confirmation. Its original identity and receipt clock
survive exact retries and restore. The underlying monetary fill remains the
target of an authorized correction. A new original monetary fill must follow
the committed confirmation in sequence and economic time. When a correction
targets an older economic snapshot, its original fill quantity and cumulative
total must remain unchanged. The correction can update its price and fees.

| Native fixture | Expected ledger and lifecycle |
| --- | --- |
| Spot correction from one lot to two, with two of four lots still working | Quote Available 602, quote Reserved 202, base 2. The remaining two lots later fill and end at 604, 0 and 4 respectively. |
| Spot bust and reserve recheck | Available 697, Reserved 303 and base 0 on a funded bust. The unfunded attempt preserves Available 0, Reserved 202 and base 1. |
| Reprice and reduce the fee of a historical spot fill | Effective quote balance 98,085 and base 200. The working variant reserves 1,000. The terminal variant reserves zero. |
| Two physical linear owners under isolated and pooled cross | Net amounts −8 and +5. Fees are 3 each. Both closed actions produce net −3, allocated fees 6 and win rate 50%. |
| Pending client receipt after the linear correction and later fill | At time 35 only the second owner is closed. After delivery at time 38, both owners qualify. The nonfinancial report contributes no fill or fees. |

The installed core requires the native runtime capability
`order_recorded_cumulative_working_correction_v1`. Original typed request
identities are preserved for recorded checkpoint readback.

The predecessor differs from the expected result on 18 of the 20 new
controls, including successful corrections and guarded refusal cases.
The source, directly installed wheel and installed wheel built from sdist
each pass 377 selected tests, including all 230 cases from the preceding
qualification. Fresh processes read five current checkpoints and one
terminal confirmation from the previous release candidate. The restored
owner accounts separately for inherited fills and actual suffix work.
Current typed and component ingress and the empty recorded stream refuse
a mismatched predecessor native wheel.

The Rust engine passed 1,035 tests with 12 ignored. Product accounting
passed 47. Temporary test and build directories were removed. The two
byte-identical wheel paths now share one file, returning 2,363,392 bytes
while retaining both verified paths and their hashes. The historical
full-custody disposition remains open.

Downstream cumulative amount restatements, arbitrary liquidity and
venue receipt authority, general outcome/import/restore, and native
margin, partial execution, async, FX and hedge outside the tested profiles
remain open. Sections 16.7 and 16.8 remain open. The older Rust boundary
still lacks evidence. Nautilus remains opt-in for owned stops. OHLC and
OLHC remain declared simulation paths. CI and release await approval.
[Structured result](recorded_cumulative_working_correction_result.json)
