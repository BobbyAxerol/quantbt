# Build And Test Cleanup

Apply the [acceptance evidence rules](acceptance_evidence.md) before
building or cleaning. Keep the original run and its verified inputs
available to subsequent reviews.

## Reusing local Q121 artifacts

`tools.q121_runtime.artifact_regression.reusable_core_artifacts()` checks a
prior core producer before another build. Reuse the three retained artifacts
when the core sources, packaging inputs, build dependencies, archive hashes
and member inventories all match. A change to those inputs calls for a new
core build.

For a local native wheel, `reusable_native_artifact(receipt_path,
receipt_sha256=...)` checks the saved build receipt, the complete Rust
source inventory, the interpreter tag, the archive RECORD and the ELF.
Take the receipt hash from the previously qualified result. For example,
the Q121 `/124` result records it as `native.build_receipt_sha256`.
Keep using that wheel for Python-only or documentation changes if the
check passes. Build a fresh native wheel when the Rust inputs change.
[Q121 `/124` result](upgrades/q121-16/imported_completed_correction_result.json).

For a local round with byte-identical direct and sdist-built wheels, capture
`regression_inputs()` before and after the full direct-wheel run. Include
the pinned harness, fixtures, roster and runtime dependency evidence. Record
the successful JUnit with `installed_regression_receipt()` and pass that
receipt to `join_rebuilt_wheel()`. The join checks both wheel hashes, the
native pair, interpreter and regression inputs. It installs the rebuilt
wheel from its own path offline, checks the installed RECORD and members,
and verifies imports in a fresh isolated process. The receipt links to the
full direct-wheel regression and records the rebuilt-wheel smoke separately.
Run the full rebuilt-wheel regression when the exact inputs differ. Keep
the source, cold checkpoint and scoped Rust gates for the affected change.

For subsequent review with the same pair, call `reusable_installed_join()`
after validating the core and native artifacts above. Take the join receipt
hash from the qualified result's `installed.join_sha256`. Pass the current
test input manifest, expected case IDs and the retained direct JUnit. The
helper checks the prior independent smoke, its sdist and its full regression
against the current package, native, interpreter, fixture and test roster
seals. Reuse a matching receipt without rebuilding, installing or rerunning
the suite. When a seal changes, rerun the affected build or installed gate
and record fresh evidence for it.

On the Q121 `/136` pair, the artifact and 647-case regression readback took
2.6 seconds with zero builds, installations or test reruns. The original
direct-wheel regression took about 7 minutes 49 seconds and the independent
sdist-wheel installation and import check took 6.4 seconds.
[Local qualification](upgrades/q121-16/MODELED_WORKING_HANDOFF_REPORT.md).

On the Q121 `/122` artifacts, the original full rebuilt-wheel run took
about 7 minutes 14 seconds. The reuse check took about 2 seconds, and the
separate rebuilt-wheel install and import check took about 6–8 seconds on the
same workspace. The `/122` result retains all three complete runs.
[Working-order qualification](upgrades/q121-16/IMPORTED_WORKING_ORDER_HANDOFF_REPORT.md).

Current Q121-16.8 [DCA cycle/portfolio continuation](upgrades/q121-16/DCA_CYCLE_PORTFOLIO_REPORT.md):
1058source/architecture,399pure+7actual accounts per exact installed target,
42complete original returns/72retained fills/168marks cold checked. All8FAILs
and19valid prefix returns retained; no financial replay/native build. Finite
160MiBwhole forecast/one worker/5GiBreserve. Only disposable roots are
`dca-cycle-portfolio-01/scratch` and `/tmp/quantbt-q121-dca-cycle-portfolio-01`.
Two full inherited SHA reads around host PID/FD/maps-reviewed exact inactive
unlinking and terminal validation are required before exit/local commit. Keep
all source/data/alphas/originals/FAILs/artifacts/env/offline dependencies. This
paragraph is not a cleanup receipt; consult that lane's closure terminal.

Current Q121-16.8 [conditional/portfolio audit](upgrades/q121-16/PORTFOLIO_CONDITIONAL_AUDIT_REPORT.md):
979source nodes/architecture,351pure and14exact request preparations per current
target PASS; originalef42pair14financial cells each joined by exact preflight-
only AST/662member proof.135API calls/132complete returns/206fills/528marks read
cold, all18guarded FAILs preserved. Finite224MiB successor budget includes both
core/target generations, one worker, unchanged native;
only reviewed inactive `portfolio-conditional-audit-01/scratch` and its exact
`/tmp/quantbt-q121-portfolio-conditional-audit-01` targets are disposable.
Required terminal under that lane's `closure` performs two full inherited
protected SHA reads around host PID/FD/maps-reviewed unlinking. Source/data/
private alpha/originals/FAILs/artifacts/current env/offline cache remain.
This paragraph is not itself a cleanup receipt; noCI/release.

Latest Q121-16.7 [remaining reactive source joins](upgrades/q121-16/REACTIVE_REMAINING_JOIN_SOURCE_REPORT.md):
664current source/cold tests and architecture PASS,0native/account/optimizer/
fit/build. Host149PIDs/81,273protected/fiveexact source-document preimages;
35inactive scratch files/16internal links removed without following,scratch0,
observedfree+364,544B (not net task saving),HWM57,257,984B. Cache inventory
selected zero safe files,no cache deletion or repeated429dedup. Original
prelaunch/read failures retained; finite tail keeps5GiBreserve. Final second
custody pass before commit; current affected public/native,wholeWFO/performance/
soak/16.8remain OPEN,noCI/release.

Latest Q121-16.7 [reactive public WFO controls](upgrades/q121-16/REACTIVE_WFO_PUBLIC_CONTROLS_REPORT.md):
12public calls/116native intents/112complete returns/four expected errors;
34pure/27subtests/architecture/fullcold and32audit-account arithmetic PASS.
No financial retry,optimizer/fit/build/default change. Host146/151PIDs,
81,215protected first-pass paths;exact native/pytest generations5files/3links
then2files/4links removed without following,scratch0,observedfree
+6,279,168/+2,150,400B (not net task saving). Retained operational FAILs/forecast
scope erratum and all source/artifacts/outputs/data/alphas/env/offline dependencies
stay. Final custody requires the second bounded hash pass. No repeated429dedup;
remaining joins/wholeWFO/performance/soak/16.8OPEN,noCI/release.

Latest Q121-16.7 [reactive whole-WFO source wiring](upgrades/q121-16/REACTIVE_WFO_SOURCE_CAPTURE_REPORT.md):
636current pure/cold tests/architecturePASS,0native/account/optimizer/fit/build.
Original312PASS/1FAIL/preimages/cost kept. Host153PIDs/80,714protected/eight exact
source-document transitions;35inactivefiles/16internal links unlinked without
following,scratch0,observedfree+364,544B/final5,416,435,712B/5,859,276inodes,
HWM82,968,576B/retained2,158,592Bbeforepublication. Exactsources/artifacts/all
FAILs/data/alphas/env/offlinecache preserved;no repeated429dedup. This is source/
namespace proof;nativepublic-WFO/batch/cold-OOS/scoring and16.7/16.8stillOPEN.

Latest Q121-16.7 [Carry current closeout](upgrades/q121-16/CARRY_CURRENT_CLOSEOUT_RECONCILIATION_REPORT.md):
41current source/53exact ledger tests reused/sevencleanup tests,architecture/
fullcold PASS,0native/account/optimizer/build. Host153PIDs/80,656protected,
oneexactplantransition;seveninactive synthetic files/sixinternallinks unlinked
withoutfollowing,scratch0,observedfree+86,016B/final5,428,297,728B/5,859,376inodes,
HWM84,320,256B/retained6,057,984Bbeforepublication. All original/failed outputs,
source/data/alphas/artifacts/env/offlinecache kept;empty-archive cleanupFAIL and
prelaunch failures retained,429dedup not repeated. Remaining peak prospectively
24MiBcombined+8MiBpublication/Git,5GiBreserve unchanged. R06now28adoptedorigins/
3,584attempts,not an unrunoptimizer;public-return/work/current-dependency gaps
and16.7/16.8remainOPEN,noCI/release.

Latest Q121-16.7 [process scalar-pool lifetime](upgrades/q121-16/PROCESS_PUBLIC_LIFETIME_REPORT.md):
197tests/37subtests/architecture/144parent-worker calls/fullcold PASS in scoped
five-child-generation owner;151callers/150financial tasks,all FAILs kept,
0finance retry/productionchange/build/optimizer. Host152PIDs/80,519protected/
oneexactplanpreimage;fourinactivefiles/fourinternalpytestlinks removed without
following,scratch0/free+12,472,320B/final5,464,993,792B/5,859,562inodes,
HWM81,932,288B/retained19,382,272Bbeforepublication/64MiB. Exactsource/wheel/
allpackets/errors/FAILs/data/alphas/env/offlinecachekept,no repeated429dedup.
Freshstaging required nextuse. Otherowners/fullWFO/performance/16.8OPEN,noCI/release.

Latest Q121-16.7 [numeric R1 audit/scalar lifetimes](upgrades/q121-16/NUMERIC_PUBLIC_LIFETIME_REPORT.md):
153current pure/architecture/two144-cycle passes/fullcold PASS in scoped owner.
328calls total includes32interrupted prefix;3supervisor FAILs preserved,no cold
account rerun/productionchange/build/optimizer. Host153PIDs/77,058pins/oneexact
plantransition;11inactivefiles/4internal links removedwithoutfollowing,scratch0/
free+12,513,280B/final5,525,118,976B/5,863,379inodes,HWM79,675,392B/
retained17,719,296Bbeforepublication/64MiB. Raw/public/work/error/FAIL/source/
artifacts/data/alphas/env/offlinecachekept,no repeated429dedup. Fresh staging
required next use. Otherowners/staticrefs/fullWFO/performance/16.8OPEN,noCI/release.

Latest Q121-16.7 [static public owner](upgrades/q121-16/STATIC_PUBLIC_OWNER_REPORT.md):
718pure/architecture/147financialcalls/144same-Corecycles/fullcold PASS in bounded
scope;4expected consumer faults,2closed preflights,0retry/build/optimizer.
Host152PIDs/73,970pins/twoexact source-plan transitions;4inactivefiles/1internal
symlink removed without following,scratch0/free+5,656,576B/final5,561,393,152B/
5,866,853inodes,HWM77,619,200B/retained11,767,808Bbeforepublication/96MiB.
All source/rawoutput/work/errors/artifacts/FAILs/data/alphas/env/offlinecache
kept;no repeated429groupdedup. Fresh native staging required next use.
Request-refcounts NOT_CAPTURED;otherowners/fullWFO/performance/16.8OPEN,noCI/release.

Latest Q121-16.7 [reusable-runner native qualification](upgrades/q121-16/EXECUTION_RUNNER_NATIVE_QUALIFICATION_REPORT.md):
876current pure/format/architecture,118FFI units/11runner tests/exact12f85765wheel
metadata PASS;66execution tests dependency-reuse only,0externalfinance/optimizer.
Historical429group dedup only read-verified,not repeated. Exactgenerated bytecode
4,837files/+115,273,728observedBpreserves sources/RECORD/numeric/bothenvs/72,601pins.
Compiler/final scratch546/909files, final136internallinks withoutfollowing;
149hostPIDs/72,721pins/scratch0/free+151,568,384B/final5,608,001,536B/5,868,293inodes,
HWM78,323,712B,retained39,628,800Bbeforepublication/64MiB. Exactbinary/wheel/source/
allFAILs/data/alphas/env/offlinecachekept;initialcompileprelaunchFAILretained,
actual5GiBreserve/capsunchanged. Newnative stagingremoved;publiclifetimes/other
owners/fullWFO/performance/16.8OPEN,noCI/release.

Latest Q121-16.7 [reusable-runner source](upgrades/q121-16/EXECUTION_RUNNER_WORK_SOURCE_REPORT.md):
817 current pure/format/architecture PASS; nine Rust tests authored NOT_RUN,
zero native imports/compile/build/accounts/optimizer. Host149 PIDs/72,580 pins,
four exact source/document transitions; empty inactive directories only,
zero files/links, scratch0, observed free -110,592B/final5,552,308,224B/
5,863,672 inodes, current-image HWM76,242,944B, retained3,014,656B before
publication/32MiB. All source/old FAILs/artifacts/data/alphas/env/cache kept;
parent plan content reconstructed and hash-verified, not original stat metadata.
Native fault/runtime/lifetime, other owners/fullWFO/performance/16.8 remain OPEN.

Latest Q121-16.7 [finite public package wrappers](upgrades/q121-16/PACKAGE_PUBLIC_OWNER_REPORT.md):
38pure/86subtests/architecture/22zero-account preparations/50roster calls/full
cold PASS;36success/10expected adapter errors/four pre-boundary rejects,0finance
retry/build/optimizer. Host148PIDs/72,532protected/one exact plan transition;
fourinactive files/twointernal links removed without following,scratch0/free
+6,758,400B/final5,565,849,600B/5,863,744inodes,HWM76,435,456B,retained4,325,376B
beforepublication/64MiB. Exactwheel/source/allraw+joined outputs/FAILs/data/
alphas/env/cache kept;no globalcache or repeated429group dedup. Stagingremoved;
package144cycle/otherowners/fullWFO/scoring/performance/16.8OPEN,noCI/release.

Latest Q121-16.7 [current package-native tail](upgrades/q121-16/PACKAGE_NATIVE_TAIL_REPORT.md):
15pure/architecture/107FFI units/66execution source-reuse/exact6af46c82wheel
metadata PASS;old timeout/pin/fixture/preflight FAILs kept,0external science/
account runs. Two serial host cleanups546/342files,final13internal links removed
without following;149hostPIDs/72,197pins/scratch0/free+139,878,400B/final
5,591,883,776B/5,864,163inodes/HWM79,548,416B,retained22,171,648B beforepublication/
32MiB. All source/exercised binaries/wheel/FAILs/data/alphas/env/offline caches
kept;no global cache cleanup or repeated historicaldedup. Stagingremoved,
actual RC06/remaining16.7/16.8OPEN,no CI/release.

Latest Q121-16.7 [package-native partial](upgrades/q121-16/PACKAGE_NATIVE_QUALIFICATION_REPORT.md):
33pure/architecture/format/66execution units PASS;two FFI resource FAILs before
tests kept,eight authored FFI witnesses NOT_EXECUTED,no new wheel/account/study.
Exact cache subset/bytecode and four serial/source cleanups kept protected
sources,all numeric caches/binaries/logs/FAILs/data/env;historical429group dedup
not repeated. Final149hostPIDs/72,056pins/38files+30internal links removed without
following,scratch0/free+557,056B/final5,635,760,128B/5,864,375inodes,HWM79,093,760B,
retained20,680,704B beforepublication/40MiB. Current FFI/artifact/public RC06/
wholeWFO/otherowners/performance/16.8OPEN;320MiBforecast NOT_ADMITTED,no CI/release.

Latest Q121-16.7 [package-wrapper source](upgrades/q121-16/PACKAGE_WRAPPER_WORK_SOURCE_REPORT.md):
702currentpure/architecture/sourceflowPASS;fixtureFAILretained,12Rust tests
authoredNOT_EXECUTED,0native/account/compile/build/optimizer. Host148PIDs/
71,845pins/sevenexactpreimages;emptyinactive synthetic dirs only,0files/links,
scratch0/free+8,192B/final5,600,038,912B/5,863,299inodes,HWM57,425,920B/
retained2,318,336Bbeforepublication/32MiB. All source/artifacts/FAILs/data/
alphas/env/cachekept. Native/runtime/fullWFO/otherowners/performance/16.8OPEN.

Latest Q121-16.7 [mixed prepared owner](upgrades/q121-16/PREPARED_OWNER_LIFETIME_REPORT.md):
66currentpure/architecture/298calls/3576slots/fullcold/144cycles PASS in segmented
scope; originalrefcountFAIL/oneownershipbaselineINCONCLUSIVE retained,0finance
retry/build/optimizer. Host151PIDs/71,797pins/oneplanpreimage;71inactivefiles/
threeinternal links removedwithoutfollowing,scratch0/free+6,520,832B/final
5,617,958,912B/5,863,382inodes,HWM57,085,952B/retained18,399,232Bbeforepublication/
96MiB. All source/fulloutputs/artifacts/FAILs/data/alphas/env/cache kept; native
staging removed. Otherowners/fullWFO/strictperformance/16.8remain OPEN.

Latest Q121-16.7 [current signal/target public owners](upgrades/q121-16/SIGNAL_TARGET_PUBLIC_OWNER_REPORT.md):
116pure/architecture/614calls/both144-cycle lifetimes/full cold census PASS;
0financial retry/optimizer/build,16expected report faults kept. Host161PIDs/
68,965protected/oneplanpreimage; fourinactivefiles/three internal links removed
without following, scratch0/free+6,234,112B/final5,663,965,184B/5,866,561inodes.
HWM56,061,952B/retained25,554,944B before publication/96MiB. All source/full
outputs/artifacts/oldFAILs/data/alphas/env/cache kept; next native use needs fresh
exact staging. Other owners/fullWFO/scoring/performance/16.8remain OPEN.

