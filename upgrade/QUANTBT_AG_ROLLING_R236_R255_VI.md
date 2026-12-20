# Antigravity · Goal quantbt-ag236-255

Bobby yêu cầu giao cuốn chiếu. Codex giao 20 vòng AG236–255 ngày 20-12-2026. AG216–235 đã bàn giao.
Dùng một phiên Antigravity, bốn gói liên tiếp. Bắt đầu tại AG236, bàn giao
sau AG255. Giữ CI, push và phát hành tạm dừng. Codex nhận bằng chứng,
kiểm độc lập, xử lý lỗi tái hiện và commit local theo quyền đã giao.

## Điều phối và nguồn chuẩn

- Thư mục chung `/home/bobby/pool_alpha/quantbt/upgrade/local/ag-coordination-79-85`.
  Đọc CHANNEL.md, GOAL_AG236_255_VI.md và bảng artifact trong
  CANDIDATE_AG81B_a535935.md. Chỉ kế thừa pin, quy tắc an toàn và cách
  cài. Các mốc dừng, roster và lệnh chạy lịch sử đã hết hiệu lực.
- Từ thư mục chung, mở `../causal-execution-conformance` ở 4d060b0
  hoặc hậu duệ chỉ đổi test và tài liệu. Đọc AGENTS.md, docs/BUILD_TEST_CLEANUP.md,
  upgrade/implement.md mục AG236–255, upgrade/QUANTBT_AG_INDEPENDENT_AUDIT_R79_R85_VI.md
  và mục nghiệm thu AG216–235 trong upgrade/QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md.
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
Sau gói bốn kiểm các yêu cầu bổ sung còn mở, ghi DONE tổng rồi đọc lại kênh.
Không tự mở AG256. File chung không thể tự bật một phiên đã tắt.

Bắt đầu gói đầu ngay khi AG216–235 DONE và phiếu này ASSIGNED.
Không cần đợi Codex ký gói cũ. Trong khi Codex kiểm bằng chứng đã chốt,
tiếp tục các ca độc lập trên đúng pin. Nếu một lỗi làm sai tiền đề gói
sau, ghi BLOCKED cho đúng các ID phụ thuộc và chuyển sang ID độc lập.
Không đổi pin theo HEAD. Nếu có phiếu mới trong CHANNEL sau AG255,
chỉ chuyển tiếp khi được ASSIGNED rõ và không có HOLD liên quan.
Ghi trạng thái chờ trong dòng DONE nếu không còn việc được giao rồi kết thúc. Dùng phiếu QUANTBT_AG_ROLLING_R236_R255_VI.md
từ bản trong upgrade để mở các tài liệu liên quan. Tools cố định ở 4d060b0.
Đối chiếu test đã có trong hai worktree, ghi khác biệt có thể đổi kết quả.
Các dòng chỉ có đổi seed, đổi tên hoặc chạy lại fixture giữ là hồi quy.

### AG236–240 · Matching qua gián đoạn sổ lệnh

Đọc test_depth_definition_epoch.py, test_chase_revision_races.py,
test_fee_schedule_maker_clock.py, test_late_print_reserve_frontier.py
và test_nautilus_partial_liquidity.py trong tests/q12116.

| ID | Phép thử và bằng chứng cần lấy |
|---|---|
| AG236 | V4/V5 Python và Rust. Một stop-limit đã trigger nhưng chưa khớp, lệnh thứ hai sửa đến cùng giá vào Open kế. Đổi thời điểm sửa và lượng còn một lot. Kiểm hàng đợi, số trigger và fill ở lần quay lại thứ hai. Đảo chiều và đổi riêng wick sau fill. |
| AG237 | Chase dừng nhận BBO trong lúc chờ ACK hủy. Cho print khớp một phần lệnh cũ trước hoặc sau cancel effective, rồi BBO trở lại với số lượng nhỏ hơn phần dư. Chứng minh tổng child còn hiệu lực cộng fill không vượt mandate qua reconnect. |
| AG238 | GTC đã đi qua partial, sau đó snapshot mất sequence rồi resync cùng giá. Cho hai bản tin cùng trade ID qua hai lần nối lại. So depth còn lại và FIFO với bản liền mạch. Nếu giao thức cấm trùng, chốt lỗi và chạy bản hợp lệ khác ID. |
| AG239 | Đổi schedule phí giữa lúc post-only vào sổ và lúc maker khớp. Dời một phần fill qua mốc phí mới và thử amend giảm trong lúc chờ. Kiểm phí theo revision, quyền giữ tiền và rebate, nêu rõ nếu phải ghim schedule toàn phiên. |
| AG240 | Nautilus và QuantBT chạy cùng tape có FOK thiếu một lot, hủy một mức ask rồi bổ sung đúng một lot trước IOC. Đối chứng bỏ FOK. So depth theo giá, lệnh sau và phí với oracle bảo toàn lượng, tách khỏi sáu divergence cũ. |

### AG241–245 · BAR1M và rủi ro tại ranh giới phút

Đọc test_bar1m_activation_reversal.py, test_gtd_stop_session_gap.py,
test_delayed_hedge_pool_race.py, test_hedge_pool_close_rights.py.

