# Native paid futures expiry correction /148

The recorded cumulative V6 linear futures stream can carry a paid expiry
claim through a compatible detached order profile and reopen exactly that
claim on a later authorized fill revision. Until then the archived claim
creates no active liability, position or payment entry. The restatement
preserves all cash already paid and posts only the outstanding difference.

## Matching, claims and client knowledge

- The exact /147 pair rejected all four automatic cases at append and
  passed all four explicit controls. Both isolated and pooled cross use
  the same original settlement, same-side and hedged position books,
  funding, reported fill lineage and two actual spot conversions.
- From two paid claims, the authorized group opens an alpha payable of
  5 and a beta receivable or payable of 5. With one partially paid claim,
  its remaining amount is repriced to minus 2 and only the touched paid
  claim reopens. Two successive detachments retain the original journal
  even when the intermediate owner's active claims are empty.
- Wrong authority and early payment are rejected before checkpoint bytes,
  input generation or claims change. The first native candidate admitted a
  group when the unauthorized leg replaced the original fill with zero lots.
  The final admission guard checks that leg against the closed product too.
  Receipt-only handoffs can retain the
  inherited delivery clocks when their order profile changes. The first
  source candidate matched the cash effects but required the wrong seed
  role for that handoff. The final candidate validates the original
  receipt identity and all clocks against the declared receipt-only path.
- Reporting cash ends at 1371 and 1107 for the same-side books, or 1371
  and 1091 for hedged books. Net PnL is 78 or 62, fees are 10 and win
  rate is 50%. Funding cost is 11 or minus 1. Every bucket and the
  client receipt snapshots match the uninterrupted owner.

## Local qualification

- 13 new controls and 27 focused source cases pass.
  The exact wheel pair passes 796 installed cases, including
  20 selected depth controls from /94–/95. The final native
  wheel is built with the existing Cargo target after the admission fix.
  The same wheel is used for every final gate.
  The direct and sdist-built core wheels are byte-identical. The installed
  regression takes 39.4 minutes and the independent
  sdist-wheel install and import takes 4.18 seconds.
- Fresh processes restore one checkpoint before reopening a dormant
  claim and one after reopening. Both archived /147 checkpoints also
  restore with the new core and native pair.
- Rust passes 1,096 cases with 12 ignored.
  Cleanup releases 320,421,888 filesystem bytes
  while retaining both producer manifests, archives and failure evidence.

## Remaining scope

General outcome and durable restore, arbitrary products and independent
package authority, native margin/partial/async/FX/hedge, and 16.7–16.8
remain open. An incompatible order profile can carry its client receipts.
It needs its own order history and authorization for later corrections.
The historical Rust case still lacks boundary evidence. Nautilus stays
opt-in for owned stops. OHLC and OLHC remain declared simulation paths.
CI and release await approval.

[Machine-readable result](native_paid_expiry_correction_result.json).
