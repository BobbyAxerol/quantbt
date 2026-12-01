# RI-12 — Q121 /91 owned amendment producer handoff

Q121 `3af7944` follows `e18b584`. Its only executable source change
since /90 is `FinancialActionPlanV6.validate_request`. That preflight
admits an amendment denominated in lots only when the request includes
an earlier declared reduce-only placement for the same order. Q121
keeps the exact /90 native wheel and owns amendment lifecycle, native
cash and actual receipt timing. RI needs an affected installed rerun on
the new core tuple.
[Q121 /91 report](../q121-16/OWNED_RECORDED_AMENDMENT_RECEIPTS_REPORT.md) ·
[Machine receipt](ri-full-closure-p12-producer-91.json)

The sealed Q121 results cover 108 cases and two original predecessor
checkpoints per role across source and both wheels. In both margin laws,
the receipt-only suffix delivers at 17 and 31, with zero repeat fills
and final closed metrics `[2, 6, 6, 0.5]`. The public action view at
horizon 16 remains incomplete while the account is flat. Proof readback
verified 32 paths, with no temporary environment or newly run account.

For RI delivery, retain the /90 mixed-pair refusal and isolated empty
stream admission, compare the only changed package module and preserve
exact RI artifacts and rollback. The remaining custody, independent
review and release gates require their existing owner decisions.