Latest Q121-16.7 [current signal/target native](upgrades/q121-16/SIGNAL_WFO_NATIVE_QUALIFICATION_REPORT.md):
213pure/current architecture/33batch+99FFI units and exact native-only metadata
PASS. One default wheel f2fcb0a0/ELF6429aeac; no financial study/optimizer rerun.
Old32MiB retained overrun81,920B remains NOT_PASS, tail36MiB prospective.
Three serial compiler/staging cleanups54/547/342files, final10internal links,
observedfree+54,464,512/+248,639,488/+139,755,520B; source/binaries/wheel/FAILs
kept. Final150hostPIDs/63,913pins/scratch0/HWM75,186,176B/free5,715,857,408B/
5,872,276inodes, retained34,623,488B before publication. Fresh staging required
next use. Actual public lifetimes/full-WFO/other owners/16.8 remain OPEN.

Latest Q121-16.7 [signal WFO source](upgrades/q121-16/SIGNAL_WFO_WORK_SOURCE_REPORT.md):
721current pure/architecture/299historical target wire readbacks PASS; initial
collection/architecture FAILs retained, zero native/account/compile/build. Host
157PIDs/63,718protected/11preimages, empty scratch only/zero files or links,
scratch0/free-45,056B/final5,777,907,712B/5,872,555inodes, retained6,037,504B
before publication/48MiB. Three read-only reviews/source lifecycle gap addressed;
all source/artifacts/data/alphas/evidence/env/cache kept. Rust/FFI NOT_RUN/current
native and affected signal/target runtime qualification/remaining16.7/16.8OPEN.
Final operational successors add17custody/RSS pure tests; publication/setup/
nested-lock/cleanup FAILs retained. Raw rusage counter is not current-image
HWM. Qualified publisher150PIDs/63,767pins/VmHWM74,936,320B and final synthetic
cleanup257files/five internal links/free+1,122,304B/VmHWM21,725,184B, scratch0.
No cap increase or repeated financial work; see linked report for full ledger.

Latest Q121-16.7 [target WFO owner](upgrades/q121-16/TARGET_WFO_OWNER_LIFETIME_REPORT.md):
299batchcalls/900slots/881measured starts,144cycles,96validpure/architecture/full
cold/origins/plateau PASS; expected8post-finance faults kept,0financialretry/build.
Host161PIDs/63,653protected/oneplantransition; twoinactive nativefiles removed,
no links, scratch0, observedfree+6,017,024B/final5,825,085,440B/5,872,665inodes.
Retained16,015,360Bbeforepublication/96MiB. All outputs/source/artifacts/data/
alphas/env/cache kept. Only target RC04/scopedRC12; remaining16.7/16.8OPEN.

Latest Q121-16.7 [capability metadata](upgrades/q121-16/ARBITRAGE_CAPABILITY_RECONCILIATION_REPORT.md):
19 valid source nodes/architecture/qualification/host cleanup PASS, zero finance/
native/JIT/build; intentional red/two helper FAILs/predeletion cleanup FAIL kept.
Host 163 PIDs/61,460 protected paths/two source-plan transitions; empty synthetic
directories only, zero files/links, scratch zero. Observed free -172,032 B/final
5,862,961,152 B/5,875,214 inodes; retained 6,279,168 B before publication/32 MiB.
All source/artifacts/evidence/data/alphas/env/cache kept. This is not additional
429-group dedup recovery; final core/other 16.7 and 16.8 gates remain open.

Latest Q121-16.7 [routed owner](upgrades/q121-16/NUMBA_ROUTED_OWNER_REPORT.md):
1,022 requests / 876 accounts / 146 profile rejects; 144-cycle persistent reuse,
24 expected report faults, cold and 63 pure/architecture PASS. Host 163 PIDs /
61,393 protected files; 17 files/eight internal links removed without following,
scratch zero; observed free +1,286,144 B, final 5,895,077,888 B / 5,875,309 inodes,
retained 49,324,032 B before publication / 96 MiB. Source/artifacts/all packets/
forecast FAIL/data/alphas/env/cache kept. Other owners/WFO/performance/16.8 OPEN.

Latest Q121-16.7 [portfolio runtime](upgrades/q121-16/NUMBA_PORTFOLIO_RUNTIME_REPORT.md):
72compiledraw+20publicinvocations/101finalpure/architecture/coldPASS;twoFAILs
retained,onecoldreconstructedreport,noaccountreplay. Host167PIDs/52,252protected/
oneplantransition;46inactivefiles/fiveinternallinksremovedwithoutfollowing,
scratch0,free+7,380,992B/final5,739,634,688B/5,885,508inodes,retained14,336,000B
beforepublication/64MiB. Exactsource/artifacts/fullpackets/FAILs/data/alphas/env/
offlinecachekept;fullWFO/remainingowners/soak/performance/currentcore/16.8OPEN.

Latest Q121-16.7 [Numba portfolio source](upgrades/q121-16/NUMBA_PORTFOLIO_WORK_SOURCE_REPORT.md):
945current source/cold nodes/architecturePASS;initialmatcherFAIL/21historicalPASS
retained,independentvalidatorfindingclosed.0finance/JIT/native/build. Host172PIDs/
51,474protectedfiles/fivepreimagetransitions;35syntheticfiles/16internallinks
removedwithoutfollowing,scratch0,observedfree+360,448B/final5,785,853,952B/
5,886,443inodes,retained4,718,592Bbeforepublication/64MiB. All source/artifacts/
FAILs/data/alphas/env/cachekept;compiled/public/soak/performance/16.8OPEN.

Latest Q121-16.7 [actual reactive controls](upgrades/q121-16/REACTIVE_ACTUAL_CONTROL_REPORT.md):
17valid tinycontrols/18actualdispatches/20accountslots, fullraw off/on/Decimal/
original-witness/processworkPASS;one harness-outputFAIL/replacement retained.
66pure+4successor/architecture/originsPASS,no production/build/optimizer change.
Host175PIDs/51,419protectedfiles/oneplanpreimage;sevenfiles/fourinternalpytest
links removed withoutfollowing,scratch0,observedfree+6,512,640B. Finalfree
5,774,921,728B/5,886,444inodes,retained6,782,976Bbeforepublication/64MiB.
Exactartifacts/source/raw/FAILs/data/env/cachekept;freshstage required nextuse.
FullWFOlineage/remainingowners/scoring/soak/performance/16.8remainOPEN.

Latest Q121-16.7 [current reactive native producer](upgrades/q121-16/REACTIVE_CURRENT_NATIVE_PRODUCER_REPORT.md):
one default offline wheel a678b03a/RECORD/origins/handshake/work surfacePASS,
zero accounts/financial/real process. Actual surface found wrong Python export
names; narrow fix/287source+11producer testsPASS,no Rust rebuild,originalFAILkept.
Host178PIDs/51,170protected files/three preimage transitions;341compiler/staging
files/no links removed,scratch0,observedfree+139,550,720B. Free5,801,672,704B/
5,886,779inodes,retained7,757,824B beforepublication/64MiB. Exact artifacts/source/
FAILs/data/env/cache kept. Actual public/process/WFO/soak/performance/16.8OPEN.

Latest Q121-16.7 [original-witness work source](upgrades/q121-16/REACTIVE_WITNESS_WORK_SOURCE_REPORT.md):
285 current cold/source tests/architecture PASS, independent review/no findings;
886 unchanged-source Rust witnesses reused. Zero real fork/native/account/build.
Host 182 PIDs / 51,094 protected files, five exact source/plan preimage transitions;
four inactive synthetic files/no links removed, scratch zero, observed free
+69,632 B. Free 5,818,351,616 B / 5,886,901 inodes; retained 4,182,016 B before
publication / 32 MiB cap. All source/artifacts/evidence/FAILs/data/env/cache kept.
Current native/public/process/WFO/soak/performance and16.8remain OPEN; no CI/release.

Latest Q121-16.7 [Python/process source bridge](upgrades/q121-16/REACTIVE_WORK_BRIDGE_SOURCE_REPORT.md):
262 current cold/source nodes/architecture PASS, 886 unchanged-source Rust
witnesses reused; zero real fork/native/account/build. Two FAILs and the initial
pre-review qualification preserved. Host 175 PIDs / 51,059 protected files and
three exact preimage transitions; five inactive pytest files/no links removed,
scratch zero, observed free +73,728 B. Free 5,845,999,616 B / 5,886,980 inodes,
retained 5,402,624 B before publication / 32 MiB cap. All source/artifacts/old
and new evidence/failures/data/env/cache kept. Current runtime/full WFO/soak/
performance and 16.8 remain open; no CI/release.

Latest Q121-16.7 [feedback/numeric source joins](upgrades/q121-16/REACTIVE_WORK_JOIN_SOURCE_REPORT.md):
92 actual native units/architecture/cold PASS; 175 Python/794 workspace witnesses
source-bound reuse, zero external financial runners or release builds. Host
179 PIDs / 50,974 protected files and four exact preimage transitions; 547 inactive
scratch files/no links removed, scratch zero, observed free +246,226,944 B.
Final free 5,872,336,896 B / 5,887,143 inodes, retained 16,662,528 B before
publication / 64 MiB ceiling. Exact binary/source/preimages/evidence/old failures/
wheels/data/env/cache kept. Current-native/public/process/WFO/soak/performance
and 16.8 still require qualification; no CI/release.

Latest Q121-16.7 [interactive source/offline proof](upgrades/q121-16/INTERACTIVE_WORK_SOURCE_REPORT.md):
175 Python / 870 Rust and architecture PASS; source-only, no release wheel or
Python account. Two compile resource FAILs remain. Exact host-checked Cargo
recoveries removed 111/709 files, observed free +728,563,712/+475,410,432 B;
executed engine binary retained before serial-stage deletion. Final host 175 PIDs /
50,934 protected files and eight exact preimage transitions; 553 scratch files,
no links removed, scratch zero, observed free +243,363,840 B. Final free
5,902,000,128 B / 5,887,237 inodes; retained 35,778,560 B before publication,
cap 64 MiB. All source/binaries/wheels/evidence/FAILs/data/env/cache kept.
Current native/runtime qualification, other owners/soak/performance/16.8 OPEN.

Latest Q121-16.7 [exact native/public controls](upgrades/q121-16/REMAINING_NATIVE_OWNER_RUNTIME_REPORT.md):
one current native wheel, 56 input slots / 36 crossings, accounting/parity/cold/
architecture PASS; zero financial retry. Host 185 PIDs / 50,860 protected files;
337 inactive Cargo/staging/cache files removed, no links, scratch zero. Observed
free +139,304,960 bytes; final free 6,523,936,768 bytes / 5,887,397 inodes;
retained 5,853,184 bytes before report/preimage publication, ceiling 96 MiB.
All wheels/source/full outputs/FAILs/data/env/offline cache kept. Native staging
removed; future use needs fresh exact staging. Original auxiliary thread-plan
limits remain disclosed, not a strict one-thread performance certificate.
Remaining owners/soak/performance and 16.8 stay OPEN; no CI/release.

Latest Q121-16.7[output preparation](upgrades/q121-16/CARRY_OUTPUT_PREPARATION_REQUALIFICATION_REPORT.md):
143source nodes/architecture/actual114encoded-store+dependency proof/current
receipt publisher+consumer/hostcleanupPASS,0newpreps/raw-request decodes/finance/
native/build. Host146PIDs/16216pins,338synthetic files/one internal link removed,
observedfree+3002368B/final12168966144B/inodes6099834, retained9211904B/32MiB.
Original requests/evidence/FAILs/source/artifacts/env/cache kept. Receipt is
current for its source, not fullCarry admission/16.7/16.8qualification.

Latest Q121-16.7[field continuation](upgrades/q121-16/CARRY_FIELD_METADATA_CONTINUATION_REPORT.md):
224current valid source nodes (200reuse/24fresh), architecture/public+unavailable
whole archives/exhaustive readbacks/hostcleanupPASS;0finance/native/optimizer/
build. Host151PIDs/10597pins; empty pytest root only,0files/links, observedfree
-24576B/final12183298048B/inodes6100325, combined87871488B/112MiB. Every old
FAIL/prefix/source/data/artifact/env/cache kept. Scope is storage only; current
114receipt/fullCarry/remaining16.7/16.8remain open. Full-queue reserve not admitted.

Latest Q121-16.7[field metadata](upgrades/q121-16/CARRY_METADATA_FIELD_CHUNKS_REPORT.md):
200source nodes/architecture/independent declaration/hostcleanupPASS; public
199record prefix/timeFAIL retained, noCOMMIT/full-public or unavailablePASS.
Host169PIDs/8444pins;266synthetic files/no links removed, observedfree+2351104B,
finalfree12219269120B/inodes6102923, combined57831424B/112MiB. Source/data/
evidence/artifacts/env/cache kept;0finance/native/search/build. FullCarry and
remaining16.7/16.8stay mandatory; failure is not made PASS by cleanup.

Latest Q121-16.7[complete114request preparations](maintenance/Q121_16_7_CARRY_PREPARATION_COMPLETION_CLEANUP.md):
191source tests/architecture/exact stage/surface/whole body+case readbacksPASS,
0finance/optimizer/build. Final168hostPIDs/17,022pins;11,337inactive files/no
links removed, observedfree+71,442,432B/final9,074,102,272B/6,113,415inodes.
Combinedretained78,864,384B/96MiB, scratch12,288Bemptyparents. All17/110timeFAILs,
source/data/receipts/artifacts/env/cache preserved; no source/financial replay or
old-evidence deletion. FullCarry/remaining16.7/16.8stay mandatory.

Latest Q121-16.7[full Carry preparation](maintenance/Q121_16_7_FULL_CARRY_PREPARATION_CLEANUP.md):
121fresh source tests/architecture/exact stage/surfacePASS;17of114requests
retained before time guard, not full preparation. Host successor177PIDs/
8,558pins preserved,3,975inactive files/no links removed; observedfree+31,215,616B,
final9,156,444,160B/6,116,736inodes. Retained16,523,264B/64MiB, emptyparent4,096B;
20objects/87,459,146decodedB cold readbackPASS for8pairs/singleton. All CLI/time/
watcher/import FAILs/evidence/source/artifacts/env/cache kept;0finance/optimizer/
build. FullCarry/remaining16.7/16.8mandatory; staging no longer installed.

Latest Q121-16.7[Python native-work bridge](upgrades/q121-16/LEGACY_NATIVE_BRIDGE_REPORT.md):
1,414fresh source/cold nodes/architecture/hostcleanupPASS,0actualnative/account/
optimizer/build/benchmark. Host163PIDs/11,282protected files,40synthetic files
removed without links; observedfree-212,992B/final9,290,342,400B/6,120,419inodes.
Retainedincludingpreimages21,975,040B/32MiB andemptyparent4,096B atreceipt.
Commands32.981980942s/cleanup5.361543744s, peakRSS258,621,440B/scratch344,064B.
All7,024pins/indexed receipts rechecked. Source/data/artifacts/evidence/env/cache
kept; exactwheel/public/completelegacy/currentCarry/Mode1/soak/16.8remain open.

Latest Q121-16.7[target transport](upgrades/q121-16/LEGACY_TARGET_TRANSPORT_REPORT.md):
46pure+74offline FFI units/architecture/two hostcleanupsPASS; compile-success/
parserFAIL retained, same authenticated binary executes once. Host163/173PIDs,
3485/3561protected files. Original551Cargo+34synthetic files/two internal links
then one successor synthetic file removed without following. Observedfree
+243834880B/+20480B; finalfree9317253120B/6124831inodes, combinedretained
13205504B/32MiB, emptyparents8192B at receipt. Commands114.559987753s including
87.257742109s FAIL; cleanup2.471322346s/2.184411787s; peakRSS816402432B/scratch
264069120B.3366original/3491successor pins verified. All binary/source/evidence/
data/env/offline cache kept;0wheel/Pythonfinance/optimizer/benchmark/CI/release.

Latest Q121-16.7[direct/shared target native owners](upgrades/q121-16/LEGACY_TARGET_OWNER_REPORT.md):
13pure+620offline Rust unit tests/architecture/named-log verification/hostcleanup
PASS,0Python finance/optimizer/wheel/benchmark. Host164PIDs/2054protected files;
only91Cargo+29synthetic pytest files/one internal link removed without following.
Observedfree+86093824B/finalfree9370890240B/6125126inodes, retained1183744B/
32MiB including old preimages, empty scratchparent4096B at receipt. Commands
56.107716667s/cleanup1.235908916s, peakRSS821329920B/scratch96821248B.1983pins/
receipt hashes verified; all source/data/artifacts/real evidence/env/offline cache
kept. No current Python transport/fulllegacy/16.7/16.8qualification claim.

Latest Q121-16.7[four reference role controls](upgrades/q121-16/CARRY_ROLE_REPORT.md):
727fresh source nodes/architecture/exact-wheel/preparation/four new accounts/
readback/parity/oracle/reconciliation/hostcleanupPASS,0optimizer/fit/build/network.
Host168PIDs/4621protected files; only2staged+1322synthetic files/one internal link
removed without following. Observedfree+15364096B/finalfree9403334656B/6125347
inodes, retained17281024B/128MiB/scratchparent4096B at receipt. Commands
122.846511668s/cleanup1.970371898s, peakRSS411324416B/scratch15384576B.
2046pins/reported refs verified; all original/new financial evidence/source/
artifacts/data/env/offline cache kept. Old QMS inventory is not cleanup. Full
Carry admission/execution and16.7/16.8remain open.

