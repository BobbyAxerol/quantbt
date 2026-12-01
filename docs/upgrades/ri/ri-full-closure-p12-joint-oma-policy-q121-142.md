# RI Phase 12 — Q121 /142, RI and OMA local qualification

Steps 56–57 qualify `fdec2749a5784abaa253b6c49543698a992ce4bc` on
`feat/ri-oma-q121-142-integration` at `upgrade/local/ri-oma-q121-142`.
The approved /142 base is Q121 `b0c5b41`, with RI `327e41c`
and the prior /141 joint qualification `6faeda1`.
The source preview merges the unified-plan changes cleanly and retains
all /142 owner code bytes. The Q121 terminal binds 120 sealed
paths and exact Python and Rust source. Q121 owns atomic booking, native
restore and receipt authority. OMA owns the modeled policy and oracles.
RI owns cutoff, APF evidence and installed readback.

OMA `d1d5864` corrects the inclusive MAR-07 boundary.
Its two files enter checkpoint `513eb80` before the OMA RES-03
projected-debt fix `4b5be4d` arrives. The second, clean
four-file handoff keeps Q121's prepared journal and receipt transport.
The retained intermediate wheel supports the quota negative control.
Q121's working carry and FFI changes are outside the sealed /142 input
and have their own checkpoint.

## Results on the final exact pair

| Check | Result |
| --- | --- |
| Source and exact native wheel | 38 focused passes |
| Normal offline installs of direct and sdist-rebuilt wheels | 390 passing test IDs per role with identical rosters |
| Rust engine, product lifecycle and recorded orders | 1,095 passed and 12 ignored |
| Producer packets from /141 and /142 | 4 exact cold restores per installed role |
| Atomic receipt cutoff | 6 records per role refused one tick early and read at their declared cutoff |

The core wheels match byte for byte. All 832 package
members and the loaded ELF match their seals. Two Python receipt
modules are the only package member differences against the prior joint
/141 core. CLI children resolve to the same installed core as the runner.

- **Atomic corrections.** The /142 group and hedged product packets
  restore on the composed pair. Their booked cash, positions, receipt
  clocks, claims, PnL and suffix counts match the owner cases. The
  /141 incremental and restatement packets also restore with their
  original identities and clocks.
- **MAR-07.** An independent decimal oracle covers below, equal and
  above all 111 published tier caps. The modeled Binance upper cap
  accepts exactly 1,800,000,000 and refuses the next price step. The
  prior joint /141 ELF reproduces the exact-cap refusal. The fixed
  live controls still fill at the after-fee threshold and refuse one
  unit below at both tested lot counts.
- **RES-03.** With capitalized interest, the corrected packet leaves
  11 booked principal and releases the affected claim when the next
  fill would cross the quota. The earlier MAR-07-only ELF reproduces
  12 actual plus nine pending on a cap of 20. The noncapitalized control
  admits the fill with 11 principal, one interest and nine pending.
  Amendment, debt booking, accrued interest and the RI readback
  also pass.
- **Compatibility.** The Q121-only /142 native rejects both opt-ins
  through bare and typed ingress and preserves the default spot route.
  The expiry preflight records 3 bare-component authority
  omissions per current installed role. The probe dispatches zero
  financial sessions and preserves the typed and mapping guards.
  The original probe passed the extension where the guard expects
  the Python package wrapper, and the margin negative control initially
  expected an unwrapped tier error. The reruns verify the wrapper and
  use the same installed wheel bytes.

## Debt, owners and next authority

The local phase is complete for the approved /142 policy and receipt
scope. The scoped evidence can extend the RI-12 register. The OMA
exact venue/account profile and formal independent review remain open.
OMA `b26ce0e` supplies an authenticated reviewer
packet on its own /122 lane. The packet binds 27 checks, 188 guide rows
and ten owner groups. Reviewer identity and signed disposition are open.

| Open gate | Owner and disposition |
| --- | --- |
| Bare expiry authority | Q121 owns adoption of a guard when the order bundle or its risk observation plan is missing. RI retests expiry, receipt and cutoff on the adopted tuple. |
| RI-05 native account and observer and RI-06 capture identity | Q121, WFO and source custodians supply authenticated originals and cutoff permissions. |
| RI-07/08 slot policy, outcomes and labels | WFO and data owners supply the common-capital comparator, actual outcomes and approved maturity. |
| Inherited custody | Original custodians reconcile 15,988 missing and three changed paths or obtain approved dispositions. |
| Wider accounting, WFO and reactive use | Scope-owner evidence for full account profiles and representative installed workloads is still required. |
| RI-F and final delivery | Independent reviewer, authoritative grant and all ten RI-F bindings precede a separate look. Zero looks and 29 final signoffs remain. CI, merge and release require exact approvals. |

Two scoped cleanup receipts preserve both builds, the exact final
packages and failure or negative evidence. Immediate host free-space
recovery across the two removals totals 1144.86 MiB. The scratch
targets are retired and a rerun starts with clean offline installs.

[Machine receipt](ri-full-closure-p12-joint-oma-policy-q121-142.json) ·
[RI Guide §13](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s13) ·
[OMA reviewer inputs](../../../../oma-v1.2/docs/upgrades/oma/oma-12-current-review-inputs.json) ·
[Previous joint qualification](ri-full-closure-p12-joint-oma-policy-q121-141.md)
