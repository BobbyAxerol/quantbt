# RI Phase 12 — Q121 /141 and OMA policy qualification

Steps 56–57 finish the approved local check for the Q121 /141
producer `074d060e540f80a7f8f59e2e1aae4513611fdf5a`, RI `0d1d1937779930b73d958998bc9b88f5059ae865`
and the 37-path OMA RES-03/MAR-07 delta from `e1842fa` to
`b614801`. Candidate `6faeda1293a18c3b68cd81f36578c738e633bc14` is in
`feat/ri-oma-q121-141-integration` at
`upgrade/local/ri-oma-q121-141`. The reviewed tree has 983 changed paths.

The composition resolves quota amendment admission in
`account/carry/orders/admission.rs` and capability negotiation in
`core/financial_replay.py`. The first keeps Q121's prepared journal and
uses OMA quota validation during order changes. The second negotiates
both opt-ins for bare and typed ingress. Q121 owns the financial
authority and restore. OMA owns the policy and modeled oracles.
RI owns the cutoff, evidence catalog and installed readback.

## Verification

| Role | Result |
| --- | --- |
| Source with the composed native wheel | 40 affected tests passed |
| Direct installed wheel and sdist-derived installed wheel | 323 qualified in each role, including two CLI case rechecks |
| Rust engine, product lifecycle and recorded orders | 1,095 passed and 12 ignored |
| Exact Q121 /141 native with the composed core | Four explicit capability refusals and the legacy spot route passed |

Both core wheels are byte-identical at `7e636d0f0c7f41034c64c88c960213af6c5269b8ebf17cf6207862ce0470f2ef`. The
native wheel is `3f19589864944da388be52baa8549749941627240a88176f4e094dedf4c177a5`. Each offline install loads
the recorded ELF and verifies all 832 core members.
Only six package members differ against the previously qualified RI /141
wheel. The initial packaging wrapper failed to locate setuptools in the
test interpreter. The retry used the pinned offline backend with the
same candidate source and native wheel.
Each role initially passed 321 cases. Two CLI children inherited
the producer's editable checkout and failed option parsing. Both exact
cases pass in each role after the runner pins the child package origin
and verifies it independently. The original terminals and retry logs
are retained.

- **RES-03.** After the partial sell, the owned reserve and pending
  quota are each 20 at cutoff 10, with zero booked principal. The next
  fill at time 15 books 10 principal and
  30 sold with distinct operation IDs and shared causation. The next
  day shows one unit of interest. An accepted amendment grows pending
  quota from 10 to 20, and the oversized amendment retains the prior
  revision and reserve without booking debt.
- **MAR-07.** At 500 and 700 lots, after-fee maintenance is 250 and
  450. The modeled order fills at the threshold and refuses at one cash
  unit below both thresholds.
- **Receipts and cutoff.** The Q121 /139–/141 recorded-order suites
  exercise predeclared submission, fill lineage and cold restore.
  An RI evidence catalog reads the same native quota, fill and debt
  pages at the authorized cutoff. Registration rejects the future source
  before reading its bytes. The profiles exercise modeled spot quota and
  position maintenance separately on the same artifacts.

## Open gates and handoff

The Q121 producer advanced to `b0c5b41` during local qualification.
The committed plan preview has no textual conflicts. Atomic correction
adds a cross-file dependency on restored receipts and RI cutoffs.
Bind the exact /142 owner terminal first, then rerun financial
restore and receipt projection, the OMA opt-ins and the RI/APF cutoff
checks on an isolated candidate. Q121's subsequent working changes
touch shared carry types and need their own checkpoint. OMA reporting
`80987ed` provides separate successor-reader and predecessor-restore
evidence.

Open debt includes the 12 bare expiry-authority omissions and
qualification of joint full-account and broader public WFO, reactive
and native workloads. Original RI-05, RI-06 and RI-07/08 inputs remain
with Q121, WFO and the original data owners. Inherited custody has
15,988 missing paths and three changed paths. RI-F has zero looks.
The final RI-12 candidate and its 29 signoffs remain open. CI, upstream
merge and release each have separate approval gates.

Cleanup retired the registered scratch and isolated installations,
observed 750.28 MiB additional filesystem free space and
rehashes 84 protected paths and 983 changed
source paths. The exact artifacts and logs are available for a fresh install.

[Machine receipt](ri-full-closure-p12-joint-oma-policy-q121-141.json) ·
[RI scope and acceptance](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s13) ·
[Prior /141 installed reader](ri-full-closure-p12-installed-native-predeclared-report-lineage-141.md)