Latest Q121-16.7[original-native references](upgrades/q121-16/CARRY_NATIVE_REFERENCE_REPORT.md):
369fresh nodes/architecture/one retained full archive roundtrip/hostcleanupPASS,
0newfinance. Host164PIDs/3346protected files;1260inactive synthetic files/one
internal test link removed without following. Observedfree+7581696B/finalfree
9443315712B/6128113inodes, retained6709248B/64MiB/scratchparent4096B at receipt.
Commands20.841398047s/cleanup1.357882883s, peakRSS310947840B/scratch7602176B.
2163pins/refs verified; all original and derived evidence/source/artifacts/data/
env/offline cache preserved. Smaller representation is not reclaimed original
evidence or full-study fit; full Carry/16.7/16.8remain open.

Latest Q121-16.7[retained overlap cold](upgrades/q121-16/CARRY_OVERLAP_COLD_REPORT.md):
9pure/architecture/one retained-packet decode/hostcleanupPASS,0newfinance.
Host181PIDs/2159protected files checked; only an empty pytest root removed,
0files/links/observed free delta. Finalfree9467420672B/6129362inodes, combined
retained1200128B/16MiB/scratchparent4096B at receipt. Commands6.233634993s plus
1sprelaunch conservative debit/cleanup0.941961751s, peakRSS285495296B.2109pins/
reported refs verified; prelaunchFAIL/source preimage/tooltrace and all original
financial evidence/source/artifacts/data/env/cache kept. Logical overlap is not
compressed saving; full Carry/16.7/16.8remain open.

Latest Q121-16.7[current Carry coordinator source](upgrades/q121-16/CARRY_COORDINATOR_SOURCE_REPORT.md):
239fresh nodes/architecture/hostcleanupPASS,0account/optimizer/fit/build/network.
Host165PIDs/2752protected files checked; only743synthetic pytest files/one
internal link removed without following. Observedfree+4538368B/finalfree
9480585216B/6129496inodes, retained3911680B/32MiB/scratchparent4096B at receipt.
Two commands9.091772931s/cleanup1.095782302s, peakRSS219312128B/scratch4554752B.
2019pins/50examples verified afterward; source/real evidence/artifacts/data/env/
cache kept. Full current Carry admission/execution and16.7/16.8remain open.

Latest Q121-16.7[complete provenance source](upgrades/q121-16/CARRY_STUDY_PROVENANCE_REPORT.md):
212actual pure/architecture/hostcleanupPASS,0account/optimizer/fit/build/network.
Host170PIDs/2617protected files checked; only696synthetic pytest files/one
internal link removed without following. Observedfree+3731456B/finalfree
9506025472B/6130345inodes, retained3534848B/32MiB/scratchparent4096B at receipt.
Two commands7.733082792s/cleanup0.941978175s, peakRSS195801088B/scratch3739648B.
1965sealed source/input pins verified afterward; all real financial evidence,
source/artifacts/data/env/cache retained. Full Carry/16.7/16.8remain open.

Latest Q121-16.7[live writer pilot](upgrades/q121-16/CARRY_LIVE_PILOT_REPORT.md):
183actual pure tests/architecture/exact-wheel/preparation/one new730Daccount/
full output readback/independent accounting/hostcleanupPASS. Host166PIDs and
2751protected files checked; only698inactive import/pytest files/one internal
link removed without following. Observedfree+9613312B/finalfree9527603200B,
retained7622656B/128MiB, empty scratchparent4096B at receipt. Six commands
49.077567188s/cleanup1.132383455s, peakRSS502345728B/scratch9740288B. All source/
artifacts/inputs/real account evidence/FAILs/logs/JUnit/env/cache kept; no optimizer/
build/network. Full Carry/legacy/Mode1/soak/16.8 remain open.

Latest Q121-16.7 [live capture source](upgrades/q121-16/CARRY_LIVE_CAPTURE_REPORT.md):
175actual pure nodes/architecture/two host cleanups PASS, original collection
ERROR retained;0account/optimizer/build. Host157/163PIDs,1970/2502protected
files; an empty root then696synthetic files/one internal link removed without
following. Observed free0/+3723264B, finalfree9545076736B, retained3608576B/
32MiB, emptyparents8192B. PeakRSS200478720B/scratch3743744B; commands10.253041s/
cleanup1.912319s. All source/real evidence/artifacts/data/env/cache preserved.
Injected hook proof is not actual live/public/whole-study qualification.

Latest Q121-16.7 [study writer source/cold joins](upgrades/q121-16/CARRY_STUDY_WRITER_REPORT.md):
376 distinct current nodes/architecture/eight original score-request-native joins
and three host cleanups PASS; scalar FAIL and two prelaunch failures retained.
Host160/158/163PIDs,5463/5346/4817protected files;10130synthetic files/nine
internal links removed without following. Final free9567367168B, combined
retained18223104B/32MiB, empty scratch parents12288B. PeakRSS546918400B is the
admitted1GiB cold consumer; source398479360B/scratch39825408B. Commands103.959633s
plus10s conservative prelaunch debit/cleanup9.889701s. All real data/evidence/
source/artifacts/env/cache kept. Live writer/WFO/16.7/16.8 remain open.

Latest Q121-16.7[retained real-packet transcodes](upgrades/q121-16/CARRY_RETAINED_TRANSCODE_REPORT.md):
265actual cold nodes/architecture/eight full-tree comparisons/reconciliation/
hostcleanupPASS,0native/account/optimizer/build.159hostPIDs/5525protected files;
11372synthetic files/seven internal links removed without following. Observed
cleanupfree+50958336B/finalfree9602031616B; retained14430208B/64MiB, emptyparent
4096B. PeakRSS360845312B/scratch50966528B; commands77.983322s+cleanup3.179326s.
All old/new real packets/source/artifacts/FAILs/logs/env/cache kept.47.91% smaller
derived representation is not reclaimed disk or full-study/performancePASS.

Latest Q121-16.7[packed capture source](upgrades/q121-16/CARRY_PACKED_ARCHIVE_SOURCE_REPORT.md):
236distinct current cold nodes/architecture/three hostcleanupsPASS, twoFAILs kept,
0native/account/optimizer/build.164/162/162hostPIDs,2566/2037/2019protected files;
8440/322/55registered synthetic files/seven internal links removed without
following. Observedfree+37892096B/+1552384B/+417792B, finalfree9352798208B;
combinedretained5349376B/16MiB, emptyparents12288B. PeakRSS360562688B/scratch
37908480B; commands56.005061s plus4.640445scleanup. All source/artifacts/actual
accounts/data/FAILs/logs/env/cache kept. Whole writer/current Carry/16.7/16.8open.

Latest Q121-16.7[Carry writer source](upgrades/q121-16/CARRY_WRITER_PREPARE_ONCE_REPORT.md):
200actual cold nodes/architecture/hostcleanupPASS,0native/account/optimizer/build.
163hostPIDs/2565protected files;8431synthetic files/seven internal links removed
without following. Observedfree+37834752B/finalfree9365618688B; retained3346432B/
16MiB, empty scratchparent4096B. PeakRSS359575552B/scratch37851136B; commands
40.997165s plus1.796768scleanup. Source/artifacts/data/FAILs/logs/env/cache kept.
V1/V2 formats/caps retained; complete writer/current Carry/16.7/16.8stillopen.

Latest Q121-16.7[legacy bridge](upgrades/q121-16/LEGACY_BRIDGE_SOURCE_REPORT.md):
1075distinct current source nodes/architecture/two hostcleanupsPASS; original
architectureFAIL kept, no threshold exception.169then165hostPIDs/5184then2423
protected files;35pytest files then an empty root removed, no links. Observed
free+548864B/-4096B, finalfree9382445056B, combinedretained18780160B/32MiB,
empty scratchparents8192B. PeakRSS232722432B/scratch299008B;23.926910scommands
plus2.813907scleanup. All source/artifacts/data/FAILs/logs/env/cache preserved,
0native/account/optimizer/build. Native owners/full16.7/16.8remain open.

Latest Q121-16.7[zero-stale mask](upgrades/q121-16/TRADABILITY_FAST_PATH_REPORT.md):
132pure/six exact helper comparisons/architecture/hostcleanupPASS,0finance/
optimizer/native/build.164hostPIDs/2441protected files; only an empty pytest
root removed, observedfree0B, finalfree9427828736B, retained3284992B/16MiB,
scratchparent4096B. PeakRSS168292352B/scratch8192B;8.328310scommands plus
0.721911scleanup. All source/artifacts/oldaccounts/inputs/masks/samples/FAILs/
logs/env/cache kept. Helper gain is not matched whole-WFO/16.7/16.8PASS.

Latest Q121-16.7[Mode1 fixed profiles](upgrades/q121-16/MODE1_SCORER_PROFILE_REPORT.md):
27current coldPASS/architecture/six accounts/three exact pairs/two hostcleanups
PASS; first stagingFAIL and24oldPASS retained,0optimizer/account retries/build.
167then168hostPIDs/2034then2270pins; registered inactive import/pytest only,
observedfree+15994880B/+16072704B, finalfree9436975104B, combinedretained6025216B/
32MiB at cleanup, emptyparents8192B. PeakRSS339226624B/scratch16084992B;
commands31.650427s+cleanup1.581252s. Source/artifacts/fullpackets/profiles/FAILs/
logs/env/cache kept; staging removed. Matched regression/16.7/16.8stillopen.

Latest Q121-16.7[current Carry fixed pilot](upgrades/q121-16/CARRY_CURRENT_PILOT_REPORT.md):
173coldPASS/architecture/exact-wheel/source-input/8controls/3pairs/5moneyoracles/
hostcleanupPASS.165hostPIDs/5600protected files;2staged files plus8159pytest files
and4internal test links removed without following. Observedfree+42283008B, final
free9467092992B, retained82534400B/128MiB, empty scratchparent4096B. Commands
688.871641s/cleanup3.059081s, peakRSS904413184B/scratch42291200B. All source/data/
artifacts/packets/FAILs/logs/env/offlinecache kept; staging no longer installed.
No optimizer/reruns/build/network; full current Carry/legacy/Mode1/soak/16.8open.

Latest Q121-16.7[financial work ledger](upgrades/q121-16/FINANCIAL_WORK_LEDGER_SOURCE_REPORT.md):
925current coldPASS/architecture/retained reduction/hostcleanupPASS,0finance/
optimizer/native/build.158hostPIDs/5614protected files;35registered inactive
pytest files removed, observedfree+290816B, finalfree9570156544B. Retained
13856768B/16MiB at receipt, empty scratchparent4096B; commands16.597911073s
plus cleanup1.712125515s, peakRSS226406400B/scratch299008B. All source/data/
artifacts/oldFAILs/packets/logs/JUnit/env/offlinecache preserved. Nine old accounts
reduced without rerun; original parent clock/public-returnFAIL remain unqualified.
Legacy/full current Carry/Mode1/soak and16.8stillopen.

Latest Q121-16.7[remaining four lineage invocations](upgrades/q121-16/WFO_LINEAGE_COMPLETION_REPORT.md):
143current coldPASS/allnewruntime gates/hostcleanupPASS.161PIDs/5269protected
files, only2import+13pytest files removed; observedfree+6172672B, finalfree
9605398528B, retained4349952B/32MiB plus14983168Bprotected oldevidence, empty
scratchparent4096B. All packets/inputs/source/FAILs/wheel/data/env/cache kept;
four new accounts, no oldaccount/optimizer rerun or build. Original bad clock
and public-returnFAIL remain; no wholephase/installed/native-staging claim.

Latest Q121-16.7[public lineage prefix](upgrades/q121-16/WFO_PUBLIC_LINEAGE_PREFIX_REPORT.md):
108current coldPASS/architecture/eight host cleanupsPASS; five actual accounts
and all six commandFAILs/full requests/packets/source preimages/wheel/data/envs
kept.164then161hostPIDs;3292pins in seven lanes/3631last. Registered inactive
import/pytest only removed,32KiBempty parents remain. Final free9619181568B,
combined retained14979072B/32MiB before index. Mixed observed free deltas are
retained; no blanket net-reclamation or wholephase/clock-prefixPASS claim.
Four financial invocations remainHELD; no optimizer/account rerun/native build.

Latest Q121-16.7[financial lineage source](upgrades/q121-16/WFO_PHYSICAL_LINEAGE_SOURCE_REPORT.md):
795distinct current coldPASS(760reuse/35fresh), architecture and three host
cleanupsPASS.160PIDs each/3831then3831then3951protected files;35synthetic files
and registered empty pytest roots only. Observedfree-4096B/+290816B/0B, final
free9670254592B, retained13971456B before final index, empty scratchparents12288B.
Source/data/wheels/allFAILs/JUnit/pins/logs/env/cache kept.0native/account/optimizer/
build; public WFO/legacy/whole counters/Mode1/Carry/soak and16.8remain open.

Latest Q121-16.7[exact native/public work](upgrades/q121-16/NATIVE_WORK_PUBLIC_QUALIFICATION_REPORT.md):
eight qualified cases/nine attempted accounts,25current cold nodes/architecture
and two host-cleanup receiptsPASS.160PIDs each/1743then1853protected files;
registered inactive cargo/import/pytest only, observedfree+138612736B/+131072B,
finalfree9703424000B, empty scratchparents8192B, retained5672960B before final
index. Exact wheel/source/preimages/FAILs/packets/logs/envs/cache/data preserved;
one raw attempt remainsUNCERTIFIED, prelaunch metadataFAIL retained. Native
staging removed; not currently installed. Full16.7lineage/Mode1/Carry/soak and
16.8stillopen, no optimizer/network/CI/release.

Latest Q121-16.7[Mode1 helper diagnostic](upgrades/q121-16/MODE1_HELPER_DIAGNOSTIC_REPORT.md):
eight numeric-parity cells/9cold nodes/architecture/host cleanupPASS, no regression
closure or account/native/optimizer/build. Initial writerFAIL/uncertified mask
attempt and all raw samples retained; one completed cell reused, seven new.
157hostPIDs/1625protected files; only two empty pytest roots removed,0files/links.
Observedfree+4096B/free9731792896B, retained2486272B, empty scratchparents8192B at
receipt. Combined9.040042s/300s; existing performance gates/16.7--16.8stay open.

Latest Q121-16.7[financial bridge source](upgrades/q121-16/FINANCIAL_WORK_BRIDGE_SOURCE_REPORT.md):
717distinct current coldPASS(141fresh/576reuse), architecture/host cleanupPASS.
161hostPIDs/4091protected files;65registered synthetic pytest files removed,
no source/artifact/evidence/env/offline dependency deletion. Observedfree+544768B,
free9757458432B/retained13139968B at receipt, empty scratchparents8192B remain.
Combined16.703835s/600s, peakRSS140660736B/scratch557056B. Initial712PASS and
review preimages retained;0account/native/build/optimizer/timing/CI/release.
Exact-wheel/public lineage/legacy/Carry/performance/soak and16.8remain open.

Latest Q121-16.7[native work owner](upgrades/q121-16/NATIVE_WORK_OWNER_REPORT.md):
624engine/21FFI Rust +90cold Python currentPASS, architecture/host cleanupPASS.
156hostPIDs/1852protected files,677reproducible Cargo files and registered empty
pytest roots removed; source/artifacts/evidence/envs/offline dependencies kept.
Observedfree+1990037504B/free9785663488B; retained3567616B/32MiB, empty scratch
parents20480B. All failures/requalification costs retained:302.212474s combined,
peakRSS1377087488B/scratch2156494848B. No wheel or Python account/study/CI/release;
bridge/legacy/full-study/16.7--16.8qualification remains open.

Latest Q121-16.7[Python capture source](upgrades/q121-16/ACTUAL_WORK_CAPTURE_SOURCE_REPORT.md):
173distinct current nodes/architecture and host cleanupPASS. Both registered
pytest roots removed after159hostPIDs/2088protected files, no files/symlinks
deleted; empty scratch parents8192B retained. Observedfree+4096B,
free9804648448B/retained3493888B at receipt; combined10.527420s including original
fixtureFAIL. Source/artifacts/all evidence/envs/cache kept. No account, optimizer,
native/build/benchmark/CI/release; full16.7/16.8 remain open.

Latest Q121-16.6[scoped acceptance](upgrades/q121-16/PHASE_16_6_ACCEPTANCE_REPORT.md)
closes remaining preset/source-binding/U08consumer work. U08host165PIDs/
1775protected files PASS;23synthetic files/one internal link removed without
following,observedfree+159744B,scratchparent4096B,retained2154496B/32MiB.
Phase431398912B/512MiB/free9833607168B at receipt. Earlier preset/binding
cleanup receipts and allFAILs/artifacts/data/source/envs retained. Onlydocs/index
metadata written after cleanup; no new scratch/deletion or finance.16.7/16.8
and final artifact/remote/publication qualifications remain separate.

Latest Q121-16.6 [helper-scope qualification](upgrades/q121-16/PACKET_B_HELPER_SCOPE_REPORT.md):
30freshPASS,772verified reusedPASS, supported export/architecturePASS.
[Host cleanup](maintenance/Q121_16_6_HELPER_SCOPE_CLEANUP.md):169PIDs/0busy,
220new-reference files plus full1524inherited pins unchanged; one synthetic file
and one internal symlink removed without following.20480allocatedB removed,
observedfree+16384B, scratch0. Post-receipt retained8011776B/8MiB, new835584B
within1MiB forecast; all FAILs/artifacts/data/source/envs retained. Grant
74.428038/180s, no native/account/build/16.7/CI/release. Full envelope stillHELD.

