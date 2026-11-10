# U04 Risk Price Source Admission

10 November 2026, UTC. Owner approves the narrow contract in
[the diagnosis/design](U04_RISK_PRICE_DIAGNOSIS_AND_DESIGN.md#proposed-contract-for-separate-approval).
This supersedes its historical source-not-authorized statement, not its failed
native evidence. Q121-16.4 remains open.

## Authorized Work

- Separate fee/principal reservation bounds from hypothetical completion prices
  in Rust; share the policy between place/amend and pending completions.
- Keep canonical fill arithmetic, actual-price fill checks, margin predicate,
  tolerances, recipes, public schemas and original requests unchanged.
- Write Rust source regressions, including explicit unsupported-contract cases.
  Static parser/format and source-custody checks are allowed; Rust execution,
  build/native qualification and fresh pilots need subsequent admission.
- Preserve BUY's existing frozen completion and pending quote-dust contract;
  do not call this a universal nonlinear/price-dependent sizing envelope.

## Resource And Cleanup Inventory

Source-only round: zero financial calls/imports, cargo/builds, restores, HTTP,
test environments or numerical runs. One read-only source reviewer, no service
changes. New tracked source/docs target under 128 KiB; ignored scratch zero;
whole-phase retained limit remains 128 MiB and disk reserve 5 GiB. Entry free
bytes: 13,197,422,592; free inodes: 6,207,604. No deletion is planned or needed.
Final custody compares the existing wheel, failed receipt and unchanged
reservation/fill/predicate files. Source starts at commit `4b4f402`; the old
wheel qualifies only that earlier Rust source, not the approved delta.

The unrelated existing `implement.md` edit at the historical documentation gate
is preserved and excluded from this task's commit. No push/CI/release/16.5.
