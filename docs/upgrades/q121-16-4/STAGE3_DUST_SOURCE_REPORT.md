# Pending-Dust Source Repair

Date: 10 November 2026. Phase: **Q121-16.4**.
Scope: [approved source-only admission](STAGE3_DUST_SOURCE_ADMISSION.md), following
the preserved [independent design](STAGE3_PENDING_DUST_DESIGN.md).
Status: **SOURCE_IMPLEMENTED / STATIC_CHECKS_PASS / RUST_TESTS_NOT_RUN**.
No compiled artifact is certified against this changed source.

## Implementation

The private `risk/pending.rs` classifier distinguishes `ExecutablePacket` from
`NoOpAtReservePrice`. The latter is allowed only for a non-reducing spot buy
whose matching quote budget cannot afford the first valid positive exact
lattice block at the frozen reserve price. Account/token ownership, price,
binding, resolved fee role and supported quote fees are checked independently
of constructing a hypothetical packet. Arithmetic/rounding/cap errors are not
converted to identity. Positive completion construction remains unchanged.

The loop in `risk.rs` counts logical pending commitments separately from dense
executable mask bits: seven pending plus one candidate fit; eight pending plus
one candidate do not, even when every pending completion is a proved no-op.
No empty public packet is admitted. No reservation, budget, fee volume, ID,
order lifecycle, priority, cancellation clock or feedback is mutated by this
read-only check. An absent reservation is not synthesized.

The predicate in `risk/policy.rs`, risk profiles/scenarios, exact financial
authority and both actual-fill paths remain unchanged. There is no permanent
dust flag: a later lower price can make the order tradable, but current sizing,
risk and financial spendability must run again before commit. This is a narrow
acceptance correction, **not** a claim of equivalence to the old rejection.

## Expected Control, Not A New Execution

The original remainder is12,891,842quote counts (0.12891842USDT). One ETH lot
costs47,872,541counts at the reserve price4,785.34, so its hypothetical completion
is zero. At the hypothetical price1,000, one lot costs10,004,000counts and can
fit. Neither observation authorizes auto-cancellation, permanent exemption or
invented fills. Literal counts come from the independent reference, not a new
native run. The saved BTC rejection and original shared behavior FAIL remain.

The separate package factor/adverse diagnostic in `packages/adverse.rs` retains
its own fail-closed `completion dust` contract (including pending submissions).
It is not silently broadened by this order-risk repair and is not claimed as
zero-completion-qualified. This round does not modify atomic/package semantics.

## Qualification Boundary

Rust test sources cover classifier and risk-preflight controls; they have not
been compiled or executed in this admission. Rustfmt can establish parse/style
properties, not Rust type correctness, actual accounting or native parity.
The earlier649passing Python reference tests are historical and are **not**
counted as tests of this production patch. Build, functional tests, native
consumer proof, benchmark and fresh shared acceptance remain separately gated.

| Source witnesses | Count | Execution status |
|---|---:|---|
| `pending_classification_tests.rs`: shapes/fees, matching budgets, affordability, partial/exact lattice, caps, rounding, quote/fee/base-count overflow, invalid owner/price/units | 14 tests | NOT_RUN |
| `pending_tests.rs`: literal ETH control, both quote modes, owner/token/state, seven/eight slots, masks/reduce-only/joint IM, stale/missing risk, ordinary/depth preflight repricing, empty candidate rejection | 19 tests | NOT_RUN |

These are33test declarations, not33successful executions. Existing risk/MM/
currency/reduce-only and order regressions also require execution under the
next admission. Preflight tests do not prove full matcher commits or actual
depth consumption. Populated dynamic fee-volume, amend/rule-change end-to-end
and reserve/release/cancel lifecycle witnesses remain native qualification
requirements, not waived coverage.

Independent read-only review found a missing first-block base-currency count
overflow check. Quote/fee arithmetic alone could succeed at1e12lots while the
base leg needed1e20counts. The classifier now performs the same checked exact
base-count conversion as a spot fill before accepting identity; a literal
regression covers the case. This was a source-review finding, not a native
test failure. No compiler or financial run was used to establish its closure.

Five financial intents remain unchanged. Four calendar accounts retain their
bounded reconciliation/parity evidence. The saved shared account remains
financially reconciled but behavior-failed, and three original cases remain
NOT_RUN. Four fresh shared base/adverse family/generic accounts would bring the
cumulative total to nine, beyond the old eight-session grant; no reset/retry is
implied. Q121-16.5, CI, push and release remain untouched.

## Static Check Journal

- Mechanical rustfmt parse/format for the initial two new files: PASS,
  0.192674seconds, peak child RSS38,973,440bytes; no compiler/test execution.
- First read-only custody command: FAIL_RETAINED, system Python lacks
  `hashlib.file_digest`; it stopped before custody completion. Conservatively
  charge1second. No source, evidence or account mutation occurred.
- Separate portable streamed-SHA successor: PASS,1.186119seconds,
  **4,024historical artifact/evidence files**, zero mismatch. Old wheel SHA256
  remains`0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c`.
- Parent Rust parse plus unchanged nine financial/risk-authority files and
  Python architecture/import gate: PASS,0.332912seconds. The architecture gate
  is the existing Python-module check, not a Rust compiler certificate.
- Formatting the initial three new Rust files: PASS,0.216680seconds. Pre-review
  final parse/style and source boundary check: PASS,0.341152seconds, retained
  as an intermediate check, not certification of the later base-count fix.

No behavioral PASS is implied by this journal. The source-only check receipt
and terminal cleanup inventory accompany the final review below.

## Final Review And Cleanup

The independent reviewer confirms the base-count finding is closed at source
level, with no additional finding in that focused verification. Both delegates
are closed; neither compiled/executed code or created scratch.
Final post-fix parse/style/source-boundary/links/whitespace check PASS:
0.574176seconds, peak child RSS40,058,880bytes. Ten unchanged authority files
include the separate package adverse contract; nonzero packet construction and
the candidate transition loop compare byte-for-byte to the parent commit.
These are static properties, not functional tests or native parity.

Machine receipt:
`.maturin/q121-16-4/attempt-001/stage3-native/readback-dust-source-01/receipt.json`.
It pins the four Rust source files and retains the failed custody wrapper
separately from its successful successor. The source round is conservatively
charged120seconds, covering all commands/reads/review/commit overhead and final
metadata, **not measured end-to-end performance**. Recorded completed check
timings total4.182293seconds; the failed wrapper is charged1second within that
120second allowance. Cumulative stage budget303.895158/1200seconds; no reset.

Terminal read-only custody rechecks4,024historical files,0mismatch. Both actual
registered roots (`stage3-native-pytest`, `observation-v2-import`) are absent and
scratch has no files. No deletion, host process intervention, environment
removal or reclaimed-byte claim. Historical phase retained100,794,368bytes
before the new small receipt, below128MiB. Free13,545,459,712bytes,
6,209,133inodes, RAM available7,148,351,488bytes; disk exceeds5GiB+512MiB.
Observed free-space delta from admission is **-15,015,936bytes** on the shared
filesystem, not attributed solely to this source work. All artifacts, raw data,
original failures and account packets stay intact. No build/test consumer exists
to reclaim in this round.

**Next owner approval:** prospective Rust-test/build/native-qualification
admission on this changed source, including full matcher/fee-volume/lifecycle
witnesses and unchanged-shape regression. Do not restore the old wheel as a
certificate. Fresh four shared pilots need a separate successor admission
after that qualification; still not Q121-16.5 or a release gate.
