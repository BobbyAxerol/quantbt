# Intrabar Entry Margin Policy V1

This additive policy belongs to the existing `intrabar_bracket_v1` execution
contract. It changes entry capacity, not the intrabar price path, fill policy,
maintenance requirement, sizing or account owner.

```python
from quantbt import EntryMarginPolicy, ExecutionContract

contract = ExecutionContract.intrabar_bracket(
    entry_margin_policy=EntryMarginPolicy.POST_ENTRY_FEE_V1,
    close_on_last_bar=False,
)
```

Pass this contract through the existing intrabar reference, kernel, session or
prepared route. Do not silently substitute a legacy contract when a selected
backend does not support the requested policy.

## Admission

For the actual proposed positive quantity `Q`, execution price `P`, multiplier
`C`, leverage `L`, one-way fee rate `f` and margin buffer `b`:

```text
fee = Q * P * C * f
required_initial_margin = Q * P * C / L * (1 + b)
post_entry_fee_v1: admit only if equity - fee >= required_initial_margin
legacy_pre_fee_v1: historical predicate uses equity before the proposed fee
```

Quantity/tick constraints and actual slippage are resolved before this check.
A rejected entry commits no position and charges no entry fee. For a reversal,
the already executed reducing exit and its fee remain committed; the replacement
entry is checked against the equity actually left. This does not require an
otherwise valid reducing exit to restore initial margin, and does not override
genuine maintenance failure or insolvency handling.

With capital 1,000, leverage 1, quantity 10, price 100 and fee 0.0004, legacy
leaves equity 999.6 against IM 1,000. The corrected policy rejects, keeping
equity 1,000 and no position. Quantity 9 is admitted, leaving equity 999.64.
Fee-zero equality remains admissible.

## Identity And Compatibility

- The frozen default is `legacy_pre_fee_v1` for historical reproduction. Its
  field is omitted from `ExecutionContract.to_metadata()` to preserve existing
  serialized identity. This is not a certificate of fee-inclusive capacity.
- Corrected metadata includes `entry_margin_policy="post_entry_fee_v1"`.
  Metadata round-trips and prepared request/cache fingerprints distinguish it.
  Unknown policies and corrected requests on unrelated engine contracts reject.
- Native request codes are 1 (legacy) and 2 (corrected), under
  `NativeIntrabarRequestCore.entry_margin_policy_schema_version() == 1`.
  Python preparation rejects unsupported native surfaces before constructing a
  corrected request, including cache-hit and one-shot routes. A wheel version
  string alone does not prove this capability.
- The Rust multi-TP profile always uses the corrected admission policy; it
  cannot opt out. Its builder order does not change the resulting request
  identity. Public multi-TP transport is a separate qualification obligation.
- Old wheel/default output shapes are not silently changed. Corrected native
  output identifies the effective policy. Final native-wheel/installed parity
  must be established on the exact artifact before a public native claim.

The [bounded native qualification](../upgrades/q121-16/INTRABAR_ENTRY_MARGIN_NATIVE_REPORT.md)
now covers source-core plus an isolated exact wheel on 61 native executions,
including facade/prepared and retention/ownership controls. It does not replace
final installed-core-pair or WFO qualification. If effective native policy does
not match the requested contract, the adapter raises and preserves the original
payload on `quantbt_native_intrabar_output`; `quantbt_execution_complete=True`
means native returned, not that accounting/policy reconciliation passed. Do not
rerun a completed financial call merely because public adaptation failed.

The policy does not shrink sizing automatically. An allocation that consumes
all initial-margin capacity before fees can therefore reject; inspect rejection
counts and reserve costs explicitly instead of treating inactivity as robustness.

This policy does not by itself certify full chronological execution, all
protection/liquidation interactions, venue fidelity or WFO continuity. See the
[P0--P3 plan](../../upgrade/implement.md#q121-16-7-execution-p0-p3) and
[qualification report](../upgrades/q121-16/INTRABAR_ENTRY_MARGIN_REPORT.md).
