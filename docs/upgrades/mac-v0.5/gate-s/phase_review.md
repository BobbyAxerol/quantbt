# MAC V0.5 · Gate S · Hồ sơ trình duyệt

**Bobby đã duyệt Gate S và mở P07–P08 ngày 10/12/2026.** Ứng viên `de3a63d`, tree
`f211c2445699c02afc1b5f599751f4862fb06804`. Wheel trực tiếp và wheel
dựng từ sdist có cùng hash core `6a0bbb49…` và ELF `493d7c50…`.
Mỗi bản cài có **2.003 ca pytest riêng biệt đạt**, thêm **72 ca order
archive, 8 ca BTC 1m, 10 ca R4 identity, 2 ca R4 triangle và 4 ca
QuantLib**. Kiểm cấu trúc V0.3 nối đủ 37 nhóm gate với từng bằng chứng
thực thi. [Receipt cuối Gate S](receipt.json) · [Phê duyệt Gate S](exit_review.json)

Goal `mac-v05-standalone-gate-s` ghim phạm vi 37 nhóm nghiệm thu P00–P06
trong ma trận Bobby đã duyệt. Các phase P02–P06 có kết quả installed
hai vai trò, ledger/trace hoặc ca từ chối theo profile, đối chiếu
source và biên nhận cleanup. Candidate runtime dùng đúng bản sửa
P05 `40294e5`.
[Ma trận P00](../p00/scope.json) ·
[Guide Gate S](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#12-p06--standalone-specialized-routes-gate-s)

| Phase | Mốc phạm vi | Receipt |
| --- | --- | --- |
| P00 | Scope và route inventory đã duyệt. Kết quả dựng và pair/ABI được đọc lại trên ứng viên cuối. | [Intake](../p00/intake.json) |
| P01 | Exit Bobby đã duyệt. R4 ID/funding và phí được chạy lại với exact package. | [Exit](../p01/exit_review.json) |
| P02 | Sizing, lot, multiplier, fee/cash, cutoff, reset và prepared parity. | [P02](../p02/phase_review.md) |
| P03 | V2 prepared reactive, V3 retirement, V4/V5 chronology, intrabar và BAR1M. | [P03](../p03/phase_review.md) |
| P04 | Vòng đời order, depth/fee, reserve, cancel/replace, OCO và rollback FOK. | [P04](../p04/phase_review.md) |
| P05 | Guard scalar/WFO, funding, FX và tiền native, margin, partial closeout và restore theo profile. | [P05](../p05/phase_review.md) |
| P06 | DCA, inverse/delivery, cash options, packages và atomic/điều kiện từ chối. | [P06](../p06/phase_review.md) |

## Kết quả đối chiếu lại

- Input và replay giữ đúng cặp ID cạnh `2^53`. R4 ghi funding 9
  với NAV 990,25. PF01 trên đường public dùng multiplier 10 và nhận
  0,1 hợp đồng, NAV 2.001.
- Tape BTCUSDT 1m 1.440 nến giữ đúng 8 ca archive mỗi vai trò.
  Ca V4 giữ giá vào/ra 60.000,6 / 58.071,4 tại Open, còn V5 giữ
  59.948,8 / 58.133,1 tại Close. Đổi suffix đã đăng ký giữ prefix.
- Tập order lưu trữ có 36 vector standalone. So Python/Rust theo
  fill clock/phase/qty/price và cash/NAV thực. Hai backend chạy đủ
  72/72 ca trên mỗi bản cài. Cổng portfolio conditional
  giữ 60 vector riêng cho P08.
- Các nhóm ca P05/P06 dùng chính artifact của bước đối chiếu lại.
  P06 có QuantLib 1.44 và archive triangle riêng cho từng vai trò cài.

## Tài nguyên và bàn giao

Các lượt nặng chạy qua `primus-build` và inventory theo phase. Peak
RSS theo worker là 683.428 KiB. Các lượt cleanup P02–P06 và Gate S
thu hồi **833.470.464 byte**. File log và artifact giữ đúng SHA-256.
Biên nhận chi tiết ghi node ID/JUnit theo role, evidence của oracle và
trạng thái cổng. Các công việc ngoài phạm vi đi theo ma trận đã duyệt.
[Binding chi tiết](../../../../.maturin/mac-v05/gate-s/final/qualification.json) ·
[Kiểm cấu trúc](../../../../.maturin/mac-v05/gate-s/final/archived-gate-structural.json) ·
[Cleanup cuối](../../../../.maturin/mac-v05/gate-s/final/cleanup.json)

## Phạm vi còn lại

Gate S áp dụng cho các tuple standalone đã đăng ký. Queue, latency,
tài khoản thật, IV surface và parity venue đi theo từng claim đã
ghim. BAR1M sử dụng opt-in và giữ giả định OHLC/OLHC theo profile.
DCA static legacy vẫn có cảnh báo safety chờ sau khi exit flat.
P07 và Gate P đánh giá multi-symbol và shared account. CI hosted
và release có gate riêng.

Rollback local dùng cặp wheel P01 đã niêm phong. Với prepared handle
cũ tạo từ timestamps có đơn vị ngoài ns, dựng lại từ nguồn đã ghim.
Dùng scope, local receipt và artifact manifests để đối chiếu lại khi
đổi candidate.
[Receipt cuối Gate S](receipt.json)
