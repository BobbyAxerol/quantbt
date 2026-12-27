# AG · Kiểm độc lập tỷ lệ thắng WR01–WR08

Bobby giao AG toàn bộ phần kiểm độc lập. Codex nhận từng biên bản, kiểm
oracle, chạy lại trên ứng viên, xử lý lỗi và commit. ACK qua CHANNEL ngay.
Giữ job và hàng đợi hiện tại. Sau lô B đang chạy, ưu tiên WR01–WR08 rồi
tiếp tục ID còn lại của AG606–645. Không chờ Codex. WR05 và WR06 chính là
AG602-B và AG604-B, chỉ chạy và đếm một lần. Không tạo thêm vòng trùng.

Từ causal-execution-conformance đọc [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#wr01-08),
[Reporting V1](../docs/metrics/REPORTING_CONTRACT_V1.md),
[cách đọc kết quả](../docs/metrics/PUBLIC_REPORTING.md) và
[quy trình AG626–645](QUANTBT_AG_ROLLING_R626_R645_VI.md).
Các link trong bản sao kênh chung tính từ bản tại upgrade.

- Áp dụng quy tắc AG626–645 về provenance, một worker, primus-build,
  kiểm kê và dọn scratch riêng, 1 GiB mỗi vòng, dự phòng 5 GiB và
  100.000 inode. Không dừng tiến trình, không đổi Git, runtime, host,
  CI hay phát hành. Chỉ ghi test và evidence trong worktree AG cùng
  dòng bàn giao vào CHANNEL bằng flock. Không dùng lẫn môi trường.
- Hai bản cài AG a535935 là đối chứng trước sửa. Tái lập đỏ trên bản
  cũ là bằng chứng hữu ích. Giữ JUnit đỏ, ghi FINDING, đừng đổi đáp
  án để pass. Không suy lỗi còn trên ứng viên từ bản cũ. Nêu đề xuất
  sửa và test tối thiểu kèm kết quả. Dùng ID WR01–04, AG602-B,
  AG604-B, WR07–08. Nếu runner đòi ID số dùng AG646–649, AG602-B,
  AG604-B, AG650–651 tương ứng và ghi liên kết ID trong CHANNEL.
- Trước mỗi lượt ghi giả thuyết và tính độc lập theo đơn vị tiền,
  Fraction hoặc Decimal. So từng posting, vị thế, số lượng đóng,
  mẫu số, thắng/hòa/thua và tỷ lệ. Ghi clock, mã instrument, account,
  nguồn phí và dấu funding, không suy đáp án từ báo cáo. Đảo một yếu
  tố tại biên và thử âm làm sai kết quả. Không đếm lại test trùng.
  Tách engine thực, facts ghi sẵn và reducer. Nếu hợp đồng không hỗ
  trợ, ghi guard và đối chứng hợp lệ sát nhất, tiếp tục ngay.

| ID | Ca chính và điều kiện nghiệm thu |
|---|---|
| WR01 | V4 Rust audit, orders và strategy. Đối chứng 6 lot gộp hoặc 6 lần vào cùng giá rồi thoát một lần, long 93→94 và short 91→90. Phí suất 1/(entry+exit), trên và dưới một bước. Thêm tổ hợp giá và cách chia khác tự tìm, nêu sai số theo tổng phí ghi nhận. NAV giống nhau chưa đủ. |
| WR02 | FillReplay và intrabar. Đóng một phần lời rồi phần còn lại lỗ hoặc còn mở, phí chia nhỏ và rebate. Dời riêng receipt cuối. Chỉ tính một episode khi về flat, kiểm cả trường hợp không có mẫu. |
| WR03 | Đảo qua zero với tỷ lệ bất đối xứng 3:1, 1:7 và một chân rất nhỏ. Tách phí hoặc rebate theo hai phần thực, đổi thứ tự long và short. So với đóng và mở tách riêng cùng tiền phí. |
| WR04 | Funding và correction hai dấu trước và sau flat, thay một chi tiết ở tương lai. So bản restore với chạy liền, kiểm khoản nhỏ giữa hai dòng lớn bù nhau và ngưỡng hòa được khai báo. |
| WR05 = AG602-B | Dời riêng receipt thứ hai qua cutoff, isolated và cross. +135 và −106 cho tỷ lệ 1/1 rồi 1/2. Kiểm claim đã trả nhưng chưa nhận và thời điểm công bố thực. |
| WR06 = AG604-B | Đổi conversion_delay trước/sau cutoff, hai tiền tệ và cả hai phía. Đối soát FX từng action. Thiếu basis phải chặn, không dùng mark tương lai hoặc đưa action chưa hoàn tất vào mẫu. |
| WR07 | Một campaign nhiều chân, một action hòa và một action còn mở. So win rate theo episode, theo action và theo kỳ kể cả 0, khác 0. Kiểm grouping, shared adjustment, tỷ lệ gộp theo tổng số mẫu và tránh trung bình phần trăm từng alpha. |
| WR08 | Kiểm báo cáo public, archive và đọc lại sau restore theo capability. Giữ ngưỡng hòa mặc định và ngưỡng cấu hình. Kiểm mẫu rỗng, thiếu ledger, truncated, NAV dương nhưng trade thua, đúng hiển thị tỷ lệ và phần trăm. |

Gửi từng ID qua CHANNEL ngay sau niêm phong. Ghi READY, FINDING hoặc
PARTIAL, SHA nguồn, manifest, đường dẫn, số ca, JUnit, hash test/helper,
trace, counterexample tối thiểu, giới hạn, cleanup và ID kế. Tách lỗi
fixture khỏi sai lệch runtime. Nếu chờ 5 phút báo lane và lý do. Đọc
kênh sau mỗi ID. Không dừng khi bàn giao một lô.
