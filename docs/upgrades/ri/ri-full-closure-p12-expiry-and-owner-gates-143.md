# RI-12 — Q121 /143 expiry and owner-gate readback

The approved local candidate is `17e890f36e019fa13d68bc39f0e416d70a210f1a` on
`feat/ri-oma-q121-143-expiry` in `upgrade/local/ri-oma-q121-143-expiry`.
It composes Q121 `68451fe` with the previously qualified joint RI/OMA
policy. The producer's 163 sealed paths and
both source rosters verify. The three shared files merge cleanly. Q121 owns
native ingress and receipts, OMA supplies the pre-existing authority pattern
and the modeled policies, and RI owns cutoff and installed readback.

## Local expiry exit

The bare route now validates recorded product authority independently of
the order risk-plan branch and before native import. Typed and mapping guard
ordering follows the same contract, including the pooled-cross refusal when
its plan is absent. The import fence reproduced three omissions before the
fix and passes all four authority cases afterward. Each installed role now
has zero bare omissions, zero native dispatches and 16 authority refusals
across the four guard and four omission combinations. The valid retirement
and ordinary expiry routes retain their admitted outcomes.

| Verification | Result |
| --- | --- |
| Source with the exact combined native wheel | 17 cases passed |
| Direct installed wheel and sdist-rebuilt wheel | 237 passing tests each, identical IDs and identical core wheel bytes |
| Rust engine, product lifecycle and recorded orders | 1,095 passed and 12 ignored |
| Original producer checkpoints | Six per installed role, including two /143 funding checkpoints |
| Q121-only /143 native with the composed core | Expiry guards pass, legacy spot passes, both OMA opt-ins refuse |
| Sealed Q121-only core with the owner patch and its native wheel | 17 expiry regression cases passed |

The checkpoint witnesses preserve original clocks, native cash, payments
and the correction suffix. The quota and maintenance controls retain
their scoped modeled results. RI/APF still observes expiry and correction
records at the original cutoffs. The two-file producer patch passes
`git apply --check` on the exact Q121 base. The proof also changes
only the intended module in a fresh installation of the producer's
sealed wheel and reruns the expiry suite with its exact native wheel.
The first producer-only runner passed the patch check but supplied
pytest a tuple. The corrected runner used a fresh installation.
Q121 owns adoption on its branch and the affected follow-up qualification.

## Owner inputs still open

| Gate | Readback and submission needed |
| --- | --- |
| RI-05 | The registered native close-account and development observer controls retain their scope. Q121, QMS and the account custodian supply the broader native account and observer manifests with grant and clocks, the original 250 USD fill and the raw cutoff-24 frontier. |
| RI-06 | The direct-target fixture and bounded reactive transport joins remain available. WFO/Mode 5 supplies the signed capture, request, trial, fold and terminal-result identity join and the authorized labels. |
| RI-07/08 | The registered Mode 4 development result retains its scope. WFO, portfolio and strategy owners supply the actual decision and maturity clocks and the incumbent/challenger on one capital, horizon, cost and opportunity roster, including refused, expired, skipped and failed origins. RI-10 remains plan-only. |
| Custody | Rebuilt /141 and applied the sealed /142 and /143 overlays through 544,574 indexed paths. The registered index contains zero exact aliases for 15,988 missing and three changed originals. The guide and workstation custodians supply exact bytes or signed dispositions by path. The producer-wide index remains separately owned by Q121. |
| RI-F | The frozen protocol has ten unbound fields, zero booked looks and zero outcome reads. Data and access owners supply the manifest, untouched attestation, scope, current grant and cutoff. The independent reviewer, authoritative operator and ledger must be bound before a separate one-look decision. |
| Delivery | The 29 release decisions remain with the owners in the register. Exact candidate adoption and evidence precede CI, merge and release approvals. |

The custody verifier was adjusted for the historical /125 multi-layer
record and /136 tooling overlay. Its retry revalidates both layers and
the complete chain. Twelve registered readiness and evidence records
were rehashed. Owner-authorized originals remain required for the open evidence gates. Cleanup rechecked
130 protected paths and recovered 823.54 MiB of
observed free space. Exact wheels, sdist, logs and negative evidence remain
in custody. A rerun uses clean offline installs.

[Machine receipt](ri-full-closure-p12-expiry-and-owner-gates-143.json) ·
[RI acceptance](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s13) ·
[Frozen confirmation protocol](ri-confirmation-protocol.json)
