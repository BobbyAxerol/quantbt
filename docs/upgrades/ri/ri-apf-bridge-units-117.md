# RI-09 — Compatible units for discrepancy arithmetic

The public APF bridge flagged incompatible event units or monetary
bases but still subtracted those values in its discrepancy rows.
Four preimage cases reproduce invalid arithmetic across different
instruments, quantity units, reporting currencies and risk numeraires.

The bridge now retains both source rows. If instrument or native
quantity unit differs, the quantity and fill-price deltas are
unavailable. If reporting currency or risk numeraire differs, the
fill-price, fee, funding, borrow, reward and NAV deltas are
unavailable. Comparability of quantity is checked separately.
Affected fields appear in the existing
`unexplained_or_unavailable` list. The blocker and original
records retain their identities.

An equal-unit control preserves signed quantity, price and cash
differences. All 25 bridge, stage and dossier cases pass on
corrected source. The baseline has nine passes and four expected
failures. Cleanup reverified both receipts, recovered 1,470,464
observed tmpfs bytes from the candidate and left zero scratch.
Zero accounts, restores, original payloads or holdout outcomes
were read or run.

This qualifies the RI-09 discrepancy arithmetic under
`V12-50/51`. Q121 retains authority for the underlying units
and economic facts. Original actor, deployment and workload
coverage retain their owner gates. Requalification on the exact
installed tuple is handled in Phase 12.
[Machine receipt](ri-apf-bridge-units-117.json)
