# Q121-16.6 - Helper Scope Cause And Narrow Repair Design

## 1. Status And Scope
**CAUSE_IDENTIFIED_BY_STATIC_SOURCE_REVIEW / FIX_PROPOSED_NOT_IMPLEMENTED.**
The owner approved identifying the precise helper/reference behind the saved
hold and proposing a justified narrow repair. This review reads source and
existing evidence only. No checker, test, harness, Rust or production repair;
no diagnostic rerun, suite, native import, account, build or16.7activation.

## 2. Baseline And Identities
Baseline local commit `d393d25`, following `9541688`; branch
`feat/v1.2.1-economics-apf`, core1.2.1/native0.4.4. The unrelated owner change
at implement.md35941 is preserved and excluded from the task commit.

| Source/evidence | SHA256 read in this review |
|---|---|
| quantity_contract.rs | `f2d0a7b6ab4b70e4508bdd7d0bc6b47b0c2d022a0ae93aba41d7a75217354b4c` |
| controller_error_routes.py | `fdec4ffd2811070399b5f4d7716fe3afa90bdc06ecddb6b2b2bc9294ab528ffe` |
| controller_bound_errors.py | `41e6db8e1361c3e1f3c74ae15cb0a9a0f6f83c12aca6e87da0ce3162cf80f859` |
| Saved diagnostic.json | `0ff69a9aa855c9d5027d316e88231732d676293d177a9fe42e5552e390ba0996` |
| Original host-cleanup.json | `6579d466687a54ef560396d96af0155c49093f31de88e7da55684207fe924237` |

The quantity source hash equals the existing numeric-contract witness, not a
new edited Rust candidate. Selected hashes were read again; this review does
not claim another execution of the full1524-pin verifier or wheel qualification.

## 3. Planned Versus Actual
| Approved obligation | Actual result |
|---|---|
| Locate reference behind saved privacy hold | Identified local `invalid` declaration at quantity_contract.rs649 and use657. |
| Establish its role from source | Boolean predicate in `PricePolicyV1::validate`, not a forwarding helper. |
| Explain first failing predicate | Global identifier-name guard at controller_error_routes.py252--257 rejects it. |
| Propose narrow repair and negative tests | Documented below and in linked successor proposal; not implemented. |
| Preserve evidence/economics and approval boundaries | No source or runtime changes; original FAIL remains. |

## 4. Exact Source Trace
`controller_bound_errors.source_error_domain` sorts the source pins.
`controller_error_routes._authenticate` preserves that order when constructing
the source mapping. In `_audit_sources`, the global loop runs before the
17-site records and tests every non-test identifier named `invalid` or `bad`
against a set of engine helper paths. It does not first establish that the
identifier refers to one of those helpers.

The domain source contains:

```rust
pub fn validate(self, value: ExactDecimalV1) -> NumericResult<ExactDecimalV1> {
    let invalid = match self.domain {
        // Each arm produces a boolean from the declared price domain.
        // Full original body remains in quantity_contract.rs649--656.
    };
    if invalid {
        return Err(error("PRICE_DOMAIN", "price"));
    }
    Ok(value)
}
```

This is an abbreviated illustration, not a compiled fixture or modified source.
The actual arms are `<=0`, `<0`, `false`, and an optional-bounds predicate.
`invalid` is an immutable local boolean at649, used as an `if` condition at657.
Neither occurrence is `invalid(...)`, an import, a function value or an alias.
The file is outside all `ENGINE` helper scopes, and outside a test module at
this point. Therefore `covered=False` at the declaration; line257 raises the
exact saved `HELD_HELPER_REFERENCE_OUTSIDE_AUDITED_PRIVACY_SCOPE`.

This first-predicate explanation is a static source derivation, not another
instrumented execution of the classifier. The prior diagnostic is the runtime
witness of the named hold; it did not capture a path/line.

