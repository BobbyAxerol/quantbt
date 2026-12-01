# RI follow-on phase 4 — Realized exposure and a matched reference

**Ready for local review.** Steps 16–20 qualify an opt-in read through
`QuantBTDiagnostics.analyze_regime_mechanism`. The original W01
cash-funded and financed accounts start at 1,000 USD and end at 992
and 988 USD. The −4 USD difference matches financing interest paid.
The fee and funding differences are zero. The existing APF owner
supplies the canonical account returns and PnL.
[Phase plan](../../../upgrade/implement.md#ri-follow-on-p04-exposure-reference) ·
[Machine receipt](ri-follow-on-p04-exposure-reference.json) ·
[Public usage](../../diagnostics/RI_QUICK_PREFLIGHT.md#matched-exposure-reference)

| Check | Observed |
| --- | --- |
| Actual exposure clocks | Opening positions are flat. Spot lots are held on [5, 30) and perp lots on [6, 31). Each measures 50 lot-ns in its own instrument unit. An independent control also verifies carried opening activity. |
| Cash and financing | The financed account carries 100 USD principal from clock 2 to 42. The last 11 ns occur after both positions close. The cash series retains its recorded opening and missing interval coverage separately. |
| Monetary attribution | The original coarse valuation spans both elapsed states. The −12 and −8 USD account amounts stay unallocated to states. Fine marked notional and direct gross history remain unavailable on those original cases. A marked control verifies the scoped net PnL per quote-hour formula. |
| Reference and feature support | Original Mode 4 C0/C1 have zero mean and terminal difference across all 153 matched periods. A missing reference retains raw candidate economics. The separate median-fit control keeps sparse and out-of-range cells visible and checks current training grants. |

The falsification criterion rejects a financing-only interpretation if
the position-time differs or the account difference exceeds the booked
financing difference. The report records a descriptive abstention
for policy choice on this sample.

The /54 source passes 71 tests. On terminal Q121 /55 `cb9209d`, source,
direct wheel and sdist-rebuilt wheel each pass 71 tests and reproduce
both original readbacks byte for byte. The exact final source is
`13eb123f9eac5d7b6b5adbc16d3d07992c4431f6`. Each installed artifact
contains the same 801 verified package members. Both custody checks
left zero scratch and freed 43,511,808 and 103,067,648 observed bytes.
Every check is read-only against the original accounts.

| Review item | Remaining work |
| --- | --- |
| Technical debt | RI supports explicit same-currency matched accounts, witnessed step marks and a fixed development median. Further feature transforms and account profiles need qualified tuples. |
| Evidence gaps | Q121 owns original fine marks, full cash intervals and direct gross attribution for this archive. The in-flight zero-hold correction stays with the native owner. It shares posting and lifecycle concepts without changing the exact frozen W01 facts. |
| Approval | The verified local scope requires no further decision. Phase 5 has advance approval. New native runs, data permissions and policy use retain their separate gates. |
