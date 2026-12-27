# Goal quantbt-ag441-450

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag441-450),
[S1–S3](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s123) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK ngay. Giữ các job hiện tại, xong [AG440](QUANTBT_AG_ROLLING_R431_R440_VI.md)
thì nối tiếp. Đọc REVIEW AG403 và AG406 để sửa guard trong attempt
riêng. Không lặp lại ca AG417 mà Codex đã kiểm. Nếu một giả thuyết
thiếu capability, ghi PARTIAL và ca đối chứng gần nhất rồi gửi ngay,
tiếp tục ID khác. Không cần chờ Codex giữa hai lượt.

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

## AG441–445 · Tranh quyền khớp và bảo vệ vị thế

| ID | Phép thử và kết quả cần kiểm |
|---|---|
| AG441 | test_gap_stop_competition.py. Hai STOP_LIMIT cùng trigger 96 và limit 95. Long 5, FOK 3 trước IOC 2. Open 95 với 2, 3, 4 lot. Dự kiến chia 0/2, 3/0, 3/1. Đảo thứ tự và đảo phía. Giữ một GTC chỉ có cơ hội tại bar sau để bắt rò depth. Kiểm working trước và sau, cash, phí. |
| AG442 | test_gap_owner_liquidation.py. Chia 10 lot thành 3 và 7, gap 19 tick. Vốn ban đầu bằng 190 cộng MM tại Open cộng phí vào và nhiễu −1/256, 0, +1/256. Đổi depth qua 6, 7, 8 và chỉ đổi râu sau Open. Tách closeout khỏi stop của từng owner và đo deficit, phí, NAV tại Open và lúc seal. |
| AG443 | test_trailing_reversal_reset.py. Đảo chiều, anchor 102, khoảng cách mới 4, Open cuối 105, 106, 107 theo quy ước trước phản chiếu. Tách chạm bằng giá, gap và không chạm. Đổi riêng khoảng cách của trail cũ sao cho không thoát trước lúc đảo. So hai path khi cực trị thuận không dời thêm anchor. |
| AG444 | test_reopen_stop_checkpoint.py. Sau khi STOP_LIMIT kích hoạt nhưng chưa marketable, cho giá chạm đúng limit với capacity 0 rồi 1. Chèn REPLACE bị từ chối, sau đó CANCEL qua ID có hiệu lực. Restore trước trigger, sau từ chối và sau partial. Đối chiếu alias, lượng dư, journal và không cho phần đã hủy sống lại. |
| AG445 | test_bar1m_later_placement.py. Dời thời điểm placement sau sang trước, bằng và sau đúng mốc retry IOC một ns. Giữ nguyên tick đầu và tổng depth, chỉ dời một lot từ retry sang phút sau. Đối chiếu trigger, phí, locked và từng callback qua hai feedback. Tách mọi trường hợp agenda không cho phép. |

## AG446–450 · Tiền khả dụng, phí và báo cáo

| ID | Phép thử và kết quả cần kiểm |
|---|---|
| AG446 | test_shared_ioc_capacity_clock.py. Volume 4 và 9. Quyết định thứ hai t11, t12, t13, tiền funding t10, receipt t22. Kiểm ngưỡng vốn 20 × volume + 1 + volume × charge + 201 với nhiễu ±1, charge ±1. Đảo market, so tiền kinh tế, quyền biết và attribution. |
| AG447 | test_sibling_fee_priority.py. Chia cùng tổng lượng đã commit thành hai print không đều và đảo thứ tự kích thước. Đặt threshold ngay dưới, bằng và trên tổng notional của prefix. Giữ snapshot lặp riêng. Kiểm fee từng fill và lúc rebate trở thành khả dụng. |
| AG448 | test_order_funding_collisions.py. Tổng 5 lot, hai phía, entitlement đến sát payment t19. Cho payment và correction đến client cách nhau 0 hoặc 1 ns khi hợp lệ. Cắt phiên hai phía của từng receipt. So tiền thực, số lot tại fixing, cash đã biết và khoản chênh do correction, tránh tính hai lần qua restore. |
| AG449 | test_spot_fee_debt_frontier.py. Đổi quyền dùng rebate bằng cách tách grant kế thành hai lượng. Chọn ví vừa thiếu một đơn vị, vừa đủ và dư một sau liability. So quote và depth trong phần chung, kiểm base, quote, payable, phí và lượng grant bị từ chối. |
| AG450 | test_owned_partial_priority.py. Hai owner trùng tên nhóm. Cho chốt lời partial rồi AMEND một phía và CANCEL phía kia ở cùng cutoff. Đảo thứ tự gửi với depth 1 và 2. Kiểm lượng bảo vệ không vượt tồn mỗi chủ, phí, tiền, quyền OCO và lệnh còn treo. Thêm control nhóm khác tên. |

## Bàn giao

Ghi START, READY, PARTIAL hoặc FINDING theo ID vào CHANNEL.md. Gửi
repro tối thiểu ngay khi có sai khác, chỉ rõ bước đầu lệch và giữ dữ
liệu cả hai vai trò. Chạy check_ready.py với JUnit, workload 1:1,
trace và manifest niêm phong. Đánh dấu PRELIMINARY đến khi Codex tự
xác minh. Sau AG445 và AG450 tổng hợp từng yêu cầu, giả thuyết chưa
đạt và nguyên nhân. Đọc CHANNEL sau mỗi lần nộp và trước DONE, tiếp
tục phiếu mới đã giao nếu có.
