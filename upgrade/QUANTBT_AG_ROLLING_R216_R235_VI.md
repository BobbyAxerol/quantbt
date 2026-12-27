# Antigravity · Goal quantbt-ag216-235

Bobby duyệt 20 vòng AG216–235 ngày 20-12-2026. AG196–215 đã ACCEPTED.
Dùng một phiên Antigravity, bốn gói liên tiếp. Bắt đầu tại AG216, dừng
sau AG235. Giữ CI, push và phát hành tạm dừng. Codex nhận bằng chứng,
kiểm độc lập, xử lý lỗi tái hiện và commit local theo quyền đã giao.

## Điều phối và nguồn chuẩn

- Thư mục chung `/home/bobby/pool_alpha/quantbt/upgrade/local/ag-coordination-79-85`.
  Đọc CHANNEL.md, GOAL_AG216_235_VI.md và bảng artifact trong
  CANDIDATE_AG81B_a535935.md. Chỉ kế thừa pin, quy tắc an toàn và cách
  cài. Các mốc dừng, roster và lệnh chạy lịch sử đã hết hiệu lực.
- Từ thư mục chung, mở `../causal-execution-conformance` ở 1c8459c
  hoặc hậu duệ chỉ đổi test và tài liệu. Đọc AGENTS.md, docs/BUILD_TEST_CLEANUP.md,
  upgrade/implement.md mục AG216–235, upgrade/QUANTBT_AG_INDEPENDENT_AUDIT_R79_R85_VI.md
  và mục nghiệm thu AG196–215 trong upgrade/QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md.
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
Không tự mở AG236. File chung không thể tự bật một phiên đã tắt.

### AG216–220 · Quyền đặt lệnh, ví phí và dữ liệu đến muộn

Đọc test_universe_reentry_packed_ledger.py, test_shared_capital_pressure.py,
test_shared_fee_currency.py và test_product_claim_correction_fx.py trong
tests/q12116 của Codex. Phân biệt eligibility của caller, tập instrument
của engine và membership báo cáo.

| ID | Tình huống mới và phép bác bỏ |
|---|---|
| AG216 | Giữ hai mã A và B đã đăng ký trong một phiên. A mất quyền mở mới sau 2/5 lot GTC. Trong lúc chờ ACK hủy, B tranh số tiền vừa đủ mua một lot. Dời riêng cơ hội B qua lúc nhả reserve ±1 tick. Kiểm số dư từng bước và đối chứng thật không rút A. |
| AG217 | Cho A quay lại sau một lần đổi eligibility, cohort thêm C cùng giá khác multiplier. So hai lịch cấp quyền ngược nhau, giữ ID instrument ổn định, đổi dữ liệu C sau cutoff. Kiểm lệnh cũ, giá vốn, phí và NAV. Nếu market bất biến, kiểm guard đổi binding khi restore, giữ riêng kết luận về caller. |
| AG218 | Fill A tới muộn sau lúc quyền tăng bị thu hồi. Khi B cùng mã có lệnh ngược chiều, thử phát lại receipt A trước và sau restore. Dựng tổng lot và phí từ fill thật theo owner. Kiểm lệnh cũ không thể nhận nhầm version cấp lại. Tách kiểm controller nếu thiếu bridge. |
| AG219 | Chọn phí khác settlement, dùng 2 đơn vị phí và tỷ giá 3 rồi 5. Dời receipt FX qua mốc đọc trước và sau 1 ns. Kiểm ví thực, quyền đọc, định giá khoản phí và revision khi tách ngày kinh tế khỏi lúc biết. Chỉ kết luận về option expiry nếu có cùng claim và fee thật. |
| AG220 | GTC thứ hai khóa ví phí trong lúc correction đổi loại phí của fill đầu. Thử free thiếu 1, vừa đủ, dư 1 quantum. Dời cancel ACK qua correction. Dựng lại từng ví và kiểm mọi debit được commit cùng nhau hoặc giữ nguyên theo profile. |

### AG221–225 · Khớp nội bar, OCO và thanh khoản

Đọc test_oco_retired_revision.py, test_oco_capacity_replacement.py,
test_seeded_bracket_walks.py và test_nautilus_depth_lifecycle.py.
Kiểm V4/V5 cả Python và Rust trong phần hỗ trợ. Nến chỉ xác định
kịch bản. Không suy diễn biên PnL từ hai thứ tự cực trị.