Latest Q121-16.6 [helper-scope review](upgrades/q121-16/PACKET_B_HELPER_SCOPE_REVIEW.md)
is static/source-reading and documentation only: no test, runtime lane, account,
consumer, scratch or deletion. Selected source/evidence hashes unchanged;
existing cleanup receipt and FAIL remain. The demonstrated checker false
positive has a separately proposed repair, not a new successful qualification.

Latest Q121-16.6 error/partial composition:
[report](upgrades/q121-16/PACKET_B_ERROR_COMPOSITION_REPORT.md),
[cleanup](maintenance/Q121_16_6_ERROR_COMPOSITION_CLEANUP.md).
29freshPASS/1source-authentication auditFAIL,743validPASS reused; no automatic
retry/repair/account. Subsequent approved6.938111s cold diagnostic saved
`HELD_HELPER_REFERENCE_OUTSIDE_AUDITED_PRIVACY_SCOPE`, without source repair,
test rerun or new scratch. Original host cleanup receipt/hashes unchanged;
later combined retained7172096B/8MiB, scratch0. Qualification remainsHELD.
Two authored failure packets archived losslessly before cleanup,11948Btar.gz.
Host170PIDs/118new-or-referenced pins and1524inherited pins unchanged; scratch0.
90112allocatedB removed, observedfree delta-57344B (not a claimed increase),
free10150707200B; combined02--06retained7147520B/8MiB at receipt. All FAIL/log/
JUnit/source/artifacts/data/cache/envs kept; no finance/build/16.7/CI/release.

Latest Q121-16.6 output-proof recovery:
[report](upgrades/q121-16/PACKET_B_OUTPUT_RECOVERY_REPORT.md),
[facts](upgrades/q121-16/packet_b_output_recovery_result.json).
38fresh/525verified reused=563distinct validPASS;3invalidated historicalPASS
explicitly rerun,4FAIL calls retained. Full declaration/authored packet export
and architecturePASS; normal/error/history output admission remainsHELD.
Final host167PIDs/1532pins/0busyPASS, scratch0;77synthetic files/12internal
symlinks removed without following, allocated3727360B/observedfree+3710976B.
Combined02--04retained2744320B/8MiB, free10763038720B at receipt. Earlier03
cleanup175PIDs/1423pinsPASS, empty4096B directory removed/free delta0.
Source/wheel/artifacts/old and new evidence/cache/envs/data preserved;
0native/account/build and no16.7/CI/release. Grant32.817860/120s cumulative.

Latest Q121-16.6 metadata fixture successor:
[report](upgrades/q121-16/PACKET_B_OUTPUT_FIXTURE_SUCCESSOR_REPORT.md),
[facts](upgrades/q121-16/packet_b_output_fixture_successor_result.json).
6freshPASS/1bundle-assertion fixtureFAIL,519earlier validPASS preserved; no
native/account/build. Host166PIDs/2280pins/0busyPASS, scratch0, empty directory
allocation4096B removed/observedfree delta0. No scratch files/symlinks deleted;
retained790528B/8MiB, free10769612800B at receipt. Original/current evidence,
source and artifacts unchanged. Assertion recovery requested, no automatic retry.

Latest Q121-16.6 fixed-control output proof:
[report](upgrades/q121-16/PACKET_B_OUTPUT_PROOF_REPORT.md),
[facts](upgrades/q121-16/packet_b_output_proof_result.json).
288freshPASS/1new metadata-fixtureFAIL; prior231PASS verified unchanged.
Architecture/exportNOT_RUN, complete output boundsHELD,0native/account/build.
Host166PIDs/2665protected files/0busyPASS; five synthetic scratch files and one
internal pytest symlink removed without following, allocated69632B removed,
observedfree+65536B, scratch0/free10773602304B at receipt. Retained4485120B/8MiB;
source/wheel/logs/JUnit/FAILs/cache/envs/data preserved. No automatic repair,
native execution,16.7/CI/release; fixture successor needs separate approval.

Latest Q121-16.6 public-controls fixture successor:
[report](upgrades/q121-16/PACKET_B_PUBLIC_CONTROLS_FIXTURE_SUCCESSOR_REPORT.md),
[facts](upgrades/q121-16/packet_b_public_controls_successor_result.json).
134fresh/97verified reused=231distinctPASS, architecture/manifestPASS;
originalFAIL retained, no native/account/build. Host170PIDs/2089protected files/
0busyPASS;50synthetic scratch files/nine internal symlinks removed without
following. Allocated512000B removed/observedfree+499712B, scratch0,
free10795814912B at receipt. Combined retained4235264B/8MiB at cleanup;
source/wheel/evidence/cache/envs/data kept. Full output admission/actual accounts/
long replay/visuals remainHELD; no16.7/CI/release.

Latest Q121-16.6 public controls preparation:
[report](upgrades/q121-16/PACKET_B_PUBLIC_CONTROLS_PREPARATION_REPORT.md),
[facts](upgrades/q121-16/packet_b_public_controls_preparation_result.json).
97PythonPASS/1negative-fixtureFAIL, remaining pure/architectureNOT_RUN; no
native import/account/build. Initial sandbox cleanup stopped before deletion;
host continuation169PIDs/1669protected files/0busyPASS, all hashes unchanged.
Registered ignored synthetic pytest scratch only:21files/four internal symlinks,
allocated262144B removed, observedfree+249856B, scratch0/free10704482304B.
Retained1720320B/8MiB at cleanup; source/wheel/logs/JUnit/nodes/prior evidence,
cache/envs/data kept. Source successor requires approval; output certificates,
public financial controls/long replay/visuals stayHELD, no16.7/CI/release.

Latest Q121-16.6 controller bootstrap successor:
[report](upgrades/q121-16/PACKET_B_CONTROLLER_BOOTSTRAP_REPORT.md),
[facts](upgrades/q121-16/packet_b_controller_bootstrap_result.json).
206Python/source, fresh-stage same-wheel surface/20caps/architecturePASS;
0Rust/build/account. OriginalFAIL unchanged. Host167PIDs/2613pins/0busy,
allocated6098944B removed, observedfree+6373376B; scratch0/free10761949184B.
Successor retained3448832B/8MiB; combined9404416B/32MiB. All source, original
wheel/evidence/cache/envs kept; target cleaned. Public financial controls,
long full-audit/output, five accounts/visuals remain open; no16.7/CI/release.

Previous Q121-16.6 controller native qualification:
[report](upgrades/q121-16/PACKET_B_CONTROLLER_NATIVE_REPORT.md),
[facts](upgrades/q121-16/packet_b_controller_native_result.json).
694Rust/181harness parentsPASS; one wheel/RECORD/stagingPASS, surfaceFAIL on
dependency bootstrap guard, architectureNOT_RUN. No retry or Python account.
Host164PIDs/1967pinsPASS; four registered roots removed, scratch0. Allocated
files2569826304B removed, observedfree+2570924032B; afterfree10768687104B,
retained5951488B. Exact wheel/FAIL/logs/source/data/cache/envs preserved.
Staging is no longer installed. Bootstrap successor requires separate approval;
whole16.6/16.7/CI/release remain open. No financial source change this tranche.

Current Q121-16.6 controller source/cold exit:
[report](upgrades/q121-16/PACKET_B_CONTROLLER_SOURCE_REPORT.md).
322Python parents/architecturePASS; Rust syntax only, compilation/testsNOT_RUN.
Final host cleanup171PIDs/2340unchanged pins/0busy; scratch0, allocated files
removed3260416B, observedfree+3186688B; retained7061504B/free10755076096B.
Both grid tranche receipts/source/data/artifacts kept, no native/account/build/
network/render. Long full-audit bound, exact native qualification, five joint
accounts and rendering remainHELD. This historical source-only receipt predates
the separately approved native execution/partial result above.

Current Q121-16.6 FX/input continuation:
[report](upgrades/q121-16/PACKET_B_FX_AND_INPUT_REPORT.md),
[facts](upgrades/q121-16/packet_b_fx_input_result.json),
[host cleanup](maintenance/Q121_16_6_FX_INPUT_CLEANUP.md).
F0/F1spent5/61requests, raw/hash evidence kept, four hourly gaps,731/731daily
FXboundaries;74current input-source parents/architecturePASS, zero new finance.
Initial host170PIDs/1152pins closes seven roots; final source-hardening cleanup
166PIDs/1156pins/0busy removes only its new135168B scratch, observedfree+135168B.
Both receipts and all raw evidence remain, scratch0. Funding inputs are source-only;
actual coordinator/TA bridge/native funding/five joint accounts/visuals remain
held. No cache/env/service/evidence deletion or16.7/CI/release authority.

Current Q121-16.6 Packet B source-only exit:
[report](upgrades/q121-16/PACKET_B_SOURCE_REPORT.md),
[facts](upgrades/q121-16/packet_b_source_result.json) and
[host cleanup](maintenance/Q121_16_6_PACKET_B_SOURCE_CLEANUP.md).
98cold parents/architecture/source reviewPASS, no account/optimizer/build/
render/network. Seven registered scratch roots closed,148hostPIDs/2629pins,
source/data/artifacts/evidence kept. Final directory-inclusive guardPASS,
scratch0; sandbox failure and historical file-only telemetry retained. Actual
shared coordinator/FX/funding/replay and remaining visuals stayHELD; preparing
FX admission does not authorize HTTP or close16.6/CI/release.

Current Packet A V2 scoped exit:
[final report](upgrades/q121-16-5/NIGHT_PACKET_A_V2_FINAL_REPORT.md),
[facts](upgrades/q121-16-5/night_packet_a_v2_final_result.json) and
[host/resource custody](maintenance/Q121_PACKET_A_NIGHT_V2_FINAL_CLEANUP.md).
15actual accounts/0reruns/343distinct source-regression IDs; prefix/retention/
default/copy proofs and all final role inventoriesPASS, scratch0. Historical
role overhead exceptions/FAILs remain, not retroactivePASS. Exact native/source
proof is local and bounded;16.6--16.8/CI/release remain separate. Source/data/
artifacts/active envs kept; only reviewed inactive test/staging scratch removed.

Historical Packet A compiled qualification exit:
[report](upgrades/q121-16-5/PACKET_A_NATIVE_QUALIFICATION_REPORT.md),
[facts](upgrades/q121-16-5/packet_a_native_qualification_result.json) and
[host cleanup](maintenance/Q121_PACKET_A_NATIVE_QUALIFICATION_CLEANUP.md).
592engine PASS (476reused/116fresh),82dependent/11FFI PASS;184original and27
successor harness PASS with189distinct nodes. One original fixtureFAIL retained.
Exact native wheel/RECORD/origin/descriptor/class-surface/architecturePASS,
zero Python financial calls. Host180PIDs/1818protected files/scratch0;
2557935616allocated scratch-file bytes removed, all artifacts/evidence kept.
Nonempty getters/public G01--G03/prefix/accounting remain HELD, phase16.5OPEN.

Historical Packet A source-only exit:
[report](upgrades/q121-16-5/PACKET_A_SOURCE_REPORT.md) and
[host cleanup](maintenance/Q121_PACKET_A_SOURCE_CLEANUP.md).
Pure302PASS (220new/82reused), architecturePASS; old1FAIL retained,
Rust/native NOT_RUN. Successor host181PIDs/0busy,
1083pins unchanged, registered scratch removed/scratch0; no environment,
cache, source, data or evidence deletion. Fixture recovery is complete.
[Native admission](upgrades/q121-16-5/PACKET_A_NATIVE_QUALIFICATION_ADMISSION.md)
was prepared in a metadata-only round, with
[metadata cleanup](maintenance/Q121_PACKET_A_NATIVE_ADMISSION_CLEANUP.md).
Subsequent native execution has a distinct approved grant/report above; no
CI/release grant or attribution of native results to source-only tests.

Current Q121 acceptance reconciliation:
[status](upgrades/q121-16/CURRENT_ACCEPTANCE_STATUS.md),
[completion design](upgrades/q121-16/REMAINING_ACCEPTANCE_COMPLETION_PACKAGE.md)
and [metadata-only custody](maintenance/Q121_ACCEPTANCE_RECONCILIATION_CLEANUP.md).
No new scratch/env/cache/account/build or deletion; old runtime/cleanup receipts
are unchanged. The most recent executed consumer cleanup remains
[runtime controller closeout](maintenance/Q121_RUNTIME_CONTROLLER_CLEANUP.md),
with both installed rostersPASS/scratch0. Older entries below are historical,
not a current claim that those consumers or P-EXEC still wait for execution.

Historical Q121-16.5 transitive source/admission review exit:
[Review](upgrades/q121-16-5/REASON_SOURCE_CLOSURE_REVIEW.md),
[facts](upgrades/q121-16-5/reason_source_review.json) and
[no-scratch closeout](maintenance/Q121_16_5_REASON_SOURCE_REVIEW_CLEANUP.md).
No new test/native/account/staging/build/decode or `.maturin` write; no scratch,
deletion, host PID scan or reclaimed-capacity claim. Two read-only reviewers
closed.198 source identities/1921 string groups plus typed provenance support
the128B reason premise; executable binding/native admission remain pending.
11s conservative metadata upper gives source853.132880/900s and priorgrant
86.605507/90s. Native577.677243s and retained2359296B/phase64757760B unchanged.
All old artifacts/evidence/FAILs/source/data/envs preserved. Separate proposed
A128KiB/B32MiB lanes are not activated, no16.6/CI/push/release.

Previous Q121-16.5 regular-file successor exit:
[Report](upgrades/q121-16-5/COMPACT_REGULAR_FILE_REPORT.md),
[facts](upgrades/q121-16-5/compact_regular_file_result.json) and
[host cleanup](maintenance/Q121_16_5_COMPACT_REGULAR_FILE_CLEANUP.md).
OnefreshPASS/310reviewedreuse ->311puretargetPASS, architecturePASS;
not wholephase/native/source-reason certification. Host170PIDs/1283pins/0busy,
exactignoredsyntheticscratch4096allocatedB removed, observedfree+45056B,
scratch0. Complete console/JUnit/hashchain kept in8 losslessgzipmembers,
2536logical/4096allocatedB; nooverflow, alloldFAILs/evidence kept. Current
retained2359296B exactlyat2.25MiBcap; phase64757760B/96MiB. Command2.359164s+
cleanup0.705827s+metadata2s=5.064991s, sourceupper842.132880/900s andgrant
75.605507/90s. Core/Rust/accounting/data/artifacts/envs unchanged. No native/
decode/build/network/16.6/CI/release; newwork requires fresh admission.

Previous Q121-16.5 oracle-type qualification fail-stop exit:
[Report](upgrades/q121-16-5/COMBINED_COLD_ORACLE_TYPE_REPORT.md),
[facts](upgrades/q121-16-5/combined_cold_oracle_type_result.json) and
[host cleanup](maintenance/Q121_16_5_COMBINED_COLD_ORACLE_TYPE_CLEANUP.md).
Fresh61PASS/onecodecFAIL/zeroNOT_RUN, D04/ledgerregressionsPASS. No repair/rerun
afterfail; architectureNOT_RUN. Host167PIDs/1283pins/fourfiles/0busy; exact
syntheticscratch1515520allocatedB removed, observedfree+2248704B, scratch0.
Fullconsole/failure/JUnit losslessreceipt verified before rawscratchcleanup,
186journalrecords reconcile, nooverflow. Afterreceiptretained2355200B/2.25MiB/
phase64753664B/96MiB, new32KiB/forecast36KiB;4KiBheadroom. Sourceupper837.067889/
900s/grant70.540516/90s retain alloldcosts/FAILs. Source/data/artifacts/envs kept;
no core/Rust/account/engine/native/decode/build/network/16.6/CI/release.

Previous Q121-16.5 cold-verdict diagnostic exit:
[Report](upgrades/q121-16-5/COMBINED_COLD_VERDICT_REPORT.md),
[facts](upgrades/q121-16-5/combined_cold_verdict_result.json) and
[host cleanup](maintenance/Q121_16_5_COMBINED_COLD_VERDICT_CLEANUP.md).
Diagnosis complete, cold-oracle list/tuplebug identified; no fix/suite/account/
engine/native run. Qualification111PASS/oneFAIL/55NOT_RUN unchanged. Host166PIDs/
1283pins/11oldhashes/twofiles/0busy. Exactsyntheticscratch45056allocatedB removed,
observedfree+57344B, scratch0. Three full diagnosticfiles occupy16KiB/forecast,
afterreceiptretained2322432B/2.25MiB/phase64720896B/96MiB. Sourceupper819.959015/
900s/currentgrant53.431643/90s retainoldcosts; allsource/data/artifacts/envs and
FAILs kept, no code/oracle/fixture change. No16.6/CI/push/release; phaseOPEN.

Previous Q121-16.5 durable-pure fail-stop exit:
[Report](upgrades/q121-16-5/COMBINED_BOUND_QUALIFICATION_REPORT.md),
[facts](upgrades/q121-16-5/combined_bound_qualification_result.json) and
[host cleanup](maintenance/Q121_16_5_COMBINED_BOUND_QUALIFICATION_CLEANUP.md).
Fresh111PASS/oneFAIL/55NOT_RUN, durable336reports/JUnit reconcile, no time/RSS
stop. D04 whole-packet reason abbreviated/unknown; no repair/retry, architecture
NOT_RUN. Host158PIDs/1283pins/10files/0busy; exact synthetic scratch1036288
allocatedB removed (legacy logical-key label), observedfree+1712128B, scratch0.
After receipt retained2306048B/2.25MiB, phase64704512B/96MiB. Input reuse uses
authenticated hardlinks; old bytes/mtime, allFAILs/source/data/artifacts kept.
New JUnit losslessly compressed/readback before only new raw encoding removed.
Sourceupper811.976539/900s carries oldcosts/allowance, native unchanged. No
native/account/decode/build/network/16.6/CI/release; whole phaseOPEN.

