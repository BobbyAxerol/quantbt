# Claude · CL60–99 · 40 vòng kiểm chéo execution

Bobby giao ngày 22/12/2026. Đây là 40 vòng sau CL59. Giữ các phần
chưa chốt của CL10–59 trong sổ riêng. Đọc tài liệu từ W ở
/home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438.

- Đọc AGENTS.md của repo và W, [cleanup](../docs/BUILD_TEST_CLEANUP.md),
  [quy tắc chọn route](../docs/execution_validation.md), [plan](implement.md#cl60-cl99),
  [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl60-cl99)
  và [phiếu tiếp quản](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md).
- Tại W, G là ../ag-coordination-79-85 và D là .maturin/claude-review-01.
  Kiểm REVIEW_OWNER.md và đuôi CHANNEL.md trước mỗi lượt. Claude chỉ ghi
  trong D và nối CHANNEL.md bằng flock. Codex kiểm chứng riêng, sửa
  runtime và commit local. Nếu Bobby đã cho phép trợ lý,
  chỉ phân công soạn test cho các ID riêng trong D. Claude giữ quyền
  điều phối, chạy, niêm phong và báo kênh. Không sửa Git, host, job
  hay bản cài, truy cập dữ liệu mới, CI, push, giao dịch hoặc phát hành.

## Làm song song ngay cả với phần CL10–59 đang dở

Quyết định mới của Bobby thay giới hạn một job tổng của Claude tại mục 4
phiếu cũ trong phạm vi dưới đây. Giữ một launcher, một worker mỗi ID và
một attempt hoạt động mỗi ID. [Primus S1–S3](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s123)
và [S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) tiếp tục áp dụng.

1. Trong khi chạy ID hiện tại, chuẩn bị đáp án và dữ kiện của ID độc lập
   kế tiếp, kiểm report và niêm phong ID đã xong. Đọc lại CHANNEL khi
   xong từng việc. Không gom nhiều ID vào một launcher kéo dài tới khi
   xong cả nhóm mới bàn giao. Ưu tiên retest FIXED_LOCAL sau job đang chạy.
2. Với hai ID độc lập, một lượt probe đang chạy có thể đi cùng **một**
   lượt quick ngắn đã có số đo đủ dư dưới 768 MiB. Xem primus-build
   --status và để launcher tự cấp chỗ. Chỉ xếp lượt phụ khi lane quick
   đang trống, không có lượt của Claude đang đợi. Tối đa hai lượt tính
   cả lượt chờ. Không đủ dữ kiện về RAM thì dùng probe tuần tự và làm
   song song bước 1. Không đưa build hay công việc nặng vào quick.
   Đo peak RSS của worker theo đúng đơn vị. Chỉ đo launcher thì chưa
   có cơ sở chọn quick. Kiểm owner sau khi lấy khóa, khóa cả ID lẫn
   lane, chuyển nguyên mã thoát của launcher qua bước in báo cáo.
   Giữ nguyên FIFO và tiến trình khác, báo lane và lý do nếu chờ quá 5 phút.
3. Hai ID phải có request và tệp test riêng, thư mục attempt mới,
   TMPDIR, cache, trace, log riêng. Chỉ đọc chung artifact đã ghim.
   Không thay test hoặc helper khi còn job dùng nó. Không chạy đồng thời
   direct và rebuilt của cùng ID. Nếu cần sửa pin, hoàn thành job hiện hành,
   đợi Codex ghim metadata mới rồi mới retest. Không đếm lại ca đã chạy.
4. Ví dụ cho từng terminal độc lập khi đủ điều kiện. Chỉ chạy sau
   preflight, ACK, START, plan và xác nhận ID cùng attempt chưa dùng.
   CL70 chỉ là ví dụ cú pháp, cần số đo thực trước khi chọn quick.

```bash
D=.maturin/claude-review-01
primus-build --lane probe --wait -- bash "$D/roles.sh" CL60 01
```

```bash
D=.maturin/claude-review-01
primus-build --lane quick --wait -- bash "$D/roles.sh" CL70 01
```

5. Tối đa 1 GiB tăng thêm mỗi attempt, chừa 5 GiB và 100.000 inode sau
   khi dự trù tất cả lượt đang chạy và sắp nhận. Đo byte và inode trước
   và sau, chỉ thu hồi scratch đã rà và hết dùng của chính attempt đó.
   Ghi số thay đổi toàn filesystem, không nhận toàn bộ là do mình thu hồi.

## Cách nhận và bàn giao

ACK gói trong CHANNEL. Ghi START từng ID, attempt, route, lane và pin.
Làm các phần CL10–59 còn thực hiện được, sau đó bắt đầu CL60. Có thể
lấy trước ID độc lập từ nhóm khác khi chờ phụ thuộc. Các nhóm A–D
có thể thiết kế riêng. Bắt đầu bằng hai ID khác nhóm nếu đủ điều kiện.
Không chờ Codex ký mới chuyển vòng. Nộp từng READY, FINDING, PARTIAL,
COVERED ngay với đường dẫn và hash manifest, số ca, lý do, owner và việc
tiếp. Mỗi năm ID báo cả phần thiếu, báo sớm khi còn năm ID độc lập.
Khi hết việc đọc CHANNEL và theo mục 1 phiếu tiếp quản. CL99 là ID cuối
mà launcher hai chữ số hiện nhận. Không tái sử dụng ID hoặc sửa launcher.
Nếu có HANDOFF_NOW, giữ tiến trình, ngừng nhận việc mới và bàn giao.

## Ma trận

Cột fixture trỏ tới tests/q12116. Đọc public route, symbol thực thi,
hợp đồng thời gian và giới hạn của từng fixture. Dùng fixture làm
điểm khởi đầu, tự tính kỳ vọng. Mỗi ID nêu rõ biến mới so với bài cũ.
Nếu phần lớn đã có trong ma trận trước, chỉ chạy tương tác mới thật sự.
Không ghép hai semantics khi không tương thích. Ghi guard khi thiếu
capability, chỉ dùng profile đã công bố. BAR1M opt-in. Không phục hồi
route retired. Không coi Nautilus là bằng chứng về hàng đợi thật.

### A · V4/V5, intrabar và BAR1M

| ID | Fixture | Biến đổi và tiêu chí phân biệt |
|---|---|---|
| CL60 | test_gap_exit_same_open.py | Cùng Open có lệnh giảm đặt trước và lệnh thoát từ callback mới. Chỉ giảm Low hoặc tăng High sau khi hết vị thế. So V4 và V5 theo đúng giờ từng route, kiểm không mở ngược khi không còn lot. |
| CL61 | test_gap_linked_orders.py | Entry stop-limit nhảy qua giá limit ở Open, retouch sau một cực trị và chỉ khớp một phần. Chạm TP trước và sau retouch, kiểm child chỉ hưởng lượng thật và không dùng râu trước parent. |
| CL62 | test_gtd_stop_session_gap.py | GTD đã kích hoạt còn dư qua khoảng nghỉ phiên. So expiry trước, đúng và sau lần mở lại một nhịp với thời gian nghỉ khác nhau. Kiểm lý do terminal, số dư và phí. |
| CL63 | test_intrabar_chronological_tp_rounding.py | Đặt TP trên tick thập phân và một giá ngay mỗi phía bằng nextafter. Tách giá limit được phép lượng tử hóa khỏi giá nến gốc. Đảo Long/Short, kiểm giá sát ngưỡng không sinh touch giả. |
| CL64 | test_intrabar_multi_tp_output.py | Hai TP cùng quy về một tick, tổng lượng lẻ và SL ở đoạn tiếp. Lần lượt đổi thứ tự tranche, kiểm số lot không bị trừ hai lần và giữ đúng phí theo fill. Tách guard cấu hình trùng giá nếu có. |
| CL65 | test_intrabar_path_reachability.py | Hai đường tick cùng OHLC và cùng thứ tự cực trị, khác số lần quay lại mức entry trước thoát. Thêm TP từng phần hoặc đưa stop về hòa vốn sau lần chạm đầu. So cash từng đường và nhãn ambiguity, không suy biên từ hai đường chuẩn. |
| CL66 | test_bar1m_gap_child_carry.py | BAR1M parent được cải thiện giá lúc gap, phút kế gap ngược sau khi thiếu volume. Thay đúng một phút bằng phút rỗng hợp lệ rồi thử thiếu dữ liệu. Kiểm anchor thật, hiệu lực child và guard. |
| CL67 | test_bar1m_activation_reversal.py | Cùng VWAP sau hai phần parent nhưng đổi thứ tự giá. Chèn crossing giữa hai phần, đảo chiều sau phần hai. Kiểm bảo vệ tại từng thời điểm, chặn dùng VWAP cuối cho đoạn đầu. |
| CL68 | test_minute_quota_gap.py | Một phút có ba lần ghé cùng mức, lệnh khác chen giữa, quota còn một lot. Đổi cách chia thanh khoản giữa hai phút với tổng giữ nguyên. Kiểm hạn mức không tái cấp theo lượt ghé hoặc restore. |
| CL69 | test_oma_bar1m_close_stream.py | Giữ parent signal, tách stream ở seal khi một receipt còn chờ rồi cấp phút tiếp theo với Close khác. Đối chiếu batch, stream và restore cho hai feedback, thử phát lại phút cũ. |

### B · Algo, hàng đợi và thanh khoản

| ID | Fixture | Biến đổi và tiêu chí phân biệt |
|---|---|---|
| CL70 | test_algorithm_feedback_budget.py | TWAP bị từ chối lát đầu, lát kế partial, ACK cũ tới sau deadline. Thay riêng thời gian nhận. Kiểm lượng chưa gửi, đang chờ và đã khớp không vượt tổng parent, phí chỉ theo thực khớp. |
| CL71 | test_algorithm_depth_age.py | Chase theo hạng hai khi top hoặc đuôi book được cập nhật nhưng mức tham chiếu đứng yên. Thử tuổi quote sát TTL và xem hạng đổi khi rút top. Không lấy clock mới từ mức khác. |
| CL72 | test_chase_reopen_priority.py | Chase post-only mở lại sau đổi epoch, một fill còn in-flight. Cho mức mới marketable rồi rút ngay. Kiểm giá tại hiệu lực sửa, thứ tự hàng đợi cũ và deadline gốc. |
| CL73 | test_chase_revision_races.py | Hai amend cùng gửi trước khi nhận partial. Trả ACK thứ hai trước thứ nhất nếu hợp đồng cho phép, rồi cancel theo revision cũ. So lệnh còn lại, hold và trace lỗi stale. |
| CL74 | test_depth_definition_epoch.py | Instrument đổi bước giá khi còn GTC và snapshot cũ chưa nhận. Dùng cùng giá tuyệt đối trên hai grid. Phân biệt đổi alias với đổi định nghĩa, chặn tái dùng depth sai epoch. |
| CL75 | test_depth_permutation_account.py | Hai account cùng sweep qua ba mức. Đảo thứ tự khai báo account nhưng giữ sequence, rồi đổi sequence duy nhất. Kiểm tổng depth, giá từng fill, phí tối thiểu và ví bị trừ. |
| CL76 | test_fok_after_depth_replenishment.py | FOK đứng sau IOC đã ăn hết một mức, book cập nhật cùng lượng rồi tăng một lot. Tách snapshot mới với delta và đối chiếu lần thử FOK tiếp, không xem hiển thị lặp là bổ sung vô hạn. |
| CL77 | test_literal_fok_chase.py | So FOK với parent chase trên lịch giá trong limit nhưng ngoài trần đuổi, rồi đảo hai điều kiện. Kiểm quyết định theo từng hợp đồng và giá, lượng còn tại hạn cuối. Không ép ghép hai API. |
| CL78 | test_nautilus_latched_stops.py | Đối chiếu Nautilus với QuantBT khi stop đã kích hoạt, limit chưa marketable, sau đó giá rời trigger và quay lại limit. Dùng tick hợp lệ, dịch một tick hai phía, tách sai khác trigger khỏi fill. |
| CL79 | test_nautilus_depth_lifecycle.py | Cùng volume thực, chia parent thành hai lần khớp giữa hai cập nhật book. Kiểm child bảo vệ trước và sau ACK lần hai trên từng backend, ghi sai khác theo capability và không giả định cùng queue. |

### C · Vốn, margin, funding và thanh lý

| ID | Fixture | Biến đổi và tiêu chí phân biệt |
|---|---|---|
| CL80 | test_intrabar_entry_margin_policy.py | Chọn multiplier và phí sao cho equity bằng MM sau khi đảo qua zero. Thử thiếu và dư một quantum. Tách phần đóng được phép khỏi phần mở mới, so reference và kernel trên policy đang hỗ trợ. |
| CL81 | test_hedge_pool_compensated_basis.py | Hai hedge cùng mã có notional lớn, thay một phần entry bằng nhiều lot ở giá kế cận. Đóng một phía ngay ranh IM rồi kiểm basis và quyền đóng phía kia bằng phân số, qua checkpoint. |
| CL82 | test_cross_margin_residual.py | Giữ nguyên tổng phí nhưng chuyển thời điểm trừ quanh ranh MM của hai tài sản. Kiểm tỷ lệ tại từng đoạn, lượng dư sau lần đóng thứ nhất và thời điểm chấm dứt breach. |
| CL83 | test_offsetting_exit_precision.py | Hai khoản PnL trái dấu gần triệt tiêu, chênh một đơn vị tiền. Đổi thứ tự hai fill hợp lệ và độ lớn vốn. Tách sai khác do làm tròn từng posting khỏi mất số khi cộng vào NAV. |
| CL84 | test_hedge_pool_gtc_ladder.py | Hai bậc GTC cùng side trong pool. Một lệnh hết hạn trong lúc lệnh kia partial, thêm một fill đối diện trước receipt. Đo quyền giảm, giá vốn và phí còn giữ theo phía. |
| CL85 | test_pool_stress_side_switch.py | Hai kịch bản stress đổi thứ tự xấu nhất sau một partial. Dịch FX một quantum quanh điểm giao, hoán vị danh sách scenario. So scalar risk và hành động tiếp sau định giá lại. |
| CL86 | test_fixing_after_pool_reduction.py | Fixing trùng lần pool giảm vị thế lần hai khi lần đầu vừa partial. Hoán đổi arrival của hai báo cáo, ghim sequence kinh tế. Tính lot chịu bill từng phía và chống ghi trùng qua restore. |
| CL87 | test_funding_revision_at_next_fix.py | Hai fixing liên tiếp trái dấu, correction của kỳ trước tới cùng tick kỳ sau và vị thế đã đổi phía. Kiểm liên kết bill, revision và delta vào đúng kỳ dù tiền ròng gần zero. |
| CL88 | test_cross_asset_funding_frontier.py | Một mã nhận funding bằng ví thanh toán dùng chung, mã kia xin mở ngay trước/sau posting. Đổi riêng FX receipt qua ngưỡng freshness, phân biệt quyền sử dụng tiền và quyền xem báo cáo. |
| CL89 | test_funding_interest_midnight.py | Funding, lãi và trả nợ cùng qua 00 UTC ở năm nhuận. Chia khoảng qua nửa đêm tại mốc không phát sinh giao dịch, tính số ngày và gốc nợ theo schedule, kiểm không thu hai kỳ. |

### D · Shared account, portfolio, replay và báo cáo

| ID | Fixture | Biến đổi và tiêu chí phân biệt |
|---|---|---|
| CL90 | test_owner_exit_add_contention.py | Một alpha có child bảo vệ, alpha khác tăng cùng phía đúng lúc depth chỉ còn một lot. Đổi priority và danh tính alpha độc lập, so quyền giảm, chi phí người tạo fill và tồn kho vật lý. |
| CL91 | test_shared_joint_split.py | Ba alpha đòi cùng hướng theo tỷ lệ tạo số dư lẻ một lot, một alpha rút bớt sau partial. Tính quy tắc phân dư từ hợp đồng, đối chiếu tổng lot từng bước và thử hoán vị nhãn. |
| CL92 | test_cross_owner_cashflows.py | Chuyển inventory nội bộ giữa hai owner quanh funding có rebate, sau đó một bên đóng hết. Kiểm tổng tiền, phí đối ngoại, PnL thực hiện và người hưởng bill khi thay giá tham chiếu nội bộ. |
| CL93 | test_portfolio_allocation_causality.py | Beta gần zero đổi dấu, một mã bị loại ngay trước rebalance, hai mã bằng điểm và khác multiplier. Đối chiếu tỷ trọng đạt được sau lot rounding và tác động khi chỉ đổi beta chưa khả dụng. |
| CL94 | test_portfolio_conditional.py | Hai mã có conditional cùng mức ưu tiên, một mã chạm trước khi target mới được biết. Cố định giá tham chiếu rồi dời cơ hội khớp thứ hai. So direct/prepared theo từng decision và tiền còn. |
| CL95 | test_closing_portfolio_targets.py | Target chỉ đóng trong lúc lệnh cũ còn partial rồi target kế đổi dấu. Chia vị thế ban đầu thành nhiều fill, kiểm pending không tăng exposure hoặc mở lại sau khi đã flat. |
| CL96 | test_fill_replay_basis_precision.py | Fill replay có trade ID quanh 2^53, phí âm dương và nhiều entry trước khi đảo chiều. Tách lỗi định danh khỏi độ chính xác basis, đối chiếu NAV sau từng posting và replay trùng. |
| CL97 | test_interleaved_replay_gross.py | Hai mã dùng cùng trade ID cục bộ, một mã hòa sau phí và mã kia thua. Kiểm namespace theo hợp đồng trước khi tính kết quả, đối chiếu gross độc lập và số vòng đóng sau khi xen kẽ thứ tự. |
| CL98 | test_independent_revisions_fx.py | Giữ NAV đầu cuối, thêm đáy giữa kỳ và một FX revision nhận muộn. So hai cutoff của panel, phân biệt tăng trưởng đầu cuối với drawdown. Đổi duy nhất FX sau cutoff và kiểm prefix bất biến. |
| CL99 | test_event_outcome_liquidation_binding.py | Equity âm trước thanh lý, phí thanh lý và bản sửa chi phí tới muộn. Dựng lại cash, deficit và NAV theo profile từ chứng cứ gốc. Thử xóa liên kết hoặc lặp terminal, chặn ghi lỗ hai lần. |

## Exit từng ID

- Trước lượt chạy, ghi tối thiểu ba giả thuyết có thể bác bỏ, seed,
  public route, backend, đơn vị, clock, cutoff và đáp án dựng độc lập.
  Tính tiền bằng số nguyên, Decimal hoặc Fraction. Phân biệt hold và
  phí đã thu, giá trigger và giá khớp, thời điểm vật lý và receipt.
- Có ca cơ sở, ca sát biên, ca âm cùng một phép thay dữ kiện tương lai
  hoặc biến đổi giữ nguyên kinh tế. Với restore, kiểm warm và cold
  độc lập trước khi so oracle. Thử làm sai một posting hoặc clock
  trên bản sao để chứng minh bộ kiểm bắt được lỗi.
- Dùng pin được giao cho hai bản cài. Kiểm exit, JUnit, origin, ELF,
  test_id, request hash, workload, trace từng bước, report, cleanup và
  manifest đúng mục 4 của phiếu tiếp quản. Khi có ngoại lệ trước emit,
  giữ input, thao tác đầu tiên lỗi và trace ngoại lệ, không biến mất ID.
  Không kết luận vượt miền từ thông báo Overflow. Chỉ ra phép trung gian.
- Nếu có sai khác, thu nhỏ phản ví dụ, giữ attempt đỏ, chỉ rõ sai fixture,
  sai nghiệp vụ, sai giả định hoặc giới hạn mô hình. Không sửa expected
  để chạy xanh. Codex xác minh lại trước khi chốt. Không cộng hai role,
  bản chạy lại hoặc số lỗi trùng nguyên nhân thành phát hiện mới.
