# Goal quantbt-ag431-440

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag431-440),
[S1–S3](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s123) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK ngay, giữ nguyên job và đầu vào đã xếp hàng. Tiếp tục đến
[AG430](QUANTBT_AG_ROLLING_R426_R430_VI.md). Ưu tiên các RETEST đã
nhận cho AG401–405, 406, 407, 409 trước khi chạy AG431. Đọc lại hai
REVIEW về IM, thứ tự khai báo, gross và quyền dùng mark. Mỗi lần làm
lại giữ ID cũ và attempt riêng. Khi gặp giới hạn profile, lưu guard
và lý do PARTIAL rồi đi tiếp phần độc lập. Bàn giao ngay từng vòng,
không đợi đủ gói, không chờ Codex duyệt lại giữa các vòng.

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

## AG431–435 · Khớp lệnh và thời gian hiệu lực

| ID | Đầu vào và điều kiện nhận |
|---|---|
| AG431 | test_bar1m_rational_frontier.py và AG410/413. Đổi AMEND từ tăng limit sang hạ lệnh bán từ 101 xuống 100 trên đoạn tăng. Trên dải tổng hợp của AG413, High 200100 hoặc 200099, hiệu lực tại 99.999, 100.000, 100.001 ns sau Open. Phân biệt chạm lệnh cũ với cơ hội đầu tiên sau sửa. Tính bằng Fraction, lưu revision, tick khớp, locked, seal, ID và cash theo callback. Giữ guard dải mặc định. |
| AG432 | test_owned_amend_trigger_boundary.py và test_owned_stop_gap_recovery.py. Sau SL 5 lot đã khớp 2 qua gap, dời đúng một lot capacity từ bar hồi sang bar kế, giữ tổng bằng 3. Hai Open hồi khác nhau và đều vượt TP cũ. Xen amend nới stop trong lúc chờ. So phí 1/256 và slippage 312,5 bps theo từng lát, owner, child và phần còn lại với đối chứng không amend. Phản chiếu long/short trên V4/V5. |
| AG433 | test_modeled_amend_business_ack.py. Dùng quote t16 microstep 0 hoặc 4 và ACK effective t16 microstep 3. Thay riêng received_at của ACK qua thời điểm client nhận fill cuối. Kiểm revision có hiệu lực, 49 so với 53, thứ tự quan sát từng report, hold và realized. So isolated và pooled, accepted với rejected. Dời receipt không được viết lại fill vật lý. |
| AG434 | test_oma_bar1m_intraminute_funding.py. Với mark 81, entry 10 ở 100, vốn 200, không phí, kiểm bill 1, 2, 3 bằng rate hợp lệ và depth 0, 1, 3 tại giá 82. Tính trước tiền, buffer và MM theo profile, không áp nguyên số 4 lot của fixture. Riêng bill 2, trước giảm kỳ vọng equity 16 và MM 16,2. Dời receipt giữ nguyên fixing và quyền giảm. Kiểm cả ca entry sau entitlement. |
| AG435 | test_group_amend_reconciliation.py. Cố định last=4, chuyển first giữa 1, 2 và 3. Đặt receipt report cũ sát hai phía của receipt nhóm sau khi sửa sang revision 3. Tách nhánh còn treo với nhánh đã cancel. Tính paid = 99 × first + 89 × (4 − first) + 1, hold theo revision hiện hành khi không có fill thêm. Sai revision thành viên cuối phải không để lại một nửa correction. |

## AG436–440 · Tài khoản và portfolio

| ID | Đầu vào và điều kiện nhận |
|---|---|
| AG436 | test_spot_protection_clock.py. Giao dịch bán có economic t10, base fee điều chỉnh available t19, nhận t28. Thay riêng thời điểm mua bù qua t9, t10, t11, giữ cash cuối đối chứng. Tại t10 ghi nguồn thứ tự có thẩm quyền hoặc guard. Phân biệt quyền sở hữu lúc bán với tiền có sẵn lúc sửa. Kiểm partial, số correction thực và restore trước và sau t19. |
| AG437 | test_financial_owned_spot_packages_native.py. Package 92 bán hai lát 1 lot ở 90 rồi 104. Đổi riêng giá lát sau sang 103 và 105. Tại t27, t28, t29 kiểm pending obligation, close clock, phí từng fill và closed_count, giữ nguyên package 91. Với cả hai lát được khớp, net của 92 lần lượt là −10, −9, −8 theo giá tăng dần. So shared và tách ví theo quyền thực của profile. |
| AG438 | tests/test_mac_p07_portfolio_market_authority.py. Portfolio direct và prepared với A thiếu giá ở mốc thứ ba, B có giá mới. So thiếu hàng với NaN giữ calendar chung. Dùng target_weight của A sát điểm không đổi số lot sau lượng tử hóa, B cần giảm về 0. Kiểm turnover, khớp cả nhóm hay từ chối, tuyệt đối không khớp A bằng giá carry. Thay giá B ở mốc cuối, kiểm prefix và hoán vị thứ tự cột. |
| AG439 | tests/test_mac_p08_shared_account_authority.py. Conditional joint risk A +4 và B −4, giá vốn 100, vốn 200. Cho hai Open bất lợi đối xứng 100 − d và 100 + d với d bằng 23, 24, 25. Tính equity 200 − 8d và gross 800, MM 8. Đối chiếu chính sách tại bằng ngưỡng, chỉ đổi râu sau Open và thứ tự cột. Tách fill, closeout, phí, deficit và thời điểm chấm dứt. Giữ đối chứng không breach với râu an toàn. |
| AG440 | test_financial_funded_revision_clock.py và test_financial_correction_reporting.py. Với cùng timestamp khả dụng, đổi ordinal correction qua fixing, sau đó chỉ dời thời điểm nhận correction qua mốc báo cáo. Đối chiếu episode, entitlement, phí, số tiền gross/net và trạng thái trước/sau. Giữ bản đọc cũ qua serialize, kiểm lại ID và bất biến lịch sử. Nếu dùng nguồn cố định, ghi rõ phạm vi bộ đọc. Không tính thành replay khớp lệnh. |

## Bàn giao

Ghi START, READY, PARTIAL hoặc FINDING theo ID vào CHANNEL.md. Gửi
repro tối thiểu ngay khi có sai khác, chỉ rõ bước đầu lệch và giữ dữ
liệu cả hai vai trò. Chạy check_ready.py với JUnit, workload 1:1,
trace và manifest niêm phong. Đánh dấu PRELIMINARY đến khi Codex tự
xác minh. Sau AG435 và AG440 tổng hợp từng yêu cầu, giả thuyết chưa
đạt và nguyên nhân. Đọc CHANNEL sau mỗi lần nộp và trước DONE, tiếp
tục phiếu mới đã giao nếu có.
