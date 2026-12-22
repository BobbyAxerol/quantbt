# Claude · CL100–139 · Kiểm định tiếp theo từ các phần còn mở

Bobby giao tiếp ngày 22/12/2026. Claude đã ACK 40 ID lúc 13:58:40 UTC.
Đọc từ W tại /home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438.
Giữ [quy trình tiếp quản](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[giới hạn chạy song song](QUANTBT_CLAUDE_EXECUTION_CL60_CL99_VI.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl100-cl139)
và [unified plan](implement.md#cl100-cl139). Đọc AGENTS.md, runbook
[cleanup](../docs/BUILD_TEST_CLEANUP.md) và [kiểm tra execution](../docs/execution_validation.md).

## Chạy ba chữ số sau thông báo READY của Codex

- Đọc ../ag-coordination-79-85/REVIEW_OWNER.md và CHANNEL.md trước mỗi
  job. Giữ ID cũ và attempt đang chạy. CL01–99 tiếp tục theo phiếu cũ.
  Dùng D=.maturin/claude-review-01. Ghi D/tests/test_CL100.py và
  D/tests/CL100-01.plan.md trước khi chạy ví dụ sau từ W.

```bash
bash upgrade/ag_cases/claude_next.sh CL100 01 probe
```

- ID từ CL100 đến CL139. Attempt 01–99, không tái sử dụng. Một khóa
  cho ID, một khóa cho lane, chung với lượt hai chữ số. Mã 4 báo ID
  đang chạy, 75 báo lane bận, 5 báo attempt đã tồn tại. Không ghi đè
  hoặc đặt hai lượt chờ cho cùng ID. Sau khi bộ chạy bắt đầu, đọc
  cả hai exit và JUnit. Không suy kết quả từ mã wrapper riêng lẻ.
- Claude điều phối trợ lý theo ID riêng và giữ vai trò duy nhất ghi
  CHANNEL. Có thể ghép một probe với một quick độc lập đã đo peak RSS
  worker an toàn dưới 768 MiB. Một worker mỗi lượt, luôn qua Primus.
  Không dừng job cũ. Giới hạn tăng 1 GiB mỗi attempt, chừa 5 GiB và
  100.000 inode sau dự toán mọi lượt. Chỉ dọn scratch của attempt đã
  kết thúc. Giữ nguồn, log, pin, bản cài, cleanup và manifest đã seal.
- Dùng D/seal3.py cho ba chữ số, kiểm các bản sao plan, test, runner
  với đúng dòng trong inputs.sha256, xác minh pin và launcher. Giữ
  seal cũ nguyên vẹn. Nếu có thay đổi ứng viên, đợi thông báo pin mới.
  Không sửa Git, host hoặc runtime. Không CI, push, live, dữ liệu mới
  hay phát hành. Không dùng route retired để thay thế ca thiếu capability.

## Mục tiêu mỗi ID

Mỗi dòng dùng fixture đầu mối trong tests/q12116. Đọc đúng nguồn,
route công khai, symbol và giới hạn hỗ trợ. Nêu khác biệt so với các
attempt cũ. Với ca không thể ghép trên một route, ghi guard và giới hạn
rõ ràng. Không tính một guard là đã chứng minh kinh tế. Đặc biệt CL49
phải tách mô tả hành vi đang xảy ra khỏi mong muốn giữ quyền bảo vệ.
Không tự áp đặt khớp khi hết hạn, chưa mở lại hoặc không có thanh khoản.

### A · Thị trường tạm ngừng, quyền bảo vệ và biên vốn

| ID | Fixture | Biến đổi mới và tiêu chí đối chiếu |
|---|---|---|
| CL100 | test_reopen_stop_checkpoint.py | CL49 · Cắt ngay trước trigger, sau lần reject đầu, trước và sau reopen. So số lệnh thử, trạng thái kích hoạt và vị thế warm/cold, giữ nguyên depth ở lần mở lại. Đếm lần thử trên từng clock, tách client và native. |
| CL101 | test_seeded_trailing_retry.py | CL49 · Trong halt gửi lặp trạng thái đóng, snapshot và reset epoch không đổi quyền giao dịch. So với im lặng cùng thời lượng, kiểm số lần thử và không cấp fill trước reopen. |
| CL102 | test_trailing_retained_stop.py | CL49 · Sau lần chạm trailing trong halt, Last quay ngược qua anchor rồi phá đỉnh mới. So với giá đứng yên, chỉ ra trigger có bị hủy hoặc dời trước khi đủ điều kiện thực thi. |
| CL103 | test_maintenance_bracket_reconnect.py | CL49 · Có lệnh thoát khác hoặc IOC maintenance giảm vị thế trước retry. Kiểm lượng bảo vệ còn thực tại reopen, cấm đảo phía hoặc hai lần đóng. Thử giảm hết và một phần trên route hỗ trợ. |
| CL104 | test_trailing_reopen_correction.py | CL49 · Deadline của mandate ngay trước, đúng hoặc sau reopen. Tách hiệu lực lệnh khỏi thời điểm client nghe tin. Không giả định quyền vô hạn, không thay deadline bằng settlement không hỗ trợ. |
| CL105 | test_owned_reject_and_trailing_defaults.py | CL49 · Halt chỉ một mã, mã còn lại có trailing cùng tick. Đổi thứ tự khai báo, kiểm budget, trạng thái market và quyền thoát tách từng mã. Kiểm peer không bị tác động bởi retry của mã đầu. |
| CL106 | test_joint_pool_admission_frontier.py | CL03/07 · Chia NAV cố định qua ba ví theo hoán vị trong pool được hỗ trợ, lệnh đóng hòa sau phí và thay đổi đúng một đơn vị tiền. So kết quả với tổng chính xác, tách ví thiếu thanh khoản thật. |
| CL107 | test_hedge_fee_maintenance_boundary.py | CL11 · Thay mark đầu vào thập phân khó biểu diễn bằng mark biểu diễn đúng nhị phân ở cùng tỷ lệ IM. So các cặp cùng chênh lệch bằng 0 và ±1 quantum, kiểm lệnh mở và lệnh giảm thứ hai. |
| CL108 | test_cross_market_fee_thresholds.py | CL11 · Chỉ thay đơn vị tiền và scale đồng thời số dư, giá, multiplier sao cho notional và phí sau đổi đơn vị giữ nguyên. Tìm mức bắt đầu đổi quyết định, phân biệt làm tròn thật và mất chính xác. |
| CL109 | test_reserve_release_priority.py | CL11 · Một phần tiền đã reserved rồi nhả đúng trước lần SELL thứ hai. Cùng số dư cuối, so nạp sẵn với đường qua nhiều posting lớn triệt tiêu. Tìm đường mà số nguyên đủ còn kiểm margin từ chối. |

### B · Nguồn tiền, lệnh thêm và thời hạn FX

| ID | Fixture | Biến đổi mới và tiêu chí đối chiếu |
|---|---|---|
| CL110 | test_scope_fx_quantization_cutoff.py | CL11 · Phân tách ngưỡng book_float của realized PnL và miền giá trị lot trong int64 qua FX không phải 1. Mỗi lần chạm một giới hạn, so sát biên, kiểm lỗi không công bố ledger dở. |
| CL111 | test_protection_basis_subsets.py | CL09 · Lệnh tăng đến sau được amend tăng lần hai khi close đã partial. Dựng tập con đã thực khớp và hold cho phần còn lại, thử đủ hoặc thiếu một đơn vị, phân biệt chính sách đề nghị và hiện hành. |
| CL112 | test_funded_partial_closes.py | CL09 · Từ lúc thêm vị thế tới khi thoát có một khoản funding credit hoặc debit. Tách tác động giá vốn và quyền chi từ bill, giữ cash khi đủ và không cưỡng ép fill khi thiếu. |
| CL113 | test_shared_basis_competition.py | CL09 · Owner B tăng cùng phía khi owner A còn OCO bảo vệ. So quyền logic và giá vốn vật lý, đối chiếu owner chịu phí khi một child mất khả năng thanh toán. Thử đổi nhãn chủ. |
| CL114 | test_shared_peer_amend_tie.py | CL09 · Tăng rồi thu hẹp lệnh tăng qua hai lần amend, lệnh đóng đang giữ phí. Chèn một lần reject do thiếu vốn, so với bỏ lần sửa lỗi. Dựng reserve và tự do trước/sau từng ACK. |
| CL115 | test_hedge_pool_amend_reconnect.py | CL09 · Lệnh thêm hết hạn sau fill đầu khi peer đang giảm ở ví khác. Restore tại hạn và nhận ACK trễ, kiểm phần tiền đã tiêu, còn giữ và có thể nhả ở đúng ví. |
| CL116 | test_oma_bar1m_cross_pool_delayed_maintenance.py | CL29 · FX tuổi đúng 40 giây có prepare thành công và session terminal. Dịch riêng từng quote ±1 ns quanh từng cursor, tìm quote đầu tiên hết hạn. Kiểm fail trước posting hoặc prefix dở theo hợp đồng. |
| CL117 | test_oma_bar1m_cross_pool_funding.py | CL30 · Funding làm ví giao dịch vừa thiếu 1 quantum trong khi collateral dư, rồi đảo dấu. Dựng riêng ví, FX và entitlement, phân biệt thiếu cash với vi phạm MM, kiểm restore trước payment. |
| CL118 | test_pool_fx_reassessment.py | CL31 · FX giữa hai lần IOC cùng phút bị guard. Đặt hai lần trên hai phút kế cận với FX mỗi phút nếu hỗ trợ. So tiền từng ví, recheck và depth, giữ ca cùng phút là guard. |
| CL119 | test_fee_wallet_late_fx_stream.py | CL33 · Fee đổi đồng tiền sau hai correction, một FX nhận đúng cuối TTL và một thiếu hẳn. Kiểm causal readback trước/sau từng receipt rồi sau restore. Đối chiếu số tiền từng ví khi không định giá được. |

### C · Quyền sửa lệnh, OCO và đường giá

| ID | Fixture | Biến đổi mới và tiêu chí đối chiếu |
|---|---|---|
| CL120 | test_oco_retired_revision.py | CL47 · Alias của peer trong OCO đã chết được dùng lại khi mở parent mới. Cancel nhắm revision cũ, kiểm không đụng parent khác. Thử V4/V5, tách lỗi trùng ID hợp lệ khỏi hủy lệnh sống. |
| CL121 | test_modeled_amend_business_ack.py | CL73 · Lệnh sửa thứ hai chỉ gửi sau khi sửa thứ nhất có hiệu lực, trước ACK. Đặt cancel ở hai phía của ACK, tách stale revision với giới hạn chỉ một amend chờ. So tiền và thứ tự thực thi. |
| CL122 | test_shared_risk_segment_frontier.py | CL82 · Dùng profile có thanh lý một phần để kiểm lượng dư và MM sau IOC đầu có phí, tiếp theo giá hồi đúng ngưỡng. Giữ ca V4/V5 đóng toàn bộ làm đối chứng khác hợp đồng. |
| CL123 | test_shared_fee_currency.py | CL91 · Sau CL91-02, dùng SharedNettingV1 với phần dư lẻ và rebate theo đồng thứ hai. Nếu reduce_first hỗ trợ, kiểm đổi thứ tự claim khi một alpha không còn quyền. Không lặp bảng NettedAlphaIntentsV1. |
| CL124 | test_dual_bracket_rebound_capacity.py | Hai bracket ngược phía cùng chạm trong phút, một child thiếu đúng một lot sau gap. Kiểm capacity còn khi đổi order priority và những lot đang bảo vệ thực sự có chủ. |
| CL125 | test_same_bar_bracket_ownership.py | Hai mã trùng tên OCO và cùng timestamp vào, chạm hai cực trị theo thứ tự ngược nhau. Thêm một mã không giao dịch, kiểm quan hệ parent, phí, trạng thái terminal và NAV không đổi. |
| CL126 | test_actual_fill_dca.py | DCA lấy giá vốn từ actual fill. Base partial và lệnh an toàn chạm cùng nến với TP, đảo thứ tự trước/sau ACK. Không dùng giá đặt làm giá vốn hoặc cho giá trước entry ảnh hưởng thoát. |
| CL127 | test_oma_dynamic_grid_ladder.py | Grid nhiều mức, chỉ một số đủ margin sau phí. Dịch Open qua hai mức đồng thời, nảy lại trong phút và đổi volume sau cutoff. So số lệnh thật, tiền giữ và lệnh thay thế sau fill. |
| CL128 | test_three_revision_bar1m_exit.py | Ba revision của GTC, revision giữa không đủ quyền do một partial vừa nhận. Đưa edit cuối vào đúng tick chạm, kiểm ID được dùng, tiền hoàn, phần dư và restore trong cả hai feedback. |
| CL129 | test_bar1m_rational_frontier.py | Hai lần chạm trên các đoạn khác nhau quy về cùng ns khi ép số nguyên. Đưa GTD hoặc activation vào biên, đổi path đối xứng, kiểm thứ tự chính xác và guard nếu clock không biểu diễn được. |

### D · Khớp, chuyển giao trạng thái và báo cáo

| ID | Fixture | Biến đổi mới và tiêu chí đối chiếu |
|---|---|---|
| CL130 | test_partial_parent_quote_lock.py | Parent đã khớp một phần, child nhả quote rồi chiến lược gửi parent khác trước receipt. Đối chiếu lượng có quyền chi, phần phí và quote bị giữ quanh từng lần partial. |
| CL131 | test_definition_fee_collision.py | Đổi tick và fee tier cùng thời điểm IOC và FOK tới, giữ book epoch cũ làm âm. Kiểm lệnh nào đủ quyền, không dùng depth cũ hay áp sai phí sau thay đổi. |
| CL132 | test_physical_action_partial_cancel.py | Cancel sau partial đã hiệu lực trước khi khách nhận fill. Ngắt phiên giữa hai receipt và gửi lại bản hủy cũ. So lượng không thể khớp lại, bút toán gốc và các mã báo cáo. |
| CL133 | test_nautilus_partial_liquidity.py | Nautilus và native khi cùng kích thước thực, hủy phần còn rồi bổ sung depth ở giá tốt hơn. Đo phần chênh do queue và volume riêng, giữ một đối chứng không thiếu thanh khoản. |
| CL134 | test_nautilus_price_grid.py | V4 và Nautilus với giá sát hai phía tick không chia hết cho 0,1, một child chạm khi chiếu giá. Kiểm strict guard và đường hợp lệ, không chuyển giá raw âm thầm để lấy parity. |
| CL135 | test_financial_feedback_partial_custody.py | Sau partial, một lỗi terminal xảy ra trong khoảng chờ báo. Kiểm khả năng đọc cash, fill, fee và trạng thái lệnh trước và sau clock công bố lỗi. Không biến prefix thành kết quả thành công. |
| CL136 | test_realized_readback_precision.py | Phí rebate trừ lỗ vừa đủ hòa ở lần đóng cuối qua zero. So tiền thực ghi với phần closed và phần mở mới, đổi cách chia lot. Xác nhận sai số đọc lại không đổi dấu PnL. |
| CL137 | test_financial_position_episodes.py | Một giao dịch vừa hòa sau funding correction, một giao dịch đảo chiều và một bên còn mở. Đổi thứ tự arrival cuối và so tử, mẫu số win rate trước, sau correction, phân biệt đếm theo fill và episode. |
| CL138 | test_joint166_archive_v2.py | CL39 · Trên phần archive hỗ trợ, đọc lại cùng chuỗi có phí và sửa bill. Bỏ một posting hoặc đổi parent của trade cùng giá trị. Kiểm reader giữ nguyên cutoff và phát hiện liên kết sai. |
| CL139 | test_fill_replay_cash_partitions.py | Reconcile cuối theo phân hoạch fill có phí, funding và thoát một phần. So kết quả native với replay của chính facts nếu hợp đồng trùng, kiểm tổng tiền từng bước, restore và lịch sử trước revision. |

## Bàn giao

Ưu tiên CL100–110 đồng thời hoàn tất ID cũ còn chạy. Mỗi ID có ba
giả thuyết trước test, dữ kiện cố định, đáp án độc lập bằng số nguyên,
Decimal hoặc Fraction, hai phía khi hỗ trợ, đối chứng âm, biến đổi
prefix và restore quanh sự kiện tranh chấp. Mỗi ca có request hash,
test_id, seed, trạng thái hoặc ngoại lệ, expected, observed và clock.
Đối chiếu tiền, lệnh và quyền sau từng sự kiện. Không lấy kết quả thực
làm đáp án. Kiểm guard độc lập và chạy lại ca ảnh hưởng sau sửa.

Ghi START từng ID. Gửi ngay READY, PARTIAL, FINDING hoặc COVERED qua
flock khi có từng kết quả. Đính kèm manifest, số ca từng vai trò, lỗi
thu nhỏ, owner, phạm vi và nợ. Không chờ ký mới làm tiếp. Mỗi năm ID
báo tiến độ, báo khi còn năm ID độc lập. Đối chiếu số đếm bằng tập ID,
không cộng lại lần sửa fixture hoặc lần đổi pin. Codex quyết định sửa
và chốt nghiệm thu riêng. Khi HANDOFF_NOW, giữ job hiện hành và bàn giao.
