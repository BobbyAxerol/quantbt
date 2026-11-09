# Q121-16.4 Pilot Input Readback

Status: PASS_INPUT_SCOPE_ONLY / FINANCIAL_ADMISSION_UNCHANGED.

The [registered input protocol](PILOT_INPUT_PREFLIGHT.md) remains separate and
byte-identical to its entry hash. Actual outcomes are recorded here, not appended
to the entry-pinned protocol. This does not approve the [financial pilot](PILOT_ADMISSION.md).

## Actual Readback

`pilot-input-readback-01/receipt.json` records PASS_INPUT_SCOPE_ONLY, unchanged
source pins, 1.924 seconds and observed child peak 210,169,856 bytes. Exactly
three January ZIP/member/checksum identities are reverified against the existing
review, with no duplicate raw pack: 240 spot rows, 240 perpetual rows and 30 rate
records over the ten-day source scope. Twenty funding timestamps are off nominal
00/08/16 boundaries. No timestamp is rounded.

At the fixed decision, the prior completed spot close is `3828.27000000` USDT
and perpetual close is `3826.21`. The last three eligible rates retain exact
source times and values:

| UTC source time | Decimal rate |
|---|---:|
| 2022-01-02 00:00:00.028 | 0.00003876 |
| 2022-01-02 08:00:00 | 0.00002263 |
| 2022-01-02 16:00:00 | 0.00006714 |

The next rate is at 2022-01-03 00:00:00.010, value `0.00006973`. It is ten
milliseconds after midnight and after the decision at midnight plus one ns,
so it is explicitly absent from the permitted decision view. These are modeled
calc-time availability rights, not a claim of observed publication timing.

The separate entry-open facts are spot `3807.03000000` and perp `3804.58`;
exit opens are spot `3137.39000000` and perp `3135.25`. All four are on the
proposed 0.01 grid without rounding. They are not visible at the earlier
decision and are not claimed to be fills, BBO or venue marks.

The known basis is negative. Consequently the registered positive-basis rule
does not activate entry for the two basis/carry recipes in this fixed week.
Do not move the week, force an entry or call their flat behavior a borrow/
hedge/campaign-activity certificate. The funding recipe's direction input is
defined, but actual orders, fills, NAV and financing behavior remain unevaluated.
Behavioral financial coverage still requires the separately admitted literal
controls and subsequent long campaigns; source readiness alone is insufficient.

| Artifact under `.maturin/q121-16-4/attempt-001/` | SHA-256 |
|---|---|
| `pilot-input-readback-01/inputs.json` | `10977e9f03e31173caf30817523dcd4a344f21c96c3f8fcb9681e942fdecf4a8` |

Permitted-view digest:
`0e6fda563a401b178a694e9dd6fb6d7f14cba0683ec46bd14fefd03f78b4f750`.
This is distinct from the source-scope/custody hashes, which include later facts.
The entry receipt preserves the exact executed command, not only an intention
to prepare data. Financial executions, requests and optimizer attempts are zero.

The financial recipe, modeled capacity/credit/risk and option/receipt dispositions
still need the separate owner decisions already submitted. No new approval is
inferred here and no earlier financial result is rerun or reclassified.
