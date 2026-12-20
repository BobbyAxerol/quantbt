# Antigravity · Goal quantbt-ag196-215

Bobby duyệt 20 vòng AG196–215 ngày 20-12-2026. AG160–195 đã ACCEPTED.
Dùng một phiên Antigravity, bốn gói liên tiếp. Bắt đầu tại AG196, dừng
sau AG215. Giữ CI, push và phát hành tạm dừng. Codex nhận bằng chứng,
kiểm độc lập, xử lý lỗi tái hiện và commit local theo quyền đã giao.

## Điều phối và nguồn chuẩn

- Thư mục chung `/home/bobby/pool_alpha/quantbt/upgrade/local/ag-coordination-79-85`.
  Đọc CHANNEL.md, GOAL_AG196_215_VI.md và bảng artifact trong
  CANDIDATE_AG81B_a535935.md. Chỉ kế thừa pin, quy tắc an toàn và cách
  cài. Các mốc dừng, roster và lệnh chạy lịch sử đã hết hiệu lực.
- Từ thư mục chung, mở `../causal-execution-conformance` ở 10297aa
  hoặc hậu duệ chỉ đổi test và tài liệu. Đọc AGENTS.md, docs/BUILD_TEST_CLEANUP.md,
  upgrade/implement.md mục AG196–215, upgrade/QUANTBT_AG_INDEPENDENT_AUDIT_R79_R85_VI.md
  và mục nghiệm thu AG160–195 trong upgrade/QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md.
  Đọc hướng dẫn của worktree AG và phần guide liên quan trước mỗi gói.
- Chỉ ghi test mới `tests/q12116/test_ag_rNNN_*.py` và evidence riêng
  `.maturin/ag-audit/rNNN/attempt-NNN` trong `../ag-audit-79-85` ở
  `04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb`. Chỉ ghi nối CHANNEL.md
  trong thư mục chung. Không sửa test cũ, runtime, seal, plan hoặc Git.
  Không stage, commit, build lại, chạy optimizer, truy cập dữ liệu riêng,
  holdout, tài khoản hoặc giao dịch. Chỉ dùng fixture tổng hợp offline.
- Pin runtime `a535935052fe936a25c5f3919a95e93abe332eeb`, tree
  `27dcb993f907d6bd9f4946db35a3416c1ebba722`. Cài riêng hai target
  offline direct và rebuilt từ sdist, native cùng ELF c5c9d637.
  Dùng Python 3.12 -I -B. Đối chiếu origin, wheel, ELF, manifest Rust,
  helper và tools với pin. Không import runtime từ worktree test.
- Dùng `primus-build --lane probe --wait --` nếu dưới 1 GiB RAM, lane
  check nếu cần thêm. Một worker, BLAS/OMP/NUMBA một luồng. Báo chờ
  quá 5 phút. Kiểm byte, inode, slot và lập inventory trước mỗi vòng.
  Tăng tối đa 1 GiB đĩa mỗi vòng kể cả scratch dùng chung, giữ trống
  5 GiB và 100.000 inode. Chỉ dọn scratch được kiểm kê, ignored, tái tạo
  được, không còn dùng. Ghi cleanup và kiểm lại hash trước khi seal.
  Giữ log lỗi, JUnit, fixture, artifact, báo cáo và toàn bộ attempt.
  Nếu dùng chung target, ghi owner các vòng và cleanup cuối gói.

## Bốn gói chạy cuốn chiếu

Đọc lại CHANNEL trước mỗi vòng, lúc nối phiên và sau DONE. Khóa flock
độc quyền trên chính CHANNEL.md, kiểm lại trạng thái trong khóa trước
khi thêm dòng đúng mẫu. Một START của AG mỗi gói. Nếu bị ngắt, kiểm
owner đã dừng, ghi RESUME theo ID đầu tiên chưa xong, tạo attempt mới.
Không giữ khóa hay slot khi chờ. Xử lý REVIEW, HOLD, RETEST theo phạm vi.
Báo BLOCKED khi sai pin, có nguy cơ ghi đè hoặc chưa xác định quyền ghi.
Không thay pin. Sau DONE gói trước nhận gói kế ngay, không chờ ACCEPTED.
Sau gói bốn kiểm các yêu cầu bổ sung còn mở, ghi DONE tổng rồi dừng.
Không tự mở AG216. File chung không thể tự bật một phiên đã tắt.

### AG196–200 · Danh sách giao dịch và lệnh đang sống

Tham khảo tests/test_mac_p08_shared_account_authority.py và
tests/q12116/test_portfolio_allocation_causality.py. Phân biệt membership
phía strategy, quyền order tại venue và membership phía RI. Ghi riêng
hành vi do strategy gửi cancel và hành vi engine tự áp dụng.

