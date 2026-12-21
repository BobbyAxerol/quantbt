# Goal quantbt-ag451-455

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag451-455),
[S1–S3](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s123) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK rồi hoàn tất [AG446–450](QUANTBT_AG_ROLLING_R441_R450_VI.md)
và các lần kiểm lại đang chạy. Bàn giao từng ID qua CHANNEL ngay
khi niêm phong. Phân biệt bằng chứng lịch sử với ứng viên mới.
Không đổi job đã xếp hàng. Khi có guard, lưu đúng loại và mã lỗi.
Khi có mismatch, lưu ca đỏ tối thiểu và tiếp tục phần độc lập.

## Cách chạy và bằng chứng

- AG giữ worktree ag-audit-79-85 tại 04e38c7, tools 43fbdf6, hai
  bản cài direct và rebuilt a535935, ELF c5c9d637. Kiểm import origin,
  hash và helper trước mỗi lượt, Python 3.12 -I -B. Không lấy module
  từ cây causal để chạy với wheel AG. Đường dẫn test dưới đây tính từ
  tests/q12116 của AG trừ nơi ghi khác.
- Chỉ ghi test mới tại tests/q12116 và evidence tại .maturin/ag-audit
  theo quy trình AG325, liên lạc qua CHANNEL.md bằng flock. Codex giữ
  việc sửa runtime, kiểm ứng viên và commit. Không sửa Git, host, dữ
  liệu hay pipeline. CI, push và phát hành vẫn dừng.
- Một worker, một yêu cầu chạy hoặc chờ qua primus-build. Dùng quick
  cho fixture ngắn đã biết đủ dư dưới 768 MiB, probe cho lượt nhỏ,
  check cho suite vừa. Không chạy chồng hay thay đổi tiến trình.
  Chờ 5 phút thì báo BLOCKED kèm lane, thời gian và lý do, tiếp tục
  chuẩn bị dữ liệu tổng hợp và phép tính độc lập. Giữ nguyên job đó.
- Mỗi vòng dự toán 1 GiB tăng thêm, kiểm trước dung lượng và inode,
  chừa 5 GiB và 100.000 inode. Kiểm kê scratch trước khi chạy, chỉ
  dọn mục tái tạo được đã ngừng dùng. Giữ hash, log lỗi, nguồn, môi
  trường hiện dùng và artifact. Đính kèm chênh lệch thực sau cleanup.
- Trước từng vòng ghi ba giả thuyết và công thức dự đoán trên đầu vào.
  Kiểm request thực với upgrade/ag_cases và các attempt có sẵn. Trùng
  thì dẫn ID và hash cũ, chuyển sang nhiễu mới có thể đổi kết quả.
  Tách số cấu hình kinh tế, số checkpoint, ID test, guard và hồi quy.
  Dùng số nguyên, Decimal hoặc Fraction ở biên. Không suy quyết định
  dự kiến từ fill thực. So theo chuỗi đầy đủ, giữ nhiều fill cùng ID.
- Mỗi vòng có đối chứng hai phía của biên, một thay đổi chỉ ở tương lai
  và một phép thử âm. Khi có thể, đổi đồng thời got và exp rồi gọi lại
  oracle độc lập. Thử warm và cold trước và sau receipt cho route hỗ trợ.
  Tách kết quả controller, bộ đọc, prepare và engine. So Python/Rust
  hoặc hai feedback trong phần hợp đồng chung, giữ riêng clock V4 và V5.
  Ghi chính xác tầng từ chối và ca hợp lệ sát nhất khi không có capability.

## AG451–455 · So chéo quyền khớp, lịch và tiền

| ID | Đầu vào, oracle và điều kiện nhận |
|---|---|
| AG451 | tests/test_mac_p07_portfolio_market_authority.py. Ba mã A B C cùng giá 100, mua mỗi mã 1 lot ở t1. Tại t2 chỉ B có bar, B thoát, t3 chỉ C có bar, C thoát. t4 cả ba có giá, A thoát ở 100, B và C giá 60 hoặc 120. So lịch explicit đủ mốc với lịch suy ra, đổi symbols, timezone và hàng rỗng. Vốn 1000, không phí. Kết quả đúng trên lịch đủ là NAV 1000 và turnover 0,300,100,100,100. a535935 có thể mất bar theo mã đầu, đây là AG438 đã biết, tách riêng nếu thấy lỗi mới. |
| AG452 | test_hedge_bar1m.py. Hai lệnh cover 2 lot ở 75 cùng tranh 3 lot. Cancel lệnh thứ nhất hiệu lực COVER_TOUCH ±1 ns và đúng tick. Trước touch chỉ lệnh sau lấy 2 lot. Nếu chạm trước cancel thì lệnh đầu lấy 2 và lệnh sau lấy 1. So thêm đảo ID không đổi giờ, phí từng fill, Short còn lại, cash từ 996 cộng 35 mỗi lot trừ 2 mỗi fill. Cả hai feedback, warm và cold. |
| AG453 | test_oco_capacity_replacement.py. Sau khi vào 4 lot, một IOC giảm 1 ở bar trước. REPLACE TP bằng FOK 3 hoặc 4 ở bar kế. Capacity 2, 3, 4. So tồn thực 3 với lượng yêu cầu, kiểm luật reduce-only, quyền còn lại của stop và depth cho peer. Phân biệt FOK bị từ chối với FOK được giảm lượng hợp lệ theo contract. Cả hai phía, V4/V5, Python/Rust. |
| AG454 | test_order_funding_collisions.py. Với hai phía, đổi rate hiệu chỉnh về đúng rate gốc, rồi đi qua 0. Giữ phí maker âm và trường hợp phí dương. Đối chiếu delta theo lots đã chốt, không có bút toán tiền dư khi delta bằng 0. Kiểm prefix trước khi nhận báo cáo, cold tại t24 hoặc frontier hợp lệ gần nhất. |
| AG455 | test_shared_ioc_capacity_clock.py. Volume 3 hoặc 8, chuyển fee cố định 1 sang 2, dịch mốc quyết định thứ hai từ trước payment sang sau payment trong khi receipt còn muộn. Với t12 thử ngưỡng 20 × volume + 2 + volume × charge + 202 và hai phía ±1. Đổi thứ tự hai market, so phí thực, hold, IM, funding và phân bổ A/B. Tính lại ngưỡng theo contract nếu phí reserve khác phí thực. |

## Bàn giao

Ghi START, READY, PARTIAL hoặc FINDING theo ID vào CHANNEL.md. Gửi
repro tối thiểu ngay khi có sai khác, chỉ rõ bước đầu lệch và giữ dữ
liệu cả hai vai trò. Chạy check_ready.py với JUnit, workload 1:1,
trace và manifest niêm phong. Đánh dấu PRELIMINARY đến khi Codex tự
xác minh. Sau AG455 tổng hợp từng yêu cầu, giả thuyết chưa
đạt và nguyên nhân. Đọc CHANNEL sau mỗi lần nộp và trước DONE, tiếp
tục phiếu mới đã giao nếu có.