## 5. Authority And Economic Meaning
The false positive is in the research source checker, not in native price
validation. `PricePolicyV1::validate` can return a real numeric error, but its
local boolean is not a producer of an arbitrary `FinancialErrorV1::InvalidInput`
argument. The literal numeric pair `PRICE_DOMAIN`/`price` must remain covered by
the existing numeric census. Do not remove the file from that census or from
the generation/unsafe/macro guard.

The certificate's `source_authenticated=False` does not by itself establish a
source hash mismatch: its current try block combines authentication with
structural analysis, and sets the flag only after both complete. The identified
blocking predicate is the name-only scope guard. No accounting, valuation,
margin, fee or economic result is newly tested or disproved here.

## 6. Tests And First Divergence
No new tests were collected or executed. The original29PASS/1FAIL,17NOT_RUN,
743verified reusedPASS and772current distinct validPASS remain unchanged.
The failing node remains the first route test. The full reason was saved by
the separately approved6.938111s diagnostic, not by a successful suite retry.
Aggregate export and architecture remain NOT_RUN for this failed tranche.

## 7. Proposed Repair
Add a small structural witness for this one known non-helper binding: verify
the pinned file, enclosing `impl PricePolicyV1`/`validate` signature and exact
boolean-producing body, then identify only its declaration and condition-use
token positions. Record them as non-helper local-binding evidence. All other
out-of-scope `invalid`/`bad` references must still hold.

Do not exempt a file, every `let invalid`, all non-call uses, or identifiers
merely sharing the name. Unknown/new helper calls, escaped function values,
aliases, shadowing or changed bodies still require proof or remain HELD.
Add path/line/symbol/context to future failure diagnostics and retain full
certificate output before assertions. No general Rust name-resolution claim.

## 8. Resources And Cleanup
This review created no runtime lane, consumer, scratch, cache or environment;
there is nothing new to delete. Original cleanup and FAIL evidence remain.
Read-only disk observation:10147598336availableB and6180597free inodes, above
the existing reserve. No reclaim amount or speedup is claimed.
The old180s execution grant expired at16:16:53UTC; its charged84.138188736s
and historical217.582469s remain unchanged. This approval does not renew it.

## 9. Compatibility And Reuse
No public API/default or exact wheel change is needed for the proposed checker
fix. No Rust rebuild is proposed. The29shape tests do not call `_audit_sources`,
but `controller_batch_capture.parse_message` imports `_enum_variants` from the
same module. Reuse must authenticate that dependency and its globals as well
as the unchanged test/source/runtime evidence; a changed module hash cannot
simply be ignored. Any affected proof is invalidated and rerun explicitly.

## 10. Remaining Debt And Limits
Identifying this false positive does not certify the17forwarding sites or
unexecuted ingress tests. Lowering/transport, getters/adapters, attachment,
I/O/OOM/panic/unknown exceptions and full native output readiness remain HELD.
The original failure is not rewritten as PASS. No other future gate is assumed
to pass after this proposed change.

## 11. Next Decision
Approve the bounded [checker successor](PACKET_B_HELPER_SCOPE_SUCCESSOR_PROPOSAL.md)
to implement the structural witness and adversarial tests, then qualify only
the affected/missing source proofs. Fresh execution requires that new grant;
native accounts and Q121-16.7 remain outside it.

## 12. Review And Rollback
Parent performed static source review; no independent native review or new
qualification certificate is claimed. No executable source changed, so rollback
for this tranche is documentation-only. A future checker repair must have its
own immutable successor seal and retain the predecessor source/receipts.

## 13. Traceability
Plan:[Q121-16.6](../../../upgrade/implement.md#q121-16-6).
Guide:[13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-13),
[14](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-14),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[APF32](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v13-apf),
[governance35](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v13-governance).
Predecessor:[composition report](PACKET_B_ERROR_COMPOSITION_REPORT.md).
Machine facts:[packet_b_helper_scope_review.json](packet_b_helper_scope_review.json).