| ID | Tình huống và tiêu chí kiểm |
|---|---|
| AG196 | A rời danh sách trong lúc BUY GTC 5 lot đã khớp 2. Giữ nguyên market đang giao dịch. Dịch riêng receipt thông báo ra trước, cùng và sau tick chạm phần dư. So với A vẫn là thành viên và tách cả trường hợp không gửi cancel. Kiểm lot, reserve, NAV và clock đầu tiên được phép phản ứng. |
| AG197 | A ra rồi vào lại trước ACK hủy. Gửi intent mới cùng nhãn strategy nhưng khác order ID, sau đó ACK cũ tới. Kiểm revision, owner và quyền dùng tiền của từng lệnh qua replay chồng lấn. Đối chứng phát lại đúng ID và payload xung đột. |
| AG198 | Khi bỏ A còn tồn kho, thay danh sách [A,B] thành [B,C] rồi đảo thứ tự cột, giữ mapping instrument ổn định. Cho A và C cùng giá nhưng multiplier khác nhau. Đối chiếu direct và prepared, phí và vị thế từng mã. Kiểm cache cũ phải bị từ chối hoặc bind lại đúng contract. |
| AG199 | Rút A khỏi tập được mở mới khi còn bracket bảo vệ vị thế. Tại phút tiếp theo chỉ một chân chạm. Thử khớp giảm tồn và ý định tăng mới đồng thời. Kiểm quyền bảo vệ, lượng được đóng và sibling qua restore. Không đồng nhất rời universe với hủy toàn bộ tại sàn. |
| AG200 | A mất quyền mở lệnh nhưng vẫn có vị thế và bill funding. Chỉ dời mark A qua ngưỡng stale một đơn vị và giữ B có giá. Kiểm quyền định giá, NAV, nghĩa vụ funding, mẫu số và cutoff khi A trở lại. Không bỏ lỗ của A khỏi tài khoản vì bộ lọc tín hiệu. |

### AG201–205 · Nhiều alpha và quyền sử dụng vốn

Bắt đầu từ tests/test_mac_p10_capital.py, tests/test_mac_p10_capital_session.py
và tests/q12116/test_shared_capital_pressure.py. Đối chiếu claim với cash vật lý,
ghi rõ route nào chỉ kiểm controller.

| ID | Tình huống và tiêu chí kiểm |
|---|---|
| AG201 | A và B trả vốn ở cùng frontier để cấp cho C thiếu một đơn vị. Một receipt bị trễ và được gửi lại. Đảo riêng thứ tự đến so với priority đã khai báo. Dựng claim và treasury sau từng chuyển, kiểm C không được tiêu grant chưa xác nhận. |
| AG202 | Khóa quyền A giữa lúc order đã partial và lúc request tăng lượng tới nơi. Cho một fill cũ đến trễ. Kiểm quyền tăng, giảm và hủy riêng, xác nhận fill cũ vẫn được quy đúng chủ và chỉ nhả phần dư thực. |
| AG203 | Ba alpha đổi mandate A sang B rồi về A trong khi callback cũ của A vẫn giữ version đầu. Thử gửi lại grant, order và recall cũ sau cold restore. So với yêu cầu cùng payload nhưng version mới, xác định ca no-op và ca stale. |
| AG204 | Trong lúc chờ C lấy vốn, tài khoản có withdrawal đã xác nhận và rebate chưa nhận. Đặt giá trị rút sát phần treasury tự do ±1 quantum. Kiểm deficit, quyền cấp mới, claim đã cấp và số dư sau khi rebate tới. Giữ riêng sự kiện tiền ngoài với PnL. |
| AG205 | Hai alpha dùng chung mã và side, giá vốn khác nhau. Một chủ thoát một phần trong khi bên kia tăng đúng lượng đó. Kiểm gross fill, phí, realized và inventory từng chủ so với sổ NET. Đảo priority và thử gửi lại fill sau restart. Nêu rõ nếu route chỉ hỗ trợ hai tập mã rời. |

### AG206–210 · Khớp nội bar và giới hạn thanh khoản

Đọc docs/ohlcv_execution.md, tests/q12116/test_armed_limit_amend_priority.py
và tests/q12116/test_minute_quota_gap.py. Không dùng lại fixture cũ chỉ đổi tên.

| ID | Tình huống và tiêu chí kiểm |
|---|---|
| AG206 | Hai đường tick có cùng OHLC, cùng High trước Low nhưng khác lần quay về limit sau activation. Cho stop-limit short, TP đã qua trước entry và SL chỉ chạm đúng biên. Dựng điểm hợp lệ đầu tiên bằng tay, so V4/V5 trong đoạn có cùng thời điểm active. Không coi hai path OHLC là biên lợi nhuận. |
| AG207 | BAR1M qua biên hai nến cha, phút cuối khớp một phần, phút đầu kế tiếp gap xuyên stop và thiếu một lot volume. Dịch riêng receipt qua close. Kiểm không dùng quota phút cũ lần hai, không mất phần bảo vệ khi đổi parent, warm/cold và cả hai feedback. |
| AG208 | Hai lệnh OCO cùng phía, một chân đã partial. Cancel/replace chân kia với một revision bị từ chối, sau đó giá quay lại tick đầu. So với replace hợp lệ và không replace, kiểm sibling, lot cap, phí và trạng thái residual theo policy xác định trước. |
| AG209 | FOK quét ba mức có một mức vừa bị lệnh trước tiêu thụ, sau đó IOC đối ứng và một post-only mới. Tách thiếu một lot, đủ lot nhưng thiếu đúng một đơn vị phí, đủ cả hai. So depth, tiền giữ và quyền queue sau lần thất bại với timeline không có FOK. |
| AG210 | NautilusTrader thực và QuantBT trên chuỗi quote có cùng timestamp nhưng sequence khác, trailing đã kích hoạt trước gap. Dịch riêng quote xác lập watermark qua yêu cầu cancel. Đối chiếu clock, side, spread và giá thực thi ở semantics chung. Tách lỗi thứ tự khỏi mô hình L1/L2 và chính sách trigger. |

