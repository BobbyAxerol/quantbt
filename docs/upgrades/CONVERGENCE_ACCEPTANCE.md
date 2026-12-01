# Kế hoạch nghiệm thu hội tụ Q121, RI và OMA

Nhánh hội tụ `integration/q121-ri-oma-convergence` giữ một bộ source và
artifact cho nghiệm thu chung. Ba upgrade giữ toàn bộ phase, scope và
owner của guide. Đợt này dùng các fixture tổng hợp và artifact offline
đã bàn giao. Merge vào nhánh hội tụ local và kiểm lại các hợp đồng bị ảnh
hưởng theo phê duyệt của maintainer. CI chung là bước sau nghiệm thu.

| Đầu vào | SHA ghim và phần việc |
| --- | --- |
| Nền hội tụ | `22545c7086d8a59201a7c5bcb30df0f630e6c2d0`, gồm baseline `/147` và fixture feedback đã sửa. Đây là điểm rollback source. |
| Q121 | Source `f6b01513d70c09423b1c2ae1e4a4f9fd10edcd9d` và handoff `95d467914721b0887dee7b7c2bc7e8ccb8298007`. Producer sở hữu paid-expiry `/148`, ledger, clocks, ABI và schema checkpoint. |
| RI | Source `a4d7722fd30a43cc68e7bd373487e5c7b3a36645` và handoff `30009583637c4f3cf89c252e0e8a3cbc9f5808f4`. RI/APF sở hữu evidence membership, cutoff, archive và readback. |
| OMA | Runtime `4b5be4da5fd9b612eb0823a5a7d572475fa09432` và báo cáo `26aaa56b7b255959d66ad6f214b5994dd6e8f61e`. OMA sở hữu policy opt-in, feedback và phép thử kinh tế theo profile. |

