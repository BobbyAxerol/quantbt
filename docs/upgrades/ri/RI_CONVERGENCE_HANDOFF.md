# Bàn giao hội tụ QuantBT Regime Intelligence V1.2

**Phạm vi nghiệm thu.** RI bàn giao đủ 12 track ở phạm vi bằng chứng đã ghi nhận. Bản ghép thử `/145` và bản hội tụ local `/147` có kết quả đã ràng buộc với artifact. Nghiệm thu chung trên SHA cuối, hoàn tất signoff và CI còn mở. [Guide RI V1.2](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s12) · [Kế hoạch hợp nhất](../../../upgrade/implement.md#ri-convergence-handoff-v12) · [Handoff ba nhánh](../../../upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md)

## SHA, tree và ma trận đã chốt

| Vai trò | Commit | Git tree |
| --- | --- | --- |
| **SOURCE_SHA** · reader RI trên `feat/regime-intelligence-v1.2` | `a4d7722fd30a43cc68e7bd373487e5c7b3a36645` | `c4e7e11fe91fc0bb9601c465947f28b54bfebd24` |
| Producer Q121 của /145 | `2a6508f5b5e4d33c18c3b58b6ae28aa02e681e4e` | `4efd406c17bf6ccccf8461c352a600c39d05c6ee` |
| Candidate ghép thử /145 | `e76a513f4f913ae8762d0c5134b0408f273aee5b` | `37e20c98d3bc4e2a8815eb1745fa2e382c74605c` |
| Producer Q121 của hội tụ /147 | `fdefea7579978a7897ad3ea6cdff7e4db211d070` | `fd0e1f7ef82f967afe3e08928aece07b4e8c5898` |
| OMA runtime đưa vào hội tụ | `4b5be4da5fd9b612eb0823a5a7d572475fa09432` | `43d27717b0bafd14f9e8dbd6ef8ff8fc311ca2a1` |
| OMA báo cáo đã ghép | `a79c3b4f6fbbf2d35c2001ad3c8a2f143983d9d0` | `7aa53e5acec097bac8e260a475a1655553a1d916` |
| OMA handoff đã đối chiếu ở cuối lượt | `26aaa56b7b255959d66ad6f214b5994dd6e8f61e` | `738d368f499ee6ef28e608644ca06ce7a0b7eea2` |
| Hội tụ local lúc build | `7991eb332b5155a06fefc7bfffe63911fc22cd29` | `d3be16aced2eee42761dab8f2ac02782c35dd910` |
| Hội tụ local có fixture hồi quy đã sửa | `22545c7086d8a59201a7c5bcb30df0f630e6c2d0` | `a91ea13cc0d43d7cf39a047b94ce9a79091042b7` |

Reader RI được ghim ở worktree `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2`. Git subtree của `src/quantbt/diagnostics` là `04928e275cb6a12a009ad037999df7dc47d46192`; của `src/quantbt/mode5/dossier` là `e6f2f2eda81d2587cda5557d80d685d8a7af5963`. Hai subtree và `src/quantbt/optimization/meta_selection` có cùng nội dung ở `7991eb3`. Phần nhận dữ liệu vẫn cần kiểm lại vì ledger, transport, native feedback và các hợp đồng producer thay đổi. `22545c7` chỉ sửa fixture test; digest roster build của code runtime, tool và workflow là `bfd790d968c8c7b704e640ab69405a5d132e2b9b9af7236314d4a0711b1ef600`.

Worktree hội tụ là `upgrade/local/q121-ri-oma-convergence`, nhánh `integration/q121-ri-oma-convergence`. Q121 `/147` có công việc paid-expiry/correction đang sửa ngoài SHA đã chốt. OMA `26aaa56` ghi nhận checkpoint phối hợp, còn bản hội tụ đã kiểm chứa runtime `4b5be4d` và báo cáo `a79c3b4`. Handoff RI là thay đổi tài liệu trên reader `a4d7722`.

Coverage có **216 yêu cầu**, gồm **210 scoped** và **6 chưa thiết lập theo trục conformance**, **317 mục bằng chứng** và **3.064 đối chiếu chính xác**. Git blob matrix là `2303f266a0f455642ac1ec7b675b28ae164fc133`, SHA-256 `fe0e471d47105cb221036903715d4b675f899f235cd2f605e3a25f4ee1ddf0e4`. Register Step 58 SHA-256 `80187ff03dec8ce4949c84e5bf99cea6eaccadf4d24d1d7bd0006f9e2a10345d`. Guide SHA-256 `8f81745465ed3c954cf06e54a3a0b57ffab8d997424d13818735e86f8a4b2b96`. [Coverage matrix](ri_coverage_matrix.json) · [Register Step 58](ri-full-closure-p12-review-register-145-native-lifecycle.json)

## Artifact và bằng chứng có thể kế thừa

Các SHA-256 dưới đây ghim đúng artifact đã cài của `quantbt-engine 1.2.1` và `quantbt-native 0.4.4` trên CPython 3.12 Linux x86_64. Trong mỗi hàng, wheel trực tiếp và wheel dựng lại từ sdist có cùng byte. Dùng artifact đã giữ để dựng consumer mới khi chạy lại.

| Tuple | Core wheel SHA-256 | Sdist SHA-256 | Native wheel SHA-256 | Native ELF SHA-256 |
| --- | --- | --- | --- | --- |
| /145 `e76a513` | `3028197dc3fb0f181ac8201fef3c84fc52a819a2d4d30aaa872e4f41804867cf` | `1adba64802cb23f7b793ef8be841e5d571a41c24bfb770385ceb41e37f3e855e` | `293797e55b2d6ba21af5298d20ad68580ea64cd983ef080cd2dce1510d687bba` | `0eabde38f83138dbfc200a0f3f88c4c400f20b5234574ec4ba1f2247597448bf` |
| /147 `7991eb3` | `8362ebf2c61d116349653dfd20e30bb4c012ea97ed3c982a9a60e3fc7465d20f` | `782157efece97ab40fbf0c1e96793439cf0128cde17de710f7740fd680c9c4b1` | `6e0c5903f2a5397c400bc9dad016a6d962de77848f92cbc71e0b79209f003168` | `269d17f9ab8fa7463a2ad9296881f8d73a3f121d10031a2eb29e8142c2870e51` |

| Hồ sơ đã kiểm | Phạm vi có thể mang sang bàn giao |
| --- | --- |
| **/145** | 30 ca source, 300 ca giống ID trên mỗi wheel đã cài, 1.096 ca Rust qua và 12 ignored. Cả hai wheel từ chối 16 thiếu authority với zero bare bypass và zero native dispatch. Projection RI/APF fixture giữ số event `[0,1,1,2,3]` ở các cutoff `[17,18,23,24,35]`; expiry khả dụng ở 18 trong fixture projection và correction khả dụng ở 24. Quota amend và bốn ca margin sau phí được đọc đúng phạm vi. Bản vá expiry chạy qua 17 ca trên Q121-only. |
| **Lineage và khôi phục /145** | Mỗi wheel khôi phục 10 packet đã niêm phong, hai packet cho mỗi đợt /141–/145. /141–/142 giữ report lineage, correction, claim và suffix. /143–/144 giữ funding, balance, positions và các clock. Hai ca live futures /145 giữ expiry kinh tế 16, ghi sổ 17, nhận ở 20/21, hai claim 5 và net PnL 6, với zero fill mới từ expiry. Catalog kiểm 6 cutoff client ở /144 và 13 ở /145 trên mỗi wheel. |
| **Hội tụ local /147** | 449 pytest ở direct gồm producer 49, response/feedback 211, OMA resource 101, OMA public 30, OMA market/package 34 và RI/APF/Mode 4 gate 24. Wheel dựng lại từ sdist qua 44 ca smoke ở phần giao và cùng các witness cold. Rust 1.096 qua và 12 ignored. Hai vai trò giữ RI/APF projection, 16 refusal expiry, quota/margin và khôi phục bốn packet /146–/147. Packet seeded OMA cũ qua trên mỗi vai trò với 10 RNG draw, 16 callback suffix, 31 lot và NAV 20.000. |
| **Tương thích checkpoint opt-in** | Legacy seeded OMA có kiểm chứng khôi phục theo hash. Với fixture campaign-slot tạo trên OMA /122, candidate hội tụ từ chối ở kiểm tra danh tính root, còn packet slot mới khôi phục đúng. Nếu phạm vi phát hành bao gồm layout slot thử nghiệm cũ, Q121/OMA phải có migration đã kiểm hoặc quyết định phạm vi có chữ ký. |
| **Kế thừa theo provenance** | Giữ số liệu 783 ca trên producer /147 và 1.356 ca mỗi vai trò trên OMA `4b5be4d` với SHA gốc. Có thể dùng lại fixture, oracle kỳ vọng, roster, packet gốc và receipt đã băm. Kết quả chạy lại trên `7991eb3` được tính theo roster của tuple đó. Chỉ kế thừa verdict executable khi source, dependency closure, artifact, fixture, profile, grant/cutoff và contract còn khớp. Hai wheel byte-identical cho phép dùng chung bằng chứng direct trong phạm vi đã chứng minh, kèm kiểm cài đặt độc lập và smoke chịu tác động trên wheel rebuilt. |

Receipt /145 SHA-256 `fbb802a81f1b3287c30779413632803a4df1d95b13a2e691d18a786bb4e49e93`. Cleanup /145 kiểm lại **192 tệp**, thu hồi **837.640.192 byte**, scratch về 0 và giữ artifact. Receipt cleanup SHA-256 `bb872477bb7e0d42833e9fd49444625557a8a82dd9124321f95e3562df5ca474`. [Báo cáo /145](ri-full-closure-p12-q121-145-native-lifecycle.md) · [Machine receipt /145](ri-full-closure-p12-q121-145-native-lifecycle.json)

Audit hội tụ local nằm dưới worktree RI tại `upgrade/private/ri/RI-12/convergence/q121-147-ri-oma/joint-audit.json`, SHA-256 `44f40995c2d1acd63ff6b4737555b7aad61359975085866ef2a2b968189ee267`. Audit dẫn tới JUnit, raw witness và các log lần đầu được giữ. Cleanup cùng lane tại `attempt-001/cleanup-receipt.json`, SHA-256 `a6d40d1ee36d3e2540395e7f39486049b91acdffc0c6b721156151b1da01b557`, kiểm lại **214 tệp**, thu hồi **840.773.632 byte**, scratch về 0. Custody đến /147 có **545.079 đường dẫn**, 759 pin metadata, **15.988 thiếu và 3 đổi hash**, zero mục được phục hồi. Q121 và custodian sở hữu bản gốc hoặc quyết định xử lý theo đường dẫn.

## Phạm vi bàn giao của 12 track RI

| Track | Bằng chứng có thể bàn giao | Gap hoặc owner của chốt cuối |
| --- | --- | --- |
| RI-01 | Source, wheel và coverage đã khóa. Đối chiếu archived RFC theo scope. | RI-01/12, Q121 và custodian chốt tuple cuối, A01 fee alias/fill, A04 corrective exit/feedback, A06 resolution/funding/sizing. |
| RI-02 | Admission theo quyền và cutoff, các clock và output preflight đã kiểm ở các tuple nêu trên. | Q121/RI kiểm lại late receipts, mixed cadence thực `INT-09` và quyền sử dụng theo output. |
| RI-03 | Regime tape bất biến, causal, một trục Quick, có UNKNOWN và hết hạn trong phạm vi local. | RI-03/data owner chốt observed/carried, provider và archive rộng hơn. `TAG-08` giữ guard disabled. |
| RI-04 | PnL contribution, conditional returns và episode trên kỳ và account đã đăng ký. | Q121/RI-04 chốt signed flows, FX, terminal và vốn hóa lại theo hợp đồng valuation. |
| RI-05 | Native mechanism và sizing/fill 0,25 lot/250 USD ở các public call tách, kèm ca shortfall 91 tại cutoff 24. | Q121/QMS/custodian xác thực hồ sơ native account/observer, fill và actor frontier gốc. |
| RI-06 | Sáu dòng capture/request/trial/fold/result khớp trong development, hai reset fold, IDs uint64 giữ nguyên. | WFO/Mode 5/capture producer xác nhận ID gốc, feasible bank, schema và nhãn đủ quyền. |
| RI-07 | Cặp Mode 4 development C0/C1 khớp vốn, kỳ và chi phí, có 5 origin và 19 labels mỗi nhánh, chênh lệch cuối kỳ 0 USD. | WFO/QMS chốt origination, decision/maturity và policy pair thực, cơ chế thiếu hoặc lỗi. |
| RI-08 | Opt-in Mode 4 `order_commands`, hồ sơ reset/continuous và các ca scheduler, callback và partial-result đã kiểm theo scope. | WFO/Q121 chốt reactive wait-flat với lệnh chờ, nợ, fill và toàn bộ origin, cùng các route Mode 1/4/5 đủ điều kiện. |
| RI-09 | APF projection và reconciliation có cutoff, evidence identity, quota và margin readback có phạm vi. | Q121/account/portfolio và RI/APF chốt signed native cash, membership và valuation. |
| RI-10 | `PLAN_ONLY` production. Cặp slot synthetic OMA có 7 origin mỗi nhánh, cap 2/1 và fill giảm vị thế giữ được. | Portfolio/Q121/OMA cung cấp cặp gốc cùng vốn, kỳ, chi phí và opportunity roster. Giữ `ALC-05` mở. |
| RI-11 | Dossier Quick và các đường directory/CLI/headless, parity output trong scope đã ghi. | RI-11/strategy/reviewer chốt bốn slice xuất báo cáo, sáu nhóm pilot và scientific usability. |
| RI-12 | Bàn giao source, artifact, JUnit, negative và cleanup theo các tuple đã kiểm. | RI-12/Q121/WFO/release owner chốt exact candidate, gate CI, khôi phục/rollback và 29 signoff. |

[Báo cáo development và phạm vi khoa học](ri-full-closure-p12-development-and-custody-144.md) · [Nghiệm thu RI trong guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s13)

## Hợp đồng phải kiểm lại trên SHA ghép cuối

Đóng băng SHA/tree, phiên bản core/native, wheel/sdist/ELF, roster, profile, budget, quyền đọc và cutoff trước khi chạy. Q121 sở hữu producer, clock, ledger và codec. OMA sở hữu opt-in và feedback/profile. RI/APF sở hữu đọc, provenance, cutoff và trạng thái coverage. So sánh test theo ID để dùng lại phần còn tương đương và chạy bổ sung đúng nhánh bị ảnh hưởng.

| Hợp đồng và symbol chịu ảnh hưởng | Phép thử chốt trên bản ghép cuối và owner |
| --- | --- |
| **Receipt đến muộn.** `NativeFinancialStreamSessionV2`, native `financial_actual_clock_page_v2`, `financial_execution_evidence`, `reconcile_execution`, `AccessPolicy.require`. | Chạy `test_expiry_boundary_handoff.py`, `test_expiry_correction_composition.py`, `test_regime_provider_vintages.py` và `test_execution_stages.py`. So đối chứng liên tục và detached, bao gồm economic, available, received, trước và đúng cutoff, đồng hồ bằng nhau, pending delivery, nhiều owner và restated output. RI/APF chỉ nhìn thấy event tại clock khách hàng được phép. Chủ trì Q121 và RI/APF. |
| **Funding/expiry/correction và cold restore.** Q121 custody, product authority, terminal journal, order/fill/cash identifiers và native checkpoint header. | Khôi phục gốc /141–/147 theo family bị ảnh hưởng, gồm funded /143–/144, live /145 và expiry/correction /146–147. So suffix, clock, phí, cash, claims, reserve, vị thế và FX có thẩm quyền. Rerun `test_product_order_expiry.py` với bare/typed/mapping, isolated/pooled cross và kiểm refusal trước dispatch. Dùng Q121-only làm negative cho các opt-in OMA. Chạy legacy seeded và fresh slot, giữ negative đối với root cũ của slot. Chủ trì Q121, OMA hỗ trợ fixture, RI kiểm kết quả đọc. |
| **Signed native cash và population.** `src/quantbt/metrics/reporting/ledger.py`, `financial_replay_adapter`, audit rows có currency quantum, amount sign, FX vintage, scope và reconciliation. | Rerun `test_financial_action_funding.py`, `test_imported_cash_receipts.py`, `test_executed_position_outcomes.py`, `test_attribution.py` và APF literal flow fixtures. Đối chiếu paid/accrued, fees, funding signed, correction, transfer, FX, gross/net, NAV/TWR và owner cash ledger trên cùng profile. Có test số âm/zero/missing và kiểm số hạng được tính đúng một lần. Q121 và account/portfolio owner cung cấp original signed facts và cấp quyền; RI/APF chiếu và đối soát. |
| **Membership, cutoff và lineage.** `EvidenceCatalog`, `Matrix.assemble/verify`, `reconcile_rosters`, native order/fill/action/package joins, capture/request/trial/fold/result. | Rerun `test_financial_order_outcome_projection.py`, `test_physical_action_durable_receipts.py`, `test_async_action_completion.py`, `test_financial_stream_binding.py`, `test_regime_native_evidence.py` và `test_regime_native_panel.py`. Kiểm omitted, extra, duplicated/reordered, sai owner/role, uint64 high bits, revised/delayed rows và failure/partial. So census đăng ký độc lập với toàn roster. Q121 sở hữu ledger membership, WFO sở hữu trial/capture, RI sở hữu readback và refusal. |
| **Archive và quyền trước I/O.** APF directory/CLI, `EvidenceCatalog.require_ref/verify_current`, nguồn digest, pointer và snapshot. | Rerun `test_regime_dossier.py`, `test_regime_mechanism.py`, `test_quick_preflight.py`, `test_carry167_native_reference.py` và archive fixture có profile liên quan. Chạy cold/warm, sai hash/pointer/source, unknown dialect, revoked/grant-cutoff, missing/extra census và full byte caps. Kiểm refusal trước đọc khi chưa đủ điều kiện, compare output parity, giữ signed source inventory và kiểm rollback/đọc lại artifact theo đúng loại. RI/APF và catalog owner phối hợp Q121/custodian. |
| **Native feedback, BAR1M, WFO và mẫu policy.** `require_feedback_delivery`, `NativeFeedbackSessionCore`, scheduler và path reset/continuous. | Rerun business ack/amend, partial custody, OMA feedback/BAR1M và `test_ri_mode4_regime_gate.py`. Chạy exact public coverage theo declared profile và matched workload/budget khi đủ nguồn. Cặp reactive phải có cùng vốn, horizon, chi phí, observer timing và đủ lệnh chờ, nợ, fills, reject, expired, skipped, failed. OMA/Q121 sở hữu hành vi native; WFO sở hữu policy run; RI kiểm cutoff và readback. |

## Trạng thái từng owner signoff

Bảng theo đúng 29 hàng trong register Step 58 và dòng guide đi kèm. Mọi final release signoff hiện đều `OPEN`. [Register có từng quyết định và receipt](ri-full-closure-p12-review-register-145-native-lifecycle.json)

| # / dòng guide | Phạm vi | Disposition local | Owner | Signoff |
| --- | --- | --- | --- | --- |
| 1 / 3247 | Khóa source, package và phạm vi tích hợp | `QUALIFIED_LOCAL` | RI-01/12 and Q121 | `OPEN` |
| 2 / 3248 | Phân loại RFC và đối chứng gốc A01/A04/A06 | `ORIGINAL_REPRODUCERS_OPEN` | RI-01/02, Q121 and archive custodians | `OPEN` |
| 3 / 3249 | Regime tape, observed/carried và tính nhân quả | `SCOPED` | RI-02/03 and market data owners | `OPEN` |
| 4 / 3250 | Năm view kết quả, conservation và dòng tiền/FX | `SCOPED` | RI-04 and Q121 account/valuation | `OPEN` |
| 5 / 3251 | Mechanism, campaign/observer, participation và exposure | `ORIGINAL_PILOTS_OPEN` | RI-05 and strategy/account owners | `OPEN` |
| 6 / 3252 | Common feasible bank, capture và geometry | `SCOPED` | RI-06 and WFO/Mode 5 | `OPEN` |
| 7 / 3253 | Clock, nhãn đủ hạn và cặp policy thực | `SCOPED_LIVE_PAIR_OPEN` | RI-07/08, QMS and WFO | `OPEN` |
| 8 / 3254 | Mode 1/4/5, reactive và trial audit | `SCOPED_LIVE_WFO_OPEN` | RI-08/12, WFO and Q121 | `OPEN` |
| 9 / 3255 | APF và phân bổ dùng native risk/slot | `SCOPED` | RI-09/10, portfolio and Q121 | `OPEN` |
| 10 / 3256 | Parity dossier, chart và transport | `SCOPED_OTHER_SURFACES_OPEN` | RI-11 and presentation owners | `OPEN` |
| 11 / 3257 | Native/reference, performance và rollback trên tuple cuối | `LOCAL_PROOFS_CURRENT_LIVE_GAP` | RI-12, Q121 and WFO | `OPEN` |
| 12 / 3258 | Đủ evidence mandatory và quyền CI/merge/phát hành | `MANDATORY_GATES_OPEN` | RI-12 and release owner | `OPEN` |
| 13 / 3262 | Causal start, exposure-time và net/gross concentration | `SCOPED` | RI-04/05 and original account owners | `OPEN` |
| 14 / 3263 | Hypothesis, competing risks, inventory và failure pilots | `ORIGINAL_PILOTS_OPEN` | RI-05/11 and strategy owners | `OPEN` |
| 15 / 3264 | Adaptive gap, response history và parameter transfer | `SCOPED` | RI-06/07 and WFO | `OPEN` |
| 16 / 3265 | Policy pair, purge và toàn bộ origin | `SCOPED_LIVE_PAIR_OPEN` | RI-07/08 and WFO | `OPEN` |
| 17 / 3266 | APF covariance/tail và cohort chia sẻ tài nguyên | `SCOPED` | RI-09/10 and portfolio owners | `OPEN` |
| 18 / 3267 | Review scientific usability của sáu nhóm pilot | `INDEPENDENT_REVIEW_OPEN` | RI-11, strategy owners and independent reviewer | `OPEN` |
| 19 / 3273 | Owner/per-output source binding, TWR và population | `SCOPED` | RI-01/02/04/12 and Q121 | `OPEN` |
| 20 / 3274 | Quyền/cutoff dẫn xuất, cache, pointer và path scope | `SCOPED` | RI-02/03/09/12 and dossier owners | `OPEN` |
| 21 / 3275 | Terminal, deficit, flow/valuation và recapitalization | `SCOPED` | RI-04 and Q121 account owner | `OPEN` |
| 22 / 3276 | Soft estimators, partition và multi-block cross-fit | `SCOPED` | RI-06/07 and WFO | `OPEN` |
| 23 / 3277 | RI-F, protocol, quyền đọc và signed review | `BLOCKED_ZERO_LOOKS` | RI-11, access and data owners, operator and independent reviewer | `OPEN` |
| 24 / 3278 | Opportunity lifecycle, recognition, settlement và toàn origin | `ORIGINAL_LIFECYCLE_OPEN` | RI-05/11 and Q121 evidence owners | `OPEN` |
| 25 / 3279 | Model sensitivity và paired stress/risk | `SCOPED` | RI-07 and portfolio risk owners | `OPEN` |
| 26 / 3280 | Same-capital, horizon, resources và pinned vintage | `SCOPED` | RI-09/10, portfolio and Q121 | `OPEN` |
| 27 / 3281 | Provider batch/chunk/resume, cache và concurrency | `SCOPED` | RI-02/03/12 and WFO | `OPEN` |
| 28 / 3282 | Quick/Research/Forward/APF dossier và production transports | `SCOPED` | RI-11/12 and strategy owners | `OPEN` |
| 29 / 3283 | 64 gate V1.2, Q121 pilots và final delivery | `ORIGINAL_AND_RELEASE_GATES_OPEN` | RI-12, Q121, WFO and release owner | `OPEN` |

**RI-10.** Production `PLAN_ONLY`. Chốt gate bằng cặp native cùng vốn, horizon và chi phí do portfolio/Q121 xác nhận, có opportunity roster, actual disposition, slot refusal, signal expiry, resource displacement và lệnh giảm rủi ro với đầy đủ clock. Handoff mô hình OMA /122 có dùng đối chứng synthetic đã đăng ký. [Báo cáo scope RI-10](ri-full-closure-p12-development-and-custody-144.md)

**RI-F.** Protocol frozen, **0 lần xem và 0 lần đọc outcome**. Còn thiếu 10 trường gồm ID manifest, SHA nguồn, khoảng UTC, origin roster, cutoff, untouched attestation, current grant, manifest/revision development được phép, reviewer độc lập và reviewer admission. Data/access owner cung cấp các binding; operator và custodian ràng buộc ledger/store và thời hạn quyền; reviewer độc lập ký protocol và kết quả đúng artifact. First look cần quyết định riêng. [Protocol RI-F](ri-confirmation-protocol.json)

**Nghiệm thu tiếp theo và CI.** Phần kỹ thuật hiện đạt trong phạm vi ứng viên local kể trên. Gate native CI ở ứng viên này còn lỗi formatting 284 file, trong đó 265 file trùng byte với một nhánh nguồn có cùng lỗi. Clippy dừng với 133 diagnostics. Public API inventory và portable links cũng đang mở ở lần precheck. Chốt một SHA ghép ổn định với Q121/OMA, sửa hoặc quyết định xử lý các gate, hoàn thành các test reader còn thiếu theo bảng và gắn signoff theo chính xác SHA. CI chung vẫn **0 lượt từ xa**. Q121 và OMA sở hữu phần source và policy; RI/APF chịu trách nhiệm attach reader receipt; release owner xác nhận tiêu chí thăng cấp.
