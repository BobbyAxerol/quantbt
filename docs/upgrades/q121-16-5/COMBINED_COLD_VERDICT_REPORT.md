# Q121-16.5 - Complete Cold Verdict And First Divergence

## Result And Boundary

**Diagnosis complete; qualification remains FAIL_RETAINED.** Owner approval of
the [proposal](COMBINED_COLD_VERDICT_DIAGNOSIS_PROPOSAL.md) and
[registration](COMBINED_COLD_VERDICT_REGISTRATION.md) authorized this diagnostic
after `82b41d1`, not a source fix or suite rerun. No Python/Rust source, oracle,
fixture or expectation changed. No engine/account/native execution, pytest,
market-payload read/decode, build, network, optimizer, CI/release or phase16.6.

The unchanged synthetic golden was reconstructed under native-import,
execution and retained-read guards. Its full packet manifest SHA256 is
`3e99b2d45241fb27c8e08273735aaab4335fadacce63389a113c10b36db692ae`,
identical to the failed pure attempt. Request identity and synthetic provenance
also match; this is not an actual-native account result. All 1,283 source pins,
historical identities and 11 predecessor evidence hashes reconcile.

The full verdict, durably saved before any assertion about its status, is:

```json
{
  "case_id": "D04",
  "manifest_sha256": "3e99b2d45241fb27c8e08273735aaab4335fadacce63389a113c10b36db692ae",
  "native_execution_authorized": false,
  "output_admission": "HOLD_OUTPUT_BOUND",
  "reason": "combined oracle: terminal native cash/principal/fees equation",
  "status": "FAIL_CLOSED"
}
```

See [machine facts](combined_cold_verdict_result.json) and
[cleanup](../../maintenance/Q121_16_5_COMBINED_COLD_VERDICT_CLEANUP.md).

## Root Cause

The first failing assertion is at
`tools/q121_runtime/limited165/combined_oracle.py:478`:

```python
sum(values[:3]) == expected_cash[c] and values[2:] == _ZERO[2:]
```

`_ZERO` is a tuple, defined at line22. `_ledger` explicitly creates each
`wallet` value as a **list** at lines389-390 and only updates its elements.
Therefore `values[2:]` is a list while `_ZERO[2:]` is a tuple. Python returns
`[0, 0, 0, 0, 0] == (0, 0, 0, 0, 0)` as False. For any nonempty wallet this
conjunct rejects even an all-zero locked/debt/claim tail. This is a **research
cold-oracle type bug**, not a demonstrated financial-engine/accounting bug.
The source-based type diagnosis does not run a patched oracle.

The independent arithmetic agrees with the literal fixture:

| Currency | Opening counts | Fill changes | Terminal counts |
|---|---:|---:|---:|
| Quote, currency0 | 1,000,000 | -12,000 -8,000 | 980,000 |
| Base, currency1 | 0 | +6,000 +4,000 | 10,000 |
| Unused currency2 | 0 | 0 | 0 |

Currency quantum is0.0001; fills are6,000 and4,000 lots of0.0001 at price2.
Quote value goes100 ->98; one acquired base unit is marked2, so NAV remains100
in this zero-fee synthetic control. Locked/principal/interest/receivable/payable
are all zero. Cash equalities hold; only list-versus-tuple tail comparisons
fail. The prior terminal-journal reconciliation is reached and passes before
this assertion. No claim is made that later history/package/risk branches pass.

`HOLD_OUTPUT_BOUND` remains a fixed base label, not the demonstrated cause.
The separately open transitive report/atomic reason source closure is unchanged.

## Support And Remaining Work

Current qualification is still **111 PASS / one FAIL / 55 NOT_RUN**, with
138 prior PASS separately reused. No new pytest cases or qualification PASS
were created by this diagnostic. Architecture/final certificates remain NOT_RUN.
The full verdict and inline diagnostic command are retained losslessly, with
the command hash and exact source/evidence references; there is no new source
file or duplicated full pin table.

The [proposed repair](COMBINED_COLD_ORACLE_TYPE_SUCCESSOR_PROPOSAL.md) is not
implemented: normalize the comparison's representation, preserve all monetary
and zero-obligation checks, add a focused regression, then qualify the failed
and unrun obligations under a fresh admission. Further defects may emerge;
finding this first divergence is not a promise that whole-packet tests pass.

## Cost And Cleanup

Diagnostic including preparation **5.003573s**, peak RSS **208,777,216 bytes**;
cleanup **0.978904s**, final metadata allowance2s: upper **7.982476 / 15s**.
Current grant upper **53.431643 / 90s**, source upper **819.959015 / 900s**;
all old costs and FAIL receipts retained, no new30/90-second allowance. Native
execution debit remains577.6772434144054s. Every guard reports zero denied
operations/native imports/financial calls and zero retained-payload opens.

Host cleanup PASS:166PIDs,1283pins,11oldhashes,two current files, zero busy
owners. Removed only45,056 allocated bytes of registered synthetic scratch;
observedfree+57,344B is not an additive second saving. Scratch zero. Three
current evidence files occupy exactly16KiB, within forecast. Combined retained
**2,322,432 / 2,359,296 bytes** and phase nonraw **64,720,896 / 100,663,296 bytes**
after cleanup receipt. Source/data/private alphas/artifacts/environments and
all old receipts remain intact. Q121-16.5 stays OPEN.

Final read-only custody reconciles1283sourcepins/11oldhashes/threecurrenthashes
and the lossless inline command. Scoped documentation links/anchors and
whitespace checks PASS. These checks are not a suite rerun. The unrelated
pre-existing owner edit in the unified plan stays outside staging.