Previous Q121-16.5 bound-diagnostic/source fail-stop exit:
[Report](upgrades/q121-16-5/COMBINED_BOUND_REPORT.md),
[facts](upgrades/q121-16-5/combined_bound_result.json) and
[host cleanup](maintenance/Q121_16_5_COMBINED_BOUND_CLEANUP.md).
Seven declared wire domains fit unchanged caps; source reason closure/native
conformance remain held. Pure time-guard FAIL retained, no terminal case/JUnit
artifacts, no fresh certified PASS, architecture NOT_RUN, no retry. Diagnostic
host158PIDs/1274pins/6files and source177PIDs/1278pins/14files,0busy. Source
scratch937984allocatedB removed (legacy logical-key label), observedfree+1409024B;
scratch0. After receipt retained2236416B/owner-approved2.25MiB, phase64643072B/
96MiB. All data/artifacts/evidence retained; sourceupper766.527373/900s includes
guard/shutdown overrun, native unchanged. No native/account/decode/build/network/
16.6/CI/release. Further qualification requires a separately approved successor.

Previous Q121-16.5 qualified-resolver fail-stop exit:
[Report](upgrades/q121-16-5/COMBINED_INVOCATION_REPORT.md),
[facts](upgrades/q121-16-5/combined_invocation_result.json) and
[host cleanup](maintenance/Q121_16_5_COMBINED_INVOCATION_CLEANUP.md).
Resolver12PASS; fresh38PASS/oneD04wire-domainFAIL/28NOT_RUN,206PASSreused;
architectureNOT_RUN. No caps/audit/accounting change or post-failure retry.
Host157PIDs/1267pins/1272oldstats/11files/0busy; exact scratch40960allocatedB
removed (legacy logical-key label), observedfree+102400B, scratch0. Retained
after receipt1970176B/2MiB, phase64376832B/96MiB. All evidence/data/artifacts
kept; sourceupper708.761927/900s carries oldcosts/allowance, native unchanged.
No native/account/decode/build/network/16.6/CI/release; whole phaseOPEN.

Previous Q121-16.5 combined-closure fail-stop exit:
[Report](upgrades/q121-16-5/COMBINED_CLOSURE_REPORT.md),
[facts](upgrades/q121-16-5/combined_closure_result.json) and
[host cleanup](maintenance/Q121_16_5_COMBINED_CLOSURE_CLEANUP.md).
Approved four-pin roster recovery/fresh seal/collectPASS; pure225PASS/oneFAIL/
35NOT_RUN, architectureNOT_RUN. Bare-name invocation resolver sees two classes'
backtest methods; no post-failure repair/retry. Host161PIDs/1262pins/11files,
0busy; exact scratch2273280logicalB removed, observedfree+2891776B, scratch0.
Combinedretained1482752B/2MiB, phase63889408B/96MiB; all data/artifacts/evidence
kept. Sourceupper667.769101/900s carries failure costs/final allowance, native
debit unchanged. No native/account/decode/build/network/16.6/CI/release.

Previous Q121-16.5 combined-source pure exit:
[Registration](upgrades/q121-16-5/COMBINED_SOURCE_REGISTRATION.md),
[report](upgrades/q121-16-5/COMBINED_SOURCE_REPORT.md),
[facts](upgrades/q121-16-5/combined_source_result.json) and
[host cleanup](maintenance/Q121_16_5_COMBINED_SOURCE_CLEANUP.md).
195pure/architecturePASS, no account/native/payload/decode/build/network.
Host160PIDs/1249pins/1242historical stats/17currentfiles reconcile,0busy;
two authoring sidecars closed. Exact ignored inactive scratch logical1785856B
removed, observedfree+2301952B; scratch0, newretained806912B/2MiB,
phase63213568B/96MiB. Data, oldPASS/FAIL, artifacts and environments preserved.
Source upper586.694416/900s carries all old costs; native debit unchanged.
Full-output and positive complete-account packet qualification remain held;
cleanup does not authorize finance/16.6/CI/release.

Previous Q121-16.5 G request-design metadata-only exit:
[Admission](upgrades/q121-16-5/G_REQUEST_ORACLE_ADMISSION.md),
[report](upgrades/q121-16-5/G_REQUEST_DESIGN_REPORT.md),
[facts](upgrades/q121-16-5/g_request_design_result.json) and
[no-scratch receipt](maintenance/Q121_16_5_G_REQUEST_DESIGN_CLEANUP.md).
No scratch/staging/cache/consumer/environment/job, no deletion or host-wide
PID/reclaimed-space claim; two read-only reviewers closed. Source/metadata
pins and pure register arithmetic checked without importing the engine or
running domain suites. Six mixed blueprints/one natural failure variant are
designs only; exact failures and full output domains held. Existing6/40/96MiB
caps unchanged; native grant separate. Proposed next source900s/retained2MiB
preparation budget is not activated by this receipt. No16.6/CI/release.

Previous Q121-16.5 coverage reconciliation metadata-only exit:
[Report](upgrades/q121-16-5/COVERAGE_RECONCILIATION_REPORT.md),
[facts](upgrades/q121-16-5/coverage_reconciliation_result.json) and
[no-scratch receipt](maintenance/Q121_16_5_COVERAGE_RECONCILIATION_CLEANUP.md).
No scratch/consumer/cache/job created, no deletion/reclaimed-space or new
host-wide PID inactivity claim.1251current source pins/1162historical stats,
four old receipt/result pairs and16current named witnesses reconcile. One
historical lifecycle pin drift uses later build/source evidence; first metadata
assertion FAIL remains unchanged.0new finance/domain tests/imports/payload
decodes/network/build; reviewer closed. Existing6/40/96MiB caps and old costs
preserved; source tables reused by hash/reference. Nine combined gaps and
observed/calibration dispositions remain open; no16.6/CI/push/release.

Previous Q121-16.5 expected-unpriceable cold/source-pilot exit:
[Report](upgrades/q121-16-5/EXPECTED_UNPRICEABLE_COLD_REPORT.md),
[facts](upgrades/q121-16-5/expected_unpriceable_cold_result.json) and
[host cleanup](maintenance/Q121_16_5_EXPECTED_UNPRICEABLE_COLD_CLEANUP.md).
66pure/architecture, saved W0cold, freshwheel/identity and5unused pilotsPASS;
8cumulative accounts,6source scenarios/11source fills. OldFAILs intact, no rerun.
Host160PIDs/0busy,1251source pins/79current files reconcile. Only registered
scratch5931008allocatedB removed, observedfree+6189056B, scratch0. Sourceproof
6262784B/6MiB, final execution10432512B/40MiB, phase62406656B/96MiB (cleanup
receipt included). Source/execution
upper515.100676/577.677243s carry old costs; data/packets/wheel/envs preserved.
PhaseOPEN; no decode/build/HTTP/16.6/CI/push/release. Future native needs fresh stage.

Previous Q121-16.5 actual input recovery/native exit:
[Report](upgrades/q121-16-5/ACTUAL_INPUT_RECOVERY_REPORT.md),
[facts](upgrades/q121-16-5/actual_input_recovery_result.json).
Host154PIDs/0busy,1246effective source pins/108currentfiles reconcile; removes
only registered staging5844992allocatedB, observedfree+5857280B, scratch0.
Seven old input pairs recovered and W1-GAP supplemented; exactwheel/K01/K02PASS,
W0-BASE full packet/cold-statusFAIL retained, five casesNOT_RUN. Source6176768B/
6MiB and phase61718528B/96MiB; source/execution upper453.951437/326.235312s.
All old failures, raw data, complete packets, input blobs, wheel and envs kept.
Fresh staging is required after any cold successor; no automatic account rerun.

Latest Q121-16.5 actual derived-checkpoint inventory exit:
[Host cleanup](maintenance/Q121_16_5_CHECKPOINT_INVENTORY_READ_CLEANUP.md)
checks161PIDs/1231source pins/153old hashes/974stats/31current files,0busy/mismatch.
11protocol/architecture and two real checkpoint/two bootstrap reads/six scans/
cold outputsPASS, no original payload reopen/raw archive reread. Native HELD,
not a permission gap. Exact scratch removed139264allocatedB, observedfree+303104B;
scratch0. Source upper343.553230/600s, separate read upper52.156673/120s,
old costs kept; exact expanded charge12367908B/cumulative1819312749B.
OldFAILs/data/artifacts/evidence intact; phaseOPEN, no native/16.6/CI/release.

Latest Q121-16.5 checkpoint reader assertion successor exit:
[Host cleanup](maintenance/Q121_16_5_CHECKPOINT_READER_ASSERTION_SUCCESSOR_CLEANUP.md)
checks161PIDs/1228source pins/133old hashes/956stats/15current files,0busy/mismatch.
Seal/571primary/16subtests/architecturePASS,0fail/skip/NOT_RUN. Exact scratch
removed, observedfree+6774784B; legacy allocated-byte key3817472 not second saving.
Upperdebit310.818596/600s carries255.479982s; owner-approved combined retained6MiB,
phase96MiB unchanged. Scratch0, oldFAILs intact, phaseOPEN. No real decode/native
in this lane; next conditional grant still requires distinct execution admission.

Latest Q121-16.5 bounded checkpoint reader source exit:
[Host cleanup](maintenance/Q121_16_5_CHECKPOINT_READER_SOURCE_CLEANUP.md)
checks158PIDs/1226source pins/118metadata hashes/11current files,0busy/mismatch;
942historical stats and four actual payload stat references reconcile without
payload byte opens. Exact synthetic scratch removed; observedfree+6778880B,
legacy byte key3817472allocated blocks. Seal/collectionPASS;493primary/
16subtestsPASS,1expected-error-spellingFAIL,77NOT_RUN, architectureNOT_RUN.
No repair/retry; upperdebit255.479982/600s carries202.698709s, allFAILs retained.
Scratch0; six actual cases/outputHELD, phaseOPEN; no actual decode/native/16.6.

Latest Q121-16.5 metadata-schema successor exit:
[Host cleanup](maintenance/Q121_16_5_CHECKPOINT_METADATA_SCHEMA_SUCCESSOR_CLEANUP.md)
checks159PIDs/1220source pins/99metadata hashes/15current files,0busy/mismatch;
924oldstats and four payload stat identities reconcile without byte opens.
Exact synthetic scratch removed, observedfree+6778880B; legacy logical-byte
key is3817472allocated bytes, not a second saving. Seal/485primary/16subtests/
architecturePASS,0skip/failure/violation. Upperdebit202.698709/600s carries
150.206862s; allFAILs/evidence retained. Scratch0, phaseOPEN, six cases/output
HELD. No actual decode/native/16.6/CI/release or current read reservation.

Previous Q121-16.5 checkpoint admission preparation exit:
[Metadata-only custody](maintenance/Q121_16_5_CHECKPOINT_INVENTORY_PREFLIGHT_CLEANUP.md)
retains sealFAIL before entry/scratch creation: new adapter expects evidence_pins
but historical metadata uses delta_pins. Collection/pure/architectureNOT_RUN;
no repair/retry, payload open/decode/native. Scratch absent, no deletion or
host-wide/reclaimed-space claim; source/old evidence and stat-only payload
custody protected. Upperdebit150.206862/600s carries119.984221s, no reset.
Both olderFAILs/currentFAIL and prior375/16subtestsPASS remain historical.
PhaseOPEN, six cases/outputHELD; no16.6/CI/release.

Previous Q121-16.5 COMMIT fixture successor exit:
[Host cleanup](maintenance/Q121_16_5_ACTUAL_COMMIT_FIXTURE_SUCCESSOR_CLEANUP.md)
checks159PIDs/1,210source pins/30predecessor hashes/15current evidence files,
0busy/mismatch;900historical stats reconcile. Removes only registered synthetic
scratch; observedfree+4,497,408B, scratch0. Receipt's legacy logical-byte label
is2,621,440allocated st_blocks bytes, not a second saving. Fresh375primary/
16subtests and architecturePASS,0skip/violation; all priorFAILs/evidence intact.
Upperdebit119.984221/600s carries70.608864s, no reset. Synthetic qualification
only: six cases/outputHELD, phaseOPEN, no native/decode/16.6/CI/release.

Previous Q121-16.5 dtype successor exit:
[Host cleanup](maintenance/Q121_16_5_ACTUAL_OUTPUT_DTYPE_SUCCESSOR_CLEANUP.md)
checks157PIDs/1,208source pins/11current evidence files,0busy/mismatch; old lane
hashes and historical stats reconcile. Removes only registered synthetic
scratch450,560logical bytes/observedfree+819,200B; scratch0. Collect375PASS;
167primary/7subtestsPASS,1read-only COMMIT fixtureFAIL,207NOT_RUN. Dtype cases
and six synthetic getter classesPASS; architectureNOT_RUN, no retry. AllFAILs/
source/artifacts/data/envs preserved;70.608864/600s conservative upper debit
carries34.467906s, no reset. Six cases/outputHELD; phaseOPEN, no16.6/native/decode.

Previous Q121-16.5 I01-I04 source/pure exit:
[Host cleanup](maintenance/Q121_16_5_ACTUAL_OUTPUT_SOURCE_CLEANUP.md) checks157PIDs,
1,205source pins and11current evidence files,0busy/mismatch. Only registered
empty scratch removed,0logical bytes/observedfree+4,096B; scratch0. Collect332
PASS;81primary/7subtestsPASS then dtype-layoutFAIL,250NOT_RUN. No retry or
native/payload/account; operationalPASS is not pure/financialPASS. All FAILs,
source/data/artifacts/envs preserved, phaseOPEN and six source casesHELD.

Latest Q121-16.5 actual-emitter/admission review:
[Metadata-only exit](maintenance/Q121_16_5_ACTUAL_OUTPUT_REVIEW_CLEANUP.md)
records no scratch/consumer/build/test environment or deletion. Runtime source
hashes and historical stat identities reconcile without payload opens/decode;
read-only reviewer closed. No reclaimed-space/host-wide inactivity claim. Six
cases/full-outputHELD; future tests/decode/native pilot need separate admission.

Latest Q121-16.5 scoped regression guard operational exit:
[Host cleanup](maintenance/Q121_16_5_FX_REGRESSION_GUARD_CLEANUP.md) checks145PIDs/
1418protected files,0busy/mismatch; removes only two registered guard import/
pytest roots, observedfree+11636736B. Scratch0; all source/wheel/evidence/data/
envs preserved.80pure/107new regression/architecturePASS;2709oldPASS reused,
not rerun, allFAILs retained.42actualFXcontrols/N13coldPASS reused;45bounded
attempts unchanged. Operationalledger591.441535s carries573.534881s, final
cold/static costs additional. Narrow taskPASS, source cases/outputHELD.

Previous Q121-16.5 N13cold successor operational exit:
[Host cleanup](maintenance/Q121_16_5_FX_N13_SUCCESSOR_CLEANUP.md) checks145PIDs/
1416protected files,0busy/mismatch; removes only two registered N13import/
pytest scratch roots, observedfree+9990144B. Scratch0; old/current evidence,
wheel/source/envs/data preserved.248pure/N13coldPASS,2709regressionPASS then
directory-read-guardFAIL;106unrun/architectureNOT_RUN.42actualFXcontrols reused,
no N13account rerun/Rust build/retry. Operationalledger542.319002s carries
485.817691s; final metadata/cold costs are additional. Source/outputHELD.

Previous Q121-16.5 opaque-owner successor operational exit:
[Host cleanup](maintenance/Q121_16_5_FX_OWNER_SUCCESSOR_CLEANUP.md) checks
147PIDs/1460protected files,0busy/mismatch; removes only two registered owner
import/pytest scratch roots, observedfree+6815744B. Scratch0; source/wheel and
all old/new failures/packets retained. Owner+18packagePASS, N13oracleFAIL;
23previousPASS reused, not rerun.45attempts consumed; no Rust rebuild, retry
or regression after failure. Operationalledger454.838547s carries438.255989s;
final metadata/cold costs are additional. Six source cases/output boundsHELD.

Previous Q121-16.5 public successor operational exit:
[Host cleanup](maintenance/Q121_16_5_FX_PUBLIC_SUCCESSOR_CLEANUP.md) checks
145PIDs/1485protected files,0busy/mismatch; removes only two registered import/
pytest scratch roots, observedfree+6610944B. Retains23publicPASS packets and
owner captureFAIL/incomplete intent, oldFAILs, exact wheel and all data/envs.
Collect43and fresh identityPASS; package/regression unqualified, no retry or
Rust rebuild. Scratch0; budget carries previous392.721217s, no reset. Cleanup
does not promote missing public claims or source cases/full-output bounds.

Previous Q121-16.5 native qualification operational exit:
[Host cleanup](maintenance/Q121_16_5_FX_NATIVE_QUALIFICATION_CLEANUP.md) checks
147PIDs/1418protected files,0busy/mismatch; removes only the three registered
scratch roots, observedfree+1974108160B. Fresh wheel/build/loaded identity and
42pure/580engine/82dependent results retained. Public collectionFAIL kept,
0accountcalls/regressionNOT_RUN; cleanupPASS is not public qualificationPASS.
All delegates closed; no data/artifact/env/service removed. New staging needs
fresh exact-wheel installation; source cases/output boundsHELD, phaseOPEN.