| ID | Tình huống mới và phép bác bỏ |
|---|---|
| AG221 | Hai nhóm OCO thật có ID phân biệt, cùng giá và khác owner nếu hỗ trợ. Nhóm A partial, nhóm B còn sống. Cho amend B và replace sibling A đã chết tranh Open kế. Kiểm độc lập ID nào được dùng volume cuối cùng khi đảo thứ tự tạo nhóm. |
| AG222 | Stop-limit đã trigger ở gap đầu, chưa fill vì ngoài limit. Đưa giá quay lại đúng limit hai lần, lần đầu thiếu một lot, xen IOC bên thứ ba. Kiểm trigger duy nhất, giá và lượng từng đoạn. Dời riêng đỉnh sau fill để kiểm prefix. |
| AG223 | Tạo hai đường tick cùng OHLC và thứ tự High trước Low, khác lần quay lại sau entry. So với hai phút tách thật và nến gộp cho trailing có activation. Dựng mốc watermark và lần đầu đảo đủ khoảng cách. Không kích hoạt bằng râu trước entry. Đảo chiều long/short. |
| AG224 | GTC post-only đang nghỉ, amend vượt spread đúng lúc book thay đổi. Đặt FOK ngay sau với lượng bằng tổng depth trong limit và thiếu 1. Kiểm trạng thái lệnh cũ theo hợp đồng, maker/taker, phí, phần depth còn lại cho IOC cuối. Không trộn clock candle với native. |
| AG225 | Chạy NautilusTrader thật trên depth với parent partial, một TP chỉ khớp một phần rồi giá xuyên stop. Ghi ID parent và con, lượng được bảo vệ và lệnh còn sống tại từng fill. So QuantBT theo cùng dữ kiện và oracle lot độc lập. Tách khác biệt cơ chế OCO, ACK, queue. |

### AG226–230 · BAR1M, margin, funding và thanh lý

Đọc test_partial_tp_before_pool_closeout.py, test_hedge_reopen_bill_revision.py,
test_repeated_mandate_fx_frontier.py và test_oma_bar1m_lifecycle_protection.py.
Dùng cả hai feedback khi profile có hỗ trợ. Kiểm warm và cold trước và
sau sự kiện đảo quyết định, không chỉ kiểm NAV cuối.

| ID | Tình huống mới và phép bác bỏ |
|---|---|
| AG226 | Sau TP partial thật trên pool hai settlement, dời FX của ví thứ hai qua lần đánh giá lại trước IOC. Chọn hai tỷ giá làm shortfall đổi dấu. Kiểm số IOC, FX thực dùng, phí và reserve với cùng mark. Ghi rõ guard nếu FX stale. |
| AG227 | IOC thanh lý đầu thiếu depth, tiếp theo cùng instrument có GTC reduce-only. Chỉ đổi lúc công bố depth mới quanh mandate thứ hai. Kiểm không tiêu lại depth cũ, không đảo vị thế khi lượng giảm còn vượt tồn. |
| AG228 | Hedge đang có hai side, short vừa đóng và mở lại. Cho correction bill short cũ về cùng thời điểm fixing kế. Đảo riêng receipt hai bill, kiểm entitlement từng kỳ, vị thế mở gốc, chênh lệch tiền và thứ tự đọc được. |
| AG229 | Phí của một partial đưa NAV tới MM ±1 quantum trước lúc mark chuyển trạng thái. Đối chiếu giữ vị thế cũ với tăng mới tại cùng ngưỡng theo từng policy. Dời close của phút sau, giữ nguyên prefix. Tách admission, liquidation và report. |
| AG230 | Mất kết nối giữa thanh toán funding và receipt, trong lúc stop đã kích hoạt mà chưa khớp. Hủy rồi nối lại trước touch và sau touch. Kiểm clock, trạng thái pending, reserve, thanh toán đúng một lần và không hồi sinh stop đã terminal. |

### AG231–235 · Reconcile, archive và giao giữa các route

Đọc test_reconnect_receipt_depth.py, test_recorded_fee_currency_revisions.py,
test_ag_packed_financial_pages.py và tools/q121_runtime/carry167_packed_archive.py.
Dùng kết quả account thực. Replay đã nhận fill chỉ đối chứng accounting.