| ID | Phép thử và bằng chứng cần lấy |
|---|---|
| AG241 | Một vị thế đã có và một entry chỉ khớp sau cực trị đầu. Đặt cùng TP, SL, phút gap và dung lượng giới hạn. Đổi owner, thay riêng đoạn trước entry. Kiểm không dùng wick cũ cho lệnh mới ở cả hai feedback, so path xác định nếu có tick. |
| AG242 | Stop-limit đã kích hoạt còn chờ qua một phút thiếu giá. GTD trùng Open có giá trở lại ±1 ns. Thêm AMEND đang bay và restore giữa hai phút. So hết hạn, quyền chạm và lượng, phân biệt calendar guard với sử dụng carry để fill. |
| AG243 | Tạo IOC bằng mandate thanh lý thật và một GTC reduce-only cùng side. Dời fill tay qua arrival bắt buộc, lượng còn nhỏ hơn mandate. Đối chiếu depth, quyền đóng, phí và đánh giá lại MM. Không thay mandate bằng SELL thường. |
| AG244 | Hai ví có funding trái dấu, một FX hết hạn đúng lúc đóng một phần. Dời riêng receipt FX một tick quanh lúc đánh giá lại. Kiểm guard stale, không gán tỷ giá của ví kia, đối chiếu NAV sau từng IOC. |
| AG245 | Một chân hedge bị bracket đóng trong lúc chân đối diện có pending increase. So với không có increase ở biên IM ±1. Khôi phục giữa seal và receipt, kiểm side, gross, reserve, phí và nghĩa của known position. |

### AG246–250 · Tiền và quyền sở hữu theo từng mốc

Đọc test_hedge_reopen_bill_revision.py, test_recorded_fee_currency_revisions.py,
test_order_funding_collisions.py và test_expiry_funding_retirement.py.

| ID | Phép thử và bằng chứng cần lấy |
|---|---|
| AG246 | Hai fixing khác ID thực. Correction của bill đầu tới ngay lúc fixing sau, giữa hai lần đã đổi hướng qua zero. Hoán vị thứ tự nhận, kiểm từng lượng, mark, rate, cash và không hồi sinh vị thế. |
| AG247 | Phí chuyển sang đồng thứ ba khi GTC còn khóa chính ví đó. Đổi cancel effective ±1 quanh correction, thử duplicate exact và conflict. So từng số dư và bút toán trước, sau, qua restore. |
| AG248 | Cùng ví ngoại tệ, hai phí trái dấu và FX muộn. Đưa cả hai báo giá vào một phiên, thay riêng báo giá chưa nhận. Đọc receipt trước và sau cutoff, xác nhận không rò valuation hay đổi số dư gốc. |
| AG249 | Hai alpha cùng side, quyền tăng của A hết trong khi partial A về trễ, B rút vốn. Thay thứ tự ACK và fill có liên kết, kiểm ownership, quyền giảm, số dư hợp nhất và phần dư một quantum. Ghi riêng nếu chỉ có controller. |
| AG250 | Hợp đồng đáo hạn ngay sau funding, còn lệnh GTC. Dời receipt settlement qua lần sửa phí, thử lệnh trên mã vẫn giao dịch dùng số dư vừa nhả. So một lần retirement, cash, phí và inventory của cả hai mã. |

### AG251–255 · Đối soát theo từng giao dịch và báo cáo

Đọc test_carry167_packed_archive.py, test_amended_reversal_journal.py,
test_financial_funded_revision_clock.py và docs/portfolio_engine_v3.md.

| ID | Phép thử và bằng chứng cần lấy |
|---|---|
| AG251 | Portfolio hai mã với alloc_per_trade, vốn, multiplier và lot step khác nhau. Hoán vị cột và lịch nến thiếu của B qua lúc A đổi dấu. Đối chiếu direct và prepared trong route hỗ trợ. Phân biệt target, đơn vị đã nhận và giá chỉ dùng valuation. |
| AG252 | Một basket gặp chân cuối thiếu một lot sau khi tính phí base ở chân trước. Chèn lệnh độc lập kế tiếp cần đúng mức depth đó. So atomic rollback với đối chứng bỏ basket và ca đủ một lot. Kiểm toàn bộ ví, phí và turnover. |
| AG253 | Qua zero khi một fill có rebate, một fill thu phí đồng khác. Đóng gói archive với trang nhỏ. Hoán đổi hai dòng phí cùng count khác currency hoặc owner trong bản sao đã đọc. So liên kết operation, turnover, UPL và NAV, chỉ đúng trường sai đầu tiên. |
| AG254 | Đóng vị thế xong mới nhận correction. Đọc APF hoặc RI trước và sau receipt khi NAV mở tới trễ. Đổi một mark tương lai, so eligibility, return, drawdown và exposure theo clock riêng. Không suy ra thời điểm biết từ cash kinh tế. |
| AG255 | Chọn một tổ hợp đã chạy trong gói mới, thêm reconnect ngay giữa hai bút toán lân cận. So one-shot, warm, cold và archive thật hai cutoff. Đổi độc lập clock nhận, ID parent, currency mà giữ NAV, chứng minh comparator bắt từng sai khác. |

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
   Ghi khác biệt với AG216–235 và các test Codex đã có. Tách ca mới,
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
4. Mỗi gói ghi coverage.json theo schema AG216–235, keys rounds_ag236_240,
   rounds_ag241_245, rounds_ag246_250 và rounds_ag251_255 tương ứng.
   Ghi rõ stem thành công của mỗi vai trò dù số attempt khác nhau. Giữ
   JUnit, workload từng ID, trace route thực gọi, import origin, peak RSS,
   lệnh, hash test, bản sao chính xác test đã chạy trong evidence, cleanup
   và sha256sums.txt. Kiểm nguồn với bản sao trước DONE từng gói và tổng.
   Khi drift, giữ cả hai phiên bản và báo Codex, không tự ghi đè. Mọi bổ
   sung dùng tệp và attempt mới. Ghi tổng ID riêng biệt, số giả thuyết đã
   kiểm, giới hạn và finding theo nguyên nhân. Không tự xác nhận parity sàn.