### AG211–215 · Thanh lý, bút toán và khôi phục

Dùng tests/q12116/test_funding_interest_midnight.py và
tests/q12116/test_option_hedge_funding_receipt.py làm đối chứng đã có.

| ID | Tình huống và tiêu chí kiểm |
|---|---|
| AG211 | Cross pool hai mã. Một lệnh reduce-only đang chờ ACK khớp một phần ngay trước IOC thanh lý. Dịch đúng một sequence với mark không đổi. Tính lại shortfall sau fill thực, chặn đóng vượt tồn và kiểm depth còn lại giữa hai mandate. |
| AG212 | Hedge cùng mã. Correction cho kỳ funding trước khi đóng một phía tới sau khi phía ấy mở lại với lot khác. Đổi riêng side của entitlement gốc và kiểm attribution, phí, MM, tiền chung và duplicate sau restore. Không gán bill theo vị thế hiện tại. |
| AG213 | Cash có khoản nợ được tính lãi và một reserve chờ giải phóng. Giữ ngày kinh tế, chỉ dịch release ACK qua rollover. So từng quantum principal, lãi, spendable và thứ tự debit khi cash vừa đủ. Tách local interest operation và receipt phía client. |
| AG214 | Quyền chọn đáo hạn còn claim trả từng phần. Thử correction của fixing khi đã trả một phần, cùng lúc bên hedge trả phí đồng khác có FX tới trễ. Kiểm claim còn lại, guard revision, giá trị quy đổi và quyền đọc báo cáo tại từng mốc. Không thay correction bằng payoff dựng tay. |
| AG215 | Chọn ca rủi ro nhất AG196–214, ghép thêm một sự kiện mới có oracle số. Phát lại qua hai route có chung hợp đồng, ngắt tại từng cursor được hỗ trợ, phát lại chồng lấn một receipt. Dựng sổ độc lập, so archive và live replay tại từng prefix. Tiêm một sai lệch vào từng trường để định vị divergence đầu tiên. |

## Điều kiện bàn giao

1. Mỗi vòng chốt trước ít nhất ba giả thuyết có thể bác bỏ, timeline,
   seed, route, signature, capability và oracle độc lập bằng số nguyên
   hoặc Decimal. Không dùng chính kết quả engine để chọn giá trị mong đợi.
   Ghi khác biệt với AG160–195 và các test Codex đã có. Tách ca mới,
   ca hồi quy và số lần chạy. Không tính thêm ID chỉ vì đổi wheel.
2. Kiểm âm bằng cách đổi đầu ra thật qua cùng comparator. So theo từng
   order, lot, ví, phí, side, cash, NAV và clock liên quan. Không chấp
   nhận exception chung, chọn một trong nhiều đáp án theo output hoặc
   so hai backend mà không có oracle. Nếu thiếu capability, ghi rõ phần
   chưa kiểm, kiểm guard chính xác và ca hợp lệ gần nhất. Không lấy halt,
   expiry hoặc membership RI làm bằng chứng dynamic universe với GTC.
3. Ghi FINDING ngay với repro nhỏ nhất, pin, expected, actual và divergence
   đầu tiên. Các ca độc lập tiếp tục. Phân loại runtime, fixture, khác
   contract, thiếu capability và thiếu dữ liệu. Mỗi vòng có dòng READY,
   NO_REPRO hoặc FINDING, link report và nợ còn mở. Giữ nguyên lần lỗi.
4. Mỗi gói ghi coverage.json theo schema AG191–195, keys rounds_ag196_200,
   rounds_ag201_205, rounds_ag206_210 và rounds_ag211_215 tương ứng.
   Ghi rõ stem thành công của mỗi vai trò dù số attempt khác nhau. Giữ
   JUnit, workload từng ID, trace route thực gọi, import origin, peak RSS,
   lệnh, hash test, bản sao chính xác test đã chạy trong evidence, cleanup
   và sha256sums.txt. Kiểm nguồn với bản sao trước DONE từng gói và tổng.
   Khi drift, giữ cả hai phiên bản và báo Codex, không tự ghi đè. Mọi bổ
   sung dùng tệp và attempt mới. Ghi tổng ID riêng biệt, số giả thuyết đã
   kiểm, giới hạn và finding theo nguyên nhân. Không tự xác nhận parity sàn.
