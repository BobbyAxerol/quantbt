# Q121-14 Static Review And Regression Ledger

Reviewer: separate read-only delegate `01a1b335-5f59-7e93-98c3-0efbec8cf916`.
It did not execute code, tests or builds. Main implemented fixes and owns
runtime verification. This is not the final independent release review.

| Finding | Current Repair | Regression |
| --- | --- | --- |
| Later native NAV paired with an earlier unrelated request | Explicit `capture_financial_execution` creates a frozen request/result witness around one existing QuantBT endpoint invocation. Projection accepts no free result/request pair; exact request digest and currency mapping are checked. | `test_later_native_nav_cannot_be_backdated_with_an_unrelated_request` |
| Different opening/capital/market/fidelity bindings still allowed positive financial claim | All binding differences remain visible; any difference prevents positive financial reconciliation. | `test_incompatible_replay_bindings_do_not_certify_financial_reconciliation` |
| Bridge attached to wrong candidate or future dossier | Both binding maps, candidate code/params/scope/units and knowledge cutoff checked before attachment. | `test_bridge_cannot_be_attached_to_wrong_candidate_or_future_dossier` |
| Normalized training/evaluation plans differed | Reporting/risk currency, clock, frequency, normalization and annual convention must match. | `test_training_currency_contract_must_match_even_when_both_panels_are_valid` |
| Comparability calendar block bypassed by research | Calendar/frequency compatibility enforced before aligned research arrays are built. | `test_planner_calendar_block_is_enforced_before_research_math` |
| Candidate cap ignored existing candidate capital | Cap enforced on the final funded weight, not only insertion size. | `test_final_candidate_weight_cap_includes_existing_capital` |
| Undefined log unnecessarily blocked simple-return contribution | Log-only invalidity stays local to log outputs; terminal loss stays in the solvent simple-return mixture. | `test_terminal_bankruptcy_only_blocks_logs_not_solvent_simple_portfolio` |
| Follow-up: raw bridge Record could keep positive claim after observed binding changed | Semantic validator reconciles both maps, differences, claim vector, blockers, discrepancies and completeness. | `test_raw_bridge_record_cannot_preserve_positive_claim_after_observed_identity_changes` |

Additional main review found clone-induced regularization/budget bias. The
research comparator groups declared lineages/exact train clones; covariance
regularizes unique train return paths then lifts clone columns. Split aliases
cannot create artificial decorrelation or extra group budget. Signed negative
hedges remain distinct and their risk contributions are not clipped.

The [phase report](phase-report.md) records actual final test/source status.
Test names above are mapping references, not claims of independent economic
experiments. Earlier failed receipts remain unchanged. No source admission,
market impact, live venue or final installed-release certificate is inferred
from this static review.