| ID | Tình huống mới và phép bác bỏ |
|---|---|
| AG231 | Hai mã có source ID cục bộ trùng số nếu hợp đồng cho phép. Chia các trang audit tại ranh giới fill, phí, funding. Kiểm ownership khi nối lại theo cursor. Thay sai instrument ở một dòng nhưng giữ tổng cash, comparator phải chỉ đúng dòng đầu sai. |
| AG232 | Một chuỗi correction phí đổi tiền tệ hai lần tới sau khi vị thế đã flat. Khôi phục giữa hai revision. Đảo receipt, lặp revision cùng nội dung rồi thử xung đột. Đối chiếu tiền từng ví và mốc đọc từng revision. |
| AG233 | Cùng lịch khớp qua zero hai lần với giá vốn không nguyên, đổi một fill thành hai fill nhỏ. Tính riêng fee tối thiểu và rounding theo lần khớp. So realized, UPL, turnover, lot, NAV và giá vốn từng prefix. Không ép bất biến khi phí thực khác. |
| AG234 | Đối chiếu portfolio một mã và event-driven ở phần giao sizing multiplier khác 1, lot không nguyên nếu hỗ trợ, giữ qua funding rồi flat. Chọn ca dưới và trên ngưỡng lot. So direct và prepared, chỉ thay future close. Ghi khác biệt timing trước khi so. |
| AG235 | Ghép ca có rủi ro cao nhất vòng này với một late receipt mới. Đọc lại packed archive thật sau hai cutoff hợp lệ. So trang operations, fees, balances, vị thế và NAV với oracle dựng từ input. Đổi một clock, một giá và một fee trong bản sao dữ liệu thực, yêu cầu định vị chênh lệch đầu tiên. |

## Kiểm soát bằng chứng vòng này

- Ghi rõ `ENGINE`, `CONTROLLER`, `GUARD` hoặc `PARTIAL` cho mỗi
  giả thuyết. Nếu tổ hợp không có route công khai, ghi symbol và
  giới hạn, kiểm guard nếu có, chạy ca gần nhất và giữ nợ. Không
  ghép hai lượt rời thành bằng chứng chạy chung.
- Mỗi đối chứng phải ghi delta đầu vào có thể kiểm lại và giá trị
  quan sát thực. Cấm đưa giá, clock, phí hoặc ID kỳ vọng vào nhánh
  actual. Phải trích từ kết quả. JSON tự tạo không thay archive.
  Với clock, so cả phía trước lẫn sau ranh giới.
- Kiểm ledger bằng số nguyên hoặc Decimal và expected tính trước.
  Ghi field thiếu rõ ràng. Trace public phải đọc đúng khóa counter
  và khớp lệnh gọi thực. Nếu route không có counter, ghi hook nào
  quan sát được. Báo riêng phần trùng regression, thiếu capability,
  guard và divergence. Lỗi trong fixture phải có log trước và sau sửa.

## Điều kiện bàn giao

1. Mỗi vòng chốt trước ít nhất ba giả thuyết có thể bác bỏ, timeline,
   seed, route, signature, capability và oracle độc lập bằng số nguyên
   hoặc Decimal. Không dùng chính kết quả engine để chọn giá trị mong đợi.
   Ghi khác biệt với AG196–215 và các test Codex đã có. Tách ca mới,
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
4. Mỗi gói ghi coverage.json theo schema AG196–215, keys rounds_ag216_220,
   rounds_ag221_225, rounds_ag226_230 và rounds_ag231_235 tương ứng.
   Ghi rõ stem thành công của mỗi vai trò dù số attempt khác nhau. Giữ
   JUnit, workload từng ID, trace route thực gọi, import origin, peak RSS,
   lệnh, hash test, bản sao chính xác test đã chạy trong evidence, cleanup
   và sha256sums.txt. Kiểm nguồn với bản sao trước DONE từng gói và tổng.
   Khi drift, giữ cả hai phiên bản và báo Codex, không tự ghi đè. Mọi bổ
   sung dùng tệp và attempt mới. Ghi tổng ID riêng biệt, số giả thuyết đã
   kiểm, giới hạn và finding theo nguyên nhân. Không tự xác nhận parity sàn.