Previous Q121-16.5 native admission preparation:
[Metadata-only exit](maintenance/Q121_16_5_FX_NATIVE_ADMISSION_CLEANUP.md)
records no scratch/staging/env or deletion. Unchanged source/plain metadata
and historical file identities only; no payload decode, Rust test/build,
native import/account or reclaimed-space claim. Future explicit scratch and
host cleanup are registered in the admission but not activated. Old artifacts,
FAILs and data remain protected; six source cases/full-output boundsHELD.

Previous Q121-16.5 FX/output source/pure successor:
[Host cleanup](maintenance/Q121_16_5_FX_OUTPUT_SOURCE_CLEANUP.md) checks171PIDs,
1164source pins/142evidence files, zero busy/mismatch. Removes only registered
synthetic scratch,3989504logical bytes/observedfree+7315456B; all old payloads,
FAILs/artifacts/envs preserved without decode. Final393pure/9subtestsPASS,
16Rustsource testsNOT_RUN; threecommands43.120205/600s, oldreaddebit unchanged.
Fourdelegatesclosed; lane4075520B/phase nonraw32862208B at capture, below8/96MiB.
Six sourcecases/output proofHELD; source-only is not native/build/financePASS.

Latest Q121-16.5 FX/output cold-design exit:
[Metadata-only exit](maintenance/Q121_16_5_FX_OUTPUT_DESIGN_CLEANUP.md) records
no scratch, payload opens/decode, native/account/build/HTTP or deletion. One
metadata worker exited, read-only reviewer closed.29source/metadata pins and
design arithmeticPASS;28future native/ledger cases remainNOT_RUN. Newmetadata
cap256KiB/phase nonraw96MiB, no oldcapraise. All oldpayloads/FAILs/source/
artifacts/envs preserved; no fresh encoded-payload integrity certificate or
reclaimedspaceclaim. Six descriptors and full-output guard remainHELD.

Previous Q121-16.5 single normalized-read successor:
[Host cleanup](maintenance/Q121_16_5_NORMALIZED_READ_CLEANUP.md) checks166PIDs/
5168protectedfiles,0busy/mismatch. Only empty registered05scratch removed,
observedfree+4096B; all parsed checkpoints/descriptors/oldFAILs/source/data/
artifacts/envs preserved. Combinedretained16498688B/phase nonraw28758016B at
capture; compact terminal metadata added later. Source readPASS35.887194s,
six descriptorsHELD, no financial/native/HTTP/build/16.6. Cold hash audit does
not decode source/checkpoint gzip again or change failed receipts toPASS.

Previous Q121-16.5 preparation/guard successor:
[Host cleanup](maintenance/Q121_16_5_PREPARATION_SUCCESSOR_CLEANUP.md) checks169
PIDs/5081protectedfiles,0busy/mismatch; removes only three registered ignored
synthetic scratch roots, observedfree+11968512B.164cases/9subtestsPASS and
matched synthetic profilePASS; all historical/new failures remain. No actual
source decode/native/account/build; bounded normalized read registered only.
Scratch0, combinedretained7204864B/phase nonraw19464192B at capture; data,
artifacts/envs/services preserved. No full-source speedup or phase/16.6 grant.

Previous Q121-16.5 limited-adapter cold stage:
[host cleanup](maintenance/Q121_16_5_LIMITED_ADAPTER_CLEANUP.md) checks165hostPIDs
and5021protectedfiles,0busy/mismatch; removes only two registered pure scratch
roots, observedfree+3522560B.91cases+9subtestsPASS; original3fixtureFAILs and
source-preparation timeout stay retained. Two control requests sealed, zero
native/account/restore. Scratch0, phase nonraw14856192B at cleanup; no data,
artifact, environment or service deletion. Source preparation stillHELD; no16.6.

## Scope

