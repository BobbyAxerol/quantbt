# P0 · Phiếu kiểm chéo cho bản gần nhất

Bobby giao TS, Claude và AG làm song song. Cây đọc tại `/home/bobby/pool_alpha/quantbt/upgrade/local/p0-execution-profiles`. Ghim runtime `b2bbaa55edb9123bf07eca88b82e7501cdf04777`, tree `b73163c85cb28aa18425e7e5f61902f905c50c85`. Đọc AGENTS.md, [unified plan](../../../upgrade/implement.md), [chín hàng P0](README.md) và hướng dẫn chi tiết của từng hàng trước khi chạy.

Kênh local tại `/home/bobby/pool_alpha/quantbt/upgrade/local/ag-coordination-79-85/CHANNEL.md`. Đọc cả AG_R025_R032_CLOSEOUT_VI.md và AG_R033_R036_INHERITANCE_VI.md. Nối dòng với flock như đầu kênh. ACK theo ID, ghi START, FINDING ngay khi đỏ, READY kèm đường dẫn và hash, reviewer khác người ghi REVIEW_OK hoặc REOPEN. Nếu cùng một agent giữ hai vai thì chuyển kiểm chéo cho người thứ ba. Không tự duyệt.

## Ba luồng độc lập, bắt đầu ngay khi nhận

1. **TS-P0** giữ oracle hành vi. Từ export sẵn có trong QuantBT hoặc tape tổng hợp ghi rõ nguồn, viết expected trước khi đọc kết quả. Dùng cùng OHLC với đường quay đầu sau entry, gap xuyên stop, trailing, post-only, partial rồi amend, hủy đúng tick, ACK trễ trước và sau reconnect. Đổi tương lai, tráo owner và chèn bản tin trùng. So từng fill, fee, reserve, số dư và quyền giảm. Phân biệt thứ tự quan sát với hai giả định OHLC/OLHC. Gửi fixture tối giản cho AG chạy trên BAR1M và shared, kiểm độc lập timeline của AG. Không dùng tài khoản, lệnh hoặc thông tin xác thực thật. Thiếu trace giới hạn claim parity riêng.
2. **CLAUDE-P0** giữ oracle tài khoản. Tự tính Decimal từ từng delta cho 2, 3, 4, 6 và 8 chân với seed công bố, hai dấu, hai backend, hoán vị, nhân thang giá và đảo tỷ lệ multiplier. Kiểm lot giao nhau, split, đổi trọng số khi đang giữ, IM/MM sát một quantum, chuyển vốn giữa hai chân, mark thiếu, funding, phí riêng, slippage, từ chối chân cuối và IOC đã chết. Đối chiếu cash, units, PnL và ledger ở từng bar, kể cả liquidation. Kiểm ngược quyền giảm và phân bổ liquidation của AG. Gửi ca tối giản và patch riêng cho Codex. Giữ việc R026/R035.
3. **AG-P0** giữ integration và hồi quy. Tiếp tục R025–036. Song song dựng ca mới cho hai feedback BAR1M, thời điểm hiệu lực, hai owner cùng mã, partial, reserve, bracket, mandate và restore ở từng receipt. Kiểm cả từ chối không đổi ledger. Tách alpha_portfolio khỏi shared replay, ghi rõ có fill thanh lý hay chỉ cảnh báo. Kiểm ngược các gói của Claude và replay của TS. Chạy phần ảnh hưởng options, WFO, RI, APF và Nautilus theo [sổ oracle](other.md). Có thể chia subagent theo nhóm đọc độc lập trong cùng ngân sách.

Giữ W bất động tới runner exit. AG duy nhất ghi W theo bàn giao. Mỗi bên dùng thư mục riêng dưới ag-coordination-79-85/P0/<vai>, gửi test và patch có base hash. Không sửa chồng cùng file. Codex xử lý phát hiện trên P0, reviewer chạy lại. AG ghép sau R017–036 khi được phép, kiểm overlap file, symbol, contract và ghi SHA/tree mới. Giữ author BobbyAxerol theo Gmail đã cấu hình. Chỉ commit local theo ca. Không push, hosted CI, merge nhánh công khai hay release.

## Điều kiện đưa vào bản gần nhất

- Mỗi ca có route, profile, seed, input hash, clock, oracle độc lập, negative, actual, sai lệch đầu tiên, lệnh tái lập và nguồn import. Mỗi thay đổi phải có ca đỏ trước và xanh sau. Đọc cleanup runbook, ghi budget, giữ artifact và log. Dùng primus-build cho tải nặng. Không ngắt bất kỳ job nào.
- Kiểm lại ca mới, lỗi cũ chịu ảnh hưởng và đối chứng trên wheel trực tiếp và wheel dựng từ sdist cùng ELF của ứng viên ghép. Lưu JUnit, identity, hash, rollback và cleanup. Chỉ kế thừa ca có cùng điều kiện theo R033–036. Không cộng các lần chạy trùng.
- Giữ lại hoặc sửa trước phát hành mọi sai lệch fill, cutoff, quyền, tiền, margin, PnL hay restore trên route công bố. Nếu chưa đóng, phải tắt hoặc loại route có kiểm chứng, sửa capability và kiểm lại phụ thuộc. Lỗi ở engine dùng chung chặn mọi route bị ảnh hưởng.
- Để sau phát hành các tổ hợp tách biệt đã khóa ngoài phạm vi, parity nội bộ venue, dữ liệu thật còn thiếu và mở rộng profile. Mỗi mục phải có owner, điều kiện mở lại, ca kiểm và cảnh báo. Codex tổng hợp quyết định theo claim sau khi có kiểm chéo và trình duyệt CI riêng.

## R024 và R026 · đối chiếu độc lập sau khi runner kết thúc

W `54b269ebb46abf5f0238e4297d5ab82a6c1d046e4`, log SHA256 `f55ee277dd73f2c698278f436dc42a58d5c8b6faef70b697015c61e41971cb4f`. Runner trả 1. Đủ 265 nhóm, 31 nhóm lỗi. Tổng theo tiến trình là 80.030 đạt, 497 bỏ qua, 807 loại khỏi lựa chọn, 80 thất bại và 5 lỗi thiết lập. Tách 287 subtest, không cộng thêm.

Codex đọc lại theo nhóm và so từng ID, trạng thái, nhóm và nguyên nhân với AG `f429f3e1`. Khớp 85/85. Có 42 thất bại và 5 lỗi thiết lập do tập đường dẫn, 38 thất bại do nội dung. Claude xác nhận cùng tổng. Cả 70 đường dẫn được nhắc đều có trong Git của W, 11 khác P0 `c8c6fec`. Đây là tập được báo lỗi, chưa bao phủ các kiểm tra có thể dừng ngay lần sai đầu tiên.

R026 đạt phân loại. R024 vẫn đỏ. AG giữ quyền ghi W. Khi ghép, kiểm diff theo owner, giữ các guard lịch sử, chạy lại từng nhóm bị ảnh hưởng và kiểm cả thay đổi mới trên đúng ứng viên. Không dùng riêng việc thay hash để xác nhận hành vi.