[Bàn giao Q121](q121-16/Q121_CONVERGENCE_HANDOFF.md) ·
[Bàn giao RI](ri/RI_CONVERGENCE_HANDOFF.md) ·
[Rà soát OMA](oma/oma-12-report.md#three-branch-integration-and-release-readiness)

## Trình tự và điều kiện chốt

1. **Ghim và ghép source.** Q121 trước, tiếp nhận handoff RI rồi OMA.
   Hai conflict Q121 trong `financial_replay.py` và
   `test_product_order_expiry.py` được xử lý ở `1ae13bd`. Giữ kiểm tra
   authority trước native import, ưu tiên pooled-cross, các capability
   OMA và ID của ma trận 12 ca. Ma trận cài spy để xác nhận thời điểm từ
   chối. Dormant claim được thêm ở cuối enum durable. Feedback và policy
   identity của OMA vẫn có mặt trong adapter đã ghép. RI handoff ở
   `8503f0d`, OMA handoff ở `7f45dbb`.
2. **Kiểm thử trên đúng artifact.** Build native một lần và dùng chung cho
   hai môi trường cài độc lập. So core trực tiếp với wheel dựng từ sdist,
   ghim tập file đóng gói, origin, phiên bản và SHA core/sdist/native/ELF.
   Dùng ba nhóm rà soát song song cho Q121, RI và OMA. Các build và bài
   chạy đo chung sử dụng một worker để kết quả và dung lượng có thể so sánh.
3. **Chạy hồi quy và bàn giao checkpoint.** Q121 chạy paid-expiry, guard,
   funding, working orders, receipt-only và ba Rust suite. OMA chạy quota,
   tiered margin, risk, feedback, slot, bracket, package, BAR1M hữu hạn và
   API/default. RI chạy late cutoff, cash, membership, archive và Mode 4.
   Kiểm cùng một luồng native từ admission, sổ cái và report đến
   readback RI/APF. Dùng checkpoint gốc đã niêm phong và checkpoint mới;
   xác minh legacy seeded và ranh giới checkpoint slot cũ riêng. Khoá
   roster trước khi chạy, giữ tất cả FAIL và chạy lại phần sửa trên SHA mới.
4. **Kiểm tra trước CI.** Chạy canonical layout, generated inventories,
   architecture, portable links, Rust fmt và Clippy theo workflow. Báo cáo
   lỗi kế thừa và lỗi xuất hiện trên source ghép theo từng gate. Tạo một
   receipt có SHA, exact artifact, số test, review độc lập, tài nguyên,
   nguồn bằng chứng và owner cho từng gap.
5. **CI và quyết định chứng nhận.** Chạy CI chung trên đúng ứng viên khi
   các exit đã duyệt đạt và phạm vi chứng nhận đủ bằng chứng. Các nhóm
   còn mở gồm Q121-16.7/16.8, 29 signoff RI và 23 hàng cần authority OMA.
   Giữ RI-10 production `PLAN_ONLY` và RI-F ở zero looks cho đến gate tương
   ứng. Handoff cũ chứng minh đúng tuple của nó. Phiên bản, merge nhánh
   bảo vệ, tag và publication theo quyết định release riêng.

## Budget và cleanup trước thực thi

Một worker và một Cargo job. Scratch tối đa 3 GiB, Cargo target tối đa
1,5 GiB mỗi target, RSS native tối đa 2,5 GiB, 5 GiB free và 10.000 inodes
dự phòng. Giữ tối đa 96 MiB bằng chứng mới ngoài scratch. Log và runner
ở `.maturin/convergence-148/attempt-001/`. Inventory dọn chỉ gồm các path
do đợt này tạo dưới `scratch/`: native build/output/import, Cargo test,
core/sdist/rebuilt, hai site cài đặt và cache/tệp pytest tạm. Giữ wheel,
sdist, raw packet, JUnit, log, source và các công cụ offline. Kiểm PID,
đường dẫn, bytes, inodes và hash trước/sau cleanup theo runbook.

[Runbook cleanup](../BUILD_TEST_CLEANUP.md#before-a-run) ·
[Quy trình CI và release](../release_packaging.md#release-preparation-checklist)

## Nghiệm thu local trên `9550a02`

Đợt này có SHA source `9550a02fc4fada6be89c16929c16e93c268072bd`, tree
`133b0c0b8784c06c0651fc502168839dd338a02b`. Hai core wheel giống từng
byte và cài trong hai target độc lập. Native ELF là
`47ce72e792da6992cb20da5092cd1f75daae4c68292ac05ab998ea58149b48e0`.
Ba subagent rà phần giao Q121/RI/OMA. Lượt rà artifact đối chiếu 842
thành phần Python với source, wheel, sdist và cả hai nơi cài.

| Chặng | Kết quả trên tuple ghép |
| --- | --- |
| Source và cặp installed | 179 ID đạt từ source, 1.105 trên direct, 540 trên rebuilt. Nhóm producer direct đạt 179 ca gồm 12 ca guard trước native import. Các role có roster đã ghi trong receipt. |
| Native Rust | 1.096 đạt và 12 ignored qua engine, product lifecycle và recorded orders. |
| Q121 → OMA → RI/APF | Cả hai vai trò xác nhận 16 ca từ chối authority, zero bare bypass và zero native dispatch trong probe. Cutoff 17/18/23/24/35 trả về 0/1/1/2/3 event. Quota theo clock và bốn ca margin sau phí khớp. |
| Restore và rollback | Hai ca paid-expiry `/148`, bốn ca `/146–147` và checkpoint seeded OMA khôi phục trên mỗi role. Checkpoint slot mới khôi phục, root slot thử nghiệm OMA `/122` bị từ chối theo danh tính. Rollback cài lại cặp hội tụ `/147` và khôi phục bốn checkpoint tương thích. |
| RI rerun | Lượt hỗn hợp đầu giữ 17 lỗi do fixture archive thay package namespace trong lúc collection. Rerun giữ đủ 631 ID, gồm 501 đạt trên mỗi installed role và 130 đạt trong tiến trình archive source riêng. |
| Cleanup | 175 PID host được rà, chênh lệch free `+880148480` byte và `+11056` inodes. Scratch đã thu hồi. Giữ cặp wheel, sdist, FAILED logs và bằng chứng nguồn. |

Native build kết thúc với exit 0. Lượt giữ wheel đầu thiếu thư mục cha
của artifact. Lượt giữ lại dùng chính wheel từ lần build đó và niêm
phong biên nhận lỗi ban đầu. [Biên nhận chạy chung](convergence-148-receipt.json)

Tiền CI trên `9550a02` đạt canonical layout, native/product inventory,
kiến trúc, governance, Phase78 promotion inventory và Native A5. Public
API inventory và đường dẫn tài liệu cần đồng bộ. Rustfmt báo 284 file;
Clippy strict dừng ở 133 lỗi của `quantbt-engine`. CI từ xa là 0 lượt.
Chứng nhận đầy đủ còn cần Q121-16.7/16.8, RI 29 signoff và OMA 23 mục
authority đã đăng ký. Test mô phỏng cash và membership đã chạy. Receipt
signed account thực, Original, BAR1M đủ producer và scope định danh vẫn
theo cổng từng owner.

## Chuẩn bị CI sau nghiệm thu local

- Sinh lại inventory từ 571 export hiện hành và chạy lại `--check` đạt.
- Sửa đường dẫn ở 24 tài liệu. Có 207 link được đưa về dạng relative và
  62 địa chỉ custody local được giữ nguyên dưới dạng text. Chạy lại
  `tools/check_docs_links.py` đạt.
- Bộ chia test CI chạy riêng 14 file dùng source namespace. Kết quả của
  17 ca kiểm bộ chia đạt. Danh sách và thứ tự file giữ nguyên trên ba
  profile `ci-core`, `release` và `native`. `ci-core` có 1.445 file,
  `release` 1.502 file và `native` 57 file.
- `src`, `rust` và đầu vào build của cặp wheel giữ cùng nội dung với
  `9550a02`. Công cụ chia test được kiểm riêng trên bản đã sửa. Lượt
  kiểm lại và cleanup có biên nhận dưới
  `.maturin/convergence-148/ci-docs-prep/`, với SHA-256 lần lượt
  `c9f1ce6f099d0c86c48fa09b9bb311685af5075f76f54962149d481623c50437`
  và `37dc0a36cd109fff1979149c302c265c51f81c38de83314444e067fb924fc16c`.

Hai cổng kỹ thuật còn chặn CI là workspace Rustfmt và strict Clippy.
Q121/native sở hữu phạm vi formatter và lint của producer. Q121, OMA
và owner của generator cần xác nhận các sửa đổi động tới visibility,
enum/layout, codec hay generated output trước khi đóng cổng. Chạy lại
đúng workflow và kiểm equivalence của artifact sau các sửa đổi này.
Các biên nhận authority của owner tiếp tục quyết định phạm vi chứng
nhận theo mục nghiệm thu ở trên.
