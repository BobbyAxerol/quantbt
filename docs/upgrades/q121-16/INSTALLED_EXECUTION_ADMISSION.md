# Current Installed Execution And Export Qualification

22 November 2026 UTC, baseline `f68fd9d`, existing Q121-16.8 B/E/F and P3.
Follow the [completion authority](COMPLETION_EXECUTION_CONTRACT.md),
[scope lock](COMPLETION_SCOPE_RECONCILIATION.md),
[16.8 plan](../../../upgrade/implement.md#q121-16-8),
[guide16](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16),
[release35.8](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v13-governance)
and [final43.4](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-phase-binding).
This tranche supplies the affected current installed execution/export witnesses,
not all16.8consumer/coverage work. No SDK/Rust/default changes, build, network,
optimizer, research alpha, existing study replay, CI or publication.

## Exact Installations And Missing Witness

Reuse current core wheel and sdist-built wheel3d7fce69 and native315fd984 from
the [qualified producer](FINAL_CORE_ARTIFACT_REPORT.md), checking its terminal
custody/source/RECORD first. Two fresh outside-checkout core/native targets,
one per core artifact. Use existing UV offline/no-deps/no-index/copy; do not
install into the main environment or repair site-packages. Verify each wheel
member, per-distribution RECORD ownership and only documented installer extras;
the empty regular single-link root `.lock` is not a distribution member.

One separate shared optional-codec target uses the retained locked PyArrow25.0.0
cp312manylinux2_28wheel, SHA256
`5d1dbf24e151042f2fa3c129563f65d66674128868496fb008c4272b16bdf778`,
50,088,993compressed bytes. No download; full RECORD/metadata/tag check before
import. All loaded QuantBT/native modules must resolve to the selected installed
target; PyArrow must resolve only to its declared codec target. No checkout/src
fallback, preloaded production modules or unrecognized dependency roots. Original
interpreter dependency roots remain read-only; numeric/codec pools use one thread.

The read-only fixture inventory found no existing actual endpoint case that
combines non-null canonical lineage, large integers and both export formats.
Do not call old detached/saved-result rendering an installed endpoint witness.
Compose the existing long/OLHC parent-child public case with **audit metadata
only**. Same two bars/prices/units/fee/risk/activation; no new alpha or economics.

## Four Cases Per Target, Eight Calls Total

| ID | Public route and exact inputs | Independent expected result |
|---|---|---|
|I01|Original two-bar multi-TP `inputs({id:"facade",expected:1180,route:"facade"})`, public Rust intrabar, audit, capital1000/lev2/step1/tick1/fee0 |Entry10@100, TP2@110/120/130/140, runner2@90;6fills, final1180/flat; one closed episode, net180/win-rate1 |
|I02|Same original factory with `adverse=True`, OLHC |Entry10@100 then stop10@90;2fills, final900/flat; one closed episode, net-100/win-rate0 |
|I03|Public Rust chronological static endpoint, two4h close labels from2024-01-01; bars(100,100,100,100),(100,120,80,100); opening=close-3h;OLHC/last risk/close funding;capital1000/lev2/MM0.005;fee/slippage/funding0;qty1/min1. Parent buy limit90, child reduce-only sell limit110 on parent full fill;JSONL audit |Parent@90 then child@110 on remaining path, final1020/flat/2fills; phase PATH/segment0 entry; no pre-parent extrema used |
|I04|Exactly I03, separate exclusive Parquet sink |Same money/order sequence; actual typed Arrow and pandas Arrow-backed readback preserve lineage and integers |

I03/I04use tag=`entry-tag`/`exit-tag`, campaign ID`2**62+19`, cycle=`cycle-3`,
level=`entry`/`tp-2`, child parent=`parent`, child OCO=`exits`; custom nested
ID`2**60+1`and null retained. Every six child lineage fields is non-null.
These annotations do not change order matching. Expected command/lifecycle/fill
tables must be checked against the complete actual returned result, not generated
from a hypothetical fill. JSONL retains documented millisecond/finite-float
semantics; Parquet exact IDs use raw Arrow and `dtype_backend="pyarrow"`, not
the documented lossy default conversion. No universal format-replay claim.

All eight calls are separate prospective installed tests, not completed research
account reruns. Save debit before dispatch and complete17result fields before
financial/report assertions. Save all reports/exports/partials before rendering
or validation; no truncation, silent field dropping or reconstructed owner.
Each full result<=4MiB, each typed field<=2MiB; native packet caps unchanged.
Unexpected failure keeps original exception/available partials and stops; no
automatic account replacement or retry. No proposals/model fits.

## Gates, Resources And Cleanup

Lane `.maturin/q121-16-8/attempt-002/installed-execution-01`;
scratch `.maturin/q121-16-8/attempt-002/scratch/installed-execution-01`;
external root `/tmp/quantbt-q121-final-execution-20261122-01`, exact subtargets
`wheel/site`, `sdist/site`, `codec/site`. All must be absent before creation.
Opening20:25:29UTC22November, hard stop23:25:29UTC. Preparation/source<=600seconds
including240booked initial metadata and30sidecar; installer/identity/runtime
<=1,200seconds; custody/publication<=600seconds; whole<=2,400seconds.
One worker/thread; sourceRSS<=512MiB/runtimeRSS<=2GiB; RAMavailable>=512MiB.
Each account<=120seconds. New retained<=96MiB; aggregate scratch+external targets
<=512MiB. Disk>=5GiB+608MiBwhole forecast before launch and>=5GiB throughout.
Forecast one codec installation plus two small core/native targets, not two
copies of the large optional codec. Budget includes UV cache/temp/export files.

Before finance: immutable source/artifact/request seals; pure isolation/RECORD/
writer/roster negatives and architecture; offline distribution verification;
fresh process origin/schema/codec probes using typed data but **zero accounts**.
Then exactly four calls per target; cold full-output/money/IDs/tables/metric
checks and cross-target financial parity. No baseline source or old native fallback.

At exit host PID/FD/maps and two full inherited protected hash passes precede
removing only this tranche's exact inactive scratch/external targets. Preserve
all artifacts, inputs, raw results/exports/reports/errors and dependency wheels.
Removed targets were tested before removal, not claimed currently installed;
later additional consumers require fresh installation but reuse these named
proofs by exact source/artifact identity, without repeating these accounts.
Mode4/5/family/financial-WFO/APF/CLI/plots,310records/96WPs/five manifests and
final handoff remain mandatory separate16.8work, not silently closed here.

## Cold Review Supplement

The eight saved accounts passed their original named assertions. Read-only
review then found missing full-metadata/report parity, exclusive export-path,
complete fill-sequence and exact rendered-value checks. These are qualification
gaps, not demonstrated engine defects. Preserve original receipts; qualify the
missing checks from the complete saved packets and files, with zero account
replays. Normalize only the two declared installation/case-root prefixes when
comparing metadata, not whole metadata fields or arbitrary differing values.
Keep JSONL precision limitations distinct from exact Arrow integer readback.
Command/lifecycle schemas do not promise all six fill-lineage fields: check
their declared order/parent/transition fields, and check all six on actual fills.
This additive cold supplement does not alter the sealed financial inputs or
the original eight-call cap. Source/cold preparation and independent review
remain inside600seconds; runtime/account caps and hard stop are unchanged.
