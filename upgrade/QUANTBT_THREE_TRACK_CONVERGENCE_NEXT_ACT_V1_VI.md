# Gói duyệt lượt nghiệm thu kế tiếp của Q121, RI và OMA

**Đã duyệt ngân sách và lượt local.** Các đầu vào có thẩm
quyền của owner tiếp tục theo mục B–C. Gói tiếp tục
Goal hội tụ hiện hành. Checkpoint đối chiếu là 820e3c6, tree
d5ab758f. Hai vai trò cài dùng runtime A090
74afa05ca5ad7bd96c17b9cc5771244d7180d842, tree aad608a và cùng
ELF đã ghim. Kiểm HEAD và đầu vào thực tế trước mỗi lượt.
Pin xin duyệt CI được xuất sau khi đạt B–D của Goal.
[Goal A–E](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md) ·
[Biên nhận artifact và review](../docs/upgrades/convergence-independent-local-review.json)

## A · Một lần duyệt cho lượt local

**Trần được duyệt là 640 MiB.** Kho giữ 512 MiB khi đề xuất. Dùng tối đa
16 MiB tăng thêm cho lượt local, còn tối đa 112 MiB cho
archive và log CI khi E được duyệt riêng. Sáu bộ artifact
cùng cỡ A090 ước tính 76.988.520 byte trước log. Kiểm kích
thước thực trước khi tải.
[Kế hoạch giữ archive CI](../docs/upgrades/CONVERGENCE_ACCEPTANCE.md#lưu-và-xác-minh-sáu-archive-của-cổng-ci)

Lượt local dùng hai bản cài A090, một worker, một numeric
thread, tối đa 15 phút, RSS 2 GiB và scratch 256 MiB.
Giữ dự phòng 5 GiB và 10.000 inode. Ghim roster, SHA nguồn
và runner, origin, ELF cùng expected literals trước chạy.
Giữ log, raw outputs và FAIL. Chỉ dọn scratch mới ghi
trong admission sau rà PID/cwd/FD/maps. Ghi bytes/inodes
và kiểm lại hash. Cả hai vai trò phải khớp exact ID, số
dư, fill và clock theo oracle của từng ca.
[Runbook cleanup](../docs/BUILD_TEST_CLEANUP.md#before-a-run)

| Thứ tự | Lượt và điều kiện đạt |
| --- | --- |
| **1 · LEG-05 và LEG-09** | A112 installed probe chạy đúng node **test_triangle_partial_resource_is_leftover_not_swept_cash**. Giữ 495.000 count A, 2.880.600 count C, lifecycle và sweep đều false. LEG-09 dùng lại probe A002 trên A090. Đối chứng funded có hai fill. Ca thiếu vốn giữ một reject **INSUFFICIENT_NATIVE_CURRENCY** và một fill của partition còn lại, số dư 79.800 quote/200 base count, NAV 998. Kiểm compound hai partition nếu roster gốc yêu cầu thêm. |
| **2 · Hành vi public và report** | Ghim worker gốc cho **ENVIRONMENTS**, **OVERLAP**, API-14 và A121-17. Kiểm bốn segment và guard không stitch, 32 quan sát chung/bốn block/một lineage, null Sharpe và tương quan với 64 mẫu, cùng revision **EXPLORATORY_POST_OUTCOME_REVISION** giữ materiality. Giữ fixture và oracle khi gắn đường cài A090. |
| **3 · Native compound** | Khóa lại ca HDA-03/05/06 và LEG-06 đã đăng ký trong claim-next-leg và risk-leg-composition. Kiểm locked/spendable qua payout, inverse trước/sau settlement, one-sided kink giữ policy, và fee/minimum/next-leg zero-rounded. ATM-10 dùng C02/C04/C07 đúng request gốc, matched/accepted 8/8, 5/10, 3/10 và phí/NAV từng arm. C02 kiểm thêm release của owner mô phỏng đang chạy. Giữ oracle cold và lỗi hot trước đó. |

Ghim scope và budget từng lane trước lúc thực thi. Khi
cần adapter, giữ fixture gốc và kiểm từng literal trước
khi công nhận kết quả. Sửa và chạy lại trong phạm vi được
duyệt. Phần thiếu đầu vào giữ exit cụ thể. A121-21 cần
phân bổ thật của ledger owner. R05, RI-F, dữ liệu, OMA
producer, Nautilus, CI và release giữ gate tương ứng.

Worker đã lưu gồm behavior-witness-01 cho ENVIRONMENTS
và OVERLAP, A030 cho API-14, apf-endpoint-weights-01 cho
A121-17, claim-next-leg-01 và risk-leg-composition-01 cho
compound, A011 cho ATM-10. A121-17 đã giữ 2.478.080 byte
mỗi vai trò ở lượt cũ. LEG-09 giữ khoảng 16 KiB mỗi vai
trò. Đây là số liệu dự báo, ghi số thực ở từng lane.
[Bảng 19 follow-up](../docs/upgrades/q121-16/convergence-19-behavioral-followups-status.json) ·
[ATM-10 và clock nguồn](../docs/upgrades/q121-16/convergence-parent-and-source-clock-attachments.json)

A118 đã đạt lượt 1 trên cả hai vai trò. Giữ hai scope đã
chạy và các exit rộng còn mở trong sổ nghiệm thu.
[Biên nhận A118](../docs/upgrades/q121-16/convergence-a118-leg05-leg09-installed.json)

A119 đã đạt lượt 2 trên cả hai vai trò. Lưu kết quả APF API/CLI,
oracle báo cáo và năm đối chứng lỗi. Giữ bằng chứng riêng cho
ngưỡng materiality khai báo và signed native cash.
[Biên nhận A119](../docs/upgrades/q121-16/convergence-a119-public-followups.json)

A120 đã đạt HDA-03/05/06 và LEG-06 của lượt 3. Hai vai trò
cùng đạt 18 ca, gồm hai đối chứng thiếu spendable có chủ
đích. Cold readback giữ số gọi native mới bằng zero.
[Biên nhận A120](../docs/upgrades/q121-16/convergence-a120-native-compound.json)

A121B đã đạt ATM-10 C02/C04/C07 trên cả hai vai trò, gồm
snapshot C02 sau khi bỏ tham chiếu owner. Giữ lượt lỗi
kiểm origin A121 trước mở account cùng receipt cleanup.
[Biên nhận A121/A121B](../docs/upgrades/oma/convergence-a121-atm10-installed.json)

A122B, A123 và A124 bổ sung guard archive/lịch WFO,
cache/risk/callback và graph LEG-07 trên cả hai vai trò.
Giữ lỗi đối chứng source-only A122 và fix origin ở A122B.
Lượt local A118–A124 ghi 60 mục kiểm mỗi wheel. Kết quả
hiện hành có cả archive, cleanup và phần owner còn mở.
[Tổng hợp trước CI](../docs/upgrades/CONVERGENCE_ACCEPTANCE.md#trạng-thái-nghiệm-thu-trước-ci)

## B · Hồ sơ owner cần bàn giao

| Hàng | Đầu vào và phép kiểm chốt |
| --- | --- |
| **Q121 R05** | Performance owner và custodian cấp receipt từng lần gọi B0/ENTRY, gồm native starts, scoring, FFI/evaluation, fill và work lỗi/dở, ghim source/build/ELF và lịch gốc. Nếu thiếu receipt gốc, đề xuất đăng ký comparator có WorkCapture và envelope riêng. Legacy R05 giữ **INCONCLUSIVE**. |
| **RI ALC-05** | Portfolio/Q121 cấp một cặp Original cùng vốn, market, kỳ, chi phí và roster cơ hội. Hai arm chỉ khác policy slot đăng ký. Đối chiếu denied/missed/expired/partial, reserve/release, giảm rủi ro và receipt qua cutoff. |
| **RI INT-02** | Custodian/Q121 cấp ba lát Original có digest và grant. A01 kiểm alias và phí 2.000 × 4 bps = 0,8 trên fill gốc. A04 nối corrective exit với order/fill/cancel/report và clock. A06 ghim cùng dữ liệu, resolution, funding và sizing qua direct/prepared. Đính digest Regime Lab và disposition theo path được phép. |
| **RI V11-01** | RI-01/12 và Q121 ký scope áp dụng của A096 trên đúng pin. Giữ single optimizer/score, alias và source owner. Active migration dùng cổng V11-31 khi thuộc claim. |
| **RI V11-16 và OMA Original** | Alpha/data, grid, account và observer owner cấp một trace Original nối account/instrument, campaign/layer, order/fill/position và native IM/MM. Kèm source/config, tape, profile, vintage/freshness của mark, clock và grant. Dùng chung D0/DG-E0/DG-R0 khi đủ provenance. Giữ 250 USD và actor frontier cutoff-24 theo RI-05. |
| **RI/APF signed cash và OMA nhóm 10** | Producer cấp audit page có chữ ký, account/currency/quantum và amount có dấu. Custodian cấp census, cutoff/availability/receipt, FX vintage và grant. Shared-sleeve hay netting cần phân bổ từ ledger cùng đối chứng sai owner, duplicate, late và revision. |
| **OMA venue, WFO và các scope khác** | Owner ghim profile/account/service, rule revision và oracle đã cấp quyền. WFO đại diện cần workload, mode, schedule, retention, seeds, metrics và envelope. Giữ exit của 10 nhóm theo sổ owner. |

[Điều kiện mở R05](../docs/upgrades/q121-16/convergence-r05-comparator-admission.json) ·
[Handoff RI](../docs/upgrades/ri/RI_CONVERGENCE_HANDOFF.md) ·
[Sổ owner của cả ba nhánh](../docs/upgrades/convergence-owner-evidence-join.json) ·
[Đối chứng R05 có actual work](../docs/upgrades/q121-16/CONVERGENCE_R05_PROSPECTIVE_COMPARATOR.md)

### B1 · Phạm vi đề xuất trước CI sau retire V3

**Trạng thái `LOCAL_DELTA_PASS / PRE_CI_OPEN`.** Dùng A151 gồm
core `06aa0eb` / tree `89d2948` và A090 ELF. Các commit sau
chỉ đổi fixture và hồ sơ. A152 thử 37 ID giống nhau mỗi
wheel, gồm P0/52a, RI V5/native target synthetic và OMA valuation/
feedback/checkpoint. A151 giữ riêng 4 refusal V3 và 10 ca V4.
A149B còn đúng pin của cold reader gốc. Sổ nguồn và signoff giữ
nguyên trạng thái. [A151](../docs/upgrades/q121-16/convergence-a150-a151-v3-retirement.json) ·
[A152](../docs/upgrades/convergence-a152-retirement-delta.json)

| Owner | Việc cần chốt trong cùng một gói |
| --- | --- |
| Maintainer và Q121 performance | Đề xuất claim mô phỏng/hồi quy trong phạm vi đủ bằng chứng, để R05 `INCONCLUSIVE` và bỏ claim tốc độ khỏi đợt này nếu guide cho phép. Ghi quyết định có chữ ký, lý do, ảnh hưởng, hai đối chứng lịch sử và đúng tuple. Nếu claim hiệu năng bắt buộc, làm một lượt đủ điều kiện mỗi arm trước timing. |
| Q121 execution, APF và đại diện test | Gắn A151/A152 và receipt khớp dependency vào ACC-09/12 và 16.8, giữ conformance, observed integration và calibration đúng phạm vi. R04 gốc và R07 toàn workload giữ giới hạn theo sổ. Chốt các hàng bắt buộc còn thiếu bằng witness hoặc disposition đúng guide. |
| RI-01/12, Q121, RI-01/02 và custodian | Trình scope adoption V11-01 trên exact tuple. RI #02 cần A01/A04/A06 và Regime Lab kèm quyền đọc hoặc quyết định theo từng path có chữ ký đúng guide. V11-16/ALC-05, signed cash/FX/membership và archive nguồn giữ exit từng claim. Giữ 29 signoff mở, trong đó #01/11/12/19/27/28/29 cần receipt E khi áp dụng. |
| OMA, Endpoint/Q121 và RI/data | Đề xuất chỉ giữ fixed facts và feedback đã có bằng chứng cùng risk/profile mô phỏng đã ghim. C1.1 chưa có producer public nên để ngoài claim đợt này. Full BAR1M, actual venue, Original, Nautilus và WFO đại diện giữ điều kiện tương ứng trong sổ 23 ID/10 nhóm. Xác nhận capability, blocker và điều kiện nhận lại từng nhóm theo guide §19.4–19.5. |
| Q121/CI owner | A153 đã ghim danh sách theo từng ID và nối hai workflow với lane hiện hành. Kiểm danh sách test thực chạy trên ứng viên trước dispatch. Biên nhận lịch sử giữ theo từng tuple. [Roster](../tests/v3_history_roster.json) · [A153](../docs/upgrades/convergence-a153-v3-roster.json) |

**Gói duyệt E chỉ lập khi các điều kiện A–D bắt buộc đã đạt hoặc
có quyết định có chữ ký được guide chấp nhận.** Ghim checkout
SHA/tree và runtime artifact, danh sách test thực chạy, scope review
và rollback. CI và Native Event API 0.4 Gate cùng chạy trên CPython
3.11–3.13. Review riêng trước release.
[Q121 16.8](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16) ·
[RI Step 58](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md) ·
[OMA §19.4](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#194-release-candidate-checklist) ·
[Gate E](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)

### B2 · Gói xác nhận phạm vi và hồ sơ mandatory

**Cập nhật sau A153.** Maintainer đã duyệt chuẩn bị hồ sơ và phân luồng V3.
Trạng thái áp dụng hiện hành ở B4. Gói dùng A151
core `06aa0eb23d85fda9578c0e6fdb418e108851fb10`, tree
`89d2948481e15eda2f84eb3f663e66e11e8a6198` và A090 ELF theo biên nhận.
Trước E, ghép pin source chạy test gồm A153 với pin runtime và ghi rõ
claim cùng roster áp dụng. [A151](../docs/upgrades/q121-16/convergence-a150-a151-v3-retirement.json) ·
[A153](../docs/upgrades/convergence-a153-v3-roster.json)

| Hàng và người ký | Đề nghị ghi vào quyết định | Tài liệu, exit và trạng thái |
| --- | --- | --- |
| **Q121 R05 · maintainer và performance owner** | Giữ B0/ENTRY `INCONCLUSIVE`. Loại claim tốc độ và same-work khỏi ứng viên lần này nếu điều khoản áp dụng cho phép. Hai arm lịch sử thiếu bộ đếm thực thi. | Ghim hai arm B0/ENTRY, R05 và lý do giới hạn trong quyết định. Khi cần claim, mở lại receipt gốc hoặc comparator có WorkCapture và eligibility envelope trước timing. ACC-09/12 cùng 16.7–16.8 vẫn theo sổ. `SCOPE_ADOPTED_R05_INCONCLUSIVE` theo B4. [R05 và điều kiện mở lại](../docs/upgrades/q121-16/CONVERGENCE_R05_PROSPECTIVE_COMPARATOR.md) |
| **OMA C1.1 · Endpoint/Q121, OMA và RI/data** | Xác nhận `PUBLIC_PRODUCER_OPEN` và để C1.1 cùng full BAR1M ngoài phạm vi chứng nhận đề xuất. Giữ từng claim fixed facts, feedback, checkpoint và risk/profile mô phỏng đã có bằng chứng trong chính profile được ghi. | A125B là source binding. A128 và A130B dùng producer thủ công. Muốn nhận lại C1.1 cần parent close public projection, typed plan và warm/cold trên route đó. 23 ID/10 nhóm tiếp tục theo guide, gồm Original, signed cash, Nautilus, venue và WFO đại diện. `SCOPE_ADOPTED_MODELED_ONLY` theo B4. [Guide OMA §19.4–19.5](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#194-release-candidate-checklist) |
| **RI V11-01 · RI-01/12 và Q121** | Xác nhận áp dụng A096 trong scope readback hẹp, giữ alias, source owner và single optimizer/score. | Đính tuple gốc A096 và kiểm delta A152/A153. Ghi rõ hỗ trợ theo profile và điều kiện V11-31 khi claim có active migration. Hàng 01, 12, 29 giữ phần receipt E khi áp dụng. `SCOPE_ADOPTED_READBACK_ONLY` theo B4. [A096](../docs/upgrades/ri/convergence-v11-01-readback-receipt.json) · [A152](../docs/upgrades/convergence-a152-retirement-delta.json) |
| **RI INT-02/Step 58 #02 · RI-01/02, Q121, WFO và archive/data custodian theo từng nguồn** | Cấp cho từng A01, A04, A06 và Regime Lab một manifest Original cùng quyền đọc, hoặc quyết định có chữ ký đúng path và điều khoản guide. | A01 đối chiếu alias/phí 2.000 × 4 bps = 0,8 trên fill gốc. A04 đối chiếu corrective exit với order/fill/cancel/report và clock. A06 đối chiếu cùng dữ liệu, resolution, funding và sizing qua direct/prepared. Regime Lab cần digest và grant cụ thể hoặc disposition hợp lệ của owner nguồn. `PENDING_AUTHORITY`. [Sổ Step 58](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md) |

Dùng cùng một hồ sơ ký cho gói này. Mỗi quyết định ghi người ký và vai trò
có thẩm quyền, ID và điều khoản, quyết định cùng lý do, SHA/tree và artifact
áp dụng, claim giữ lại, claim hoãn và điều kiện mở lại. Mỗi manifest
nguồn kèm path, SHA-256, revision, provenance, account/currency và clocks
khi áp dụng, quyền và hạn đọc, oracle cùng kết quả đối chiếu. Hàng #02
được đối chiếu từng path trước khi cấp quyền I/O.

RI còn **29 signoff mở**, bảy hàng 01/11/12/19/27/28/29 cần CI khi áp
dụng. Signed cash/FX, membership, archive Original, V11-16 và ALC-05
giữ hồ sơ riêng theo scope. RI-F giữ zero looks. Gate E cần A–D mandatory
đạt hoặc có quyết định hợp lệ theo guide, rồi xin duyệt exact SHA/tree
cùng hai workflow. Ghi technical debt vào cùng hàng owner với blocker,
evidence hiện có, claim bị ảnh hưởng và phép thử mở lại. [Sổ owner](../docs/upgrades/convergence-owner-evidence-join.json) ·
[Gate E](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)

### B3 · Kiểm hồ sơ B2 trên ứng viên hội tụ

A154 xác minh hai lần hash của 160 đầu vào, gồm ba guide,
core/sdist/native của A151, bằng chứng A152/A153 và 36 file
lưu của A096. Pin review `754156f` / tree `106f1c3` có cùng
đầu vào runtime và packaging với A151. Sổ giữ 310 Q121, 216 RI
và 188 OMA. Các con số là số requirement đã đối chiếu sổ.
Có 29 signoff RI đang mở, bảy hàng đợi kết quả E khi áp dụng
và 23 ID OMA ở 10 nhóm authority. [Biên nhận A154](../docs/upgrades/convergence-a154-owner-evidence-readback.json)

`CODEOWNERS` ghi một maintainer giữ các vai trò review code liệt kê,
gồm benchmarks, runtime và docs. Có thể ghi chung ba quyết định
B2 nếu người xác nhận nêu rõ vai trò áp dụng cho từng scope.
Quyền đọc và disposition của custodian đi theo đúng nguồn. Đính
chữ ký, ngày, phạm vi và path vào từng hàng B2.
[Phân công review](../.github/CODEOWNERS)

Regime Lab đã có digest đăng ký của báo cáo audit
`REGIME_LAB_ACTUAL_SOURCE_AUDIT_VI.md`,
`6c7695461be6f3f32c7606349325cf74ff934a9ce1548df32d5e18184fc32373`.
Custodian cần cấp vị trí và grant hiện hành cho đúng nguồn mà claim dùng,
hoặc một disposition được guide cho phép. A01, A04 và A06 cần quyền
và manifest theo từng nguồn. A154 giữ zero lượt đọc Original
và RI-F zero looks. [RI §13.4](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#134-source-inventory-and-use) ·
[Sổ RI #02](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md)

| Track | Bằng chứng kỹ thuật đã chốt tại chặng B3 | Quyết định còn mở |
| --- | --- | --- |
| **Q121** | A156 đạt hai ca ACC-09 public trên cả hai wheel A151. A157 chuyển fixture raw reset sang V2 với open bằng close và đạt hai biến thể dict/typed. [R05, ACC-09/12 và 16.7–16.8](../docs/upgrades/q121-16/CONVERGENCE_PRE_CI_Q121_REVIEW.md) | B4 đã áp dụng giới hạn R05. Global clauses và signoff 16.7–16.8 tiếp tục theo từng exit. |
| **RI** | A155/A155B đối chiếu artifact và source của 31 module A096, chạy đúng 9 ca mỗi wheel. Hai checkpoint khớp byte. [Biên nhận A155](../docs/upgrades/ri/convergence-a155-v11-01-installed-readback.json) | B4 đã áp dụng V11-01 readback. #02 vẫn cần bốn đầu vào custody hoặc quyết định đúng từng path. [Sổ RI](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md) |
| **OMA** | Đối chiếu 32 COR/SDK và 23 ID authority. A156 đạt ví dụ V4 Rust/OLHC và readback archive APF V1 trên hai wheel, giữ đúng NAV và zero execution/minute reads khi đọc archive. [Phạm vi OMA-12](../docs/upgrades/oma/oma-12-report.md#pre-ci-disposition-for-the-proposed-limited-modeled-scope) | B4 áp dụng phạm vi mô phỏng. C1.1 giữ `PUBLIC_PRODUCER_OPEN`. |

A155 giữ biên nhận dừng do scratch cài đặt vượt giới hạn ban đầu.
A155B kiểm bản cài từ wheel rebuilt, dùng lại đúng bytes rồi chạy phần
còn thiếu. Cả hai lane giữ raw, checkpoint, lỗi và cleanup. A156 và A157
chạy một worker mỗi lượt dưới lock chung. [Biên nhận A156/A157](../docs/upgrades/convergence-a156-acc09-sdk15-installed.json)

### B4 · Quyết định phạm vi theo chỉ thị maintainer

Ngày 02-12-2026, maintainer yêu cầu thực hiện đúng ba quyết
định trong B2. Các lượt review kỹ thuật Q121, OMA và RI xác
nhận bằng chứng và giới hạn áp dụng. Pin quyết định là checkout
`736da766eca7c7f891bbfaf0725c422c226099a6`, tree
`9e995083704048cc101701397d9586274c4d5518`, runtime core
A151 `06aa0eb` và native A090. A158 ghi nguồn quyết định
trong cuộc trao đổi, vai trò review kỹ thuật, bằng chứng exact
và các điều kiện còn mở. [Biên nhận A158](../docs/upgrades/convergence-a158-owner-scope-dispositions.json)

| Phạm vi | Quyết định có hiệu lực trên đúng pin | Biên nhận và điều kiện mở lại |
| --- | --- | --- |
| **Q121 R05** | Giữ B0/ENTRY `INCONCLUSIVE_BENCHMARK`. Loại claim tốc độ, same-work và chứng nhận hiệu năng Mode 1 khỏi phạm vi đợt này. Giữ kết quả warm/cold lịch sử đúng scope. | Cần bộ đếm B0/ENTRY có provenance hoặc comparator WorkCapture đủ điều kiện khi mở claim hiệu năng. ACC-12 giữ từng trục conformance, observed và calibration. Phase 16.7–16.8 giữ các exit của clauses áp dụng. [Review Q121](../docs/upgrades/q121-16/CONVERGENCE_PRE_CI_Q121_REVIEW.md) |
| **OMA** | Giữ phạm vi mô phỏng đã có evidence cho từng profile, fixed facts, feedback và checkpoint. Loại C1.1 và full BAR1M. C1.1 giữ `PUBLIC_PRODUCER_OPEN`, BAR1M giữ default-off. | Mở lại khi có public parent-close projection, typed ExecutionPlan, producer clock và warm/cold cùng scope. Các claim venue, Original, signed cash, Nautilus và WFO đại diện vẫn theo sổ 23 ID/10 nhóm. [Review OMA](../docs/upgrades/oma/oma-12-report.md#pre-ci-disposition-for-the-proposed-limited-modeled-scope) |
| **RI V11-01** | Áp dụng readback hẹp đã ghim gồm A096 và 9 ID A155/A155B mỗi wheel. Giữ alias, source owner và single optimizer/score. | Active migration cần V11-31. Step 58 #02 cùng 29 signoff phát hành giữ điều kiện của từng hàng. [Review RI](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md) |

**Quyết định với nguồn Original trong scope này.** Giữ A01,
A04, A06 và báo cáo audit Regime Lab ngoài claim tái hiện Original.
Mỗi nguồn giữ một mục riêng ở sổ RI với oracle, bằng chứng hẹp
và tiêu chí mở lại. Gate #02 có điều kiện riêng. Custodian cần cấp
manifest/path/hash và quyền đọc đúng scope, hoặc ghi disposition
theo từng path được guide chấp nhận. Quyết định phạm vi của
maintainer và review kỹ thuật đã được ghi riêng với quyền nguồn.
[Hồ sơ từng nguồn](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md#hồ-sơ-trình-ký-sau-retire-v3)

Gate E giữ điều kiện A–D bắt buộc của scope đăng ký và duyệt
exact SHA/tree riêng. CI hosted và release chưa chạy.
[Gate E](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)

### B5 · Hồ sơ Original, review độc lập và kiểm cổng trước CI

Lượt này đối chiếu checkpoint `6d3296f` / tree `32f5c0b`
với quyết định phạm vi A158 và artifact A151/A090. Giữ
biên nhận cũ theo đúng hash và ghi các kết quả bổ sung
trên nhánh hội tụ. [Scope A158](../docs/upgrades/convergence-a158-owner-scope-dispositions.json)

| Phần việc | Kết quả và điều kiện còn mở |
| --- | --- |
| **RI #02** | Hồ sơ intake ghi đủ A01, A04, A06 và Regime Lab. Mỗi dòng có oracle, custodian và hai mẫu nộp hồ sơ, gồm nguồn kèm grant hoặc quyết định đúng path. Đối chiếu sổ đã đăng ký ghi zero nguồn được cấp mới và zero quyết định custodian được chấp nhận. #02 giữ `PENDING_AUTHORITY`. [Hồ sơ intake](../docs/upgrades/ri/convergence-int02-source-intake.json) |
| **Q121 W05/ACC-05** | A160B đọc lạnh hai packet paid-expiry `/148` trên mỗi wheel A151, khớp đúng oracle A093 về cash, PnL, fill, claim và clock. Zero lượt chạy lại prefix. Giữ bốn ca rollback A045 đúng tuple tiền nhiệm. Các profile và claim ngoài hai packet vẫn theo sổ 16.7–16.8 và ACC-12. [Biên nhận A160/A160B](../docs/upgrades/q121-16/convergence-a160-paid-expiry-readback.json) |
| **OMA scoped review** | Reviewer độc lập xác minh hai lần 282 tệp và chốt thành phần review SDK-01/14/16 trong scope mô phỏng B4. A161 đạt quay lui A151→A090 cho hai checkpoint của một profile sealed feedback, giữ clock 18, ba fill, NAV 20.000 và từ chối sai policy. Fixed-fact và các profile khác giữ bằng chứng quay lui theo đúng tuple của chúng. [Review độc lập OMA](../docs/upgrades/oma/CONVERGENCE_MODELED_INDEPENDENT_REVIEW.md) · [Biên nhận A161](../docs/upgrades/oma/convergence-a161-sealed-feedback-rollback.json) |
| **Cổng checkout** | A159 chạy logic Bash hiện có ở local. Đúng commit/event SHA/tree được nhận và bốn đầu vào sai bị từ chối. Hai workflow dùng cùng cổng và matrix Python 3.11–3.13. Gate E giữ điều kiện A–D và duyệt exact SHA/tree của ứng viên cuối. [Biên nhận A159](../docs/upgrades/convergence-a159-offline-checkout-guard.json) |

### B6 · Gói duyệt một lần cho toàn bộ phần còn lại trước CI

**Đã duyệt. Goal `q121-ri-oma-pre-ci-a-d` đang thực hiện.** Hoàn tất
mọi exit A–D áp dụng cho phạm vi đã chốt ở B4. Sửa gap thuộc
scope, chạy lại phần chịu ảnh hưởng, chốt hồ sơ có thẩm quyền và
nộp đúng một gói duyệt E khi ứng viên đủ điều kiện. B6 tiếp nối
checklist A–D hiện hành và dừng trước CI hosted.
[Checklist A–D và Gate E](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md) ·
[Unified plan](implement.md#d--gói-b6--goal-nghiệm-thu-còn-lại-trước-ci)

**Nền thực thi.** Worktree `upgrade/local/q121-ri-oma-convergence`,
nhánh `integration/q121-ri-oma-convergence`. Checkpoint kỹ thuật
`1ecd2306d45c3114c5a3124108d3d93696461309`, tree
`249f6e2f01e8b39fe744580acccddbd09c14c3c7`. Dùng runtime
core A151 `06aa0eb` và ELF A090 theo biên nhận. Ghim cả wheel
direct, sdist và wheel dựng lại. Kiểm delta thực tế từ checkpoint tới
lúc bắt đầu và tới ứng viên cuối. Giữ refs bàn giao Q121 `95d4679`,
OMA `26aaa56`, RI `3000958`. Mỗi thay đổi chung ghi rõ file,
symbol, hợp đồng và owner. Thứ tự ghép Q121 → OMA → RI/APF.
[Artifact A151](../docs/upgrades/q121-16/convergence-a150-a151-v3-retirement.json) ·
[Biên nhận B5](#b5--hồ-sơ-original-review-độc-lập-và-kiểm-cổng-trước-ci) ·
[Quy tắc phối hợp](QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh)

**Scope đã chốt.** Q121 giữ R05 `INCONCLUSIVE_BENCHMARK`,
loại claim tốc độ, same-work và chứng nhận hiệu năng Mode 1.
OMA giữ fixed facts, feedback/continuation và các profile mô phỏng
đã ghim, loại C1.1 và full BAR1M. RI V11-01 áp dụng readback
hẹp theo A096/A155, active migration theo V11-31 khi có claim.
Original chưa có authority giữ giới hạn đã ghi. Mỗi yêu cầu ngoài
scope vẫn giữ trạng thái và điều kiện mở lại trong sổ tương ứng.
[Quyết định B4](#b4--quyết-định-phạm-vi-theo-chỉ-thị-maintainer) ·
[Biên nhận A158](../docs/upgrades/convergence-a158-owner-scope-dispositions.json)

| Lượt | Việc được duyệt và exit trước CI |
| --- | --- |
| **A–B · Khóa sổ áp dụng** | Đối chiếu register 310 Q121, 216 RI, 188 OMA và năm handoff manifest. Ghi từng điều kiện bắt buộc, claim theo profile đang áp dụng, chứng cứ kế thừa theo dependency, phép thử còn thiếu và điều kiện chỉ chờ E. Đối chiếu 19 follow-up Q121, 29 signoff RI, 32 COR/SDK và 23 ID theo 10 nhóm OMA. Exit là danh sách còn phải chạy hoặc cần owner theo ID và exact tuple. [Sổ chung](../docs/upgrades/convergence-owner-evidence-join.json) · [Năm manifest Q121](../docs/upgrades/q121-16/five_manifest_reconciliation.json) |
| **Q121 · 16.7 P0–P2** | Dùng A151/A153 cho clock V4, A156 cho callback và BAR close, A160B cho hai paid-expiry checkpoint `/148`. Đối chiếu phần partial/TP, admission, margin, hedge, FX và settlement còn áp dụng theo đúng profile và oracle đã ghim. Chạy delta thiếu chứng cứ. Exit gồm lệnh/fill/reserve/fee/cash theo clock, từ chối trước mutation, cùng cold/rollback ở nơi có claim. [Guide Q121](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16) · [Handoff Q121](../docs/upgrades/q121-16/Q121_CONVERGENCE_HANDOFF.md#cổng-còn-mở-và-phép-thử-chốt) · [A160B](../docs/upgrades/q121-16/convergence-a160-paid-expiry-readback.json) |
| **Q121 · 16.7 P3 và 16.8 W01–W06** | Gắn named witness ACC-01/09/12 vào literal oracle, package/ABI, ví dụ có thể chạy, issue #68–#72/#30/#41, ma trận rollback và review. ACC-12 giữ riêng conformance, observed integration và calibration. R04 cần ledger shadow gốc cho RNG/144 slot hoặc disposition đúng scope giữ `UNKNOWN`. R06 giữ giới hạn A143C cho Mode 4 và chứng minh direct parity nếu claim còn áp dụng. R07 dùng đúng RC01–12, retention/reset/lifetime và envelope đã đăng ký, có FAIL/branch OOM riêng khi áp dụng. Signed shared-sleeve/netting, observed và calibration nhận hồ sơ của owner tương ứng khi claim yêu cầu. Exit là từng clause áp dụng đạt hoặc có disposition phù hợp guide. [Sổ Q121 và residuals](../docs/upgrades/q121-16/CONVERGENCE_PRE_CI_Q121_REVIEW.md#các-hàng-167168-còn-áp-dụng) · [R07](../docs/upgrades/q121-16/convergence-r07-resource-dispositions.json) |
| **OMA · Quay lui fixed-fact và review** | Giữ A161 cho sealed feedback. Dùng fixture đã chạy ở A152 trong `test_oma_sdk_population.py` để niêm phong packet A151 có request chain, clock, profile, schema, caller state và hash, rồi thử restore bằng A090 trong tiến trình riêng. Ca minute-mark giữ NAV `100,120,108,90,110,110`, drawdown 25% và peak sớm. Ca late-mark giữ `1000,None,990`, grid và typed refusal của policy sai khi áp dụng. Exit là kết quả restore/caller-state/provenance khớp oracle. Nếu predecessor từ chối, giữ nguyên lỗi và xác minh đường phục hồi bằng packet predecessor đã ghim cho đúng profile khi có. Review độc lập ghi profile có rollback và giới hạn còn lại. [Fixture A152](../tests/q12116/test_oma_sdk_population.py) · [Review/A161](../docs/upgrades/oma/CONVERGENCE_MODELED_INDEPENDENT_REVIEW.md#a161--sealed-feedback-rollback) · [Guide OMA §19.4–19.5](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#194-release-candidate-checklist) |
| **RI · INT-02 / Step 58 #02** | Tiếp nhận bốn dòng A01/A04/A06/Regime Lab song song với local. Mỗi dòng nhận manifest/path/hash và grant có hiệu lực, hoặc quyết định có chữ ký đúng path từ custodian. Kiểm authority trước I/O. Đối chiếu A01 phí 0,8 trên fill notional 2.000 ở 4 bps, A04 corrective exit và receipt clocks, A06 cùng nguồn direct/prepared về resolution/funding/sizing, và Regime Lab theo digest đã đăng ký. RI-01/02 và Q121 ghi từng quyết định được guide chấp nhận. Exit cần đủ bốn dòng hợp lệ. [Hồ sơ điền một lần](../docs/upgrades/ri/convergence-int02-source-intake.json) · [Guide RI §13.3](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#133-acceptance-and-completion) |
| **RI · Các cổng A–D còn áp dụng** | Giữ adoption V11-01 và kết quả 9/9 mỗi wheel. Đối chiếu 29 hàng theo claim, gồm ALC-05/V11-16, signed cash cùng account/currency/quantum và FX vintage, census membership, grant/cutoff archive và Quick/Research/Forward/APF theo scope. Dùng A129/A136/A137/A139 và các receipt Original đủ quyền khi khớp. Giữ RI-F zero looks. Các phần phụ thuộc E của #01/11/12/19/27/28/29 vẫn chờ run. Exit là từng yêu cầu A–D bắt buộc đã đạt hoặc có disposition đúng guide và owner. [Step 58 và hồ sơ owner](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md) |
| **C–D · Joint route và kiểm ứng viên cuối** | Đối chiếu chuỗi intent → admission → fill/fees/debt → ledger → receipt → RI/APF readback theo cùng provenance. Dùng lại các fixture đã ghim khi route/clock/dependency khớp. Rerun phần chịu ảnh hưởng trên source và đúng core/native, gồm đối chứng authority/capability, receipt muộn, duplicate, membership, checkpoint và rollback trong phạm vi có claim. So A155/A156, A160B/A161 và signed cash/FX theo nguồn tương ứng. Giữ V3 historical roster và cổng V4/V2 hiện hành. Chốt artifact, ABI, import origin, raw log, residuals và review độc lập trên ứng viên cuối. [Báo cáo hội tụ](../docs/upgrades/CONVERGENCE_ACCEPTANCE.md) · [A159 checkout guard](../docs/upgrades/convergence-a159-offline-checkout-guard.json) · [Roster V3](../tests/v3_history_roster.json) |

**Được duyệt trong B6.** Tái dùng tối đa ba agent Q121, OMA và RI
để rà độc lập, ghép evidence và xử lý nguồn hỏi đáp. Một đầu mối cập
nhật unified plan, chạy một runtime/build worker hoặc một Cargo job
tại một thời điểm. Được sửa lỗi thuộc hợp đồng hiện hành, retry đúng
fixture, cập nhật hồ sơ, chạy lại affected tests, cleanup và commit local.
Giữ artifact hiện có khi input seal khớp. Nếu package input thực sự đổi,
chỉ chuyển tiếp với artifact offline đã kiểm đủ scope và budget. CI hosted,
push, PR, merge, release, publish, dữ liệu/quyền mới, RI-F first look,
profile/model mới, replay hoặc optimizer ngoài envelope giữ quyết định
riêng. Quyền đọc Original đi theo grant của từng nguồn.
[Quy tắc workspace](../AGENTS.md)

**Budget đề nghị.** Tối đa 6 giờ tiến trình cộng dồn, 30 phút mỗi
lượt runtime, 2 GiB peak RSS, 160 MiB scratch đồng thời và 24 MiB
evidence tăng thêm cả gói. Lượt fixed-fact OMA đầu tối đa 120 giây,
512 MiB RSS, 128 MiB scratch, 2 MiB retained trong ngân sách chung.
Luôn giữ 5 GiB và 10.000 inode dự phòng. Đo lại bytes/inode trước
mỗi lượt và kiểm forecast scratch cộng retained trên đĩa hiện hành.
Cài từng role và thu hồi scratch đã ghi khi cần. Giữ source, exact
wheel/sdist/ELF, logs, raw, FAIL, grant refs và cache offline. Mỗi
lượt ghi cleanup inventory, kiểm PID/FD/maps, rehash trước/sau và
báo dung lượng thực. Hiện checkpoint có khoảng 203 MiB trên mức
dự phòng trước chi phí mới. Dùng lại bằng chứng và tiếp tục phần
độc lập nếu một workload vượt ngân sách.
[Runbook cleanup](../docs/BUILD_TEST_CLEANUP.md#before-a-run)

**Exit Goal.** Mọi điều kiện A–D áp dụng trước CI đều có kết quả
đạt hoặc disposition do đúng owner chấp thuận theo guide. Báo cáo
mỗi hàng ghi ID, route, clock, owner, trạng thái, exact source/artifact,
evidence, FAIL/skip, debt, giới hạn claim, cleanup và điều kiện mở lại.
Nếu #02 hoặc đầu vào bắt buộc khác chưa tới, đưa rõ phần thiếu vào
journal và tiếp tục các mục độc lập. Khi đủ, xuất một gói duyệt E gồm
exact commit/tree của ứng viên, artifact/rollback, danh sách ca thực
chạy, các signoff còn chờ CI, hai workflow và đủ matrix CPython
3.11–3.13. Trình riêng gói đó trước khi dispatch.
[Gate E](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)

**Nội dung duyệt một lần**

> Tôi duyệt toàn bộ B6 và tạo Goal `q121-ri-oma-pre-ci-a-d`.
> Thực hiện A–D trong phạm vi B4, theo ngưỡng B6. Tự sửa và chạy
> lại các gap thuộc phạm vi, nhận hồ sơ đúng thẩm quyền, nghiệm thu,
> cleanup và commit local. Hoàn tất Goal khi đủ hồ sơ để trình một
> gói duyệt riêng cho CI trên đúng ứng viên.

#### Tiến độ Goal B6 · A162–A164

Lượt chạy trên `7971248` / tree `f5b74c5` đã đối chiếu
các mục áp dụng theo track và đưa ba nhóm bằng chứng mới
vào sổ. Hai vai trò A151/A090 giữ đúng artifact và scope.
Các phép thử dùng fixture có sẵn, một runtime worker lần
lượt. CI hosted và release vẫn chờ Gate E.

| Lượt | Kết quả và giới hạn |
| --- | --- |
| **A162C · OMA rollback** | Hai packet fixed-fact từ A151 đều đọc được trên A090. Cả hai tiến trình restore-only có nguyên bằng chứng admission, audit header, identity và sáu buffer giống nhau. Giữ NAV hiện thiếu ở mốc mark tới muộn, drawdown 25% ở ca còn lại và từ chối đổi grid trước mutation. A162 lỗi import và A162B lỗi đối chiếu identity giữa chuỗi tạo owner khác nhau vẫn giữ raw. [A162](../docs/upgrades/oma/convergence-a162-fixed-fact-rollback.json) |
| **A163B · Q121/RI joint** | Sáu ca partial protection, cancel/late fill và split-TP cùng ba ca Quick đạt trên mỗi role A151. Hai archive hợp lệ và hai bản đã thay đổi để kiểm refusal khớp byte qua hai role. Giữ đúng phạm vi signed native count tổng hợp, cutoff và membership; các nguồn signed thực theo đúng owner. [A163B](../docs/upgrades/q121-16/convergence-a163-p1-quick-installed.json) |
| **A164 · Q121 P2/OMA SDK-05** | Hai ca RES-03, hai ca MAR-07 và ba coarse WFO default-off đạt mỗi role. Tám đề xuất/role ở ba mode và zero lower-minute preparation trong fixture. Giữ phạm vi tổng hợp, các claim venue/đại diện/performance đi theo sổ riêng. [A164](../docs/upgrades/oma/convergence-a164-modeled-policy-coarse-sdk.json) |

B6 vẫn hoạt động. RI #02 chưa có hồ sơ được chấp nhận
cho A01/A04/A06/Regime Lab. Các điều kiện Original và
signoff ở RI giữ trạng thái theo từng hàng. Các clause
16.7–16.8, ACC-09/12 và review khả năng áp dụng phần còn
lại theo sổ Q121/OMA. Các mục A–D độc lập tiếp tục.
[Q121](../docs/upgrades/q121-16/CONVERGENCE_B6_APPLICABILITY.md) ·
[OMA](../docs/upgrades/oma/CONVERGENCE_B6_APPLICABILITY.md) ·
[RI Step 58](../docs/upgrades/ri/convergence-b6-applied-gates.json)

#### Danh sách chốt B6 trước khi trình CI

**Goal `q121-ri-oma-pre-ci-a-d` đang hoạt động và B6 đã được duyệt.**
Danh sách này gom các việc còn lại vào cùng Goal theo phạm vi B4,
để thực hiện trọn A–D và trình một gói CI riêng trên đúng checkout.
Mốc kiểm hiện tại là `dcf490cc17bbef53452ce6e3ebb03f1510bd46cc`,
tree `584044c45895b6f3d9674f3d48db7333b9da0cb7`. Ghim lại SHA/tree
sau commit chốt. Dùng cặp core A151 và native A090 khi dependency
seal giữ nguyên. Lượt A165 đạt bốn ca recorded V6 foreign debt
trên mỗi wheel, gồm fixing gốc của isolated/cross, từ chối FX quá
hạn và làm tròn một lần theo owner. Detached restore A145 giữ phạm
vi tiền nhiệm. [Biên nhận A165](../docs/upgrades/q121-16/convergence-a165-foreign-debt-a151.json)

A166 đạt **119/119 ca trên mỗi wheel A151** gồm 105 W04, 10 W03/P3
và bốn ca funding/APF cùng Quick FX. A167 đạt **16/16 lượt gọi SDK
legacy trên mỗi wheel**, đối chiếu 50 signature, 571 export, chín
import và ABI. Mỗi role có 9 cảnh báo OHLCV của ca mô phỏng cũ,
được giữ trong raw A166. Hai lượt cài dùng chung với A167 đã
cleanup, thu hồi quan sát 96.206.848 byte và 2.122 inode. Đối chiếu
A–D cuối vẫn theo các claim và authority bên dưới.
[A166](../docs/upgrades/q121-16/convergence-a166-issues-examples-a151.json) ·
[A167](../docs/upgrades/oma/convergence-a167-legacy-sdk-a151.json)

| Chặng · owner | Việc còn phải chốt và exit |
| --- | --- |
| **1 · A–B · Ba owner track và đầu mối hội tụ** | Đối chiếu 714 ID theo namespace. Gắn từng clause áp dụng với guide, route/symbol, owner, clock, profile, literal oracle và đối chứng, dependency và artifact. Q121 kiểm năm manifest, 734 field và 19 follow-up. RI kiểm 216 ID và 29 dòng Step 58. OMA kiểm 188 ID, 32 COR/SDK, roster affected của §19.5 và 23 ID trong 10 nhóm authority. Exit là mỗi dòng áp dụng có trạng thái, evidence hoặc đúng điều kiện chốt và owner. Đếm test theo ID và role riêng với requirement. |
| **2 · B–D · Q121 execution, APF/WFO và reviewer** | Chốt P0–P3 và W01–W06 theo scope đã chọn. A166 đã kiểm W04 issue/repro, W03/preset/report theo A116 và phần funding→APF/Quick FX. Gắn các kết quả vừa đạt vào từng dòng áp dụng. Gắn literal route và negative vào ACC-01/09/12, #68–#72 và #30/#41. Kiểm dependency cho public composition, artifact/origins, resource RC01–12, checkpoint và rollback tương ứng. Giữ R04 `UNKNOWN` cho shadow ledger chưa có, R05 `INCONCLUSIVE_BENCHMARK`, giới hạn R06 và điều kiện từng RC theo sổ. Tách conformance, observed và calibration. Exit từng mục áp dụng là kết quả qua hoặc disposition được guide chấp nhận, với raw FAIL và first divergence được giữ. |
| **3 · B–D · OMA, Endpoint/Q121 và reviewer độc lập** | Chốt W1–W7 và §§19.4–19.5 của phần mô phỏng đã duyệt. Đối chiếu test chịu ảnh hưởng trong 156 yêu cầu kế thừa theo source/route và roster, ghi phần đã chạy trên A151 và chỉ rerun các ca áp dụng đang thiếu. Gắn snapshot công khai A167 cho 16 lời gọi legacy trên mỗi wheel. A167 ghi zero native import và zero minute work trong các lời gọi ấy, rồi đọc ABI đã ghim. Ghi thay đổi mặc định chuẩn bị plan V3→V2 đã duyệt và giữ example V4. Gắn A149B trên core `076a486` cho tám restore theo oracle clock A134, giữ lần lỗi A134. Dùng A161/A162C cho feedback, fixed facts và rollback, A163B/A164 cho readback và coarse routes. BAR1M giữ mặc định tắt. Exit là review mới theo exact tuple với 32 dòng COR/SDK và điều kiện từng nhóm authority. C1.1, full BAR1M, profile venue, Nautilus, Original, WFO đại diện và signed cash ngoài claim mô phỏng giữ các điều kiện mở lại. |
| **4 · B–D · RI-01/02, RI-12, Q121/producer và custodian từng nguồn** | Chốt Step 58 #02 theo bốn dòng A01/A04/A06/Regime Lab bên dưới. Áp dụng lại V11-01 readback hẹp theo A158 và A155/A155B, với 9/9 ca trên mỗi wheel. Đối chiếu #01/05/09/11/12/29 và các hàng A–D còn lại theo scope, gồm V11-16 trên cùng native account, campaign/layer/order/fill, IM/MM, oracle fill 250 USD và cutoff 24, cùng ALC-05 Original với hai arm cùng vốn/tape/horizon/chi phí và toàn bộ origin. Signed cash/FX, membership và archive theo guide và claim đã đăng ký. Giữ fixture tổng hợp đúng phạm vi. Actual authority, producer, literal oracle và đối chứng phải khớp cùng account, clock và cutoff trước khi đóng phần Original. RI-10 production giữ `PLAN_ONLY`, RI-F giữ zero looks. |
| **5 · C–D · Đầu mối hội tụ và reviewer ba track** | Đóng các sai khác thuộc hợp đồng hiện hành, chỉ rerun test bị ảnh hưởng. Xác minh chuỗi intent → admission → fill/fees/debt → ledger → receipt → RI/APF bằng các witness cùng provenance đã đăng ký. Ghi trường hợp nào có uninterrupted/chunked/detached, membership, receipt muộn, tamper và FX vintage theo đúng fixture. Đối chiếu ba handoff, source/build inputs, core direct/sdist/rebuilt, native wheel/ELF/ABI, import origin, rollback, raw logs, lỗi, skip và custody. Exit là checkout sạch đã commit, dossier, review độc lập và các hồ sơ bắt buộc đã đạt hoặc có disposition hợp lệ. |

[Guide Q121-16 và ACC](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16) ·
[Guide RI §13.3](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#133-acceptance-and-completion) ·
[Guide OMA §§19.4–19.5](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#194-release-candidate-checklist) ·
[Sổ Q121](../docs/upgrades/q121-16/CONVERGENCE_B6_APPLICABILITY.md) ·
[Sổ OMA](../docs/upgrades/oma/CONVERGENCE_B6_APPLICABILITY.md) ·
[Step 58 RI](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md)

**Đầu vào cần custodian cho RI:INT-02.** Hiện 0/4 dòng có hồ sơ hợp lệ.
Có thể nộp một hồ sơ chứa đủ bốn dòng nếu người ký có thẩm quyền
với cả bốn. Mỗi dòng cần manifest, locator được cấp quyền, revision,
SHA-256, quyền sử dụng, cutoff và hiệu lực của grant, hoặc quyết định
hoãn claim theo đúng định danh nguồn/path có chữ ký và được reviewer
chấp nhận theo Step 58 #02. Trường hợp hoãn ghi lý do, control còn áp
dụng và điều kiện mở lại. Dùng kênh có quyền truy cập cho locator hoặc
tài liệu riêng. RI-01/02 và producer xác minh thẩm quyền trước I/O.

| Nguồn | Chứng cứ cần đối chiếu khi có grant |
| --- | --- |
| **A01** | Prepared request gốc và fill/account cùng run. Notional 2.000 × 4 bps một chiều = phí 0,8, kèm alias, currency, quantum và ID. |
| **A04** | Corrective exit gốc, lệnh/fill/cancel/report cùng account, với event, availability và client receipt clocks. |
| **A06** | Direct/prepared dùng cùng source và revision. Đối chiếu resolution/fidelity, funding, sizing, filled quantity và clocks. |
| **Regime Lab** | Original L05 khớp digest đã đăng ký và map tới các phát hiện. L07 cần quyền và digest riêng khi trích làm evidence. |

[Hồ sơ điền bốn dòng](../docs/upgrades/ri/convergence-int02-source-intake.json) ·
[Quyền theo consumer và cutoff](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#212-v12--quyền-dùng-derived-evidence-theo-consumer-và-cutoff)

**Thực thi và báo cáo.** Tái dùng ba subagent cho các phần độc lập.
Một worker runtime/build dùng lock chung. Giữ budget B6 gồm 6 giờ
tiến trình cộng dồn, 30 phút mỗi lượt, RSS 2 GiB, scratch đồng thời
160 MiB, evidence mới 24 MiB, dự phòng 5 GiB và 10.000 inode.
Trước mỗi lượt ghi inventory. Khi xong kiểm PID/FD/maps, chỉ dọn scratch
ignored, inactive và tái lập được, rehash phần giữ và ghi bytes/inode
thu hồi thực. Mỗi mục debt ghi ID, trạng thái, first divergence hoặc
đầu vào thiếu, ảnh hưởng đến claim, owner, oracle, đối chứng, evidence
và điều kiện mở lại. Cập nhật unified plan, lưu receipt và commit
coherent local. [Cleanup](../docs/BUILD_TEST_CLEANUP.md)

**Điểm bàn giao.** Sau khi mọi exit A–D đủ điều kiện, trình duyệt E
một lần cho SHA/tree cuối, hai workflow CI và Native Event API 0.4 Gate
trên CPython 3.11/3.12/3.13, artifact/ELF, roster và rollback. Ghi bảy
phụ thuộc CI của RI #01/11/12/19/27/28/29 theo phạm vi, cùng các điều
kiện ký phát hành. Push, PR và dispatch theo gói E. Release và merge
vào nhánh đích theo quyết định sau CI. Thay đổi phiên bản, live, profile mới, replay hoặc optimizer ngoài envelope
và grant nguồn mới theo gate riêng của B6.
[Gate E](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)

> Tôi xác nhận tiếp tục toàn bộ phần còn lại của A–D trong Goal
> `q121-ri-oma-pre-ci-a-d`, theo danh sách chốt B6 và phạm vi B4.
> Tự xử lý gap, chạy lại phần chịu ảnh hưởng, nghiệm thu, cleanup
> và commit local. Tiếp nhận hồ sơ từ đúng owner. Khi đạt đủ exit,
> trình một gói duyệt CI riêng trên đúng SHA/tree.

#### Tiến độ Goal B6 · A168–A169

**Checkpoint được kiểm** `5d9f4b0346e8b3a81377608ffbd9f4f7a10873a4`,
tree `2e82b627eb75671dccdbf91f248c9bbd095deb5a`. Cặp A151/A090
giữ nguồn thực thi và ELF đã ghim. Mọi biên nhận tiền nhiệm còn
giữ đúng tuple. [Kiểm source, package và register](../docs/upgrades/convergence-a169-candidate-input-audit.json)

| Phần | Tiến độ và exit còn mở |
| --- | --- |
| **Q121 · W04, W03/P3 và P2** | Gắn 45 selector W04 vào 105 ID A166, gồm #68–#72 và các hồi quy #30/#41, giữ 10 ID W03/P3 và bốn ID APF/RI riêng. A165 nhập phần P2 nợ và FX đúng fixture. Đối chiếu 19 follow-up, 179 nhóm tồn và ba cổng ACC-01/09/12 theo nguồn, oracle và phạm vi từng phần. Các mục chỉ có witness hoặc disposition một phần giữ trạng thái mở. [Sổ Q121](../docs/upgrades/q121-16/convergence-b6-q121-issue-clause-join.json) |
| **Q121/RI/OMA · A168** | 6/6 ca trên mỗi wheel A151. Hai ca sizing C01Q/E giữ phí và cash với multiplier khác nhau. C02 giữ một fill ở 3 ns, 1/5 lot mục tiêu và `DEADLINE_INCOMPLETE` với hạn 17 ns, thuộc T40. Hai ca slot mô phỏng kiểm cap admission, hủy có hiệu lực và report đến sau restore. Ca V2 native static kiểm ABI 0.5, đường typed session và các oracle hiện có. Giữ riêng lattice đã đăng ký, T39/E121-36, Original và điều kiện của mỗi claim. [Biên nhận A168](../docs/upgrades/q121-16/convergence-a168-public-clause-campaign-a151.json) |
| **OMA · §19.4–19.5** | Ghi 27 mục checklist, 32 COR/SDK và 156 yêu cầu kế thừa theo ID và bằng chứng có thật. Giữ 23 ID trong 10 nhóm authority theo B4. A169 đọc độc lập A167 và tám valuation của A149B. A149B giữ attribution trên core `076a486` và source match ở các dependency trực tiếp. Gắn A168 ở hai hàng CLK-04/END-02. Review đủ scope trên ứng viên cuối vẫn là một exit A–D. [Sổ OMA](../docs/upgrades/oma/convergence-b6-final-scope-review.json) |
| **RI · 29 hàng Step 58** | Kiểm đủ 216 ID, gồm 64 mục V1.2, và gắn bốn ca A166 funding/APF và Quick FX theo từng hàng. A168 bổ sung hai ca slot mô phỏng hiện hành. A113 giữ năm cutoff theo A090, với request, oracle và các dependency trực tiếp đã được đối chiếu. INT-02 vẫn `PENDING_AUTHORITY` với 0/4 hồ sơ. ALC-05/V11-16 và nguồn signed thực giữ điều kiện owner. Bảy phụ thuộc CI và 29 signoff phát hành theo sổ. [Sổ RI](../docs/upgrades/ri/convergence-b6-a166-signoff-successor.json) |

A168 chạy một worker, hai role cài tuần tự. Hai cleanup thu hồi
quan sát 87.359.488 byte và 1.828 inode. A169B kiểm lại 875 hash
đầu vào, gồm 843 tệp package với cả wheel direct, sdist và wheel
dựng lại. Cổng checkout local nhận đúng commit/event/tree
và từ chối bốn đối chứng. A169 giữ hai lỗi trình kiểm về
phân loại directory sdist và số mẫu NAV của ca zero-volume.
Hai sửa đổi chỉ ở trình kiểm. Zero scratch của bước rà tĩnh.
[Biên nhận A169](../docs/upgrades/convergence-a169-candidate-input-audit.json)

Cổng E tiếp tục chờ đủ A–D. Tiếp nhận bốn hồ sơ RI đúng
thẩm quyền, chốt từng witness còn áp dụng và review exact
candidate trước khi trình gói CI riêng.
[Hồ sơ RI:INT-02](../docs/upgrades/ri/convergence-int02-source-intake.json)

#### Tiến độ Goal B6 · A170–A172

Checkpoint rà `afc59e3d027d81ec77fd4d18fec962fd0a1c5e29`,
tree `7579923ab4037cf60a5c42720bab1506fc50fee6`. Đối chiếu
lại ba handoff, candidate A151, ELF A090 và hai workflow. Phạm
vi và điều kiện của mỗi claim vẫn theo B4. [Hồ sơ A172](../docs/upgrades/convergence-a172-pre-ci-dossier.json)

| Phần | Kết quả và điều kiện chốt |
| --- | --- |
| **Q121 · A170** | 2/2 ca trên mỗi wheel A151. Oracle lưới T03/E121-03 xác nhận 0,30 hợp lệ, dư 0,20, 5/3 lot và từ chối 0,40 trong helper trước execution. Ca lệnh cha T39/E121-36 giữ 40 lot đã khớp, 30 pending và 30 chưa phát hành, 3.000 reserve. Fill cũ đến muộn được tính một lần và giữ kết quả 90/10 lot cuối. Các ca này gắn theo từng phần của clause, với ACC-01/09/12 và các điều kiện hiệu năng theo sổ. [A170](../docs/upgrades/q121-16/convergence-a170-lattice-parent-reserve-a151.json) |
| **RI · A171** | Chạy lại đúng 130 ID source archive của A002/A080, namespace cô lập và zero native import. Đối chiếu đủ 501 ID installed mỗi role, gồm bốn ca chịu ảnh hưởng đã đạt lại trên A151 ở A152 và 497 ca giữ bằng chứng A090 theo đúng route. Giữ ba partition và trạng thái chính xác theo từng lượt. [A171](../docs/upgrades/ri/convergence-a171-rerun-partition.json) |
| **OMA · Review A172** | Reviewer kỹ thuật tách khỏi người viết worker A167 và người lập sổ OMA. Xác minh 27 mục, 32 COR/SDK, ảnh hưởng trong 156 yêu cầu đã đăng ký, artifact, V4/V2, default-off và rollback theo bằng chứng từng lượt. Phạm vi mô phỏng B4 đạt review kỹ thuật trên tuple được ghi. Cả 23 ID và 10 nhóm authority giữ điều kiện. Ghim lại review khi xuất ứng viên cuối. [Sổ OMA](../docs/upgrades/oma/convergence-b6-final-scope-review.json) · [Review A172](../docs/upgrades/convergence-a172-pre-ci-dossier.json) |

Hai cleanup A170 thu hồi quan sát 87.359.488 byte và 1.828
inode. Cleanup A171 thu hồi 3.235.840 byte và 856 inode, giữ
517 tệp fixture. Lỗi chuyển danh sách ID cũ trong trình lập
chỉ mục A171 đã được lưu và sửa. A172 ghim lại 277 tham
chiếu, không có scratch. [Runbook cleanup](../docs/BUILD_TEST_CLEANUP.md)

**Điều kiện xuất gói CI.** Hai workflow và sáu job theo
ma trận Python 3.11–3.13 đã được định danh từ checkout local.
Guard nhận đúng checkpoint và từ chối bốn pin sai. Hồ sơ A172
để trống SHA/tree trình duyệt E đến khi tất cả exit A–D áp dụng
và quyết định owner đã được chốt. RI INT-02 còn 0/4 nguồn
hợp lệ. Giữ V11-16/ALC-05 Original và các trục cash/FX,
membership, archive theo thẩm quyền khi áp dụng. Bảy hàng
Step 58 cần kết quả run đã có vị trí nhận biên nhận. Gate E
và quyết định release giữ nguyên quyền duyệt.
[Hồ sơ INT-02](../docs/upgrades/ri/convergence-int02-source-intake.json) ·
[Gate E](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)

#### Tiến độ Goal B6 · A173–A174

**Checkpoint rà** `cb0d69560edff5a11f1ba0f94ea68a745a146746`,
tree `adf6df891b63c7c785cffd9613cb0ac0bba31ff2`. Bổ sung
hai thành phần cho Q121 16.7 P2/P3, W05 và luồng joint D.

| Phần | Kết quả và scope |
| --- | --- |
| **A173 · Cold restore nợ ngoại tệ** | Tám ca đạt trong tám tiến trình, bốn ca trên mỗi wheel A151 và cùng ELF A090. Dùng packet `/79` đã niêm phong, kiểm cả isolated và pooled-cross tại hai mốc. Middle giữ hai fill thừa kế, append hai fill vật lý và có report 29/30/31/33. Terminal giữ bốn fill thừa kế, report 36 và zero fill mới. Alpha 111, Beta −99, net 12. Nợ native 20 principal và 4 interest giữ hai FX fixing đã đăng ký. Toàn bộ payload nghiệp vụ khớp A145. [Biên nhận A173](../docs/upgrades/q121-16/convergence-a173-foreign-debt-detached-a151.json) |
| **A174 · Mode 4, R06** | A164 xác minh producer hiện tại trên cả hai wheel ở đúng case per-fold causal, bốn đề xuất lịch sử mỗi role, tài khoản stitched và audit giữ đúng fixture. A143B/C khớp bảng fold, native work, số lần thử, sampler digest và cấu trúc artist theo archive tiền nhiệm. A174 xác minh từ raw có hash, zero proposal/rerun. Archive direct A143 vẫn thiếu audit đầy đủ. Exact full-result parity và render trên hai live object, nếu đưa vào claim, cần hai bản ghi live cùng workload được duyệt. [Biên nhận A174](../docs/upgrades/q121-16/convergence-a174-r06-component-join.json) |

A173 chạy một worker, cài từng role và thu hồi quan sát 87.384.064
byte, 1.834 inode qua hai lần cleanup. Đỉnh RSS 241.364 KiB,
scratch 75.898.880 byte. A174 chạy 0,16 giây, zero scratch.
Giữ lần lỗi chỉ mục A174 về dạng trường proposal và bản kiểm đã sửa.

A173 chốt chiều `/79 → A151` cho đúng mô hình V6. Rollback từ
export A151, hồ sơ venue và signed RI/APF giữ exit riêng. Ref bàn giao
và metadata đăng ký vẫn ghi RI INT-02 có 0/4 hồ sơ hợp lệ. A172
tiếp tục là bản chuẩn bị trước CI với SHA/tree phê duyệt còn trống.
[Hồ sơ A172](../docs/upgrades/convergence-a172-pre-ci-dossier.json) ·
[Intake INT-02](../docs/upgrades/ri/convergence-int02-source-intake.json)

#### Tiến độ Goal B6 · A175

A175 bổ sung rollback W05 cho hai mô hình nợ ngoại tệ recorded V6
đã đăng ký. Checkpoint được kiểm là `8857efc392c33a956b0dd525f80ab64311b47c9e`,
tree `b27b99baf3fd83c4337862d1e496ed50635fa9c7`. Cả direct và rebuilt
A151 đọc root `/79` ở mốc 17, append phần middle đã ghim tới 33 và
xuất checkpoint mới với 1 MiB caller state. Bốn tiến trình A090
đọc đúng bốn digest vừa xuất rồi append terminal tới 36.
Cả tám ca đạt. Hai wheel A151 xuất checkpoint giống từng byte
theo mỗi kiểu margin isolated và pooled-cross. Cả bốn file
A151 vừa xuất cũng khớp bytes với checkpoint middle `/79`.
[Biên nhận A175](../docs/upgrades/q121-16/convergence-a175-foreign-debt-a151-rollback.json)

Middle ghi hai fill mới mỗi ca và receipt 29/30/31/33. Mỗi ca
rollback giữ bốn fill thừa kế, zero fill mới, report 36 và khớp
oracle A145/A173 về account, principal/interest và FX fixing. Hai
hướng được giữ cùng bằng chứng W05. A173 là luồng `/79 → A151`.
A175 là luồng `A151 → A090` bắt đầu từ checkpoint mới của đúng
hai profile này. Các profile khác giữ chứng cứ riêng.
[A173](../docs/upgrades/q121-16/convergence-a173-foreign-debt-detached-a151.json)

Bốn site được cài tuần tự dưới cùng lock. Host cleanup thu hồi
174.768.128 byte và 3.668 inode. Lưu riêng bốn file checkpoint
tổng 4.326.548 byte cùng log, hash và biên nhận readback. Zero
root mới hoặc replay prefix. INT-02 vẫn 0/4 hồ sơ hợp lệ
và các điều kiện owner theo scope giữ trạng thái trên dossier.
[A172](../docs/upgrades/convergence-a172-pre-ci-dossier.json) ·
[Intake INT-02](../docs/upgrades/ri/convergence-int02-source-intake.json)

#### Tiến độ Goal B6 · A176

A176 chốt chiều rollback W05 của hai ca recorded V6 paid-expiry
`unopened-hedged` và `reopened-same-side` đã đăng ký ở A160B.
Checkpoint source là `104eb37c3d370bcf28d34e397d8c95318b222d4b`,
tree `1b3c298290c595d394e922d84ca5380323f63099`.
Bốn writer A151 xuất checkpoint generation 1 với đúng 1 MiB caller
state. Bốn tiến trình A090 đọc chính các file vừa xuất và chỉ append
terminal tới horizon 37. Hai wheel A151 xuất bytes giống nhau theo
từng ca. Tám tiến trình đều đạt.
[Biên nhận A176](../docs/upgrades/q121-16/convergence-a176-paid-expiry-a151-rollback.json)

Mỗi reader ghi hai fill ở suffix cuối. PnL `62` và `78` cho hai ca,
cash, claim, FX, client clock, book và positions khớp oracle A093/A160B.
Không có `PositionSettlement` lặp hoặc reserve còn mở. Lượt này chạy
85,829 giây với một worker, bốn site tuần tự. Host cleanup thu hồi
174.764.032 byte và 3.668 inode. Giữ bốn packet tổng 4.358.060 byte,
kết quả và lỗi preflight trước khi ghim đúng checkout A160B cho fixture.
[A160B](../docs/upgrades/q121-16/convergence-a160-paid-expiry-readback.json)

Chứng cứ `/148 → A151` và `A151 → A090` theo đúng hai ca được ghép
vào W05/ACC-05. A175 giữ ca nợ ngoại tệ theo mô hình riêng. Hồ sơ RI
INT-02 vẫn có 0/4 nguồn hợp lệ. Scope thực tế, các exit A–D và duyệt
Gate E theo dossier hiện hành.
[A175](../docs/upgrades/q121-16/convergence-a175-foreign-debt-a151-rollback.json) ·
[A172](../docs/upgrades/convergence-a172-pre-ci-dossier.json) ·
[Intake INT-02](../docs/upgrades/ri/convergence-int02-source-intake.json)

#### Gói chốt phần còn lại của B6 trước CI

Tiếp tục Goal `q121-ri-oma-pre-ci-a-d` đã được duyệt. Mốc đối chiếu
sau A176 là `dee6633fd4960972bc84fba9cb6c4acf9c10b24c`, tree
`8182a32eb5fb922ec666e124f143d6a0ef6585e5`. Delta từ A172 chỉ gồm hồ sơ
và kế hoạch. Ghim lại source, hai vai trò core A151, sdist, native wheel
và ELF A090 theo dependency seal trước khi nhận bằng chứng. Tái dùng
các reviewer theo track khi việc độc lập và giữ một worker thực thi.
[Hồ sơ A172](../docs/upgrades/convergence-a172-pre-ci-dossier.json) ·
[Phạm vi B4 và A158](#b4--quyết-định-phạm-vi-theo-chỉ-thị-maintainer)

| Hạng mục và owner | Hành động và exit |
| --- | --- |
| **RI INT-02 · Custodian từng nguồn, RI-01/02 và producer Q121** | Chốt bốn dòng A01, A04, A06 và Regime Lab. Hiện 0/4. Đề nghị custodian gửi manifest/hash/revision kèm grant còn hiệu lực hoặc quyết định hoãn Original có chữ ký theo từng nguồn/path. Một hồ sơ có thể chứa cả bốn dòng nếu chữ ký bao phủ cả bốn. Xác minh thẩm quyền và scope trước khi đọc. Với grant, đối chiếu đúng oracle mỗi dòng. Với quyết định hoãn, ghi lý do, control giữ lại, điều kiện mở lại và xác nhận theo Step 58 #02. [Mẫu đầu vào và oracle](../docs/upgrades/ri/convergence-int02-source-intake.json) |
| **Q121 · Execution, APF/WFO, performance owner và reviewer** | Chốt từng clause áp dụng ở 16.7–16.8 và ACC-01/09/12. Ghép A173/A175/A176 đúng profile. Gắn bằng chứng A088 cho CAU-05 hai symbol trong scope lịch sử và kiểm đường đi qua ingress hiện hành, chỉ chạy lại selector trên hai wheel A151 nếu kiểm dependency xác định cần bằng chứng hiện hành. Giữ R05 `INCONCLUSIVE_BENCHMARK` theo A158. Với R04 nhận ledger gốc hoặc quyết định giữ `UNKNOWN` nếu guide chấp nhận. Với R06/R07 xác nhận giới hạn Mode 4 và RC01–12 theo sổ. Yêu cầu live audit/render parity, plateau/OOM rộng, observed/calibration hoặc signed shared-sleeve cần chứng cứ và owner tương ứng khi thuộc claim. [Sổ Q121](../docs/upgrades/q121-16/CONVERGENCE_B6_APPLICABILITY.md) · [Giới hạn R06](../docs/upgrades/q121-16/convergence-a174-r06-component-join.json) |
| **OMA · OMA, Endpoint/Q121, RI/data và reviewer độc lập** | Gắn review A172, A161/A162C và các witness hiện hành vào SHA/tree cuối sau kiểm delta. Chốt W1–W7 trong scope mô phỏng, giữ C1.1 `PUBLIC_PRODUCER_OPEN` và full BAR1M default-off. Sổ 23 ID/10 nhóm giữ điều kiện và thẩm quyền riêng theo claim. [Sổ OMA](../docs/upgrades/oma/CONVERGENCE_B6_APPLICABILITY.md) · [Review A172](../docs/upgrades/oma/convergence-b6-final-scope-review.json) |
| **RI Step 58 · RI-12 và owner từng hàng** | Gắn lại V11-01 readback hẹp 9/9 mỗi wheel. Cập nhật trạng thái theo từng hàng áp dụng. V11-16/ALC-05, signed cash/FX, membership, archive thực và scientific usability chốt bằng hồ sơ đúng thẩm quyền hoặc disposition được guide cho phép nếu claim tương ứng áp dụng. Giữ 29 signoff phát hành theo sổ, RI-10 `PLAN_ONLY` và RI-F zero looks. Các phần phụ thuộc run của #01/11/12/19/27/28/29 gắn ở E khi áp dụng. [Step 58 và quyền nguồn](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md) |
| **A–D cuối · Đầu mối hội tụ và reviewer ba track** | Đối chiếu dependency, quyền, clock, cả hai vai trò wheel, ABI, rollback và luồng producer → ledger/receipt → RI/APF. Sửa/rerun phần thiếu hoặc chịu ảnh hưởng trong scope. Giữ raw, FAIL, skip, technical debt và giới hạn claim theo từng ID, owner và điều kiện mở lại. Ghi inventory trước runtime, cleanup và hash sau runtime theo B6. Commit local, kiểm branch sạch và chốt danh sách exit đạt hoặc disposition hợp lệ. [Checklist A–D](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md) · [Runbook cleanup](../docs/BUILD_TEST_CLEANUP.md) |

CAU-05 đã đối chiếu JUnit A088 có hash đăng ký cho cả hai vai trò.
Ca tổng hợp chỉ thấy symbol 0 tại 39, sau receipt 40 mới thấy cả hai
symbol tại 41. Fixture và Rust giữ nguyên tới A151. Ingress native
của ca đi qua `financial_request`; review source thấy guard V3 mới
ở config, và ca dùng default `None`. Ghi PASS của hai lượt A088 vào
clause này theo đúng tuple lịch sử. Quyết định về lượt chạy A151
chỉ cần nếu review cuối yêu cầu bằng chứng installed hiện hành.
[JUnit A088 và hash](../docs/upgrades/ri/convergence-v11-01-readback-receipt.json) ·
[Selector CAU-05](../tests/liquidity_q12109/test_public_depth.py#L261)

Một lần duyệt áp dụng cho các bước local ở trên trong ngân sách B6 còn lại.
Quyền đọc và ký đi theo owner/custodian thực tế. Workload mới ngoài
envelope, dữ liệu mới, thay đổi claim và RI-F first-look theo gate
riêng. Khi mọi điều kiện A–D áp dụng đã đạt, chốt exact SHA/tree sau
commit và trình một gói E cho hai workflow, sáu job CPython 3.11–3.13,
artifact/rollback, roster thực chạy và các ô Step 58 chờ CI. Đến lúc
đó mới xin duyệt push, PR hoặc dispatch. Release có quyết định riêng.
[Gate E](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)

> Tôi duyệt một lần gói chốt A–D còn lại trong Goal
> `q121-ri-oma-pre-ci-a-d`, theo phạm vi B4 và budget B6. Tự xử lý
> gap, chạy lại ca chịu ảnh hưởng, nhận và kiểm hồ sơ đã có thẩm
> quyền, nghiệm thu, cleanup và commit local. Khi A–D đạt, trình
> gói xin duyệt CI riêng trên đúng SHA/tree.

#### Tiến độ Goal B6 · A177

A177 đạt đúng một selector CAU-05 trên mỗi wheel A151, dùng ELF A090.
Đường `event_driven(...).simulate(financial_request=...)` đi qua ingress
hiện hành. Callback lúc 39 thấy `[0]`, symbol 1 nhận ở 40 và callback lúc
41 thấy `[0, 1]`. Hai JUnit mới cùng với A088 được ghim theo runtime thực
chạy. Gắn kết quả phạm vi này vào ACC-09/W01, field `/rows/274/fields/0`.
[Biên nhận A177](../docs/upgrades/q121-16/convergence-a177-cau05-received-quotes-a151.json)

Một worker, hai role được cài tuần tự trong 12,781 giây. Đã kiểm lại
21 đầu vào niêm phong. Cleanup thu hồi 87.351.296 byte và 1.828 inode.
Sổ ứng dụng giữ exit ACC-09 toàn cục, các profile khác và owner còn mở.
[Sổ Q121](../docs/upgrades/q121-16/CONVERGENCE_B6_APPLICABILITY.md)

#### Tiến độ Goal B6 · A178

Gắn biên nhận vào từng hàng Step 58, kiểm RC01–12 theo route A151,
và xác nhận OMA A172 có thể kế thừa trên các đầu vào kỹ thuật đã
kiểm. Giữ biên nhận RC05 V3 trong phạm vi lịch sử, plateau R07 theo
workload, và R04 `UNKNOWN` chờ ledger gốc hoặc quyết định bằng văn bản
đúng thẩm quyền. INT-02 còn 0/4 hồ sơ custodian. Checklist Gate E
chờ các exit A–D áp dụng và pin cuối.
[Biên nhận A178](../docs/upgrades/convergence-a178-b6-local-proof-successor.json)

### B7 · Quyết định của Bobby và gói trình Gate E

Bobby chốt dùng kết quả thực thi và oracle trong phạm vi kỹ thuật B4/B6
để trình CI. Các yêu cầu tìm hồ sơ Original của RI INT-02 và ledger
shadow đầu của Q121 R04 chuyển về điều kiện mở lại claim lịch sử.
Quyết định này cập nhật điều kiện trước Gate E nêu ở B4/B6. Các verdict
Original, quyền nguồn và signoff phát hành giữ theo sổ của từng track.
[Quyết định và biên nhận A179](../docs/upgrades/convergence-a179-modeled-technical-pre-ci.json)

| Hàng nghiệm thu trước CI | Bằng chứng và giới hạn |
| --- | --- |
| **A · Phạm vi, source và artifact** | A172 đối soát 714 ID, A178 gắn từng biên nhận và giữ đúng tuple thực chạy. Khóa source/A151 direct, sdist, rebuilt và A090 native theo hash. Chứng cứ lịch sử giữ artifact và phạm vi ban đầu. 714 là số ID đã đối soát. [A172](../docs/upgrades/convergence-a172-pre-ci-dossier.json) · [A178](../docs/upgrades/convergence-a178-b6-local-proof-successor.json) |
| **B–D · Q121** | Phạm vi kỹ thuật gồm các clause đã kiểm, với 119 ID A166 trên mỗi role, oracle lattice/parent reserve A170, receipt CAU-05 A177 và continuation/rollback A173/A175/A176 theo profile. R04 giữ các control đo thực tế và cold readback đã ghim. Lần shadow đầu giữ `UNKNOWN`. R05 `INCONCLUSIVE_BENCHMARK`, R06/R07 chỉ giữ các kết quả thành phần. Whole-phase 16.7–16.8, observed/calibration và claim hiệu năng rộng giữ điều kiện riêng. [Sổ Q121](../docs/upgrades/q121-16/CONVERGENCE_B6_APPLICABILITY.md) · [R04](../docs/upgrades/q121-16/FINAL_WORK_AND_OWNER_RECONCILIATION.md) |
| **B–D · RI** | V11-01 readback 9/9 mỗi wheel. A171 có 130 ca source-only, 4 ca chịu tác động thực chạy trên A151 mỗi role và 497 ca cùng route A090 kế thừa. A179 chạy A01/A04/A06 trên cả hai wheel A151, với oracle phí, cutoff/correction và sizing/funding theo đúng đường công khai đã kiểm. Step 58 #02 giữ phân loại RFC theo §13.3. A01/A04/A06 Original giữ `NEEDS_REPRO`, Regime Lab Original chưa xác minh. Các claim Original, signed cash/FX, population và quyền archive thực ở ngoài gói kỹ thuật này. 29 signoff phát hành vẫn `OPEN`, RI-10 `PLAN_ONLY` và RI-F zero looks. [Step 58](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md) · [A179](../docs/upgrades/convergence-a179-modeled-technical-pre-ci.json) |
| **B–D · OMA** | Review A172 giữ hiệu lực cho tới checkout có đầu vào kỹ thuật trùng khớp. Cùng A161/A162C, bằng chứng bao phủ fixed-fact, sealed feedback, restore và rollback của đúng profile mô phỏng. C1.1 `PUBLIC_PRODUCER_OPEN`, full BAR1M ngoài scope và mặc định tắt. Claim cần nguồn venue hoặc authority bên ngoài theo sổ 23 ID/10 nhóm. [Review OMA](../docs/upgrades/oma/convergence-b6-final-scope-review.json) |
| **C–D · Joint route, cleanup, pin** | Chốt dependency, ABI và import origin theo A172/A178/A179. Chứng cứ joint giữ từng fixture intent, admission, fill/phí/cash/debt, receipt và RI/APF. A179 giữ fail/skip theo raw, hai vai trò pass ba nhóm kiểm và cleanup thu hồi 87.351.296 byte, 1.828 inode. Exact commit/tree của ứng viên được đọc sau commit gói tài liệu và đưa trực tiếp trong yêu cầu duyệt E. [Hồ sơ A179](../docs/upgrades/convergence-a179-modeled-technical-pre-ci.json) |

**Phạm vi xin duyệt E.** Push đúng ứng viên lên ref hội tụ, rồi
dispatch workflow **CI** (`ci.yml`) và **Native Event API 0.4 Gate**
(`native.yml`) với `expected_commit` và `expected_tree` đã duyệt.
Cả hai dùng matrix CPython 3.11–3.13. Thu run ID, attempt, job/matrix,
checkout, raw logs, archive hash, artifact/RECORD/ELF/ABI và clean
install theo workflow. Gắn Step 58 #01/11/12/19/27/28/29 theo phép
kiểm thực chạy. Nếu hosted từ chối hai input hoặc checkout lệch pin,
dừng và đối chiếu đường chạy exact trước khi dùng kết quả. Commit và
tree thay đổi sau sửa cần trình lại pin. Merge, release và publish
giữ phê duyệt riêng.
[Gate E](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit) ·
[CI](../.github/workflows/ci.yml) · [Native Gate](../.github/workflows/native.yml)

Bobby có thể duyệt một lần theo B8 cho các pin sửa lỗi tiếp nối
và phần RI chờ CI. Khi được duyệt, B8 thay yêu cầu xin duyệt
lại từng pin trong phạm vi và điều kiện ghi tại gói đó.
[Gói B8](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#b8--gói-duyệt-một-lần-cho-gate-e-và-phần-ri-chờ-ci)

## C · Hai quyết định thiết kế và comparator OMA

### C1 · Full BAR1M

Endpoint/Q121, RI và OMA chốt ADR đầu tiên cho một cell
spot tổng hợp default-off qua event_driven và ExecutionPlan.
MinuteResolutionV1 cấp đúng vai trò trade/mark/index/FX/liability
và clock cần thiết. Giữ guard native với matcher availability
sau economic close. Client nhận report theo clock riêng.

Giữ hai variant A047 làm đối chứng. Raw parent signal-0
giá 110 đóng tại C2. A047 đọc parent, dựng event giá trade
100 rồi đặt lệnh từ timer C1+2. Ca producer thật phải giữ
**không có lệnh do parent trước C2** và tránh fill ngược vào
phút đã qua. Đăng ký một phút hoàn tất C3 tổng hợp cho ca
dương. Kiểm zero-volume, stale/missing, mutation tương lai,
cả hai feedback mode và warm/cold giữ identity. Full BAR1M
còn path nội phút, ambiguity, shared capacity, EX1/END và
reader V2 trên public route.
[Fixture và giới hạn phút](../docs/upgrades/oma/oma-12-report.md#qualified-minute-input-and-stream-projection-boundaries) ·
[Ca A047](../docs/upgrades/oma/oma-12-bar1m-route-boundary.json)

#### C1.1 · Một cell spot close-only qua producer công khai

Mục tiêu là xác minh tín hiệu parent đã đóng tạo quyết
định đúng clock và lệnh mua có thể khớp bằng dữ liệu trade
phút **sau** parent. Scope đề xuất gồm một instrument, một
account spot, dữ liệu tổng hợp, default-off. Ghim fixture
A047 và tách suffix C2–C3 thành một request có nguồn, cutoff
và đơn vị riêng. A125B xác minh phần nguồn, A128 chạy
oracle native thủ công. Producer dùng chung còn mở.

| Owner và route | Source và điều kiện chốt |
| --- | --- |
| RI/data · Chuẩn bị market | `resolve_minute_data` giữ parent A047 đóng tại C2, giá 110. `QualifiedMiniBundle.confirmed_minute_bars` xác minh lại bytes cho khoảng C2–C3. Kiểm định danh instrument/currency, role `trade_price`, `execution_observation`, price tick và quantity lot chính xác. Mark/index/FX/liability khai báo unused cho cell spot này. |
| Endpoint/Q121 · Plan và callback | `QuantBTEndpoint.event_driven` và `simulate` nhận giá trị opt-in typed. `ExecutionPlan` ghim hai nguồn, capability, quyền đọc, clock, profile và path model. `FinancialOrderContext` cung cấp parent ở clock đã đăng ký qua callback hiện có. Đối với row A047 không có receipt riêng, fixture khai báo receipt bằng availability C2. Dùng độ trễ gửi 1 ns cho ca dương. |
| Q121 native · Match, post và receipt | Adapter hiện hữu hạ C3 thành dữ liệu thanh khoản theo lot/tick. Ca dương khai báo buy limit 101 GTC, volume 3 lot và participation 1.000.000 ppm. Native ghi fill 3 lot ở 101 tại C3 và xuất report ở C3+20. Zero-volume giữ working order đến cancel/expiry theo khai báo. Số ppm này chỉ thuộc fixture C3. Không thêm callback chiến lược ở từng phút thấp hơn. |
| OMA/Q121 · Continuation và oracle | `NativeFinancialStreamSessionV2.append/checkpoint/restore` dùng chung projection. Ghim progression và trạng thái đã nhận parent. Từ chối outer plan digest sai trước nạp checkpoint. Xác minh caller state trước callback/matching. Oracle so raw order, fill, fee, cash, clock và causal identity ở single-run, warm và cold. |

Exit yêu cầu cùng fixture qua hai chế độ feedback. Cả hai
phải giữ không có lệnh parent trước C2, arrival C2+1,
không có fill tại hoặc trước C2, giá tín hiệu 110 độc lập với
fill 101 và report đúng C3+20. Đối chứng gồm zero-volume,
suffix sửa ở tương lai, source thiếu/stale/sai role, đơn vị
sai, trộn liquidity input và checkpoint sai plan.
Giữ thêm đối chứng 100.000 ppm của A047. Native tính
capacity nguyên bằng volume × ppm / 1.000.000, nên
3 lot ở 100.000 ppm cho capacity zero. Lệnh đến C2+1
đủ điều kiện xét C3 dưới GTC. Ca IOC/FOK từ chối dùng
thanh khoản của BAR đã đóng và không chờ BAR sau.
Ghim market receipt C3+20 và feedback latency không
vượt 20 ns để native `max(available + latency, receipt)`
cho đúng C3+20. Đây là clock của fixture đã khai báo.
Chạy lại test minute resolver, declared publication/warm-cold,
endpoint default và C1.1 trên hai core wheel mới. Cơ sở giữ
cùng ELF A090 khi manifest Rust và ABI không đổi. Bất kỳ
thay đổi native nào cần ghim lại roster và build.

Đề xuất envelope riêng cho C1.1 gồm một worker, 300 giây
cho lượt offline đầu, 1 GiB RSS, 192 MiB scratch và 10 MiB
lưu thêm, giữ 5 GiB và 10.000 inode dự phòng. Kiểm forecast
theo artifact/consumer thực tế trước admission. Inventory
chỉ có build scratch, hai consumer mới và fixture staging.
Giữ core wheel/sdist chính xác, ELF, log, kết quả và FAIL.
Nếu thiếu capacity hoặc xác nhận owner về route/clock,
giữ producer ở trạng thái chờ. Còn path nội phút, ambiguity, shared
capacity, EX1/END và V2 public reader sau C1.1.

**Bằng chứng nguồn A125B.** Giữ A047 nguyên bytes, parent
`signal-0` giá 110 tại C2 và receipt nguồn null. Phút C3
đăng ký riêng với giá 101, volume 3 hoặc zero và nhãn tài sản
tổng hợp ETH/SYNTH_QUOTE. Request bundle C3 gồm nhãn close
trong `[C3,C3+1)`. Grid thực thi lấy khoảng C2–C3. Mốc đến
muộn C3+5 bị từ chối ở C3. Thiếu coverage, sai role,
clock hoặc tài sản bị chặn. Composite có cả C3 nhưng
kéo parent A047 qua C3 trả `PARENT_SIGNAL_SCOPE`.

Trước shared edit, endpoint/Q121 cần xác nhận cách hạ
source close, clock và lưu parent vào request/stream hiện có.
RI/data xác nhận binding tài sản tổng hợp và quy tắc cutoff.
OMA xác nhận oracle fill và continuation. Quy ước receipt
bằng C2 chỉ áp dụng cho fixture được đăng ký. Kết quả A125B
đã xác minh dữ liệu nguồn với zero tài khoản native hoặc
strategy callback. Phép thử kế tiếp là public route và restore.
[Biên nhận A125/A125B](../docs/upgrades/oma/convergence-a125-c11-source-input.json)

**Oracle native A128.** Hai wheel giữ cùng 12 ca trên
ba nhánh capacity và hai feedback mode. C3 dương khớp
3 lot ở 101, receipt C3+20. Đối chứng 100.000 ppm và
volume zero cùng giữ 303 reserve, zero fill. Client có
cùng prefix đến C3+19. Actor dùng timer C2 và adapter
thủ công. Exit của producer còn gắn nguồn vào
`ExecutionPlan`, hạ dữ liệu vào request và warm/cold.
[Biên nhận A128](../docs/upgrades/oma/convergence-a128-c3-manual-native.json)

**Continuation A130B.** Kiểm 16 packet A090 tại C2+20
trước khi admit C3 và C3+19 sau fill/before receipt.
Warm append và cold restore ở tiến trình khác giữ
khớp caller-state, ledger, cash postings và receipt.
Giữ 8 whole V2 gốc, zero lượt chạy lại các whole
accounts. Producer cần chạy lại hai cutoff với
`ExecutionPlan` và provenance nguồn thật của route.
[Biên nhận A130/A130B](../docs/upgrades/oma/convergence-a130-c3-stream-continuation.json)

[Minute resolver](../src/quantbt/contracts/minute_resolution.py) ·
[Qualified bundle](../src/quantbt/contracts/bundle.py) ·
[ExecutionPlan](../src/quantbt/planning/models.py) ·
[Feedback adapter](../src/quantbt/backends/financial_order_adapter.py) ·
[Stream adapter](../src/quantbt/backends/financial_stream_adapter.py) ·
[Native capacity](../rust/crates/quantbt-engine/src/orders/liquidity_v1/events.rs) ·
[Native arrival eligibility](../rust/crates/quantbt-engine/src/account/carry/orders/liquidity.rs) ·
[Native receipt clock](../rust/crates/quantbt-engine/src/account/carry/orders/bar_publication.rs)

##### C1.1 · Source binding trên nhánh hội tụ

| Phần giao | Route, symbol và tiêu chí giữ |
| --- | --- |
| RI/data → Endpoint | `resolve_minute_data(..., known_at_ns=C2)` xác minh parent A047. Chiếu close 110 thành một fact dành riêng cho client qua `InformationViewV1.bind_client` và `FinancialOrderContext.information`. `InformationKind` hiện thiếu loại close của BAR. Cần thêm kind có type và kiểm từ chối trước receipt; fact tín hiệu cần nguồn riêng với feed trigger. |
| RI/data → Q121 native | `QualifiedMiniBundle.confirmed_minute_bars` xác minh suffix C2–C3 đã ghim ở C3 với role `trade_price/execution_observation`. Lower theo Decimal/lattice vào `LiquidityExecutionEvent(bar)`. Giữ assumption receipt C2/C3+20 trong fingerprint vì input có receipt null; không dùng suffix làm callback data. |
| Endpoint/Q121 → OMA | `QuantBTEndpoint.simulate` rẽ sớm ở nhánh `native_currency_v1`, từ chối trộn bar/tape input và bỏ qua resolver plan chung. Bind tùy chọn typed tại preparation của nhánh này trước `prepare_financial_action`, giữ sole authority của input. `PreparedExecutionPlanV2` hiện cần generic market/instrument handles. Giữ envelope native của `FinancialExecutionRequestV1`; bound plan thuộc Python preparation. |
| OMA/Q121 → RI readback | Dùng cùng matcher/ledger/receipt và `NativeFinancialStreamSessionV2.append/checkpoint/restore`. Ghim plan, digest nguồn và phần đã công bố cho client. Từ chối caller/plan sai trước đọc native. Oracle giữ arrival C2+1, 3@101 tại C3, report C3+20 ở hai chế độ feedback; đối chứng zero/100.000 ppm, IOC/FOK, lỗi role/unit và sửa suffix trong tương lai. |

Status `SOURCE_BINDING_READY / PUBLIC_PRODUCER_OPEN`. Các phép
A125B/A128/A130B cấp đầu vào, oracle thủ công và checkpoint trong đúng scope.
Cần Endpoint/Q121, OMA và RI/data xác nhận typed projection/plan trên lane
hội tụ trước shared producer edit. Chạy public, warm/cold, default-off và
reader gates của C1.1 trên hai core wheel đã ghim. C1.1 chưa cấp quyền với
full BAR1M, actual venue, signed RI/APF và Original.

##### C1.1 · Public producer source A180B

`QuantBTEndpoint.event_driven(...).simulate()` nhận opt-in
`market_inputs=Bar1MCloseInputsV1(...)` trên route native cash spot audit.
Producer chuẩn bị parent 110 từ nguồn đã đóng, ánh xạ UTC sang native
clock, rồi hạ phút trade sau parent vào matcher hiện có. Callback dùng
`context.parent_bar_close("ETH")` tại clock nhận. A180B đạt 17 ca
public và 269 ca tổng cộng với ELF A090. Kết quả source đã đạt,
còn phép kiểm cùng plan qua warm/cold và hai core wheel cài độc lập.
[Biên nhận A180B](../docs/upgrades/oma/convergence-a180-public-close-source.json)

A181B bổ sung warm/cold theo cùng `prepare_bar1m_close` và
`Bar1MCloseStreamV1`. Caller giữ manifest bằng JSON và packet native
riêng, rồi truyền expected digest khi khôi phục. Kết quả gồm 11 ca
stream trên source, trong đó có hai tiến trình cold tách riêng.
Exit còn phép kiểm installed trên hai core wheel của ứng viên C1.1.
[Biên nhận A181B](../docs/upgrades/oma/convergence-a181-close-stream-source.json)

A182C đạt 281/281 trên mỗi wheel. Hai tiến trình cold mỗi vai trò
xác minh đúng origin cài đặt cùng packet và caller. Đã giữ hai kết
quả không đạt của A182/A182B và dọn hết staging của lượt này. Còn
đối chiếu replay bằng đúng bytes A047/A125 đã lưu, trên cùng plan.
[Biên nhận A182C](../docs/upgrades/oma/convergence-a182c-close-stream-installed.json)

A183 hoàn tất replay trên đúng bytes A047/A125. Mỗi wheel đạt sáu
ca public, sáu ca warm và 12 restore cold. Cùng 12 packet đối ứng
trùng byte giữa hai role. C1.1 đạt exit local theo oracle của cell
spot một phút. Full BAR1M tiếp tục qua scope nhiều phút, path nội
phút, ambiguity, shared capacity, risk và các route đã ghi trong guide.
[Biên nhận A183](../docs/upgrades/oma/convergence-a183-c11-retained-fixtures.json)

### C2 · Nautilus SRC-07 và VAL-02

Đề xuất runner fixture-only dùng public BacktestEngine
Nautilus với tape IOC SHA
0773c47577c70524045ac8d5a9cf8bf25f08e239e0fbbfd21af44be82f49a62d.
Quote ask/bid tại 9/29, IOC tại 10/30, sell reduce-only.
Oracle hai fill ±1 BTC tại 100 USDT, phí 0,018 USDT mỗi fill,
terminal NAV 999,964 USDT và position/reserve về zero.
Ghi first divergence ở side, giá, clock, phí và posting.
Facade candle dùng vertex/settlement pulse. Đăng ký tape
riêng nếu chọn so qua facade đó.

PyPI công bố wheel NautilusTrader 1.230.0 CPython 3.12
x86-64 theo LGPL-3.0-or-later, SHA
8f4ff2e8af10e93ed643496eb62999b00558085f0e0bff17fc76e08809ba91b9,
với attestation đến source commit
`8160730c7c550480b0a439fb11086a4c4de15f0b`. Wheel có
182.608.916 byte theo pin metadata. Repo hiện có pin public
source và tape QuantBT. Cần artifact thật, kiểm SHA, RECORD,
runtime/deps và quyền sử dụng trong scope comparator.

Với kho local 542.302.208 byte ở checkpoint A123, giữ thêm
wheel cần 724.911.124 byte trước log và archive CI, vượt
trần 640 MiB. Ưu tiên một bản lưu có quyền và đúng hash
từ custodian. Nếu tải bản public để chạy, đề xuất trần
832 MiB để giữ cả wheel, 112 MiB dành cho CI và các receipt.
Chốt forecast scratch cài đặt và dependencies trước tải.
OMA và reviewer ký scope kết quả sau khi đối chiếu hai phía.
[Wheel và attestation trên PyPI](https://pypi.org/project/nautilus_trader/1.230.0/#files) ·
[Tag nguồn](https://github.com/nautechsystems/nautilus_trader/releases/tag/v1.230.0) ·
[Sổ comparator và trace QuantBT](../docs/upgrades/oma/oma-12-owner-gate-audit.json)

Đọc danh mục ZIP của wheel đã ghim ngày 02-12-2026 cho thấy 764
member và 579.936.175 byte khi giải nén. Bản wheel nguyên và bản cài
cần tối thiểu 762.545.091 byte trước dependencies và log. Headroom
trên dự phòng 5 GiB của workspace lúc rà khoảng 470 MB. C2 cần
thêm dung lượng hoặc một cặp wheel/site đúng pin và có quyền sử dụng.

A187 đo thêm danh mục sáu dependency còn thiếu theo `uv.lock`.
Tổng archive chính xác là 237.699.207 byte. Danh mục ZIP dự báo
758.992.896 byte file block khi cài, gộp thành tối thiểu 996.692.103
byte trước staging, log và thư mục.
Số trống lúc chốt C1.3 là 5.721.239.552 byte, dư 352.530.432 byte
trên sàn 5 GiB. Danh mục đang xem xét gồm 26 Cargo test executable
có thể relink của A043 và bốn consumer site cũ A060/A070, tổng
585.396.224 byte theo hardlink. Ngay cả khi toàn bộ danh mục này
đủ điều kiện dọn, forecast vẫn thiếu 58.765.447 byte trước staging.
Các đường dẫn vẫn được giữ theo custody hiện hành.

Runner đối chứng IOC đã qua kiểm cú pháp và ghim tape,
wheel SHA, RECORD, import origin, lifecycle, thời điểm, phí và cash.
Lượt này chỉ đọc danh mục từ URL đã ghim, chưa tải wheel hay chạy
Nautilus. Ghim forecast `22e36fd650c5c8446e451e4a4db506946242c2c3736643025ae8502aaf523463`
và runner `2042b6402f10a0b2a15637a4b31dcf8976051043e06afa907c08e2b08cf15266`.
[Wheel PyPI](https://pypi.org/project/nautilus_trader/1.230.0/#files) ·
[Runbook cleanup](../docs/BUILD_TEST_CLEANUP.md)

#### Kết quả A194–A194D

A194 dừng khi tải, giữ 84.934.656 byte đầu cùng receipt lỗi.
A194B lấy phần còn lại theo đoạn HTTPS đã ghim, xác minh bảy
wheel và RECORD, rồi chạy NautilusTrader 1.230.0. Trên tape
L2 một phía, BUY nhận ACK ở +10 mà không có fill. SELL
reduce-only bị từ chối ở +30. Mã trong wheel yêu cầu cả bid
và ask trước khi fill model đọc depth. Giữ kết quả phân kỳ
của đúng tape gốc.

A194C/A194D dùng cùng hai nguồn với mỗi bên thêm một lot ở
giá cách một tick trên phía đối diện. Hai bản chạy đều khớp
1 BTC tại giá 100 USDT ở +10 và −1 BTC tại cùng giá ở +30,
phí 0,018 USDT mỗi fill, vị thế và reserve về zero, NAV
999,964 USDT. Depth bổ sung không bị khớp. Lượt QuantBT qua
probe public A021 trên core/native gốc cho cùng financial
trace sau khi áp dụng nguồn hai phía. Chứng cứ áp dụng cho
IOC mô phỏng trong phạm vi này. Venue, tier margin và các
profile lifecycle rộng vẫn theo cổng riêng. Giữ đủ bảy wheel,
các raw result và lỗi. Xóa site riêng sau kiểm host và hash.
[Biên nhận C2](../docs/upgrades/oma/convergence-a194-nautilus-ioc-differential.json)

## Câu duyệt phần local

> Tôi duyệt phần A của gói này, trần 640 MiB và tối đa
> 16 MiB phát sinh cho lượt local trên A090. Làm trọn các
> lane synthetic đủ điều kiện, tự sửa và chạy lại trong
> scope, cleanup, commit và báo cáo phần chưa đạt cùng
> chứng cứ. Giữ các gate dữ liệu, R05, RI-F, thiết kế
> producer, Nautilus, CI và release theo Goal.

Khi A–D của Goal đạt, trình gói E với SHA/tree cuối,
dispositions có chữ ký và hai workflow. Sau duyệt riêng,
theo dõi sáu job CPython 3.11–3.13 đến terminal và đối
chiếu archive theo đúng run và attempt.
[Cổng E](QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)
