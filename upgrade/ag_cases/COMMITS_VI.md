# Lịch sử kiểm định từ 3a36f1c đến d1db06c

221 commit local trên nhánh `feat/causal-execution-conformance`, tác giả
BobbyAxerol. Mới nhất ở trên. [Tra file, SHA đầy đủ và số dòng](files.tsv).
Dùng `git show --stat <SHA>` để xem phạm vi và `git show <SHA> -- <file>`
để xem diff. Dữ liệu lấy từ Git với `--no-renames`.

Mỗi commit được xếp một lần theo thứ tự ưu tiên. Cột src/rust gồm
cả thay đổi test Rust nằm trong cây mã. Số commit không đo số lỗi.
Cột test gồm commit có tests/ nhưng không chạm src/ hoặc rust/ hay tools/.

| Phạm vi | src/rust | tools | test | docs/plan | khác |
|---|---:|---:|---:|---:|---:|
| Tất cả | 84 | 1 | 33 | 102 | 1 |
| Sau a535935 | 0 | 0 | 20 | 11 | 0 |

| SHA | Ngày tác giả | Nhóm | Tệp | Tiêu đề gốc |
|---|---|---|---:|---|
| `d1db06c` | 2026-12-20 | test | 7 | Verify AG276-280 and test stop amendments, queue reveal, funding and repeated liquidation |
| `de1d1d3` | 2026-12-20 | test | 4 | Verify AG266-275 and exercise hedge arrival and fee boundaries |
| `7cf6ffb` | 2026-12-20 | docs/plan | 2 | Queue AG276-285 for independent execution, collateral and order handoff checks |
| `6cc8c7f` | 2026-12-20 | test | 9 | Verify partial OCO replacements, dual brackets, maker queue evidence and fee releases |
| `2199dbf` | 2026-12-20 | test | 10 | Verify AG256-265 and test rebound priority, shared capital and expiry postings |
| `3656e43` | 2026-12-20 | docs/plan | 2 | Queue AG266-275 for independent reversal and pooled risk checks |
| `1a41cbd` | 2026-12-20 | test | 14 | Verify AG236-255 and test hedge, fee, funding and retirement boundaries |
| `8315e8e` | 2026-12-20 | docs/plan | 2 | Queue two independent AG follow-ups after the AG255 handoff |
| `43fbdf6` | 2026-12-20 | docs/plan | 2 | Queue AG236-255 and overlap independent checks with acceptance |
| `4d060b0` | 2026-12-20 | test | 13 | Verify AG216-235 and cover order commitments, trailing clocks and pooled closeout |
| `b1fa811` | 2026-12-20 | docs/plan | 2 | Queue AG216-235 for independent matching, wallet, closeout and archive checks |
| `1c8459c` | 2026-12-20 | test | 6 | Verify AG196-215 with native archive, fill-OCO, hedge correction and closeout regressions |
| `2e83af1` | 2026-12-20 | docs/plan | 2 | Queue AG196–215 for independent execution and capital lifecycle audits |
| `10297aa` | 2026-12-19 | test | 8 | Reconcile 36 independent audit rounds and verify reserve, funding, hedge and stop boundaries |
| `564e63e` | 2026-12-19 | test | 5 | Exercise price priority, protective quotas and shared depth across ten audit rounds |
| `2405126` | 2026-12-19 | docs/plan | 3 | Extend the independent rolling audit through AG195 |
| `42d8776` | 2026-12-19 | docs/plan | 3 | Queue twenty rolling AG goals and bind ten independent Codex rounds |
| `2ccbd02` | 2026-12-19 | docs/plan | 3 | Verify AG154 through AG159 on both wheels and assign the next six audits |
| `0cb5f7f` | 2026-12-19 | test | 5 | Trace shared spot sale proceeds and retry identity across fills, callbacks and restore |
| `f14f624` | 2026-12-19 | test | 6 | Verify GTD expiry and maker sale funding across receipt boundaries and accept AG148-153 |
| `8a7a8da` | 2026-12-19 | test | 4 | Trace BAR1M exit commitments after split entries and document stop availability |
| `5fe9205` | 2026-12-19 | test | 3 | Verify latched stop-limit priority under competing IOC and FOK replacements |
| `3630a9d` | 2026-12-19 | test | 3 | Verify V5 callback cutoffs against both order tape routes and accept AG142-147 |
| `d0dab1c` | 2026-12-19 | test | 3 | Test close anchored trailing stops across opening gaps and intrabar rebounds |
| `25fe2c7` | 2026-12-19 | test | 5 | Verify rejected hedge amendments, partial cancel clocks and reserved spot cash across reconnect |
| `505149f` | 2026-12-19 | test | 3 | Check partial GTC edits against pooled liquidation across reconnect and late receipts |
| `74d1561` | 2026-12-19 | test | 3 | Verify funding order and partial pooled liquidation through reconnect and review AG134 through AG141 |
| `c618d71` | 2026-12-19 | test | 3 | Reconcile signed fees and funding on partial exits with and without terminal risk snapshots |
| `677767f` | 2026-12-19 | test | 3 | Test reversed funding settlements across account receipts, restore and closed episodes |
| `2b46f71` | 2026-12-19 | docs/plan | 2 | Assign the independent AG81-B retest and AG134 through AG141 on the verified candidate |
| `401ef1e` | 2026-12-19 | docs/plan | 2 | Record AG81-B installed verification and scope the AG122 through AG133 handoff |
| `a535935` | 2026-12-19 | src/rust | 6 | Reject prior trades outside an observed funding cutoff without rewriting settled cash |
| `e6eb649` | 2026-12-19 | docs/plan | 2 | Record AG107 installed evidence and hand off the independent retest through AG133 |
| `374ab03` | 2026-12-19 | src/rust | 6 | Preserve funded GTC priority and cap immediate hedge liquidation at spendable lots |
| `26eb052` | 2026-12-19 | docs/plan | 2 | Record installed account and independent interaction checks for AG79 through AG111 |
| `f55364c` | 2026-12-19 | src/rust | 19 | Reconcile causal funding, collateral, wallet rights and pooled liquidation across account reports |
| `e18104c` | 2026-12-19 | docs/plan | 3 | Clarify shared portfolio maintenance and record AG endpoint retests |
| `3cde18f` | 2026-12-19 | tools | 6 | Preserve bounded native financial audit pages in packed cold archives |
| `b3eabaf` | 2026-12-19 | docs/plan | 2 | Record installed successive fee revisions and scope independent AG checks |
| `62752f7` | 2026-12-19 | test | 4 | Verify wallet and FX continuity across successive recorded fee revisions |
| `6ea07a0` | 2026-12-19 | docs/plan | 1 | Define independent AG audit rounds 79 through 85 and evidence handoff |
| `04e38c7` | 2026-12-19 | docs/plan | 2 | Record installed foreign fee rounding and FX qualification |
| `65baa2d` | 2026-12-19 | src/rust | 5 | Round foreign fees once per monetary root across recorded session corrections |
| `3b28737` | 2026-12-18 | docs/plan | 2 | Record installed three-session fee and journal qualification |
| `64c14f2` | 2026-12-18 | src/rust | 7 | Preserve completed trade history and reconcile late fees across three recorded sessions |
| `f64dfd4` | 2026-12-18 | docs/plan | 2 | Record round 75 installed trade handoff and rollback evidence |
| `ad06b8d` | 2026-12-18 | src/rust | 7 | Reject reused recorded trade identities across account handoffs and restores |
| `db012b6` | 2026-12-18 | docs/plan | 2 | Record installed correction lineage and receipt inversion results |
| `9c4ef52` | 2026-12-18 | src/rust | 7 | Bind recorded corrections to the source revision and original fill cause |
| `cc5d729` | 2026-12-18 | docs/plan | 2 | Record installed three-wallet correction checks and checkpoint compatibility |
| `7ff2e38` | 2026-12-18 | src/rust | 7 | Reject source-supplied reservation tokens in recorded fill replacements and verify atomic spot batches |
| `71a929f` | 2026-12-18 | docs/plan | 2 | Record installed two-market spot audit and round 72 cleanup |
| `5ff6ff5` | 2026-12-18 | src/rust | 8 | Protect other spot reservations from sales and amendments backed by debt |
| `e0177d6` | 2026-12-18 | docs/plan | 2 | Record both installed spot correction checks and round 71 cleanup |
| `4be730d` | 2026-12-18 | src/rust | 6 | Allow fully funded spot sell downsizing after a purchase correction |
| `e488ee8` | 2026-12-18 | docs/plan | 2 | Record round 70 installed receipt checks and scope of Chase validation |
| `7965150` | 2026-12-18 | src/rust | 7 | Validate Chase correction authority and preserve amended prices across inverted receipts |
| `cd75630` | 2026-12-18 | docs/plan | 2 | Record round 69 installed evidence and the replay boundary for legacy confirmations |
| `41f90ad` | 2026-12-18 | src/rust | 9 | Bind slice corrections to accepted placements and preserve pre-close confirmations through restore |
| `b5d1ec0` | 2026-12-17 | docs/plan | 2 | Record round 68 TWAP qualification across both installed cores |
| `aa5a1c8` | 2026-12-17 | src/rust | 6 | Validate slicing report ownership and protect terminal TWAP budgets across cancellation |
| `ed8e5d0` | 2026-12-17 | docs/plan | 2 | Record round 67 cancellation and reserve evidence on both installed cores |
| `542b564` | 2026-12-17 | src/rust | 8 | Keep unbound cancel rejections out of chase state and validate competing cancel revisions |
| `7338d08` | 2026-12-17 | docs/plan | 2 | Record round 66 installed revision and cancel race verification |
| `c5d1e4a` | 2026-12-17 | src/rust | 6 | Validate chase decisions and execution identities across successive edits |
| `a6170f1` | 2026-12-17 | docs/plan | 2 | Record round 65 installed chase and checkpoint verification |
| `7650a95` | 2026-12-17 | src/rust | 6 | Preserve chase terms when the final fill overtakes an amend ACK |
| `94c2256` | 2026-12-17 | docs/plan | 2 | Record AUD-144 and AUD-145 reconnect results and checkpoint replay limits |
| `3d6108b` | 2026-12-17 | src/rust | 10 | Protect received depth across resets, retransmissions and cold restore |
| `fbbd437` | 2026-12-17 | docs/plan | 2 | Record round 63 dual-slot installed depth and recovery verification |
| `294fe99` | 2026-12-17 | src/rust | 6 | Invalidate delayed depth from earlier tick or price band regimes |
| `c3d027f` | 2026-12-17 | docs/plan | 2 | Record round 62 installed maker queue and fee schedule evidence |
| `e619107` | 2026-12-17 | src/rust | 9 | Refresh resting maker eligibility at timed fee schedule changes |
| `62853c1` | 2026-12-17 | docs/plan | 2 | Record round 61 installed verification and build wait reporting |
| `65754f2` | 2026-12-17 | test | 4 | Verify cross-symbol fee re-entry under pending edits and wallet transfers |
| `ff60b35` | 2026-12-17 | docs/plan | 2 | Record round 60 installed bid replay and checkpoint verification |
| `c9a65e1` | 2026-12-17 | src/rust | 6 | Keep fee-inclusive bids editable when split fills exhaust executable lots |
| `95cf6f2` | 2026-12-17 | docs/plan | 2 | Record round 59 installed replay and transfer reconciliation evidence |
| `d174dfc` | 2026-12-17 | test | 5 | Reconcile opposing spot transfers across maker priority, retries and restore |
| `84113ef` | 2026-12-17 | docs/plan | 2 | Record round 58 installed transfer and custody checks |
| `0402291` | 2026-12-17 | src/rust | 6 | Refresh working spot queues when locked or in-transit assets become spendable |
| `17d6bc5` | 2026-12-17 | docs/plan | 2 | Record round 57 installed fee wallet checks and remaining coverage |
| `fb61c94` | 2026-12-17 | src/rust | 6 | Reconcile spot holds and depth across all wallets affected by a funding bill |
| `e6ce389` | 2026-12-17 | docs/plan | 2 | Record round 56 installed wallet and funding checks on both core wheels |
| `05b9487` | 2026-12-17 | src/rust | 7 | Reconcile spot sell backing with settled receipts and funding in a shared quote wallet |
| `842c724` | 2026-12-16 | docs/plan | 2 | Record round 55 shared spot wallet qualification and installed evidence |
| `0f8f59c` | 2026-12-16 | src/rust | 9 | Protect shared spot inventory from competing holds and base debt |
| `dc26a46` | 2026-12-16 | docs/plan | 2 | Record round 54 installed checks and liability scope |
| `140d573` | 2026-12-16 | src/rust | 13 | Reconcile modeled spot holds with accrued liabilities and payable revisions |
| `16e6d62` | 2026-12-16 | docs/plan | 2 | Record round 53 installed spot fee and inventory checks |
| `b41fdad` | 2026-12-16 | src/rust | 9 | Recheck spot maker inventory after rebates and shared fee tier changes |
| `2051ff0` | 2026-12-16 | docs/plan | 2 | Record round 52 installed checks for late trades and temporary holds |
| `28ee52d` | 2026-12-16 | src/rust | 8 | Keep spot maker leaves and FIFO through transient holds during delayed prints |
| `d9f7176` | 2026-12-16 | docs/plan | 2 | Record round 51 installed FIFO checks and shared-wallet replay limits |
| `6645eaa` | 2026-12-16 | src/rust | 6 | Preserve spot maker priority across simultaneous IOC and FOK holds on shared wallets |
| `7f8669e` | 2026-12-16 | docs/plan | 2 | Record round 50 installed reserve release and queue priority evidence |
| `b4158a4` | 2026-12-16 | src/rust | 10 | Refresh spot maker eligibility on net reserve changes and preserve FIFO across unfilled IOC and FOK |
| `c53d7d9` | 2026-12-15 | docs/plan | 2 | Record round 49 installed spot fee and inventory verification |
| `d156b02` | 2026-12-15 | src/rust | 9 | Fund spot reductions after base fees and refresh maker priority on committed inventory changes |
| `843832b` | 2026-12-15 | docs/plan | 2 | Record round 48 installed quote budget and restore evidence |
| `a8c3aa6` | 2026-12-15 | src/rust | 10 | Enforce cumulative lot limits and release capped quote orders across fills and repricing |
| `3420bc0` | 2026-12-15 | docs/plan | 2 | Record round 47 installed feedback and ledger verification |
| `fa0ebe2` | 2026-12-15 | src/rust | 7 | Resolve delayed chase and TWAP responses without replaying older fill quantities |
| `23523f3` | 2026-12-15 | docs/plan | 2 | Record round 46 installed algorithm and ledger verification |
| `90cc609` | 2026-12-15 | src/rust | 11 | Expire BBO, chase and slice references from the selected price observation |
| `290c520` | 2026-12-15 | docs/plan | 2 | Record round 45 installed depth expiry evidence and replay limits |
| `2bd8ece` | 2026-12-15 | src/rust | 11 | Age native depth from each price observation across execution, receipt and restore |
| `4fb8828` | 2026-12-15 | docs/plan | 2 | Record round 44 queue recovery installed and rollback evidence |
| `855cfa9` | 2026-12-15 | src/rust | 9 | Fence delayed trades at queue reset and order arrival times |
| `5f9e5e6` | 2026-12-15 | docs/plan | 2 | Record round 43 shared queue installed and rollback evidence |
| `37e55d3` | 2026-12-15 | src/rust | 8 | Preserve FIFO when a resting level appears alongside a later GTC |
| `044c6eb` | 2026-12-14 | docs/plan | 2 | Record round 42 installed hedge fee and rollback verification |
| `aa502be` | 2026-12-14 | src/rust | 6 | Price resting hedge GTC risk and reserves as maker after partial depth fills |
| `d801346` | 2026-12-14 | docs/plan | 2 | Record round 41 installed depth cost and rollback checks |
| `3940468` | 2026-12-14 | src/rust | 6 | Check delayed hedge liquidation against executable depth costs |
| `68f917b` | 2026-12-14 | docs/plan | 2 | Record installed and rollback checks for round 40 wallet close rights |
| `947d7ad` | 2026-12-14 | src/rust | 6 | Bound delayed hedge liquidation by free lots and protect funded GTC priority |
| `29ed122` | 2026-12-14 | docs/plan | 2 | Record installed wheel and rollback evidence for the round 39 hedge audit |
| `5c3562c` | 2026-12-14 | src/rust | 5 | Preserve funded GTC reductions competing with a delayed hedge liquidation |
| `7fc0a64` | 2026-12-14 | docs/plan | 2 | Record round 38 installed GTC and liquidation checks and cleanup |
| `8fd8af3` | 2026-12-14 | src/rust | 9 | Recheck delayed hedge liquidation after competing GTC fills and bound paired sell risk |
| `77f25a4` | 2026-12-14 | docs/plan | 2 | Record round 37 installed hedge pool evidence and cleanup |
| `076c2fc` | 2026-12-14 | src/rust | 9 | Serialize delayed hedge maintenance across two CrossGross traders |
| `368392c` | 2026-12-14 | docs/plan | 2 | Record round 36 installed hedge and order timing verification |
| `fc55728` | 2026-12-14 | src/rust | 10 | Recheck delayed hedge maintenance by side and verify same-tick order priority |
| `177bab8` | 2026-12-13 | docs/plan | 2 | Record round 35 installed audit and manual reduction limits |
| `ca80243` | 2026-12-13 | test | 4 | Verify manual exits and reduce-only depth across delayed maintenance and restore |
| `e7bb6f6` | 2026-12-13 | docs/plan | 2 | Record round 34 in-flight order and liquidation verification |
| `5b21a67` | 2026-12-13 | src/rust | 12 | Preserve maintenance priority over in-flight placements and checkpoint pooled rejects |
| `9efb2ec` | 2026-12-13 | docs/plan | 2 | Record round 33 protection, maintenance and installed evidence |
| `c51cbe8` | 2026-12-13 | src/rust | 10 | Keep protection live after rejected edits and honor BAR1M maintenance during GTC updates |
| `bd4a435` | 2026-12-13 | docs/plan | 2 | Record paired installed revision and ledger checks for round 32 |
| `e0065af` | 2026-12-13 | src/rust | 14 | Enforce venue grids through order revisions and cap rejected amendment effects |
| `187d784` | 2026-12-13 | docs/plan | 2 | Record round 31 installed venue checks and handoff |
| `04c6dbf` | 2026-12-13 | src/rust | 18 | Bind venue orders to their execution context and preserve fill evidence |
| `3e8a186` | 2026-12-13 | docs/plan | 2 | Seal paired installed funding and venue checks for round 30 |
| `16a57c4` | 2026-12-13 | src/rust | 13 | Expose terminal funding deficits and reject ignored candle venue instructions |
| `576ff7e` | 2026-12-13 | docs/plan | 2 | Record installed bracket audit and scope the round 30 funding checks |
| `d086014` | 2026-12-13 | src/rust | 17 | Check reduce-only inventory at execution and wait for entry cancellation after stop STP |
| `cb9f643` | 2026-12-13 | docs/plan | 2 | Record round 29 installed correction and reversal verification |
| `3a518b0` | 2026-12-13 | src/rust | 10 | Enforce historical order limits and keep the effective completion boundary on late fills |
| `7642095` | 2026-12-13 | docs/plan | 2 | Record round 28 installed retry and execution lineage verification |
| `4b12577` | 2026-12-13 | src/rust | 13 | Bind executions to accepted revisions and isolate rejected order identities |
| `e07050b` | 2026-12-13 | docs/plan | 2 | Record round 27 GTD, reopening and installed verification |
| `9a62d3a` | 2026-12-13 | src/rust | 22 | Preserve working stops when a GTD replacement has expired at ingress |
| `ac6fcaf` | 2026-12-13 | docs/plan | 2 | Record round 26 owner allocation and installed verification |
| `c236b59` | 2026-12-13 | src/rust | 12 | Delay protection until an owner acquires lots and size opposing targets across NET inventory |
| `ad16d1d` | 2026-12-13 | docs/plan | 2 | Record round 25 installed reversal and margin qualification |
| `19c758a` | 2026-12-13 | src/rust | 8 | Keep protected reversal leaves through an exact flat partial fill on V4 and V5 |
| `8f1a40f` | 2026-12-13 | docs/plan | 2 | Record round 24 gap, protection and restart qualification |
| `da498b7` | 2026-12-13 | src/rust | 10 | Preserve triggered market exits across gaps and allow owned policy edits by disabled leg ID |
| `ae7b442` | 2026-12-13 | docs/plan | 2 | Record round 23 funding, margin and valuation qualification |
| `025bfe8` | 2026-12-13 | src/rust | 15 | Carry equity remainders into chronological maintenance previews |
| `38738bb` | 2026-12-13 | docs/plan | 2 | Record round 22 installed protection and portfolio verification |
| `b2a2e29` | 2026-12-13 | src/rust | 12 | Guard owned bracket amendments and preserve portfolio fill provenance |
| `ec8859c` | 2026-12-13 | docs/plan | 2 | Record round 21 gap, protection and liquidation qualification |
| `17b1de2` | 2026-12-13 | src/rust | 10 | Rearm BAR1M stop protection after confirmed sibling cancellation |
| `75190a9` | 2026-12-12 | docs/plan | 2 | Record round 20 installed shared account verification |
| `b4819dc` | 2026-12-12 | src/rust | 9 | Refresh fee-inclusive maker priority after sibling executions |
| `47c216d` | 2026-12-12 | docs/plan | 2 | Record round 19 fee tier and working order installation checks |
| `475345e` | 2026-12-12 | src/rust | 11 | Reserve working leaves at the post-fill fee tier for depth and quote executions |
| `1117bf4` | 2026-12-12 | docs/plan | 2 | Record round 18 installed order and reserve evidence |
| `ff8ce7d` | 2026-12-12 | test | 6 | Reconcile contested depth, protective exits and reserved cash across order revisions |
| `b471014` | 2026-12-12 | docs/plan | 2 | Record round 17 installed closeout and history checks |
| `b477733` | 2026-12-12 | src/rust | 19 | Carry entry cost and partial realization through V4/V5 exits and checkpoints |
| `7b04e8f` | 2026-12-12 | docs/plan | 2 | Record round 16 same-timestamp accounting and installed wheel evidence |
| `aeaa715` | 2026-12-12 | src/rust | 22 | Reconcile simultaneous funding and margin across V4/V5 account boundaries |
| `83f6d02` | 2026-12-12 | docs/plan | 2 | Record round 15 long-run ledger verification on both installed wheels |
| `e1e8631` | 2026-12-12 | src/rust | 35 | Carry sub-ULP equity postings across chronological fills, marks and cold restores |
| `25ad128` | 2026-12-12 | docs/plan | 2 | Record installed round 14 threshold oracles and cleanup |
| `01aab54` | 2026-12-12 | src/rust | 31 | Use committed lot values at economic boundaries and reconcile partial liquidations |
| `2a4faba` | 2026-12-12 | docs/plan | 2 | Record round 13 installed resolution checks and cleanup |
| `fb0a59a` | 2026-12-12 | src/rust | 10 | Resolve intrabar maintenance at first protective touch across resolutions |
| `34a6322` | 2026-12-12 | docs/plan | 2 | Record installed shared-capital verification and scoped cleanup |
| `5b90138` | 2026-12-12 | test | 5 | Reconcile shared capital, funding and liquidation at contested fill boundaries |
| `912a8aa` | 2026-12-12 | docs/plan | 2 | Record round 11 installed equivalence checks and cleanup |
| `df5b12b` | 2026-12-12 | src/rust | 7 | Resolve conditional target deltas in lots and reconcile execution routes |
| `55aa36f` | 2026-12-12 | docs/plan | 2 | Record round ten installed replay evidence and retained scope |
| `011c8b4` | 2026-12-12 | test | 9 | Exercise seeded shared liquidity, intrabar protection and repeated cold recovery |
| `a57d267` | 2026-12-12 | docs/plan | 2 | Record round nine installed execution evidence and remaining boundaries |
| `49de2ff` | 2026-12-12 | src/rust | 6 | Reject incomplete hedge pool collateral and verify stress and residual depth |
| `233749a` | 2026-12-12 | src/rust | 8 | Isolate received reductions from bracket and mandate inventory across shared books |
| `997d568` | 2026-12-12 | src/rust | 7 | Read shared BAR1M funding at the actual fixing visit and publication frontier |
| `3b25951` | 2026-12-12 | docs/plan | 2 | Record round eight installed parity, evidence boundaries and cleanup |
| `b652fcf` | 2026-12-12 | src/rust | 29 | Bind shared reductions to received fills and settle BAR1M hedge stress at committed FX |
| `4ee9527` | 2026-12-12 | test | 5 | Verify split hedge orders on both installed wheels and align examples with V4 |
| `3ff0d30` | 2026-12-12 | src/rust | 29 | Bind shared reductions to actual holdings, support joint hedge stress and retire legacy execution profiles |
| `dbf272e` | 2026-12-12 | docs/plan | 2 | Record round six installed coverage, cold bracket recovery and remaining evidence limits |
| `da6e69c` | 2026-12-12 | src/rust | 9 | Bind native bracket, hedge and portfolio orders to alpha owners and reconcile per wallet |
| `5b93d48` | 2026-12-12 | khác | 3 | Record installed shared-account and execution verification across both wheels |
| `e30156b` | 2026-12-12 | src/rust | 15 | Bind shared NET targets to received NAV, native fills and fees across markets |
| `fe68cdf` | 2026-12-12 | docs/plan | 2 | Seal round-four installed census and document alpha risk boundaries |
| `459574f` | 2026-12-12 | src/rust | 10 | Reject unlisted candles and trace held stops, gap closeouts and TWAP reserves |
| `e70aa2a` | 2026-12-12 | docs/plan | 2 | Record installed round-four baseline and extend checks to alpha risk reports |
| `a58e8fa` | 2026-12-12 | src/rust | 16 | Reconcile maintenance on the lot grid and reject unfunded first marks |
| `0b04e2c` | 2026-12-12 | test | 3 | Check BAR1M order revisions against rational first touches and reopen maintenance |
| `88df9a8` | 2026-12-12 | src/rust | 29 | Fix decimal lot, notional, margin and exact intrabar price boundaries |
| `8df1123` | 2026-12-12 | docs/plan | 2 | Plan fourth execution audit around intrabar counterexamples and installed regressions |
| `1813bdb` | 2026-12-12 | docs/plan | 2 | Record third-pass installed conformance and census |
| `8647078` | 2026-12-12 | src/rust | 7 | Bind fold-local inputs and package scores to the deployment contract |
| `a3d9c80` | 2026-12-12 | src/rust | 13 | Bind linear package lots and option hedge prices to their exact inputs |
| `5d1774b` | 2026-12-12 | src/rust | 4 | Normalize funding clock before exact settlement and observation lookup |
| `389ca4c` | 2026-12-12 | docs/plan | 2 | Qualify partial OCO and shared liquidity on declared clocks |
| `c3d5e9f` | 2026-12-12 | src/rust | 13 | Bind candle and signal clocks across prepared and compatibility routes |
| `1dfbf10` | 2026-12-12 | docs/plan | 2 | Plan third-pass execution conformance audit |
| `a91a51d` | 2026-12-12 | docs/plan | 2 | Record second-pass execution qualification on both core artifacts |
| `263084e` | 2026-12-12 | test | 1 | Verify the APF reader from source and installed wheels |
| `e36ea04` | 2026-12-12 | src/rust | 6 | Bind WFO strategy, scoring and deployment to the market clock |
| `67ff8ad` | 2026-12-12 | docs/plan | 2 | Qualify scalar and portfolio contract unit equivalence |
| `7bd52cd` | 2026-12-12 | docs/plan | 2 | Qualify signed funding and checkpoint conservation |
| `d13057d` | 2026-12-12 | docs/plan | 2 | Qualify second-pass matching and lifecycle boundaries |
| `8a4359f` | 2026-12-12 | src/rust | 9 | Bind executable OHLC rows to a single UTC calendar |
| `6dc5119` | 2026-12-12 | docs/plan | 2 | Plan independent second-pass execution audit |
| `9a77eb5` | 2026-12-11 | test | 3 | Certify the backtest audit on both installed core artifacts |
| `d1b4769` | 2026-12-11 | test | 5 | Qualify WFO V4 retention and pin reviewed readback methods |
| `e1a686e` | 2026-12-11 | docs/plan | 2 | Trace product and shared-capital backtest coverage |
| `e558179` | 2026-12-11 | test | 3 | Qualify signed funding and migrate margin controls to V4 |
| `1b31807` | 2026-12-11 | docs/plan | 2 | Record stop-limit and event matching audit |
| `af15330` | 2026-12-11 | src/rust | 4 | Honor timestamp labels stored as text on market frames |
| `ecabcb5` | 2026-12-11 | src/rust | 12 | Bind sparse inputs and market rows to causal execution clocks |
| `3a36f1c` | 2026-12-11 | docs/plan | 2 | Inventory public backtest routes and plan execution audit |
