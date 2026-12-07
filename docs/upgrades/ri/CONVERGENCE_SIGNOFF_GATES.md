# RI V1.2 · Điều kiện nghiệm thu theo 29 signoff

Đối chiếu trên `cf4551f` với runtime `74afa05`. Số dòng trong cột ID dẫn tới guide §13.3. Con trỏ `/delivery_checks/N` trỏ vào Step 58 và giữ nguyên văn yêu cầu, owner và disposition gốc. Bảng mô tả điều kiện, bằng chứng đã có và điều kiện còn thiếu. Cả 29 final signoff đều `OPEN`. [Guide §13.3](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#133-acceptance-and-completion) · [Step 58](ri-full-closure-p12-review-register-145-native-lifecycle.json) · [Sổ owner](../convergence-owner-evidence-join.json)

`A–D` ghi các kiểm tra kỹ thuật và đầu vào owner trước khi gửi CI theo phạm vi chứng nhận. **Bắt buộc** đánh dấu cổng đã được sổ chung xác định cho ứng viên. **Theo phạm vi** giữ điều kiện mở đối với profile, workload, transport hoặc claim được đưa vào chứng nhận. Điều kiện phạm vi chỉ được xử lý theo guide và hồ sơ có chữ ký của owner tương ứng. **Local** chỉ bằng chứng kỹ thuật đã đối chiếu. **Tham chiếu** chỉ nhóm test liên quan, cần giới hạn theo claim. **Chờ đầu vào** giữ nguyên phần authority hoặc workload còn thiếu. Mỗi ô E có hai khả năng là **Chờ run** cho bảy signoff cần gắn kết quả exact hoặc **Không có phụ thuộc E riêng** theo Goal hiện hành. Các job liên quan ở E xác minh phần thực sự đã chạy và có archive. Bằng chứng local đã ghim giữ nguyên phạm vi nếu một job không chạy đúng ca đó. [Bảng bằng chứng local](convergence-current-signoff-attachments.json) · [Cổng E](../../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)

| RI signoff · dòng guide · Step 58 | A–D · điều kiện, trạng thái và bằng chứng | E · điều kiện và bằng chứng chờ | Phát hành · người ký và trạng thái |
| --- | --- | --- | --- |
| 01 · 3247 · `/delivery_checks/0` | **Bắt buộc, local một phần.** A096 và A155/A155B ghim source, artifact và installed readback. Maintainer và review kỹ thuật RI đã chốt V11-01 ở phạm vi readback. RI-01/12 và Q121 còn xác nhận tuple phát hành. | **Chờ run.** Gắn `checkout.txt`, parity source/package và clean core/native ABI của đúng tuple trên hai workflow. | `OPEN` · RI-01/12 và Q121 ký tuple và scope. |
| 02 · 3248 · `/delivery_checks/1` | **Bắt buộc, chờ authority.** Bốn nguồn được ghi riêng theo claim và điều kiện mở lại. Mỗi nguồn cần manifest Original cùng grant, hoặc disposition có chữ ký theo đúng path và được RI-01/02 cùng Q121 chấp nhận theo guide. | Không có phụ thuộc E riêng. | `OPEN` · RI-01/02, Q121 và archive custodians ký hồ sơ Original hoặc disposition được guide cho phép. |
| 03 · 3249 · `/delivery_checks/2` | **Theo phạm vi, tham chiếu.** Ghim observed/carried, UNKNOWN, nguồn, clock khả dụng và cutoff trên provider được chứng nhận. Roster có provider-vintage, execution-stage và Quick. Chưa có authority cho tuple mở rộng. TAG-08 giữ disabled. | Không có phụ thuộc E riêng. | `OPEN` · RI-02/03 và market data owners ký tuple dữ liệu và semantics. |
| 04 · 3250 · `/delivery_checks/3` | **Theo phạm vi, local một phần.** Đối soát năm view, conservation, population, flow và FX. A112 có fixed-flow/comparable population, A101 và roster có fixture cash. A139 kiểm native signed cancellation theo cent và cohort RI bằng fixture riêng. Các profile rộng cần amount/currency/quantum, FX vintage, provenance và grant gốc. | Không có phụ thuộc E riêng. | `OPEN` · RI-04 và Q121 account/valuation ký phạm vi tiền tệ và valuation. |
| 05 · 3251 · `/delivery_checks/4` | **Bắt buộc cho V11-16, local một phần.** A113 giữ một account mô phỏng qua năm cutoff và các biên nhận fixed-fact/risk hỗ trợ. Chờ cùng trace account/campaign/layer/order/fill/margin, actual 250 USD và actor frontier cutoff 24 từ owner. Các alpha family khác theo scope được chứng nhận. | Không có phụ thuộc E riêng. | `OPEN` · RI-05 và strategy/account owners ký provenance và claim mechanism. |
| 06 · 3252 · `/delivery_checks/5` | **Theo phạm vi, tham chiếu.** Ghim typed capture → request → trial/fold → result, uint64, common feasible bank và geometry. Roster native evidence/panel hỗ trợ. Chờ capture/bank/labels thật hợp lệ. | Không có phụ thuộc E riêng. | `OPEN` · RI-06 và WFO/Mode 5 ký common bank và provenance capture. |
| 07 · 3253 · `/delivery_checks/6` | **Theo phạm vi, tham chiếu.** Ghim activation, mature labels, cutoff, budget và matched policy pair. Provider-vintage, execution stages và policy migration hỗ trợ. Chờ cặp actual. | Không có phụ thuộc E riêng. | `OPEN` · RI-07/08, QMS và WFO ký timetable, labels và cặp policy. |
| 08 · 3254 · `/delivery_checks/7` | **Theo phạm vi, local một phần.** Roster Mode 4/migration và hai ca A122B từ chối schedule chưa hỗ trợ. Cần public workload Mode 1/4/5 hoặc reactive đã cấp quyền, trial audit, reset/continuous và continuation theo estimand. | Không có phụ thuộc E riêng. | `OPEN` · RI-08/12, WFO và Q121 ký route, defaults và workload đã kiểm. |
| 09 · 3255 · `/delivery_checks/8` | **Bắt buộc cho phần ALC-05/V11-16, local một phần.** A053/A115 có slot tổng hợp, A113 có grid, A089/A100/A101 có archive/cash. Chờ matched Original arms, native risk, signed cash và census có quyền. Production RI-10 giữ `PLAN_ONLY`. | Không có phụ thuộc E riêng. | `OPEN` · RI-09/10, portfolio và Q121 ký phạm vi native risk, slot và accounting authority. |
| 10 · 3256 · `/delivery_checks/9` | **Theo phạm vi, local một phần.** Roster dossier/Quick và A119 API/CLI cho một fixture APF. Còn chart/numeric parity và directory/frames/notebook/portal transport theo scope. A133 có năm ca chart APF trên mỗi wheel, là phép kiểm renderer bổ trợ. | Không có phụ thuộc E riêng. | `OPEN` · RI-11 và presentation owners ký đúng surfaces đã nghiệm thu. |
| 11 · 3257 · `/delivery_checks/10` | **Bắt buộc, local một phần.** A090/A100/A101 ghim ABI, exact restore/rollback và synthetic cash. Kiểm final artifact compatibility, hồi quy Q121, matched performance theo profile hoặc disposition được guide cho phép. | **Chờ run.** Gắn native/Rust/ABI và clean-install của đúng tuple, cùng những phép restore/performance thực sự xuất hiện trong roster run. Các ca local giữ receipt riêng. | `OPEN` · RI-12, Q121 và WFO ký scope hồi quy, restore và performance. |
| 12 · 3258 · `/delivery_checks/11` | **Bắt buộc, local một phần.** A096/A108/A106 và A117 ghim danh tính, roster và kiểm pin. Cần đủ review, authority/disposition hợp lệ cho bắt buộc, optional guards và quyết định E riêng. | **Chờ run.** Gắn kết quả cả hai workflow/sáu job đúng SHA/tree và review artifact. | `OPEN` · RI-12 và release owner ký hồ sơ mandatory, xin quyền merge/phát hành ở gate riêng. |
| 13 · 3262 · `/delivery_checks/12` | **Theo phạm vi, tham chiếu.** Mechanism/attribution hỗ trợ causal/exposure-time. Còn actual timestamp, net/gross campaign và portfolio netting trên cohort nguồn. | Không có phụ thuộc E riêng. | `OPEN` · RI-04/05 và original account owners ký exposure/population. |
| 14 · 3263 · `/delivery_checks/13` | **Theo phạm vi, chờ đầu vào.** Ghim family recipes, hypotheses hoặc abstentions, actual inventory/campaign, competing risks và failure evidence của pilot theo guide. Chưa gắn chứng cứ exact riêng cho hàng. | Không có phụ thuộc E riêng. | `OPEN` · RI-05/11 và strategy owners ký pilot hoặc disposition đúng guide. |
| 15 · 3264 · `/delivery_checks/14` | **Theo phạm vi, chờ đầu vào.** Ghim eligible common bank, units, response history và causal data roles cho adaptive gap và parameter transfer. Chưa gắn chứng cứ exact riêng cho hàng. | Không có phụ thuộc E riêng. | `OPEN` · RI-06/07 và WFO ký bank, eligibility và giới hạn suy luận. |
| 16 · 3265 · `/delivery_checks/15` | **Theo phạm vi, tham chiếu.** Policy migration/execution-stage hỗ trợ control. Chờ cặp actual cùng clock, purge/maturity, đủ origin và disposition thất bại. | Không có phụ thuộc E riêng. | `OPEN` · RI-07/08 và WFO ký cặp policy và population. |
| 17 · 3266 · `/delivery_checks/16` | **Theo phạm vi, local một phần.** A106 shared-cost/membership và allocation bounds, A112 fixed-flow. Chờ same-capital shared-resource cohort có entitlement, covariance/contribution, risk/tail và causal availability. | Không có phụ thuộc E riêng. | `OPEN` · RI-09/10 và portfolio owners ký cohort và resource authority. |
| 18 · 3267 · `/delivery_checks/17` | **Bắt buộc với hồ sơ scientific usability V1.1.** Chờ sáu phạm vi pilot có source/public route/claim evidence hoặc disposition phù hợp và reviewer độc lập xác thực. | Không có phụ thuộc E riêng. | `OPEN` · RI-11, strategy owners và reviewer độc lập ký phạm vi và kết luận. |
| 19 · 3273 · `/delivery_checks/18` | **Theo phạm vi, local một phần.** A089/A100/A101 gắn producer, fixture cash và membership. A139 kiểm exact native cents và guard bỏ sót thành viên của cohort RI. A141 ghép tám checkpoint với RI /135 theo hash và clock cùng tape, trong phạm vi review receipt lịch sử. Cần xác nhận từng owner/output, TWR/population, producer capability, quyền và refusal trên profile được yêu cầu. | **Chờ run.** Gắn job/roster có thử canonical producer, typed consumer và clean native/core. Actual population giữ hồ sơ authority riêng. | `OPEN` · RI-01/02/04/12 và Q121 ký binding nguồn và limits. |
| 20 · 3274 · `/delivery_checks/19` | **Theo phạm vi, local một phần.** A100, A106, A122B và A080 giữ controls archive. A129 đã có biên nhận `2cfb786`, bốn ca mỗi role kiểm mục đích của grant tại cùng cutoff qua cold/warm trước I/O. A133 đạt hai ngưỡng output 25.915/62.216 byte trên cả hai role. A136 kiểm archive Quick và Research local, gồm generation và cold readback. A137 đạt CLI pointer, watermark và retry với grant tổng hợp. Còn signed inventory, production grant và parsed memory theo scope. | Không có phụ thuộc E riêng. | `OPEN` · RI-02/03/09/12 và dossier owners ký access, custody và transport scope. |
| 21 · 3275 · `/delivery_checks/20` | **Theo phạm vi, tham chiếu.** Outcomes/action/attribution hỗ trợ terminal control. Cần profile gốc và declared flow/valuation để kiểm loss, deficit, simple/log eligibility và recapitalization. | Không có phụ thuộc E riêng. | `OPEN` · RI-04 và Q121 account owner ký terminal/recap contract. |
| 22 · 3276 · `/delivery_checks/21` | **Theo phạm vi, chờ đầu vào.** Ghim oracle partition, common eligible bank và source history của wider cross-fit/uncertainty. Historical controls giữ tuple riêng. Chưa gắn chứng cứ exact riêng cho hàng trên A090. | Không có phụ thuộc E riêng. | `OPEN` · RI-06/07 và WFO ký estimators và phạm vi uncertainty. |
| 23 · 3277 · `/delivery_checks/22` | **Bảo vệ, zero looks/zero outcomes.** Ghim protocol và 10 binding còn thiếu. Nếu scope đã duyệt có claim xác nhận, cần data/access grant, trusted reviewer, store/operator ledger và phê duyệt first look riêng trước khi đọc. Test synthetic chỉ chứng minh contract. | Không có phụ thuộc E riêng. CI không cấp first look. | `OPEN` · RI-11, access/data owners, operator và reviewer độc lập ký binding và kết quả exact theo protocol nếu được mở. |
| 24 · 3278 · `/delivery_checks/23` | **Theo phạm vi, local một phần.** A133 đạt 18 ca opportunity trên mỗi role cho mẫu số, hiệu lực hủy, fill báo muộn và protective unwind. Roster lịch sử giữ provenance riêng. Chờ Original lifecycle, recognition/settlement và toàn origin của actual pilot. | Không có phụ thuộc E riêng. | `OPEN` · RI-05/11 và Q121 evidence owners ký actual lifecycle và trace. |
| 25 · 3279 · `/delivery_checks/24` | **Theo phạm vi, chờ đầu vào.** Ghim cặp actual stress/risk, tách model sensitivity khỏi sampling CI, giới hạn verdict khi thiếu quan sát stress. A123 chỉ hỗ trợ phần producer risk-cache trong scope synthetic. | Không có phụ thuộc E riêng. | `OPEN` · RI-07 và portfolio risk owners ký scenario và giới hạn verdict. |
| 26 · 3280 · `/delivery_checks/25` | **Theo phạm vi, tham chiếu.** Policy migration/outcome projection hỗ trợ control. Chờ producer-backed same-capital, horizon, pinned vintages và resource displacement cho scope đã định. Production RI-10 giữ `PLAN_ONLY` khi phần joint chưa có authority. | Không có phụ thuộc E riêng. | `OPEN` · RI-09/10, portfolio và Q121 ký cặp nguồn và resource scope. |
| 27 · 3281 · `/delivery_checks/26` | **Theo phạm vi, local một phần.** A106 và roster current có provider vintage và lifecycle budget. Cần batch/chunk/resume, cache, age/boundary, concurrency và portability cho từng tuple được hỗ trợ. | **Chờ run.** Gắn job và raw roster provider tests thực sự chạy, checkout và artifact hashes. | `OPEN` · RI-02/03/12 và WFO ký provider tuples và giới hạn concurrency. |
| 28 · 3282 · `/delivery_checks/27` | **Theo phạm vi, local một phần.** A096/A100 có Quick và archive, A119 có APF CLI/API và roster có dossier. Cần đủ Quick/Research/Forward/APF, production transport/pilot theo scope. A133 có biên nhận PNG/artist ở cả hai role trong scope APF. A136 đạt sáu ca Quick/Research local trên mỗi role. A137 đối sánh dossier Research/Forward API và CLI theo từng byte. | **Chờ run.** Gắn exact package/smoke và test dossier/slices có trong roster. Production transport giữ hồ sơ riêng. | `OPEN` · RI-11/12 và strategy owners ký bốn slice và transport/pilot đã đủ bằng chứng. |
| 29 · 3283 · `/delivery_checks/28` | **Bắt buộc, local một phần.** A096, A106 mỗi role 501, A080 source-only 130 và A117. Cần đủ 64 V1.2 dispositions, applicable Q121 pilots/critical pairs và exact producer/reader evidence trước promotion. | **Chờ run.** Gắn tổng hợp sáu job, evidence manifest và review final artifact/rollback trên đúng tuple. | `OPEN` · RI-12, Q121, WFO và release owner ký final delivery. Quyết định protected merge, tag, publish giữ quyền riêng. |

RI-10 production `PLAN_ONLY` là giới hạn profile. `ALC-05` vẫn chờ cặp Original cho claim thuộc phạm vi và không được hạ thành optional. RI-F `PROTECTED_ZERO_LOOKS_NO_OUTCOMES` là trạng thái protocol. Mở first look cần đúng người và đúng quyền. Hai trạng thái này giữ nguyên khi các guard synthetic hoặc CI đạt. [Bàn giao RI](RI_CONVERGENCE_HANDOFF.md) · [Protocol RI-F](ri-confirmation-protocol.json)

## Hồ sơ kỹ thuật sẵn sàng trình owner

Rà đến commit hội tụ `c40ff603ae1d4c79f68ffd7eebdb0d7738ff898f` với runtime A090 `74afa05ca5ad7bd96c17b9cc5771244d7180d842`. A096 đã ghim source và alias, hai core wheel cùng SHA-256 `48bbd015…`, sdist `cb4b5841…`, native wheel `007a54d5…` và ELF `911e3f97…`. A106 giữ 501 ID installed trên mỗi vai trò. A080 giữ 130 ID source-only. A117 giữ pin kiểm dispatch local. Hồ sơ công khai ở commit này vẫn ghi 29 signoff mở. [A096](convergence-v11-01-readback-receipt.json) · [A106/A080/A117](convergence-pre-ci-signoff-evidence-successor.json) · [Sổ owner](../convergence-owner-evidence-join.json)

| Hàng Step 58 | Phần đã chuẩn bị và đầu vào cần owner xác nhận |
| --- | --- |
| 01, 12, 29 · V11-01 | Maintainer áp dụng readback hẹp của A096/A155/A155B trên tuple bên dưới. RI-01/12 và Q121 còn các xác nhận của Step 58. Active migration cần bằng chứng V11-31. |
| 02 · INT-02 | RI-01/02, Q121 execution/preparation, WFO và archive custodian đối chiếu A01 alias/phí trên fill gốc, A04 corrective exit cùng các clock, A06 resolution/funding/sizing khớp direct/prepared. Cần hash Regime Lab và grant cho từng nguồn, hoặc disposition đã ký theo từng path nếu guide cho phép. |
| 09, 17, 26 · ALC-05 | RI-09/10, portfolio và Q121 bàn giao cặp Original cùng vốn, market, horizon, chi phí và census cơ hội. Hai arm chỉ khác policy slot đã đăng ký. Oracle theo từng origin giữ denied, missed, expired, partial, reserve/release, protective reduction và clock receipt. |
| 05, 09 · V11-16 | RI-05, strategy/grid, Q121 account, observer và data custodian cấp cùng một trace Original cho account/campaign/layer/order/fill/position và native IM/MM. Manifest ghim source/config, tape, profile, mark vintage/freshness và clock. Phép thử chốt cần fill gốc 250 USD và actor frontier đầy đủ ở cutoff 24. |
| 04, 09, 17, 19 · Cash, FX và membership | Q121 account/valuation ký audit page với account, revision, currency quantum, signed cash và FX vintage. Account/portfolio custodian ký census độc lập trên cùng account/revision/cutoff. RI/APF đối chiếu ledger, attribution, NAV/TWR và membership. Ledger owner cấp phân bổ shared-sleeve/netting nếu thuộc scope. WFO ký lineage capture/trial/fold khi được dùng. |
| 20, 28 · Archive và transport | RI-02/03/09/12, RI-11 và các owner archive/dossier xác nhận inventory nguồn có chữ ký, source digest, pointer/snapshot, mục đích, quyền đọc, cutoff/availability và transport thuộc scope. A129/A133/A136/A137 sẵn sàng làm biên nhận kỹ thuật kèm hồ sơ. |

Mỗi hồ sơ ghi claim và ID Step 58, người ký cùng vai trò, quyết định theo guide, phạm vi/xuất xứ, đường dẫn cùng SHA-256, quyền và thời hạn đọc, oracle đối chiếu và giới hạn được chấp nhận. A–D nhận các hồ sơ mandatory theo scope và xác nhận quyền trước I/O. Sau CI, đính `run_id`, `attempt`, job, roster và hash artifact đúng tuple vào các hàng 01, 11, 12, 19, 27, 28, 29. Review và ký phát hành theo từng owner tiếp tục qua register Step 58. [Checklist đầu vào](../../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b--hồ-sơ-owner-cần-bàn-giao) · [Owner và phép kiểm](RI_CONVERGENCE_HANDOFF.md#hợp-đồng-phải-kiểm-lại-trên-sha-ghép-cuối)

### Hồ sơ trình ký sau retire V3

Hồ sơ giới hạn claim ở mô phỏng và nghiên cứu bằng fixture đã đăng ký. Checkout rà là `754156f2ede9a4ed4d46634d6151320b49069422`, tree `106f1c39176a08ad1bb510a540621092b9be1410`. Runtime A151 là `06aa0eb23d85fda9578c0e6fdb418e108851fb10`, tree `89d2948481e15eda2f84eb3f663e66e11e8a6198`. Hai core wheel dùng SHA-256 `e9d0ac89a3b92bfbfd2b31252ef4bbf44f3ee46d0a7b5675202e996f9951c117`, sdist phát từ source `fa81a02e9c92c9de82825fa370ffed5132c0df788b41b4f77dfb78053f061af7`, native wheel `007a54d564a8a138201278d1b3c51aeb92634d5fe374c2d264b8e426cba59647` và ELF `911e3f977c806bec8bc223e934325614cb50d6f6a18d0fb4e34725d63c24af9c`. A152 đạt bốn ca RI mỗi wheel. A153 tách ca V3 lịch sử theo ID trên gói gốc. Nghiệm thu A–D và quyết định duyệt E dùng đúng SHA/tree được chọn sau khi hồ sơ được ký. [A151](../q121-16/convergence-a150-a151-v3-retirement.json) · [A152](../convergence-a152-retirement-delta.json) · [A153](../convergence-a153-v3-roster.json)

**V11-01 · Hàng 01, 12, 29.** A096 ghim 31 operation, 40 alias, 29 module với 47 định nghĩa và riêng hai module Quick với năm định nghĩa. Trên cả ba artifact core A151, 30 module giữ nguyên hash và `endpoint.py` đổi hash do thay đổi ingress. AST của `EndpointConfig.canonical_one_way_fee_rate` và `QuantBTEndpoint.walk_forward` giữ nguyên. A155/A155B ghim lại đủ 52 AST và đạt đúng chín ID A096 trên mỗi wheel A151. Mỗi wheel kiểm năm refusal trong tiến trình không nạp native và bốn ca native cho Quick cutoff, append/restore và BAR receipt đến muộn. Hai checkpoint tổng hợp trùng hash. Bảng source/alias ghi cách dùng chung optimizer và score trong phạm vi này. [A096](convergence-v11-01-readback-receipt.json) · [A155/A155B](convergence-a155-v11-01-installed-readback.json) · [Guide V11-01 và V11-31](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#122-v11-supplementary-conformance-register)

Ngày 02-12-2026, theo chỉ thị maintainer ở B4, áp dụng `SCOPE_ADOPTED_READBACK_ONLY` cho A096 và A155/A155B trên checkout quyết định `736da766eca7c7f891bbfaf0725c422c226099a6`, tree `9e995083704048cc101701397d9586274c4d5518` và đúng artifact A151/A090 ở trên. Review kỹ thuật RI xác nhận phạm vi này sau khi kiểm lại hash JUnit, import origin và command receipt của bốn nhóm, roster trùng 9/9 mỗi wheel và checkpoint cùng digest. Quyết định gồm bảng source owner và alias ghim trong A096, tuyến dùng chung optimizer/score và những assertion được kiểm trên gói. Active migration nằm ngoài quyết định và cần V11-31. Phần producer và delivery của Step 58 ở hàng 01, 12, 29 tiếp tục xét theo owner và E. [Quyết định B4](../../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b4--quyết-định-phạm-vi-theo-chỉ-thị-maintainer) · [A155/A155B](convergence-a155-v11-01-installed-readback.json)

A155 giữ kết quả direct 9/9 và lỗi khi scratch vượt 128 MiB ở bước cài rebuilt. Installer đã trả 0 và hash của bản cài rebuilt khớp. A155B dùng lại hai site đã ghim, chạy rebuilt còn thiếu và giữ biên nhận lỗi ban đầu. Cleanup sau khi A156 nhả site xác minh 102 hash, rà 185 tiến trình, thu hồi 142.598.144 byte và 3.643 inode. Bằng chứng này áp dụng cho chín ID trên mỗi vai trò. Roster 501 installed và 130 source-only giữ hồ sơ riêng. [Biên nhận nghiệm thu](convergence-a155-v11-01-installed-readback.json)

**INT-02 · Hàng 02.** RI-01 đã phân loại đủ 10 mục RFC, trong đó bốn mục là `NEEDS_REPRO`. Guide yêu cầu giữ ánh xạ A01–A16 riêng với RFC. Step 58 giữ 12 ca lưu trữ cho 13 phát hiện và ba reproducer gốc đang mở. Theo chỉ thị maintainer, claim tái hiện Original của bốn nguồn dưới đây ở ngoài phạm vi đợt này. Guide RI-01 cho phép ghi `NEEDS_REPRO` khi triệu chứng chưa thể tái hiện. Step 58 #02 cho phép nộp disposition theo đúng nguồn và giữ `ORIGINAL_REPRODUCERS_OPEN` trước khi có chấp thuận hợp lệ. [Mười mục RFC](ri-01-report.json) · [Guide §13.1–13.3](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#131-regressions-từ-regime-lab-không-được-quên) · [Step 58](ri-full-closure-p12-review-register-145-native-lifecycle.json)

| Nguồn và trạng thái trong review kỹ thuật RI | Bằng chứng áp dụng | Đầu vào để đóng theo nguồn |
| --- | --- | --- |
| A01 · `NEEDS_REPRO` · hoãn claim đối soát phí trên fill gốc | Source bind `EndpointConfig.canonical_one_way_fee_rate`. ISS41 kiểm alias trên fill notional 100 ở 5 bps. Q121 đã kiểm riêng 64 khoản phí native ở 4 bps trên 32 account tổng hợp. [A01 /135](ri-full-closure-p01-a01-fee-alias-witness-135.md) | Q121 execution/preparation, WFO và custodian xác thực prepared request, cấu hình canonical/legacy alias, account và fill receipt cùng lượt. Oracle là notional 2.000 × 4 bps = phí 0,8. Giữ phép hồi quy selection bị ảnh hưởng khi áp dụng. |
| A04 · `NEEDS_REPRO` · hoãn claim corrective exit gốc | `collect_action_receipts` liên kết physical action và client receipt trên tuple /58. Bốn ca Q121 /135 kiểm correction và client receipt lân cận. [Source binding A04](ri-next-local-p01-current-interfaces.md) · [A04 /135](ri-full-closure-p01-bindings-135.md) | Q121 physical action, account/venue owner và custodian xác thực corrective command và trace cùng account/venue, order/fill/cancel/report, retention và event, available, client clocks. Oracle đối chiếu actual feedback với lệnh và từng trạng thái của cùng trace. |
| A06 · `NEEDS_REPRO` · hoãn claim direct/prepared trên cùng nguồn gốc | `bind_intrabar_profile_v2` ghim resolution, timestamp semantics và execution contract được trả về. [Source binding A06](ri-next-local-p01-current-interfaces.md) | Q121 preparation, WFO và custodian xác thực cùng tape/config, profile và clock ở direct/prepared. Oracle đối chiếu resolution/fidelity, funding, sizing và lượng thực khớp. |
| Regime Lab · `ORIGINAL_LAB_ARCHIVE_UNAVAILABLE` · hoãn claim kiểm tra Original | Guide L05 và custody RI-02 ghim filename `REGIME_LAB_ACTUAL_SOURCE_AUDIT_VI.md` và SHA-256 `6c7695461be6f3f32c7606349325cf74ff934a9ce1548df32d5e18184fc32373`. HMA/E-D và sáu pilot có hồ sơ riêng. [Guide L05](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#134-source-inventory-and-use) · [Custody RI-02](ri-full-closure-p02-originals.json) | Regime Lab archive custodian cấp locator đã đăng ký, revision, provenance và grant còn hiệu lực. RI-01/02 xác minh đúng digest và phạm vi báo cáo. Bằng chứng cho từng reproducer A01/A04/A06 cần quyền và manifest riêng. |

Metadata ở checkout quyết định và các hồ sơ custody đã đăng ký chưa có locator kèm grant hợp lệ hoặc disposition có chữ ký cho bốn nguồn. Dossier đọc lại metadata công khai, giữ 0 lượt đọc payload Original và 0 lượt xem RI-F. Với mỗi nguồn, custodian có thể nộp manifest và grant hoặc ký quyết định hoãn claim theo path nếu có thẩm quyền xử lý phạm vi đó. Quyết định hoãn cần định danh nguồn và path, digest kỳ vọng hoặc lý do thiếu digest được custodian xác nhận, quyền/vai trò người ký, ngày, lý do, claim và phạm vi hoãn, đối chứng còn áp dụng và điều kiện mở lại. Producer tương ứng xác nhận giới hạn kỹ thuật. RI-01/02 và Q121 đối chiếu quyết định theo §13.3 và Step 58 #02. Custodian vẫn sở hữu quyền nguồn, việc mở payload cần grant còn hiệu lực theo §2.1.2. INT-02 tiếp tục **`PENDING_AUTHORITY`** trước E. [Điều kiện quyền nguồn](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#212-v12--quyền-dùng-derived-evidence-theo-consumer-và-cutoff) · [Đầu vào theo owner](../convergence-owner-evidence-join.json)

**OMA C1.1 và full BAR1M.** Review kỹ thuật RI đồng ý với giới hạn phạm vi mô phỏng ở B4. A125B ghim asset tổng hợp A047 và cutoff của fixture. A128/A130B chứng minh oracle và continuation qua adapter thủ công. C1.1 giữ `SOURCE_BINDING_READY / PUBLIC_PRODUCER_OPEN` và full BAR1M giữ default-off. Mở lại cần public typed parent-close fact, nguồn và capability trong `ExecutionPlan`, permission/cutoff của RI/data và warm/cold trên đúng public route ở cả hai feedback policy. Quyền nguồn nằm ở custodian của từng input. [A125B](../oma/convergence-a125-c11-source-input.json) · [A128](../oma/convergence-a128-c3-manual-native.json) · [A130B](../oma/convergence-a130-c3-stream-continuation.json)

Đối chiếu lại đủ 29 hàng với nguyên văn §13.3 và Step 58. Hàng 01, 11, 12, 29 giữ các điều kiện nghiệm thu ngoài phạm vi V11-01 readback đã duyệt. Hàng 02 chờ authority theo bảng trên. Original V11-16 và ALC-05 ở hàng 05/09 giữ điều kiện đầy đủ cho claim tương ứng. Hàng 18 cần review sáu pilot khi claim khoa học V1.1 nằm trong phạm vi. Hàng 23 giữ zero looks và zero outcomes. Chỉ phần phụ thuộc run của 01, 11, 12, 19, 27, 28, 29 chờ E. Các hàng bắt buộc khác và những claim actual cash/FX, membership và archive vẫn theo owner ở bảng Step 58. Cả 29 signoff phát hành giữ `OPEN`. [Register Step 58](ri-full-closure-p12-review-register-145-native-lifecycle.json) · [Bằng chứng trước CI](convergence-pre-ci-signoff-evidence-successor.json)

Bằng chứng local dùng trong bảng gồm [partition A106](convergence-exact-installed-partition-receipt.json), [RI A096](convergence-v11-01-readback-receipt.json), [RI A113](convergence-v11-16-five-cutoff-current-receipt.json), [slot và risk](../convergence-ri-oma-technical-attachments.json), [signed-cash và membership synthetic](convergence-typed-cash-membership-cross-owner-attachments.json), [archive A122B/A106/A080](convergence-apf-archive-signoff-attachment.json), [A129](convergence-a129-opportunity-purpose.json) và [pin A117](convergence-pre-ci-signoff-evidence-successor.json). A133 đã có [biên nhận renderer và opportunity](../convergence-a133-render-and-opportunity.json). A136 ghi [biên nhận archive Quick/Research](convergence-a136-archive-transport.json). A137 ghi [biên nhận CLI trên hai bản cài](convergence-a137-installed-cli-transport.json). A139 có [biên nhận cents và cohort](convergence-a139-native-cents-and-ri-cohort.json). A141 có [join checkpoint /135](../oma/convergence-a141-hedge-funding-and-restore.json). Các ô E vẫn thiếu `run_id`, `attempt`, job, hash checkout/archive và review trên ứng viên đã duyệt. Các ô phát hành vẫn thiếu quyết định ký có scope và evidence của owner. [Workflow CI](../../../.github/workflows/ci.yml) · [Workflow Native Event API 0.4](../../../.github/workflows/native.yml)

### A178 · Đính biên nhận local vào Step 58

A178 đối chiếu lại cả 29 mục trên `c22c5d5` / tree `81463c4`. Hàng
01, 11 và 29 nhận bằng chứng nhận diện gói từ A171/A172. A171 giữ 130
ca source-only, bốn ca bị ảnh hưởng thực chạy trên A151 mỗi wheel và
497 ca theo route kế thừa A090 mỗi wheel. V11-01 giữ readback hẹp
9/9 trên mỗi wheel A151 theo A155/A155B. Hàng 11 và 29 nhận thêm đúng
profile continuation/rollback A173/A175/A176 và clock A177.
[Bằng chứng và con trỏ từng hàng](../convergence-a178-b6-local-proof-successor.json)

Các quyết định đối với từng claim, 29 signoff và bảy phần chờ CI giữ
theo Step 58. Hàng 02 còn 0/4 hồ sơ thẩm quyền. RI-F giữ zero looks.
[Hồ sơ INT-02](convergence-int02-source-intake.json)

### A179 · Quyết định phạm vi kỹ thuật cho INT-02

Bobby chốt dùng kết quả kiểm thực tế trong phạm vi kỹ thuật trước CI.
A179 đạt đủ A01, A04, A06 trên mỗi vai trò A151. A01 dùng prepared
orders V2 next-close với cả hai cấu hình phí và fill 2.000 × 4 bps.
A04 kiểm cancel, receipt, correction và prefix qua public native
endpoint. A06 kiểm direct/prepared Rust, funding và dấu vân tay cadence.
[Biên nhận A179](../convergence-a179-modeled-technical-pre-ci.json)

Step 58 #02 giữ mười phân loại RFC theo §13.3. Original A01/A04/A06
giữ `NEEDS_REPRO`, Original Regime Lab chưa xác minh và zero lượt
đọc. Hồ sơ custody chuyển thành điều kiện mở lại các claim đó. 29
signoff phát hành giữ `OPEN` và bảy phần phụ thuộc CI giữ theo sổ.
[Quyết định B7](../../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b7--quyết-định-của-bobby-và-gói-trình-gate-e)

### A186C · Kiểm source chịu ảnh hưởng bởi native BAR path

Bảy ca source trên ELF A186C kiểm A04 cancel/correction, late BAR
receipt của route cũ, Quick archive/cash/membership ở static và
stream, cùng APF funding. Hai archive tổng hợp và một packet spot
được giữ theo hash. A01/A06 B7 giữ kết quả trên route gốc. Khi chốt
core wheel và ELF hội tụ, chạy lại các ca chịu ảnh hưởng đã ghi,
bổ sung V6 paid history/restore và đối chiếu packet A183 trước promotion.
29 signoff vẫn theo từng hàng ở trên, với bảy phần đính hosted CI
khi áp dụng. [Biên nhận A186C](../oma/convergence-a186c-modeled-path-source.json)

A189 chạy tám ca chịu ảnh hưởng trên mỗi core wheel với ELF A186C,
gồm V6 cross/restore và các ca A186C. A190 dùng chính packet
A183 tiền nhiệm để kiểm một fill kế thừa và receipt đúng C3+20.
Các ca này bổ sung bằng chứng local cho candidate đang làm và giữ
phạm vi 29 hàng theo sổ. [Biên nhận A189/A190](../oma/convergence-a189-a190-modeled-path-installed.json)

### A197C · Nối bằng chứng installed mới vào Step 58

Runtime `7d98831` và ELF `65c7bc92…` đạt 505 ID trên mỗi
core wheel. Tám ca chịu ảnh hưởng kiểm cancellation/correction,
late receipt, Quick native cash, archive membership, APF funding
và V6 restore. Mỗi role đọc một packet RI A189, giữ bốn fill
kế thừa và không chạy lại prefix. Sổ máy ghép đủ 29 ID/dòng
guide và gắn từng selector thực chạy vào phần local có liên quan.
Bằng chứng A166/A178/A179 giữ provenance của ứng viên gốc.
[Installed A197C](../oma/convergence-a197c-cor12-installed.json) ·
[Join Step 58](convergence-a197c-step58-evidence-join.json)

V11-01 còn bảy selector để rebind đủ trên ứng viên mới, gồm
hai đọc cash native và năm đối chứng không nạp native. Handoff
giữ bốn ca kiểm vintage, late receipt, expiry và correction
cho phần chịu ảnh hưởng của ứng viên cuối. 29 chữ ký phát hành
giữ `OPEN`. Bảy hàng #01/11/12/19/27/28/29 chỉ gắn kết quả
hosted CI sau khi có lượt exact được duyệt. Không phát sinh
Original mới hoặc RI-F look. RI-10 production giữ `PLAN_ONLY`.
[Handoff RI](RI_CONVERGENCE_HANDOFF.md#hợp-đồng-phải-kiểm-lại-trên-sha-ghép-cuối)

### A198 · Exact V11-01 trên ứng viên lifecycle

Trên runtime `cab1ba0` và hai core wheel A198, đủ **9/9**
ID V11-01 trên mỗi role. Bốn ca chạy native, gồm hai ca
bổ sung cutoff 21/24. Năm đối chứng chạy trong tiến trình
core-only có audit guard native import. Sổ ghi exact IDs,
hai loại JUnit, hash core/ELF và cleanup. Kết luận readback
giữ phạm vi A155. Bốn ca representative vintage/late receipt/
expiry/correction vẫn theo exit của bản hội tụ cuối. Các
hàng owner và CI vẫn theo Step 58.
[Biên nhận A198 V11-01](convergence-a198-v11-01-rebind.json)

### B8 · Phần kỹ thuật Step 58 trên 5903c73

Gate E đạt cả sáu job hosted và 268/268 ID archive đúng SHA/tree.
Bảy hàng **#01, #11, #12, #19, #27, #28, #29** đạt `PASS_SCOPED`
cho phần kỹ thuật theo B8. Biên nhận ghi run, attempt, job,
artifact và hash từng log. Artifact Native CPython 3.12
`15763011990` có 60/60 ca installed. A207 chặn ba request thiếu
capability trước session và ca đối chứng giữ hai fill.
[Báo cáo Gate E](../convergence-gate-e-5903c73.md) ·
[Biên nhận Step 58](convergence-gate-e-5903c73-step58.json)

Cả 29 signoff phát hành vẫn `OPEN`. Các phần owner của bảy hàng
giữ theo bảng Step 58. RI-10 production là `PLAN_ONLY`. RI-F giữ
0 lượt xem và 0 outcome được đọc. [Sổ Step 58](ri-full-closure-p12-review-register-145-native-lifecycle.json)

### NEXT-04 · Biên nhận kỹ thuật trên c79f776

Core và Native đạt đủ sáu job trên
`c79f77639fdf23c8d2dc9e0219f25e64b9724ad2`, tree
`644660a09ec48e6de928f4acc19c581ead33832d`. Mỗi job Core
xác minh 268 ID archive. Cả hai role CPython 3.12 chạy
45 ca RI/APF và lặp lại năm refusal trong tiến trình
chưa nạp native. [Unified plan](../../../upgrade/implement.md#next-01-05-candidate-after-allowlist)

| Hàng Step 58 | Bằng chứng kỹ thuật đã ghép |
| --- | --- |
| 01 | Exact current source, API/registry và parity package ở Core/Native. Roster V11-01 đại diện có cutoff, late receipt và năm refusal trong tiến trình chưa nạp native. |
| 11 | Wheel và ELF Native trên ba bản CPython, cùng restore warm/detached và ba typed refusal trên ELF công khai tiền nhiệm. |
| 12 | Ba job Core và ba job Native cùng SHA/tree, current roster và 268 biên nhận archive với hash custody. |
| 19 | Actual native package #69/#70 và delayed BAR receipt vào APF. Quick kiểm cash, FX, membership và cutoff trên fixture của cùng account. |
| 27 | Tám phép kiểm provider vintage, budgets, chunk/resume và cold checkpoint. Profile production tiếp tục theo provider tuple và owner của Step 58. |
| 28 | APF #72 và các ca Quick/Research/Forward qua SDK, archive và CLI. Các gói trên PR đạt trên cả sáu job QMS. |
| 29 | Bảng 216 requirement và 64 disposition V1.2, cùng biên nhận source, rollback và candidate artifacts của phạm vi đã chạy. RC validate-only đạt cùng pin, gồm hai receipt QMS cài từ wheel và sdist. |

Manifest Core/Native/Nightly SHA-256
`8486ced20312b4c062b9537585e98520d23c929b94ea2d09f36ab90e81f08933`.
Bảy hàng trên ghi phần kỹ thuật theo fixture và profile
đã khai. Cả 29 signoff phát hành giữ `OPEN`. Các claim
Original, signed cash/FX, membership và archive thực
giữ điều kiện theo từng owner. RI-10 production là
`PLAN_ONLY` và RI-F giữ zero looks. [Core](https://github.com/BobbyAxerol/quantbt/actions/runs/47403592186) · [Native](https://github.com/BobbyAxerol/quantbt/actions/runs/47403597257) · [QMS PR](https://github.com/BobbyAxerol/quantbt/actions/runs/47403599976)

Biên nhận hợp nhất sau khi RC đạt có SHA-256
`96d820b5a5a0c2a65f4eec06461686f81f829693efb16d82d480e48f337ff0a1`.
[Exit NEXT-01–05](../../../upgrade/implement.md#next-01-05-qualification-exit)

### NEXT-07 · Exact candidate and claim scope

The successor intake matches all 29 Step 58 rows to the existing guide
lines and owners. The hosted technical attachments for #01, #11, #12,
#19, #27, #28 and #29 remain available on their pinned candidate.
The current candidate needs those attachments on its own hosted run when
the row applies. Scoped local rows cover receipt cutoff, native cash,
archive membership, funding vintage, and detached expiry/correction through
the RI/APF readers. The V11-01 readback scope adopted in B4 remains the
reference for the four native cases and five no-native preflight refusals.
[Exact V11-01 IDs](convergence-a198-v11-01-rebind.json) ·
[Unified plan](../../../upgrade/implement.md#next-07-debt-closure)

Original A01/A04/A06 and Regime Lab keep the B7 modeled disposition with
separate Original authority. The signed cash/FX, membership and archive
claims retain the requirements of their own source. RI-10 production remains
`PLAN_ONLY` pending the same-capital native pair and qualification by its
portfolio owner. RI-F retains zero reads of protected outcomes and zero
looks. Each release decision continues on its exact owner, profile and
candidate. [Intake](convergence-int02-source-intake.json) ·
[RI-F protocol](ri-confirmation-protocol.json)

On the integrated runtime `d84ee04`, both installed core roles passed
120 RI/APF selectors. Rebound V11-01 included all four exact native cases
and five separate refusal cases that ran without importing native. Both
restores read the older QMS revision chain and kept zero training rows
after insufficient custody. Both read the older confirmation checkpoint
as `EFFICIENT` when it carried complete support. Typed refusal and raw
replay covered its predecessor with incomplete support. The seven current
hosted attachments and 29 release decisions follow the existing register.
[Exact local candidate](../../../upgrade/implement.md#next-07-debt-runtime)

### NEXT-07 · Biên nhận pre-CI theo hàng Step 58

Đối chiếu 29 hàng theo line của guide, owner và node đã chạy trên
hai role 005 cùng ELF 007. Bổ sung direct 007 cho #10, #20 và #28
theo đúng phạm vi thực chạy. Ví dụ Quick tổng hợp tạo cùng dossier
từ SDK và CLI, export khớp từng byte. Reader APF V1 giữ archive và
manifest ID, cutoff và số tiền cũ. Report mới thêm 12 field về clock
availability. Report đã lưu có identity riêng. [Chi tiết migration](../q121-16/CONVERGENCE_B6_APPLICABILITY.md#next-07--đối-chiếu-trước-ci-trên-runtime-007) ·
Roster, nguồn và obligation mỗi hàng được lưu ở
`.maturin/next-07/pre-ci-work/evidence/pre-ci-profile-readback.json`,
SHA-256 `072e0118bf2f43a2e5928324f67b30069787234b5423fd84be846220335be320`.

| Hàng chờ đính kỹ thuật | Phần kiểm trên ứng viên hosted |
| --- | --- |
| 01 | Checkout SHA/tree, parity source/package và clean native/core ABI. Đính V11-01 theo roster thực tế. |
| 11 | Native trên ba phiên bản CPython, ELF/wheel đã ghim, restore và refusal đã chạy trên predecessor. |
| 12 | Core và Native đủ matrix trên cùng pin, gồm kiểm 268 ID archive mỗi job Core. |
| 19 | Canonical native package và delayed BAR receipt vào APF/Quick. Ghim native cash, FX, membership và cutoff đúng fixture. |
| 27 | Provider-vintage, budget, chunk/resume, cache và cold checkpoint theo job/selector lưu trong hosted. |
| 28 | Quick/Research/Forward/APF qua route và transport có trong roster, cùng exact installed wheel/sdist. |
| 29 | Đối chiếu 216 requirements và 64 dispositions, artifact/rollback và RC cho scope được phê duyệt. |

Bảy biên nhận hosted lịch sử vẫn gắn SHA/tree `c79f776`. Các hàng
còn lại dùng đúng receipt kỹ thuật và điều kiện owner tương ứng.
Tất cả 29 signoff phát hành giữ `OPEN`. RI-10 production giữ
`PLAN_ONLY`, RI-F giữ zero protected looks và zero outcomes.
[Quyền Original và Step 58](#next-07--exact-candidate-and-claim-scope)

### NEXT-07 · Nghiệm thu lại RI trên release wheel

Checkout `e9a87f2`, tree `60319306047bbeb5ae04241e0fb37b17eb866c23`,
dùng runtime release `c579f71`. Hai core wheel cùng SHA-256 `118b0fcc9…`,
native wheel `5a27eaa4…`, ELF `6b09a681…`. Mỗi vai trò đạt 28 ca
RI, provider, archive và native slot. Trong đó có bốn ID native V11-01.
Năm ca V11-01 còn lại chạy trong tiến trình riêng và chứng minh không
nạp native. Bản thử local của chính CI runner đạt 21 ca `ri-readback`
và năm ca `ri-preflight` trên mỗi vai trò. Hai lượt có JUnit, node ID
và import origin riêng. Receipt và ánh xạ 29 hàng nằm ở
`.maturin/next-07/ri-rebind-e9a87f2/step58-technical-rebind.json`,
SHA-256 `25a294963758a78b2ecdb8ffd746b89e9b5929b13fdb48c0b10cd07588428cbd`.
[Register Step 58](ri-full-closure-p12-review-register-145-native-lifecycle.json) ·
[Native CPython 3.12](../../../.github/workflows/native.yml#L164)

| Step 58 | Bằng chứng cục bộ và phần cần gắn sau khi hosted chạy đúng SHA/tree |
| --- | --- |
| 01 | Gắn Core source/package parity, Native ABI và roster V11-01 của hai role. Scope adoption hiện có là readback. Active migration vẫn theo V11-31. |
| 11 | Gắn wheel/ELF native của ba bản CPython, exact installed roles 3.12 và các ca restore thực chạy. Giữ rollback và performance theo profile của receipt tương ứng. |
| 12 | Gắn sáu job Core/Native và xác minh 268 ID archive mỗi job Core. Review duyệt chạy và quyết định release theo cổng riêng. |
| 19 | Gắn Quick cash, canonical package và BAR đến muộn từ `ri-readback`. Các ca synthetic kiểm native postings và cutoff. Actual cash/FX và census membership vẫn cần chứng từ owner. |
| 27 | Gắn đúng job/selector cho provider vintage, budget, chunk và cold checkpoint. Tuple production và concurrency theo phạm vi đã rà. |
| 28 | Gắn Quick/Research/Forward/API và APF CLI từ JUnit đã tuyển. Production transport và pilot giữ claim riêng. Bằng chứng installed QMS nếu áp dụng lấy từ workflow QMS riêng. |
| 29 | Gắn tổng hợp Core/Native, exact artifact, rollback, 216 yêu cầu và 64 disposition. Registry ghim và biên nhận kỹ thuật cần quyết định owner trước release. |

**RI-10 · #09, #17, #26.** Chạy lại đúng cặp tổng hợp
`RI12-DEV-SLOT-122` thông qua native owner trên cả hai role.
Bốn tệp đầu ra mỗi role khớp từng byte với lần OMA /122. Cùng vốn
2.000, fee 0, horizon 25 và bảy origin. Chỉ cap đổi 2 → 1.
Origin 20 hết hạn tại 21, báo tại 24 khi cap 2, và bị từ chối
tại 2, báo tại 5 khi cap 1. Hai nhánh giữ fill giảm vị thế 10 lot
nhận tại 14, kết thúc cash/NAV 2.000, vị thế 0. [Bằng chứng đã đăng ký](../oma/oma-12-ri-slot-and-q121-145-readback.json)

Tám book Original đã có quyền đọc theo phạm vi lưu trữ, cùng
opening 2.000 counts. Các book khác roster, horizon hoặc profile
nên chưa có cặp production đủ điều kiện. `RI8-SLOT-PAIR` cần
portfolio producer và Q121 account owner cung cấp hai arm dưới
cùng source, opening account, horizon, fee, risk và protection,
cùng opportunity census, revision chính sách, quyền và budget.
Đối chứng theo origin giữ denied/missed/expired/partial, release,
displacement và protective fill tại clock thực. RI-10 production
giữ `PLAN_ONLY`; ALC-05 vẫn mở. [Tám book đã kiểm](ri-full-closure-p07-resources.md) ·
[Đề xuất cặp và quyền cần xác nhận](ri-full-closure-p08-admission.md)

**Authority.** INT-02 còn 0/4 manifest có grant hoặc disposition
theo nguồn đã được chấp nhận. RI-F giữ 10 trường chưa được cấp,
0 outcome đã đọc và 0 look đã ghi. Tiếp tục cổng first-look riêng
sau khi xác nhận manifest, quyền, cutoff và reviewer theo protocol.
Cả 29 quyết định phát hành giữ `OPEN`. [Intake](convergence-int02-source-intake.json) ·
[Protocol](ri-confirmation-protocol.json) · [Step 58](ri-full-closure-p12-review-register-145-native-lifecycle.json)

**Cleanup.** Một worker offline, dùng lại wheel đã ghim. Dọn đúng
scratch sau khi kiểm file đang mở. Đo trên ổ đĩa ghi nhận thêm
55.095.296 byte trống và 3.112 inode. Giữ log của lượt refusal đầu
cùng kết quả lần chạy lại ghi JUnit riêng. Cleanup nằm trong
`step58-technical-rebind.json` đã ghim ở trên.

### NEXT-07 · Nghiệm thu RI trên ứng viên 74713d6

Checkout `74713d6a4c0e315a2a2faef1261f441ab4211c84`, tree
`5a9ae2478407924c4655f5ea1962eca2a3482308`. Lượt installed
CPython 3.12 đạt 829 ID trên mỗi core role. Trong đó có 21
`ri-readback` và 5 `ri-preflight` mỗi role. Guard preflight
xác nhận zero import native. Readback kiểm late receipt, committed
cash, provider vintage, cold checkpoint, membership và archive
qua API/CLI trong fixture đã ghim. Cả hai vai trò dùng ELF
`f92fc00561d9d181fa8a3647a4b23ae072524aae920fb67e57a55f8fb5c84a47`.
Receipt `qualification.json` có SHA-256
`87d7d3cab090e4165bdd70f82acbd9eac76f589f9b78d5c1e59525622657b328`.
[Artifact và cleanup](../../../upgrade/implement.md#next-07-debt-goal-local-exit).

Bảy mục #01, #11, #12, #19, #27, #28 và #29 có binding local và
tiếp tục chờ hosted joins khi áp dụng. Cả 29 release signoff vẫn
`OPEN`. Cặp production cùng vốn, quyền Original, signed cash/FX,
membership và archive thực giữ theo từng claim. RI-F có zero look.

### Kiểm lại khả năng ghép Original cho RI-10

Đối chiếu metadata đã cấp của tám sổ Original cho 28 cách ghép.
Bốn cặp cùng horizon gồm một cặp ở 24 và ba cặp ở 31. Hai cặp
static/stream giữ cùng kết quả kinh tế. Hai cặp còn lại thay đổi
quyền mua bằng vốn vay. Các sổ có tám source hash riêng. Cặp dùng
cho #09, #17 và #26 cần incumbent và challenger trên cùng
opportunity census, profile, vốn, chi phí và clocks, với slot policy
là biến can thiệp. `RI8-SLOT-PAIR` hiện là đề xuất chờ producer và
custodian cấp phạm vi chạy. Quyền readback của sổ đã niêm phong vẫn
áp dụng cho lifecycle và audit đã đăng ký.
[Biên nhận tám sổ](ri-goal-p08-native-slot-readback.md) ·
[Đăng ký cặp và quyền](ri-full-closure-p08-admission.md).

### NEXT-07 · Readback sau khi sửa clock fixing BAR1M

Trên runtime `cabb6ae`, mỗi core role đạt 21 ca RI readback và
5 preflight. Lượt preflight giữ zero native import. Kiểm thêm APF
đọc fill ở đúng receipt và funding episode qua cutoff và restore.
ELF `3719d91d…` giữ cash booking tại seal và delivery sau source
fixing đến muộn. Các kết quả này bổ sung bằng chứng local cho
ứng viên. Bảy hàng hosted và 29 signoff giữ cổng tương ứng,
cùng quyền Original và RI-F.
[Roster và SHA/tree](../../../upgrade/implement.md#next-07-bar1m-fixing-receipt).
