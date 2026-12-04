# Recorded-Policy Retention Oracle Recovery

R04 score returned a complete native/public packet, NAV19,986, four original
fills, actual entry/exit5/5, quote19,986/base0, anchor520/5. Its original command
failed only when the audit-only wallet-journal walker was applied to a score
result. The native retention contract intentionally omits audit postings and
order report arrays; retained terminal accounting, counts and contingent state
remain authoritative. See account/native_currency/transaction.rs:669 and the
previous qualified relative-expiry retention oracle. Do not change production
retention, manufacture rows or rerun the account.

Narrow successor: audit retains full posting/fill/fee/command checks. Score/
compact require the optional journals/report arrays to be absent, compare actual
terminal wallet/NAV and entry/exit/fill counts with declared source arithmetic
and the matched R02S audit account. Per-fill identity/fee chronology/commands
are explicitly NOT_RETAINED for those profiles, not copied from inputs or
claimed as observed. Infer aggregate fee residual only under this spot/no-flow
fixture and join to matched audit; no generic trade/return metric is invented.

Cold positive/negative tests read original R01/R02S/R03/R04 packets, mutate
NAV/cash/retention shape only in separate synthetic namespaces, and must reject
them. Reuse unaffected42source/fixture witnesses; no source/core/native/request
change. Persist a new cold recovery receipt and R04 audit without rewriting its
FAIL. Only after source/cold/architecture gates PASS may the eight unused
requests continue. Same deadline, caps, thirteen financial invocation ceiling,
and full-failure cost ledger. No account/optimizer/build/network/CI/release.
