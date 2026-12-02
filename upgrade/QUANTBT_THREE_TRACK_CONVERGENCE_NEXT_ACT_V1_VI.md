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
