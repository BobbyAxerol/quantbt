# Source Revision And Information Rights

The package coordinator consumes canonical source effects; it is not a second
correction or accounting authority. This document describes current supported
behavior, not an automatic historical dependency-restatement service.

| Source | Dependency / Current Handling | Executable Witness |
|---|---|---|
| Actual fill or fee revision | Existing financial source IDs/revisions append canonical effects; original traces stay retained. Package effects are folded once by delivered report IDs, and a resource allocation cannot spend its source twice. | `tests/accounting_q12104/test_native_hardening.py`; package net-output and delayed-resource tests |
| Funding correction | Separately supplied entitlement/payment/correction remains a carry fact; no inference that corrected fills manufacture a new payment. Difference posts once without rewriting the earlier prefix. | `tests/carry_q12105/test_native_carry.py::test_late_funding_correction_posts_difference_once_and_never_rewrites_prefix` |
| Borrow/rate/recall | Quota, collateral assessment, debt, interest and received recall metadata retain their clocks. NAV solvency does not remove a due-currency shortfall. | `tests/packages_q12111/test_public_financial_packages.py` |
| Market/FX snapshot | Deliver only the actual source delta, preserve newer received facts, and explicitly rebase approved risk currency. Unrelated carry cannot copy hidden prices or overwrite a newer risk packet. | Native `orders/packages_v1/frame_delta.rs` tests; `test_risk_recovery.py` |
| Risk snapshot | Causal packet ordinal prevents an older delayed receipt replacing a newer known risk request. | Native `account/carry/orders/packages/atomic_tests.rs` |
| Hedge mandate | Versioned explicit factor/target; client applies at receipt, native at availability. Old working/cancel-pending commitments must be reconciled; original primary demand remains unchanged. | `test_public_prefix_and_sharing.py` |
| Firm quote | Eligibility and consumed capacity are keyed to quote identity; duplicate publication does not replenish capacity. Receipt and physical revocation remain distinct. | `test_public_atomic.py` |
| Transfer/redemption claim | Claims are not spendable proceeds. Dependent actor waits for the actual completed event and its receipt. | `test_public_financial_packages.py` |

If a later canonical correction invalidates an already used resource budget, the
coordinator does not silently re-run old decisions or borrow opening cash to hide
the mismatch. Further incompatible allocation fails closed. A caller requiring
restated dependent funding/settlement/reward facts must provide approved linked
revisions; separately sourced terms are not rewritten by a guessed formula.

Checkpoint proofs here cover independent native state before/after a package
commit, including full precommit faults and postcommit poison. This is not a
claim of portable persisted full-strategy/WFO recovery. Downstream APF archive,
replay and installed artifacts retain their own Q121-13/14/15/16 gates.
