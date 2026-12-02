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
oracles báo cáo và bốn đối chứng lỗi. Giữ bằng chứng riêng cho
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
[Sổ owner của cả ba nhánh](../docs/upgrades/convergence-owner-evidence-join.json)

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

Custodian cấp đường dẫn wheel NautilusTrader 1.230.0 CPython
3.12 x86-64, SHA
8f4ff2e8af10e93ed643496eb62999b00558085f0e0bff17fc76e08809ba91b9,
source/toolchain/deps/RECORD và quyền dùng. Wheel có
182.608.916 byte. Ưu tiên artifact đủ quyền đã lưu một bản
tại custodian. Chốt nơi giữ và envelope riêng nếu cần thêm
bản lưu. OMA và reviewer ký scope sau khi kiểm quyền và
đối chiếu hai phía.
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
