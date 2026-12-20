# Antigravity · Goal quantbt-ag306-315

Chạy sau khi AG296–305 ghi DONE tổng, đã giải quyết REVIEW và nhận
ASSIGNED. Không bỏ qua gói còn đang chạy. Dùng [hợp đồng bàn giao](QUANTBT_AG_ROLLING_R296_R305_VI.md),
[quy tắc chung](QUANTBT_AG_ROLLING_R236_R255_VI.md), [kế hoạch](implement.md),
AGENTS.md và cleanup của hai worktree. Đọc tài liệu liên kết ở bản
trong upgrade của nhánh causal. Trong ../ag-coordination-79-85 dùng
GOAL_AG306_315_VI.md và CHANNEL.md có flock. AG giữ worktree 04e38c7,
runtime a535935, tools 43fbdf6 trên 4d060b0. Cài hai bản riêng từ wheel
direct và sdist đã dựng, ELF c5c9d637. Fixture tổng hợp offline, một
worker primus-build, probe nếu dưới 1 GiB, check khi cần. Chờ hơn
5 phút báo vào kênh. Dự phòng 5 GiB và 100.000 inode, tối đa 1 GiB
đĩa tăng thêm mỗi vòng. Không build lại, sửa Git, sửa runtime, dùng dữ
liệu ngoài, chạy CI hay phát hành.

## Cách nghiệm thu

Ghi START từng gói. Trước mỗi vòng, chốt ba giả thuyết và chỉ ra
khác biệt với ca cũ trong cả hai worktree. Thêm biến thể có thể làm
đổi quyết định và một control bỏ đúng tác nhân đó. Nếu chỉ thay seed
hoặc dùng lại fixture, tính hồi quy. Kiểm từng thời điểm qua ledger
độc lập. Thay sai một trường của kết quả thật và yêu cầu bộ so báo
đúng sai lệch đầu tiên. Giữ mọi attempt, ghi FINDING ngay khi tái hiện.
Nếu thiếu capability, kiểm lỗi contract rồi ghi PARTIAL cho phần ghép.
Khi có khác biệt, chỉ tạm dừng ID phụ thuộc. Dùng schema gói trước với
rounds_ag306_310 và rounds_ag311_315. Mỗi ID phải có đúng một dòng
workload, JUnit, trace, origin, hash thật của artifact và bản sao test.
Ghi cleanup, seal, DONE từng gói. Đi tiếp gói hai trừ khi có HOLD.
Sau DONE tổng, đọc kênh và nối phiếu ASSIGNED tiếp theo nếu có.
Codex kiểm lại và phụ trách mọi commit.

## AG306–310 · Khớp lệnh

Q121 giữ lifecycle và depth. OMA giữ quy tắc kích hoạt. Các module
dưới tests/q12116 của worktree AG là điểm xuất phát.

| ID | Phép phân biệt và oracle |
|---|---|
| AG306 | test_chase_cancel_authority.py. Child tái sử dụng ID sau khi lệnh trước đã terminal. Cancel cũ đến sau ACK mới. Ghép một partial trên child mới rồi kiểm theo generation, phí và hạn mức còn lại khi BBO đảo chiều. |
| AG307 | test_chase_revision_races.py. Hai lần amend cùng giá, lần đầu giảm, lần hai tăng. Print xen giữa hai hiệu lực. Đảo riêng thứ tự ACK và so FIFO đối với peer đến sau lần giảm, trước lần tăng. |
| AG308 | test_hedge_pool_maker_transition.py. Hai lệnh cùng mức giá qua reset book, một lệnh đã khớp taker. Chia print vừa đủ thành hai phần qua reset. Đối chiếu lot external đứng trước, maker/taker fee và cap của từng chủ. |
| AG309 | test_hedge_bar1m_risk_touch.py. Mark mới đủ hạn nhưng FX cũ hết hạn đúng lúc chạm TP. Đảo vai trò hai nguồn, dịch 1 ns và so bracket với GTC. Kiểm không dùng điểm tương lai và receipt sau seal ở cả hai feedback. |
| AG310 | test_hedge_pool_close_rights.py. Hai ví có cùng side, một ví đã giảm ngoài lệnh đang bay. IOC thiếu đúng một lot thẩm quyền dù còn depth. Kiểm lệnh của ví kia còn được dùng bao nhiêu và phí thực qua restore. |

## AG311–315 · Kế toán và readback

Q121 giữ posting. Portfolio giữ vốn từng chủ. RI giữ clock của kết quả.

| ID | Phép phân biệt và oracle |
|---|---|
| AG311 | test_cross_symbol_bid_reentry.py. Lệnh maker khớp dở được sửa khi giao dịch mã khác vừa đổi bậc phí. Thử giao dịch mã khác bị từ chối, kiểm không đổi volume tích lũy hoặc thứ tự lệnh vì lần thử thất bại. |
| AG312 | test_spot_bid_transfer_revisions.py. Tách một khoản chuyển vốn thành hai phần quanh lúc tăng lượng. Đẩy receipt muộn nhưng giữ hiệu lực. So từng ví, phần held và lần retry ngay sau đó. |
| AG313 | test_order_funding_collisions.py. Lệnh trailing thoát thành hai phần. Sửa bill đầu khi phần hai đã đóng, rồi đảo chiều. Đổi clock nhận qua lần mở mới. So từng kỳ entitlement, từng bút toán và episode. |
| AG314 | test_hedge_pool_gtc_ladder.py. Hai mức chờ cùng ví, phí trên fill mức thứ nhất làm phần dư thiếu một đơn vị tiền. Một chủ khác đủ vốn. Đối chiếu release theo thứ tự, lượng của từng giá và tiền từng chủ. |
| AG315 | test_simultaneous_funding_report.py. Hai khoản lớn trái dấu xen các khoản nhỏ ở hai kỳ. Dùng Decimal so số dư trên từng cutoff, đổi thứ tự mã rồi đọc lại report hai lần. Không suy từ NAV cuối rằng mọi khoản đã đúng. |
