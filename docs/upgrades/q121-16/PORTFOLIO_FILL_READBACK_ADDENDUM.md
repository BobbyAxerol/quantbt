# Portfolio retained-fill readback addendum

25 November 2026 UTC. Supplements the
[conditional/portfolio report](PORTFOLIO_CONDITIONAL_AUDIT_REPORT.md) and its
[structured result](portfolio_conditional_audit_result.json). Source, exact
artifacts, defaults and all135 physical API-call counts are unchanged.

After the completed host two-read cleanup, an additional zero-account cold gate
checks all52 retained target-helper fills from14 original Rust portfolio
returns. Each fill must have the eligible closing bar, expected symbol and side,
positive quantity, literal slipped close price and one-way fee. The roster has
unit contract multipliers and zero funding. Independent rational arithmetic
uses `close * (1 + side * slippage)` and `qty * price * fee_rate`; each bar/symbol
sum must equal its literal accepted target delta. Split close/open reversal
fills are checked individually and then reconciled to the same target delta.

All52 pass. Together with154 event/intrabar retained fills already checked,
this covers all206 retained fills in the original132 complete returns. The20
other portfolio results retain no fill audit; their complete position/equity/
fee paths remain checked and no synthetic fill or episode source is invented.
Modeled risk liquidation is not converted into an unrecorded ordinary fill.
The original cash/account and unavailable-outcome boundaries remain unchanged.

Evidence is retained under the same private lane:
`portfolio-conditional-audit-01/late-portfolio-fill-readback.json`, its exact
original packet hashes, `late_portfolio_fills.py`, `entry-late-portfolio-fills.json`
and `commands/late-portfolio-fill-readback/{intent,command.log,receipt}.json`.
An exploratory display reader's scalar `fill_count` conversion TypeError is
preserved in `late-read-preparation-failure.json`; it occurred before numerical
checks and made zero financial calls. The18 original guarded FAILs stay.

This append-only gate creates no scratch/installed target and performs no new
account, native execution, build, optimizer or financial replay. Both disposable
roots remain absent; its empty cleanup inventory is recorded in the receipt.
`closure/post-validation.json` joins this result to the completed protected
custody without rewriting the original sealed report or result. Original
181selected/3accepted limits/126OPEN,16.6 and R05 remain unchanged; noCI/release.