Cleanup is a required operational exit gate for every build/test phase, including
failed runs. It is not a financial, empirical, remote or release certificate.
The [unified plan](../upgrade/implement.md#mandatory-buildtest-cleanup-gate) and
[workspace rules](../AGENTS.md#build-and-test-cleanup) govern this procedure.

Latest Q121-16.4 post-U07 coverage/disposition reconciliation:
[Metadata-only exit](maintenance/Q121_16_4_POST_U07_RECONCILIATION_CLEANUP.md)
protects3355priorphasefiles/1267current source/303Rustpins and63unchangedintents.
No scratch/staging/environment/finance/test/native/build/network/deletion or
reclaimed-space claim. First historical full-manifest equalityFAIL retained;
scoped successor binds1241unchanged pins and lists6research-helper deltas,
never exempts changed runtime/tests.21namedfunctions/53parametercases and2Rust
witnesses reused, not rerun;34original/13successor inputs checked as metadata.
Both read-only reviewers closed. D01/D02/remainingtuples stay open, no16.5/CI/
push/release. Metadata cap1MiB/wholephase128MiB; final receipt checks custody.

Previous Q121-16.4 one-case U07 successor execution:
[Host cleanup](maintenance/Q121_16_4_U07_SUCCESSOR_EXECUTION_CLEANUP.md)
checks159hostPIDs/1267source/3312historical/39currentevidencefiles,0busy/mismatch;
removes only registered scratch, observedfree+9506816B.317pure/58new controls,
exact restore/zero-account handshake,1successor account and4saved-packet cold
audits PASS; no U04-U06rerun.63total intents, oldFAILs retained. Charged
290.550928/1200s includes prior219.417685s and cleanup/metadata allowance;
additional71.133243/600s. Post-readbackretained405504B/phase121278464B, no
artifact/data/env/service removal or staging reuse. Mapping-display error is
retained separately; correction cold-only. PhaseOPEN, no16.5/CI/push/release.

Previous Q121-16.4 U07single-pilot admission preparation:
[Metadata-only inventory](maintenance/Q121_16_4_U07_PILOT_ADMISSION_CLEANUP.md)
binds1262source/303Rustpins,3309current historical files,13successor inputs/
expectations and62unchanged intents. Exact wheel/build/CRC/RECORD checks are
read-only: no extraction, staging/import, tests/account, build or deletion.
Prospective one-case lane/scratch remain absent; execution needs separate
approval and current-source pure/staging/handshake gates. No16.5/CI/release.

Previous Q121-16.4 U07fee-baseline pure successor:
[Host cleanup](maintenance/Q121_16_4_U07_FEE_BASELINE_SUCCESSOR_CLEANUP.md)
checks151PIDs/1262source pins/3283historical files/23current evidence files,
0busy/mismatch; removes only two registered pure scratch roots, observedfree
+5279744B.306purePASS/13seals; initial305testPASS/wrapperFAIL retained with
original additive source.62financial intents unchanged, zero native imports/
accounts/staging/builds. Combinedretained1769472B/phase120311808B at capture,
cumulative214.025973/1200s includes prior/failure/coldmetadata costs. Input
qualification is not U07native acceptance; separate pilot admission/no16.5.

Previous Q121-16.4 committed-dispatch recovery/three-pilot continuation:
[Host cleanup](maintenance/Q121_16_4_U04_U07_COMMITTED_RECOVERY_CLEANUP.md)
checks160PIDs/1258source pins/3206historical files/63current evidence files,
0busy/mismatch; removes only native-03scratch,free+7675904B.240pure/U04cold/
staging/probe/U05/U06PASS; U07fails missing initial effective fee schedule,
partial packet/NAVnull retained, no retry.62original intents,157.431993/1200s
including prior charges; combinedretained1368064B/phase118534144B. Artifacts,
packets/FAILs/JUnit/envs/data preserved; no staging reuse,16.5/CI/release.

Latest Q121-16.4 four-pilot successor execution:
[Host cleanup](maintenance/Q121_16_4_U04_U07_FOUR_PILOT_SUCCESSOR_CLEANUP.md)
checks147PIDs/3172historical files/1254source pins/33current evidence files,
0busy/mismatch; removes only registered scratch, observedfree+7733248B.
225pure tests and exact restore/probePASS, but first cash20account's history
oracleFAIL remains despite matching terminal/journal/risk components. Full
packet/FAILs preserved; three pilots held, original intents59/no retry.
58.929099/1200chargedseconds, retained118018048under128MiB. Staging absent;
future cold correction/native use needs separate approval. No16.5/CI/release.

Latest Q121-16.4 four-pilot successor admission preparation:
[Metadata-only inventory](maintenance/Q121_16_4_U04_U07_FOUR_PILOT_ADMISSION_CLEANUP.md)
records no scratch/restore/import/test suite/finance/build/deletion. Unchanged
34request/34expectation refs,64unique blobs,42builder pins,303Rust inputs,
2959historical files/eightpacketpins and58intents reconcile. Exact new wheel
SHA/build output seal/RECORD match;5hashed payloads+1unhashed self-entry.
Prospective four-case lane/staging remain absent; preparation is not execution
approval. Whole-phase117166080B fits128MiB with proposed3MiB increment;
future resources and host cleanup need fresh checks. No16.5/CI/release.

Latest Q121-16.4 carry price/fee offline/native qualification:
[Host cleanup](maintenance/Q121_16_4_U04_CARRY_PRICE_FEE_NATIVE_CLEANUP.md)
PASS checks148PIDs/9044protected files,0busy/mismatch; removes onlythree
registered scratch roots, observedfree+1950552064B,retained117161984under128MiB.
Prior pin hardlinks preserve117paths/hashes/modes and separately reclaim17997824B.
564+82Rust/38pure/12public/2586broad cases PASS;42focused carry cases overlap
broad coverage.99200oracle restored, fresh build output seal/RECORD/source/
loaded identity PASS. Old FAILs/wheels/data/envs remain. No original pilot,
CI/release/16.5; future execution requires exact reinstall after cleanup.

Earlier Q121-16.4 carry price/fee source-only successor:
[Metadata-only custody](maintenance/Q121_16_4_U04_CARRY_PRICE_FEE_SOURCE_CLEANUP.md)
records no new scratch/environment/native/financial execution or deletions.
New/changed domain tests remain NOT_RUN; static/design review is not runtime
restoration. Previous wheel/candidate staysHELD, old failures and99200oracle
stay unchanged. Rust execution/fresh sealed qualification/pilots need separate
admission; still16.4, not16.5. Preserve all artifacts/data/receipts and caches
needed offline; no broad cleanup is authorized by this source-only inventory.

Previous Q121-16.4 risk-price Rust/native attempt:
[Operational cleanup](maintenance/Q121_16_4_U04_RISK_PRICE_NATIVE_CLEANUP.md)
PASS checks158hostPIDs/8958protectedfiles,0busy/mismatch; removes onlythree
registered roots, observedfree+1949536256B,retained130506752under128MiB.
555+82Rust/28current pure/10public cases PASS,
but broad2352PASS/1FAIL stops qualification: existing carry hedge is blocked.
CandidateHELD, end-of-build wheel seal unproven, no pilot/16.5/release. Cleanup
must preserve all failures/wheels/data/envs; it cannot turn qualification green.

Earlier Q121-16.4 source-only risk-price successor:
[Metadata-only receipt](maintenance/Q121_16_4_U04_RISK_PRICE_SOURCE_CLEANUP.md)
preserves2,959historical files/eight sealed packet files, with only two approved
existing Rust deltas among1,146oldsourcepins and three additive source modules.
No scratch/deletions/native/finance/build/environment or network activity;
19source tests written, NOT_RUN. Old wheel/FAIL stay historical and unchanged;
new Rust execution/build/native qualification/pilots require separate admission.

Earlier Q121-16.4 five-case native admission, stopped after first witness:
[Host cleanup](maintenance/Q121_16_4_U04_U07_NATIVE_CLEANUP.md) checks156hostPIDs,
2,959priorphasefiles/1,146currentpins/42currentevidencefiles, zero busy/mismatch.
Only registered native/test scratch is removed; observed free delta9,052,160B.
Final177puretestsPASS and saved12snapshot accounting reconcile, but SELL
admission is Accepted@1/Canceled@2 instead of required Rejected@1. Original
FAILs stay; one new intent, four held, other29unadmitted. Cold schema repair
and price-design report do not fix/promote native. No Rust/core/build/HTTP/CI/
release/16.5, service/env/private data deletion or financial retry.

Earlier Q121-16.4 U04-U07 request/pure preparation:
[Host cleanup](maintenance/Q121_16_4_U04_U07_PREPARATION_CLEANUP.md) checks165
hostPIDs/2881priorphasefiles/2260baselinepins/42currentpins/57unchangedintents.
Only the registered inactive pytest root is removed, with reviewed internal
symlinks not followed.167pure tests and34typed-request lossless seals PASS;
all34native cases stay NOT_RUN. No restore/import/build/account, source/Rust
patch, service/env/data/private-alpha cleanup or later-phase activation.
Exact wheel/build/source custody is not installed/runtime capability proof.

Earlier Q121-16.4 approved U08 checkpoint/canonical cold proof:
[Host cleanup](maintenance/Q121_16_4_U08_CHECKPOINT_CLEANUP.md) checks165hostPIDs,
zero busy scratch owners,2,847oldphasefiles/2,260baselinepins/67currentpins and
57unchangedintents. Only the registered pytest root is removed, without
following reviewed internal fixture symlinks; the first cleanup stop stays.
Final221tests plus34subtests and bounded source-canonical return readback PASS;
original event/invalid/obligation sidecars stay intact. No account/native rerun,
build/restore/network or later-phase activation. Artifacts/envs/data/services
remain; sandbox PID visibility is not substituted for host checks.

Earlier Q121-16.4 C1 cold consumer/pure-oracle implementation:
[Host cleanup](maintenance/Q121_16_4_COLD_SUPPLEMENT_CLEANUP.md) checks161hostPIDs,
zero busy owners,2,815prior phase files/2,260baseline source pins and16current
cold pins. Only registered inactive pytest scratch is removed; logs/JUnit and
the first harness FAIL stay. Final136tests plus34subtests PASS; no account/native
run, positive APF chain or later-phase execution. U08 remains blocked pending
checkpoint convention review; U10 only matches its declared limited projection.
Sandbox PID visibility is not used as host cleanup proof.57financial intents
remain unchanged; environments/services/private alphas/artifacts stay intact.

Earlier Q121-16.4 supplement contract preparation:
[Metadata-only custody](maintenance/Q121_16_4_SUPPLEMENT_CONTRACT_CLEANUP.md)
protects 2,808 prior phase files, 2,260 source pins and all 57 existing intents.
Fifty-seven independent arithmetic/metadata assertions validate proposed
expectations, not new engine/domain tests. No finance, native import, numerical
account analysis, scratch, deletion or restore/build; both read-only reviewers
closed. U08 checkpoint and U10 full-trace limitations stay explicit. No phase
closure, later-phase or publication authority follows from this preparation.

Earlier Q121-16.4 witness reconciliation:
[Metadata-only exit](maintenance/Q121_16_4_WITNESS_RECONCILIATION_CLEANUP.md)
preserves 2,798 prior phase files and all 57 intent slots; zero new finance,
test suites, imports, scratch, deletions or service/environment changes. Named
executed witnesses are read from original receipts/JUnit/logs, not rerun.
Current native production and selected APF component source hashes reconcile;
historical failed parents and metadata wrapper failures remain. Both read-only
reviewers are closed. This is not phase acceptance or a new 16.5 grant.

Earlier Q121-16.4 disposition review:
[Metadata-only cleanup](maintenance/Q121_16_4_DISPOSITION_REVIEW_CLEANUP.md)
records zero new scratch, deletions, native/financial runs or tests. Readback
checks 57 intent slots, 180 sealed blob references, 74 original intake cards,
2,260 current source pins and preservation of 2,791 historical phase files.
Four explicitly named historical summary differences do not exempt runtime
source; original FAIL receipts and three artifact generations remain intact.
New metadata stays below 2 MiB and whole-phase storage below 128 MiB. No space
recovery or full-phase PASS is claimed; phase remains open for owner disposition.

Latest Stage 3 shared-clock recovery cleanup:
[Host receipt](maintenance/Q121_16_4_SHARED_CLOCK_RECOVERY_CLEANUP.md) verifies
157 host PIDs / 8,557 protected files, zero busy owners/hash mismatches; only
the two registered inactive roots are removed. Scratch is zero; retained
122,232,832 bytes stays below 128 MiB. Lossless hardlink dedup keeps all source-pin
paths/hashes and reclaims 3,932,160 allocated bytes; terminal cleanup separately
observes +28,401,664 free bytes. All artifacts/data/failures/logs/JUnit/envs stay.
819 current tests, saved-family cold accounting and one new generic/full parity
PASS close only the shared gap. Ten cumulative intents; no base/family rerun,
Rust build, HTTP, CI, push, release or16.5. Total charged399.770056407/600seconds
includes dedup and all prior/new failures/cleanup; prior debit custody is sealed.

Earlier Stage 3 shared-clock cleanup:
[Host receipt](maintenance/Q121_16_4_SHARED_CLOCK_CLEANUP.md) checks159PIDs/
8,411protectedfiles,0busy/mismatch;removesonlyregisteredclockpytest/importroots,
observedfreebytes+68,689,920,scratch0,retained117,362,688Bbelow128MiB. Current
738puretestsPASS;sourceclockcorrectionandbasecoldreusePASS.Newadversepacket
saved,butcoldpending-cancelprovenanceoracleblocksaccountingcertification;
genericNOT_RUN,noreplayorloosening.Failedreceiptsandallartifacts/data/envsstay.
Charged149.664239430/600s;ninecumulativeStage3intents.Nobuild/HTTP/service/
CI/releaseor16.5.Cold-oraclerecoveryrequiresseparateownerapproval.

Earlier Stage 3 shared-successor cleanup:
[Host receipt](maintenance/Q121_16_4_SHARED_SUCCESSOR_CLEANUP.md) checks157PIDs/
8,321protectedfiles,0busy/mismatch;removesonlyregisteredpytest/importroots,
observedfreebytes+68,739,072,scratch0,retained112,521,216Bbelow128MiB. Current
716puretestsPASS;twofreshbaseaccountsreconcileandhavefullfacadeparity.Adverse
failsinitialsource-clockadmissionbeforecallback;onecaseNOT_RUN,notfour-pilot
PASS. Fiveoldplusthreenewintents=eight;allartifacts/data/failures/envspreserved.
Charged150.716428/1200saftercleanup.Noautoretry/build/HTTP/service/CI/release
or16.5.Newadverserequest/financialadmissionneedsseparateownerapproval.

Earlier Stage 3 pending-dust native qualification cleanup:
[Local report](upgrades/q121-16-4/STAGE3_DUST_NATIVE_REPORT.md#cleanup) records
618Rust,2,586native/publicPython and15currentguard tests PASS,0failed/skipped;
exactnewwheel/source/origin/RECORD and bounded synthetic accounting verified,
notmarket/full-phase acceptance. Host cleanup checks164PIDs/8,205protectedfiles,
0busy/mismatch,removesonlythree registeredpending-dust roots;observedfreebytes
+1,949,306,880,retained107,147,264below128MiB.Stagingisabsent;old/newartifacts,
data,failures/logs/JUnit/envsremain.No marketpilot/CI/push/releaseor16.5.
OriginalfivepilotintentsandsharedbehaviorFAILstay;freshfourneedadmission.

Earlier Stage 3 source-only round:
[Pending-dust repair](upgrades/q121-16-4/STAGE3_DUST_SOURCE_REPORT.md) implements
the approved narrow Rust contract and writes33source tests, allNOT_RUN.
No compiler/build/native restore/import/finance or test scratch is created.
Read-only custody verifies4,024historical artifact/evidence files,0mismatch;
the old wheel remains unchanged and does not qualify the changed Rust source.
No deletion or reclaimed-space claim; build/functional/native/pilot admission
remains separate. Five old financial intents and behavior FAIL remain, no16.5.

Latest Stage 3 native cleanup:
[Q121-16.4](maintenance/Q121_16_4_STAGE3_NATIVE_CLEANUP.md) cleanup03records161
hostPIDs/8,111protectedfiles,zero busy/mismatch;onlyregisteredinactivepytest
root removed,+41,283,584observedfreebytes.Nativeextractionstaysabsent.Scratch0,
retained100,519,936bytesbelow128MiB.Final649puretestsPASS;independentdust
reproduction/designcomplete,notaproductionfix.Nativeintentsremain5;shared
behaviorstillblocked,3casesNOT_RUN.Noaccountretry/restore/build/HTTP/service/
CI/releaseor16.5activation.Allhistory/data/artifacts/envsstay;earliernative
andcold-recoverycleanupreceiptsremainhistorical,notrewrittenascurrentPASS.

Earlier Stage 3 pure cleanup:
[Q121-16.4](maintenance/Q121_16_4_STAGE3_PURE_CLEANUP.md) records174hostPIDs/
4,357protectedfiles,zero busy/mismatch,onlyregistered inactive test scratch
removed,+815,104observedfreebytes.185current-source puretests,fourfullintents
andtwohandpacketspass;scratch0,retained90,456,064bytesbelow128MiB.No native
import/restore/finance/HTTP/buildorservice/environmentaction.Pilotapproval
remainsseparate;pre-expiry andsyntheticgoldensarenotrealsettlementacceptance.

Earlier Stage 2 native cleanup:
[Q121-16.4](maintenance/Q121_16_4_STAGE2_NATIVE_CLEANUP.md) records two host-checked
removals followed by a third terminal cleanup of registered inactive test/import
scratch; the final check covers 169 host PIDs and 7,737 protected files, zero busy
owners/hash mismatches, and +20,905,984 observed free bytes. Scratch is zero;
whole-phase retained is 87,224,320 bytes below 128 MiB. Exact artifacts, data and
all failures remain. 496 current-source tests, eight independently reconciled
saved packets and four full facade comparisons pass. The original first
account is not rerun; its failed receipt and failed readback remain alongside
the separately approved passing cold successor. Short-pilot scope only, not
whole-phase/venue qualification. No service/environment/CI/release action.

Earlier Stage 2 pure cleanup:
[provenance followup](upgrades/q121-16-4/STAGE2_PROVENANCE_FOLLOWUP.md) checks
170hostPIDs/3,940protectedfiles,zero busy/mismatch;onlythe same registered
inactivepytestrootremoved,+6,107,136observedfreebytes.Current220puretests/four
unchangedfinancialpayloadsPASS,retained75,821,056bytes,scratch0;0native/finance/
restore/HTTP/build.Nopilotapprovalinferred;allhistory/artifacts/data/envsremain.

Earlier Stage 2 pure cleanup:
[Q121-16.4](maintenance/Q121_16_4_STAGE2_PURE_CLEANUP.md) checks169hostPIDs/
3,889protectedfiles,zero busy/mismatch;onlyregistered inactivepytestscratch
removed,+8,925,184observedfreebytes. Finalpuretests215PASS,fourfullrequests/
twohandpacketsreconcile;0nativeimports/restores/finance/HTTP/build. Readback
retained73,543,680bytes,scratch0;all data/artifacts/evidence/envs remain.
Actual-nativepilot/accounting stillneedsseparateapproval,notwhole16.4PASS.

Earlier bounded-band successor cleanup:
[Q121-16.4](maintenance/Q121_16_4_STAGE1_BAND_CLEANUP.md) checks 168 host PIDs and
7,243 protected files, zero busy owners or hash mismatches. Only the two approved
inactive test/import roots are removed; observed free-space delta is 26,038,272
bytes. All old/new evidence and exact artifacts remain; terminal retained
70,492,160 bytes is below 128 MiB. Eight short basket/triangle pilots and cold
readback pass their bounded scope, not the whole phase or observed calibration.
Native staging requires exact restoration. No environment/service/CI/release action.

Earlier Stage 1 native cleanup:
[Q121-16.4](maintenance/Q121_16_4_STAGE1_NATIVE_CLEANUP.md) checks167hostPIDs/
7,046protectedfiles,0busy/mismatch;onlyinactiveregisteredpytest/exact-import
rootsremoved,+44,064,768observedfreebytes,retained63,721,472bytesbelow128MiB.
Twoinactivebasketaccountsreconcilebutdonotexercisethetradedpilot;scopeSTOP,
sixNOT_RUN,noretry. Alloutputs/artifacts/data/envsretained,noservice/CI/release.

Earlier Stage 1 pure cleanup:
[Q121-16.4](maintenance/Q121_16_4_STAGE1_PURE_CLEANUP.md) checks168hostPIDs and
6,912protectedfiles,0busy/mismatch;onlyregisteredinactivepytestscratchremoved.
Observedfree-bytechange+880,640,retained59,314,176bytesbelow128MiB. No native
import/restore/finance/HTTP/buildorservice/environmentaction.134purechecksand
fourcoldrequestsPASS;nativepilot/accountingstillrequiresseparateapproval.

Earlier long-campaign cleanup:
[Q121-16.4 cleanup](maintenance/Q121_16_4_LONG_CAMPAIGN_CLEANUP.md) checks
173hostPIDs/6,852protected files,0busy/mismatch;removes only the registered
inactive V2import/long-pytest roots and observes6,926,336bytes recovery. Retained
57,298,944bytes is below96MiBtarget/128MiBceiling. All9longaccounts and cold
readback PASS;basis/carry activity has only8closedepisodes,so no activity or
whole-family promotion. Exactwheels/raw/pilot/controls/all evidence/envs stay.
Native staging needs exact restoration;no service/CI/release action occurs.

Earlier traded-financing controls:
[Q121-16.4 cleanup](maintenance/Q121_16_4_TRADED_FINANCING_CLEANUP.md) verifies
176hostPIDs/6,687protectedfiles,0busy/mismatch,removes only the two registered
inactive import/test roots and observes6,090,752bytes recovery. Retained28.613MiB
at cleanup stays below64MiB;artifacts/raw/data/originalpilot/allfailures remain.
One premutation wrapper-ordering refusal is retained as FAIL,with a separate
passing manual successor and conservative120secondbudgetcharge. No financial
retry/build/environment/service removal or long-campaign grant occurs.

Latest observation-budget native qualification:
[Q121-16.4 cleanup](maintenance/Q121_16_4_OBSERVATION_V2_CLEANUP.md) checks
160host PIDs/6,584protected files,0mismatch/busy;removes only three registered
inactive observation-V2 roots and observes187,781,120bytes recovery. Retained
25,190,400bytes is below64MiB. New/old exact artifacts,data,all earlier evidence
and environments remain;staging needs verified restoration before reuse.
The narrow V2 local gate passes,not long campaigns or whole16.4/CI/release.
Restorationfollowup alsoPASS:157hostPIDs/6,608files,0mismatch/busy,6,152,192
additionalbytesrecovered;all registeredrootsabsent,27,553,792bytesfinalretained.
Exact`--restore`preserves sealedcandidate;no rebuild or financialexecution.

Earlier combined-oracle/capture source round:
[Q121-16.4](maintenance/Q121_16_4_COMBINED_SOURCE_CLEANUP.md) checks161host PIDs
and6,516protected files,0mismatch/busy;registered pytest scratch is absent,so
no deletion and0bytes recovery are claimed. Retained19.043MiB is below64MiB.
45newpure cases pass,with0newnative/HTTP/build;combined native traded proof and
versioned observation-capacity admission remain open. Artifacts/data/failures
and environments stay unchanged;no native staging is restored.

Latest source-only family followup:
[Q121-16.4](maintenance/Q121_16_4_SOURCE_FOLLOWUP_CLEANUP.md) checks160host PIDs
and6,483protected files,0mismatch/busy;removes only inactive pytest scratch and
observes16,384bytes recovery. Data/artifacts/all failed/passing evidence remain;
retained17.035MiB is below64MiB. No new native session or staging restore occurs;
source clocks pass,but full observation capacity and traded-debt oracle stay open.

Latest finite family pilot cleanup:
[Q121-16.4](maintenance/Q121_16_4_FINITE_PILOT_CLEANUP.md) checks146host PIDs
and6,452protected files with0mismatch/busy,removes only exact inactive pytest
fixtures/native staging,and observes5,857,280bytes recovery. Exact source/data/
artifacts and failed/passing evidence remain;retained16.039MiB is below64MiB.
The16-session accounting pilot passes its bounded scope,not long campaigns or
whole16.4. Native staging needs exact restoration before reuse.

Latest local financial-WFO final closeout:
[Q121-16.3 terminal cleanup](maintenance/Q121_16_3_FINAL_CLEANUP.md) follows all
four completed public studies and cold readback/static gates. Queue cleanup
checks149host PIDs/5,850protected files,0mismatch/busy, with5,050,368bytes net
recovery. Post-readback cleanup checks148PIDs/5,867files,0mismatch/busy; its
net free-byte delta is-770,048, not claimed as recovery. All exact artifacts,
data, receipts/failures and environments remain. Native staging needs exact
restoration before reuse. Retained113,242,112bytes is below128MiB.

Earlier local financial-WFO undefined-OOS corrective round:
[cleanup](maintenance/Q121_16_3_UNDEFINED_OOS_CLEANUP.md) verifies150host PIDs
and5,656protected files with0mismatch, removes only registered inactive
native-import/pytest/Numba scratch, and observes13,762,560bytes recovery.
The final affected-source regression has1,786PASS. Exact wheel, all data and
passing/failed evidence remain; staging needs exact restoration before reuse.
Carry-only successor/admission and whole16.3exit remain open.

Historical local financial-WFO study admission round:
[Q121-16.3 study admission/first-launch cleanup](maintenance/Q121_16_3_STUDY_ADMISSION_CLEANUP.md)
records three host-verified exact scratch removals, zero protected mismatches
and unchanged artifacts/data/failures. Corrected-source tests pass1,614cases;
fresh queuev2is admitted/running, not study-complete. Native staging was restored
from the same wheel for that active queue; terminal cleanup is still pending.

Earlier local financial-WFO risk-observation round:
[Q121-16.3 risk-observation cleanup](maintenance/Q121_16_3_RISK_OBSERVATIONS_CLEANUP.md)
checks 147 host PIDs and 5,199 protected files with no mismatch, removes only
inactive registered build/import/test/JIT scratch and recovers 227,516,416 bytes
(216.98 MiB) immediately. Retained lane is 29.32 MiB; artifacts, source/data and
every failed/passing receipt remain. No environment or service is removed.
Bounded risk integration passes; long queue and parent phase gates stay open.

Earlier local financial-WFO queue/output admission round:
[Q121-16.3 queue admission cleanup](maintenance/Q121_16_3_QUEUE_ADMISSION_CLEANUP.md)
checks 148 host PIDs and 5,118 protected files, removes only inactive native
staging/test/JIT scratch and recovers 5,251,072 bytes (5.01 MiB) immediately.
Exact artifacts, source/data, all failed/passing receipts and primary/offline
environments remain. Available space is 14,595,624,960 bytes after cleanup.
No optimizer or publication ran; stale order-risk observations and long-run
output/command admission remain open, independently of operational cleanup PASS.

Earlier local financial-WFO scheduler round:
[Q121-16.3 scheduler cleanup](maintenance/Q121_16_3_SCHEDULER_CLEANUP.md)
records two host-verified exact removals,5,010terminal protected references,
174.71MiB immediate recovery and successful exact-wheel restoration/cold import.
Retained evidence is22.64MiB and final available space13.63GiB. All artifacts,
market data, failures and primary/offline environments remain. The fixed730D
pilot now completes; long studies and parent Q121-16.3 gates remain open.

Earlier local financial-WFO observation round:
[Q121-16.3 observation cleanup](maintenance/Q121_16_3_OBSERVATION_CLEANUP.md)
records exact inactive build/import/test removal, verified wheel restoration and
cold import, 4,914 terminal protected-file checks and 168.6875 MiB total observed
free-space recovery. Primary/offline environments, artifacts, source, market data
and failures remain. This operational PASS does not close the long carry pilot
or performance gate; Q121-16.3 stays open and no optimizer queue was launched.

Latest local package cleanup:
[M5-12](maintenance/M5_12_CLEANUP.md) records terminal wheel/sdist consumers,
exact artifact/input custody,619,225,088bytes recovered at final cleanup and
explicit forecast/custody exceptions now accepted by the owner, with failed
receipts retained and no technical gate waived. The
[qualification summary](mode5/M5_12_LOCAL_QUALIFICATION_SUMMARY.md) separates
passing local consumer gates from later owner handoff review and remote/public
NOT_RUN. Cleaned environments require fresh installation before rerun.

Earlier approved architecture/source/wiring preflight:
[pre-M5-12 technical closure](maintenance/PRE_M512_TECHNICAL_PREFLIGHT.md)
records exact inactive consumer/unit-cache cleanup, preserved artifacts/source,
measured recovery, terminal custody readback and the serial resource budget.
At that historical checkpoint full M5-12, installed/remote qualification and
publication were unrun; the later local execution is linked above.

Latest current-capability corrective cleanup:
[ACC-01](maintenance/ACC01_CLEANUP.md) removes only the registered inactive
scratch, verifies106retained files and464current source files, and observes
30.35MiB free-space recovery. All failed/passing evidence, exact wheels,
historical receipts, primary environment and shared caches remain. This is
not package or public-release qualification.

Latest shared executable-handoff cleanup:
[M5-11.14](maintenance/M5_11_14_CLEANUP.md) removes the exact inactive registered
fixture/JIT scratch root, preserves110protected files and all failed/passing
evidence, and observes50.63MiB immediate recovery. Existing tooling/native
artifacts remain; no build/install, service control or economic promotion occurs.

Latest additional-alpha research cleanup:
[M5-11.8](maintenance/M5_11_8_CLEANUP.md) records reviewed superseded-consumer
removal before admission and exact inactive scratch removal after terminal
research/proof owners. It preserves 5,566 checked files and all scientific
evidence; terminal observed recovery is 2,412,544 bytes. No environment build,
service stop, broad cache purge or release is performed by the research lane.

Latest shared-reporting cleanup:
[M5-11.7.3](maintenance/M5_11_7_3_CLEANUP.md) removes exact inactive fixture
scratch after terminal reporting workers, preserves 259 protected inputs,
four prior receipts and all scientific/source artifacts, and observes 3.66 MiB
immediate recovery. No global cache, environment or service removal occurs.
The previous
[M5-11.7.2](maintenance/M5_11_7_2_CLEANUP.md) removes only inactive fixture scratch,
rechecks 262 protected inputs and original evidence, and observes 8.46 MiB
immediate recovery; retained reporting receipts stay below 64 MiB. No build,
environment, financial evidence or service is removed. The prior
[M5-11.7.1](maintenance/M5_11_7_1_CLEANUP.md) removes only exact inactive pytest
scratch, verifies 185 protected inputs and retained report/evidence hashes,
and observes 5.11 MiB immediate recovery across two removals. No environment,
financial evidence, alpha/market source, artifact or service was removed.

## Before A Run

1. Measure `df -h` and `df -i` for the actual working filesystem. Check both
   bytes and inodes, including filesystem-reserved space and quotas if relevant.
2. Inventory `rust/target`, `.maturin`, temporary build caches and intended
   consumers. Avoid summing overlapping or hard-linked directory sizes.
3. Estimate peak incremental space for the run and leave at least 5 GiB safety
   headroom beyond that estimate. Stop before creating another environment if
   that budget is unavailable; this is a policy budget, not a performance gate.
4. Record the exact scratch directories and retained outputs. Prefer reusing
   one controlled tooling environment, not a new full dependency environment
   for every small test shard. Independent installed consumers still need
   isolated financial/config/RNG state and exact installed artifacts.
5. Check active host processes before deleting a cache or virtualenv. Sandbox
   process listings can hide host processes. Never kill unrelated services.
6. For checkpointed research, do this review between lanes as well as at phase
   exit. Clean completed test-fixture scratch and superseded consumers before
   admitting another lane. Distinguish the retained ceiling from current usage;
   inspect duplicate snapshots, verbose per-bar JSON and repeated reports
   before increasing the allowance. Do not treat a larger allowance as the
   solution to unexamined storage duplication.

## Retain

- Tracked/untracked source, Git objects/branches and user working changes.
- Alpha/market data, private sandboxes, research outputs and evidence bundles.
- Immutable JSON/XML receipts, benchmark outputs, command/build/consumer logs.
- Exact core/native wheel and sdist files referenced by receipt hashes.
- Source staging files referenced by historical source/artifact verification.
- The primary project environment, current test/build tooling environment and
  historical `pair` environments still referenced by replay harnesses.
- Offline dependencies needed to reinstall consumers; do not remove the only
  cached wheel/source package while networking is unavailable.

Do not edit old evidence to make a cleaned environment look installed. A stored
receipt describes its historical execution. To rerun after environment cleanup,
create a fresh isolated consumer using the retained exact artifacts, record new
logs/receipt, and verify loaded module origins and extension hashes again.

## Eligible Scratch

Only exact paths reviewed for the current cleanup are eligible:

- Inactive Rust incremental compilation cache inside an ignored target tree.
- Superseded or failed installed-consumer virtualenvs identified by `pyvenv.cfg`.
- Build-tool virtualenvs no longer used, after their exact output is retained.
- Disposable caches with no active process or offline dependency requirement.

Removing consumer dependencies is not removing their proof: retained logs,
receipt and exact artifacts remain independently hash-verifiable. However,
that deleted environment cannot be executed until reinstalled. Never delete
an entire evidence lane merely because it contains a disposable virtualenv.

Use exact directory names, verify resolved paths and Git ignore status, and
reject symlinked roots or unreviewed path changes. Do not use broad wildcard
deletion, `git clean -fdx`, whole-`.maturin` removal, Docker/system prune, log
truncation, arbitrary Poetry-environment removal or global cache removal.

## After A Run

1. Preserve evidence/artifacts before deleting scratch, on success or failure.
2. Record protected artifact/log hashes and source state before cleanup.
3. Remove reviewed scratch only after confirming inactivity and ownership.
4. Recheck exact hashes, source/working-tree changes and current native imports.
5. Record before/after filesystem bytes and free space, deleted paths, retained
   environments, cleaned consumers needing reinstall and any exclusions.
6. Commit the coherent rules/plan/report change without unrelated working edits.

Report actual filesystem improvement separately from apparent `du` sizes. A
hard-linked package shared by UV and a virtualenv is freed only after its last
link is removed. Process-held deleted files and filesystem reserves can also
prevent a directory-size reduction from becoming available working space.

## ENOSPC Recovery

Start with known reproducible inactive cache, not source or scientific outputs.
If the sandbox or approval mechanism cannot launch because disk is full, report
that limitation and request host guidance; do not bypass approval or claim that
cleanup happened. Once recovered, preserve the failed build record and use a
fresh output lane. A partially installed consumer is never a passing package
proof. Resume domain work only after disk and evidence checks are complete.

## Recorded Cleanup

The [M4-ML-09 terminal receipt](maintenance/M4_ML_09_TERMINAL_CLEANUP.md)
records 24 fixed original-route accounts, six mature fit/rank checkpoints,
116 focused tests, 18,076 protected references and exact owned fixture cleanup.
Actual available bytes increase by 49,152 at cleanup. Full IS/screen measurement
is read-only; all original/failed study evidence and exact native artifacts
remain. No optimizer rerun, environment replacement, CI or publication occurs.

The [M4-ML-07 receipt](maintenance/M4_ML_07_CLEANUP.md) records completed local
research owners, three exact inactive scratch roots,135 protected files unchanged
and94,208 actual available bytes recovered. The retained original accounts,
model/query/failure evidence, current tooling and native binaries remain.

The [M4-ML-06 receipt](maintenance/M4_ML_06_CLEANUP.md) records terminal
research/test workers, one exact ignored scratch root, 1,462 protected files
unchanged and 3,141,632 bytes of actual available-space recovery. All source,
original accounts, model/query/failure evidence and current tooling remain.
This registered source-only research closure is not an installed/public proof.

The [M4-ML-03](maintenance/M4_ML_03_CLEANUP.md),
[ML-04](maintenance/M4_ML_04_CLEANUP.md) and
[ML-05](maintenance/M4_ML_05_CLEANUP.md) receipts record terminal research/test
owners, exact ignored fixture cleanup and unchanged protected model/account
evidence. The private CPU-only wheel remains for offline research; no core
environment, native artifact, service or scientific result was removed.
These source-only KEEP_V1 receipts are not final-wheel or public release proofs.

The [M4-ML-01/02 receipt](maintenance/M4_ML_01_02_CLEANUP.md) records exact
inactive fixture cleanup with 425 protected hashes and 170 host processes
reviewed. ML-02 observed +2,211,840 available bytes; all failed/passing replay,
private market/alpha evidence and the reused native/tooling remain. No finance,
environment replacement, build, service stop or release occurred.

The [shared alpha diagnostics receipt](maintenance/SHARED_ALPHA_DIAGNOSTICS_CLEANUP.md)
records 348 passing local checks, removal of one exact owned synthetic test
root, 34 protected source/artifact/evidence hashes unchanged and 2.66 MiB observed
free-space recovery. Initial failed attempts are retained; no financial study,
environment replacement, native rebuild or release occurred.

The [M5-11.6.1 terminal receipt](maintenance/M5_11_6_1_TERMINAL_CLEANUP.md)
records completed quarterly study/verifier owners, two exact inactive test-root
removals and 40,492 protected files unchanged. It distinguishes linked-path
retention from unique-inode bytes and reports the actual -819,200-byte free-space
delta without claiming a net saving. All native/data/source/failure evidence and
current tooling remain; no release or economic promotion follows from cleanup.

The [M5-11.6.1 admission receipt](maintenance/M5_11_6_1_ADMISSION_CLEANUP.md)
records eight completed original HMA controls, 104 pure-tool tests and exact
inactive scratch removal after host-process review. It preserves two agent XML
receipts, verifies 3,022 protected files and observes 0.38 MiB free-space recovery.
Current JIT/native/tooling and all financial/failure evidence remain. This is
not admission of a variant study or quarterly economic certification.

The [M5-11.6 rolling-preflight receipt](maintenance/M5_11_6_ROLLING_PREFLIGHT_CLEANUP.md)
records 16 cells, eight fixed IS controls, 41 exact inactive JIT-cache files,
629 protected hashes and 72 host processes reviewed. Observed recovery is
1.23 MiB; every source, failed/passing evidence, environment and native binary
remains. This is not long economic-study or release certification.

The [M5-11.6 native transaction receipt](maintenance/M5_11_6_NATIVE_TRANSACTION_CLEANUP.md)
records one incremental offline build, 12 bounded saved controls, exact inactive
six-file JIT-cache removal, 540 protected hashes and 72 host processes reviewed.
Candidate/original native binaries, source copies and every failed/passing
receipt remain. The observed free-space delta is negative 40 KiB after receipt
writes/host activity, not a claimed saving. A later owner-isolation guard has its
own source/test amendment; no long WFO, environment removal or release occurs.

The [M5-11.6 performance receipt](maintenance/M5_11_6_PERFORMANCE_CLEANUP.md)
records 16 completed matched account controls, 1,819 protected files verified,
71 host processes reviewed, exact inactive JIT/test scratch removal and 1.43 MiB
observed recovery. Source snapshots, every financial/failure receipt and the
current environment/native artifact remain. Full-tape HMA replay and the long
research phase are not certified as closed by this cleanup.

The [M5-11.6 bounded-tranche receipt](maintenance/M5_11_6_TRANCHE_CLEANUP.md)
records four reaped 128-attempt studies, terminal cold readback, exact inactive
JIT-cache removal and 1,743 protected files unchanged. The no-delete preflight
failure remains retained. Actual available-space recovery is 124 KiB; no source,
financial evidence, current environment or native artifact is removed. The
57-fold research phase and mature-meta gates remain open.

The [M5-11.5 decision receipt](maintenance/M5_11_5_DECISION_CLEANUP.md) removes
three exact inactive scratch roots after all financial and test workers exit,
verifies 4,402 protected files and 170 host PIDs, and retains every account,
failed receipt, artifact and current environment. Its final 5.18-MiB observed
recovery is separate from earlier fixture cleanup and from retained scientific
evidence. No installed-package or economic certification follows from cleanup.

The [M5-11.4 between-lane review](maintenance/M5_11_4_STORAGE_REVIEW_CLEANUP.md)
removes three obsolete consumers and seven inactive fixture roots, verifies
8,779 protected files and nine artifact references, and records a 1.661-GiB
observed available-space increase. It distinguishes current 2.335-GiB evidence
from the prospective 10-GiB ceiling, retains the failed/partial parent and all
account evidence, and does not certify full diagnostic coverage.

The [M5-11.3 forward receipt](maintenance/M5_11_3_FORWARD_CLEANUP.md) records
the closed serial prefix studies and all three annual forward owners, exact
inactive scratch removal, protected source/account retention and terminal
readback of 7,948 pins. No financial rerun, environment deletion, service stop
or broad cache cleanup occurs; adverse economics and failed receipts remain.

The [M5-11 cold-gap receipt](maintenance/M5_11_COLD_GAP_CLEANUP.md) records
registered fixture scratch removal, preserved failed/completed receipts and
three retained source-bound dossiers. Final readback verifies 1,787 pins and
1,392 original probe view records; no finance is repeated. Remaining free space
is capacity, not net savings from the intentionally retained evidence.

The [M5-11.1 owner-stopped tranche receipt](maintenance/M5_11_1_TRANCHE_CLEANUP.md)
records exact research-worker stop/reap custody and inactive HASH Numba-cache
removal, 2,777 retained pin checks and 1.40 MiB observed filesystem recovery.
Complete/failed/censored research evidence, source, current tooling and exact
artifacts remain. An interrupted account's exact work stays unknown; cleanup
does not certify the incomplete phase or terminal order state.

The [M5-11 receipt](maintenance/M5_11_CLEANUP.md) records exact inactive
research-test/native-extraction scratch removal after host process/FD/maps
review, 3,620 protected records (one documented authorized sampler amendment),
115 retained files and 329 current source/harness hashes checked. Observed
filesystem recovery is 15.50 MiB; evidence, failures, private inputs and current
tooling remain. Native extraction requires exact-artifact restoration for rerun.

The [M5-10 receipt](maintenance/M5_10_CLEANUP.md) records exact inactive
build/test/installed-consumer scratch removal after host process/FD/maps review,
2,757 protected, 491 retained and 317 current source/harness hashes unchanged,
and 386.48 MiB observed filesystem recovery. Exact core/native artifacts,
failed/passing receipts, prior/private evidence and current tooling remain.
Cleaned consumers require fresh installation before rerun.

The [M5-09 receipt](maintenance/M5_09_CLEANUP.md) records exact inactive
research-test scratch removal after host process/FD review, 3,449 protected
prior and 18 current source hashes unchanged, and 7.29 MiB observed filesystem
recovery. All dossiers/plans/journals, original/failed/repair receipts, source
copies, data and current environments remain; no financial rerun/build occurred.

The [M5-08.1 receipt](maintenance/M5_08_1_CLEANUP.md) records exact inactive
historical-diagnostic scratch removal after host process/FD review, 2,803
protected and 635 retained hashes unchanged, and 8.26 MiB observed filesystem
recovery. All actual account paths, source copies, failed attempts, current
tooling and artifacts remain retained; no environment or rebuild is involved.

The [M5-08 receipt](maintenance/M5_08_CLEANUP.md) records exact inactive
pytest/JIT/plot scratch removal after host process/FD review, 1,445 protected
and 1,339 retained hashes unchanged, and 7.61 MiB observed filesystem recovery.
All five-alpha paths, sampler/stress evidence, failed attempts, private source,
current tooling and exact artifacts remain retained; no rebuild ran.

The [M5-07 receipt](maintenance/M5_07_CLEANUP.md) verifies 1,359 protected and
21 current source/harness hashes, retains all math/benchmark/failure evidence,
and removes only the inactive registered scratch after host process/FD review.
Actual filesystem recovery is 6.46 MiB; no environment or artifact is removed.

The [M5-06 receipt](maintenance/M5_06_CLEANUP.md) records two exact inactive
scratch removals, 1,055 protected inputs and 21 current source/harness hashes
verified, and 10.86 MiB combined observed filesystem recovery. Native binary
provenance was corrected in a preserved new revision; account/geometry matrices
remain byte-identical, with no additional alpha execution or environment removal.

The [M5-05 receipt](maintenance/M5_05_CLEANUP.md) records two registered inactive
scratch removals, 802 protected inputs, 79 prior receipts and 10 current-source
hashes unchanged, and 11.44 MiB combined observed filesystem recovery. All
evidence, private sources/data, artifacts and current environments remain retained.

The [M5-04 receipt](maintenance/M5_04_CLEANUP.md) records two inactive registered
pytest/JIT scratch removals, 669/743 protected and 73/48 retained hashes unchanged,
and 6.38/5.81 MiB observed filesystem recovery. No environment or artifact was removed.

The [MET-03 receipt](maintenance/MET03_CLEANUP.md) records source/installed
reporting certification, sequential consumer removal, preserved exact artifacts
and failed evidence, and concurrent resource budgets. It distinguishes apparent
hard-linked sizes from measured filesystem recovery; no Rust rebuild occurred.

See the [2026-10-06 receipt](maintenance/CLEANUP_2026-10-06.md) for exact deletions,
retained-file checksums, environment retention and measured disk improvement.
The [E04/E05 follow-up](maintenance/QMS_E04_E05_CLEANUP_2026-10-06.md) records
two inactive consumer removals, exact retained artifacts and 1.09 GiB reclaimed.
The [E03-G01 follow-up](maintenance/QMS_G01_CLEANUP_2026-10-06.md) records only
inactive Rust incremental-cache removal, unchanged protected hashes and 219.656
MiB actual free-space improvement; current consumers/evidence remain retained.
The [PRE-E06-02 receipt](maintenance/QMS_PRE_E06_02_CLEANUP.md) records tooling
reuse, under 1 MiB retained test evidence and unchanged protected hashes; no
disposable build scratch was created or deleted.
The [PRE-E06-06 receipt](maintenance/QMS_PRE_E06_06_CLEANUP.md) records four
exact inactive artifact-consumer/build removals, 401 protected hashes unchanged
and 1,155.10 MiB observed free-space improvement. Exact artifacts, staged source,
passing/failing evidence, current tooling and offline dependencies remain;
cleaned consumers require fresh installation before rerun.
The [E06 receipt](maintenance/QMS_E06_CLEANUP.md) records two new inactive
consumer removals, 93 protected hashes unchanged and 1,135.17 MiB observed
free-space improvement. Exact artifacts, logs, frozen histories and current
tooling remain; E06 consumers require fresh installation before any rerun.
The [E07 receipt](maintenance/QMS_E07_CLEANUP.md) records four exact inactive
build/consumer removals, 941 protected hashes unchanged and 1,151.35 MiB observed
free-space improvement. Exact artifacts, staged source, histories, passing and
failed evidence, tooling and offline dependencies remain; cleaned consumers
require a fresh isolated installation before rerun.
The [E08 receipt](maintenance/QMS_E08_CLEANUP.md) records four exact inactive
build/consumer removals, 410 protected hashes unchanged and 1,155.875 MiB
actual free-space improvement. Exact final artifacts, histories and successful/
failed evidence remain; no broad cache or historical-lane deletion occurred.
The [sampler-helper receipt](maintenance/QMS_SAMPLER_HELPER_CLEANUP.md) records
seven exact inactive build/consumer removals, 740 protected hashes unchanged
and 1,697.207 MiB actual improvement. Failed and passing lanes remain sealed;
the copy-mode disk-budget variance is explicit and future preflight corrected.
The [M5-02 receipt](maintenance/M5_02_CLEANUP.md) records four registered inactive
JIT scratch removals, 435 protected hashes and 232 retained evidence/copy hashes
unchanged. The observed immediate free-space increase is 8.871 MiB; no private
evidence, alpha/data source, shared environment or artifact was removed.
The [M5-03 receipt](maintenance/M5_03_CLEANUP.md) records one registered inactive
pytest/Numba/Matplotlib scratch removal, 765 protected and 52 retained hashes
unchanged, and 5.574 MiB immediate improvement. Both reused environments,
successful/failed receipts, private reanalysis and prior inputs remain retained.
