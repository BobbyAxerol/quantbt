# Claude · 30 vòng kiểm định execution CL10–CL39

Bobby giao ngày 22/12/2026. Tiếp nối [phiếu tiếp quản](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md).
CL01–09, kể cả retest CL07 và CL08, nằm ngoài 30 vòng này. Đọc từ
W = /home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438.
Nếu đang ở thư mục trao đổi, mở bản W/upgrade. Đọc AGENTS.md của repo
và W, docs/BUILD_TEST_CLEANUP.md, [plan](implement.md#cl10-cl39),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl10-cl39) và các quy tắc
trong phiếu tiếp quản trước khi chạy. Giữ các hợp đồng và defaults đã duyệt.

## Nhận việc và bàn giao liên tục

- Claude chịu trách nhiệm thiết kế ca mới, chạy hai vai trò, phân tích,
  thu nhỏ ca đỏ, đề xuất sửa và kiểm lại. Codex kiểm độc lập, sửa mã,
  quyết định nghiệm thu và commit local. AG đang nghỉ. Không đổi người.
- Từ W đặt G=../ag-coordination-79-85 và D=.maturin/claude-review-01.
  Kiểm REVIEW_OWNER.md và đuôi CHANNEL.md trước mỗi job. Nối ACK cho gói,
  START từng ID và bàn giao ngay khi có kết quả qua flock mục 1 của phiếu.
  Chỉ ghi D và nối CHANNEL.md. Không sửa runtime, Git, cài đặt, cấu hình,
  job khác hoặc seal. Không push, CI, phát hành, lấy data mới hay giao dịch.
- Đi liên tục CL10 đến CL39. Không dừng ở cuối nhóm, không đợi Codex ký.
  Khi vướng route hoặc có lỗi, bàn giao PARTIAL hoặc FINDING ngay, kèm
  bước tái hiện và owner. Chọn ID độc lập kế tiếp. Gặp FIXED_LOCAL, hoàn
  tất job hiện hành, kiểm lại ca đỏ, ca ngay hai phía và hồi quy liên quan
  trên bộ pin mới được chỉ định rồi quay lại ID còn trống. Không tự thay
  ELF hoặc sửa launcher. Giữ nguyên job khi nhận HANDOFF_NOW.
- Sau mỗi năm ID gửi thêm bảng đã chạy, thiếu, lỗi chung theo nguyên nhân,
  các attempt cần kiểm lại và ID tiếp theo. CL39 xong, quay lại phần dở có
  thể chạy, đọc kênh lấy gói nối tiếp và áp dụng cửa sổ chờ trong phiếu gốc.
  Phiên khởi động lại đọc CHANNEL và manifest, tiếp từ ID chưa bàn giao,
  không ghi đè thư mục cũ. Nếu trùng ID đã được dùng ngoài gói, báo Codex
  và giữ riêng ca mới bằng attempt kế tiếp.

## Ma trận công việc

Cột giữa chỉ tới fixture trong tests/q12116. Đọc cả symbol sản xuất và
quy tắc của route. Fixture giúp dựng đầu vào. Dựng đáp án riêng trước
khi chạy. Ghi biến mới so với ca sẵn có. Nếu đã phủ, thay một tương tác
khác trong cùng dòng và chỉ ra vì sao phân biệt được lỗi. Không tính đổi
tên, đổi seed đơn thuần, chạy lại hay đổi vai trò là một vòng mới.

| ID | Fixture gợi ý | Tình huống mới và điều kiện đối chiếu |
|---|---|---|
| CL10 | test_reserve_economic_frontiers.py | Sau partial t14, hai owner tranh tiền nhả ở t15 bởi cancel/place/amend. Tách quyền chi t15 với receipt t18, khôi phục giữa hai mốc. Dịch một tick và đổi owner, loại lịch CL02-B đã phủ. |
| CL11 | test_hedge_pool_close_rights.py | F1/F2 của CL03/07 ở nhiều quy mô. Giữ NAV khi chuyển ví, tính IM đúng bằng Decimal, thiếu/dư một đơn vị nhỏ nhất. Tìm mức tolerance che mất thiếu thật, đối chiếu cả hai phía và độ phân giải float. |
| CL12 | test_protection_pending_basis.py | Partial rồi lệnh tăng giá vốn hết hạn trước, cùng và sau dispatch lệnh đóng. Dựng tập cam kết thực sự còn sống và tiền phải giữ cho từng tập con. Đối chứng hủy thay hết hạn. |
| CL13 | test_hedge_pool_rejected_amend.py | Sửa tăng vượt sức mua sau khi lệnh đối diện đã partial. Đưa print đúng giá ngay sau lần từ chối, kiểm revision cũ, quyền ưu tiên, hold và phí, so với bỏ request lỗi. |
| CL14 | test_hedge_pool_arrival_fee_bound.py | Một lệnh đổi maker sang taker sau trượt giá qua nhiều mức. So phí tròn theo từng fill với một fill cùng VWAP, đặt vốn ở ngưỡng phân biệt. Kiểm từng ví và độ sâu còn lại. |
| CL15 | test_post_only_reject_fok_wallet.py | Post-only chạm ngay lúc depth được bổ sung rồi FOK và IOC cạnh tranh. Hoán đổi ưu tiên hợp lệ, xác minh lệnh từ chối không tiêu depth, tiền hoặc phí của lệnh sau. |
| CL16 | test_quote_fok_committed_prefix.py | Một mức tốt và hai mức sát ngoài limit, rút một lot trước hoặc sau FOK. Dùng IOC kế tiếp đo lượng thật còn, kiểm toàn bộ hoặc không cho FOK và phần đã tiêu từ prefix. |
| CL17 | test_queue_reveal_split_print.py | Một print tách đôi qua ranh giới mất đồng bộ. Giữ clock giao dịch, đảo receipt quanh snapshot và amend giảm. Dựng hàng chờ từ gốc, không tiêu lại volume trước reset. |
| CL18 | test_oco_partial_requote_peer.py | OCO partial, sửa peer rồi chạm lại cùng giá sau reconnect. Kiểm lượng còn theo chính sách hủy đã công bố, duplicate report và peer khác owner trùng tên. |
| CL19 | test_oco_capacity_replacement.py | Đầy slot khi replace đổi nhóm OCO ngay trước gap. So lỗi owner với thiếu capacity, áp lực lên slot cuối, khớp cũ sau reject và sự kiện hủy duy nhất khi thành công. |
| CL20 | test_limit_bracket_tick_walk.py | Entry 99, TP 105, SL 98 trong 100/106/97/101. Thêm lần quay đầu trước cực trị, phản chiếu short và dịch entry một tick. So đường tick thật với V4 khi cùng thứ tự, không gọi OHLC/OLHC là biên. |
| CL21 | test_stop_limit_open_retouch.py | Gap vượt stop và limit, chỉ retouch trước kích hoạt hoặc sau khi kích hoạt. V4 direct/prepared và backend hỗ trợ, cấm lấy râu cũ, kiểm giá và thời điểm fill đầu. |
| CL22 | test_v5_prepared_callback_cutoff.py | V5 sửa hoặc hủy trên callback trước/đúng/sau Open, giữ timestamp nhưng đổi calendar nội bộ. So prefix cache với bản mới và phần tương thích V4, kiểm cả signal đến muộn. |
| CL23 | test_trailing_equal_extrema.py | Hai đỉnh bằng nhau cách một nhịp thu hẹp rồi kích hoạt trailing. Đổi vị trí điểm lùi đúng một tick quanh ngưỡng, đối xứng short, kiểm cực trị trước entry không đi vào anchor. |
| CL24 | test_trailing_split_parent_recovery.py | Partial parent thứ hai đến khi trailing đã kích hoạt, ngắt trước ACK và sửa lượng còn. Tính stop, quyền thoát và lượng không bảo vệ từng bước, tránh cấp lại quyền cũ. |
| CL25 | test_minute_protection_gap_competition.py | BAR1M gap qua SL khi reduce GTC cùng tới Open, thiếu một lot. Đổi Low sau Open và so prefix, kiểm hai feedback, clock seal và báo cáo trễ. |
| CL26 | test_partial_tp_fee_mm_boundary.py | TP partial chịu phí làm MM đổi ngay tại lần chạm. Dịch mark hoặc phí một đơn vị, kiểm breach theo lượng dư và không thanh lý phần đã đóng. |
| CL27 | test_oma_bar1m_intraminute_funding.py | Fixing trong phút trùng touch thoát rồi đảo vị thế. Chỉ dời arrival qua seal, dựng entitlement, payment và receipt độc lập, không ghi hai lần khi restore. |
| CL28 | test_hedge_bar1m_risk_touch.py | Hai phía cùng mã, mark hết hạn giữa Open và seal, chỉ một phía chạm bảo vệ. Đổi thứ tự báo cáo, giữ nguyên quyết định tại clock risk thật và phí từng phía. |
| CL29 | test_ranked_closeout_after_tp_fx.py | TP giảm risk trước IOC thanh lý khi FX của một ví vừa hết hạn. Xếp lại mandate sau fill theo FX khả dụng, chặn dùng FX tương lai, đối chiếu từng ví. |
| CL30 | test_third_wallet_funding_recheck.py | Ví chỉ có collateral nhận sốc FX ngay giữa fixing và payment. Giữ giá hai market, phân biệt tiền chi được với collateral và kiểm recheck sau debit. |
| CL31 | test_repeated_mandate_fx_frontier.py | Thanh lý thiếu depth rồi retry khi FX đổi, IOC thứ hai cạnh tranh depth mới. Đối chiếu lần tiêu depth và penalty từng lần, chặn mandate cũ sau hồi phục. |
| CL32 | test_hedge_reopen_bill_revision.py | Sửa bill sau khi đóng rồi mở lại cùng side và ID mã. Xiên receipt qua reconnect, kiểm debit theo đời vị thế gốc, correction lặp và cha sai. |
| CL33 | test_recorded_fee_currency_revisions.py | Đổi phí thành rebate bằng đồng khác, FX đến muộn sau correction. Tách posting gốc, delta, cash từng ví và availability của số quy đổi, kiểm thiếu FX. |
| CL34 | test_shared_reduction_authority.py | Hai alpha nhận fill cùng mã khác clock, một alpha xin đóng quá quyền khi tài khoản vẫn đủ. Đổi thứ tự receipt, tách quyền vật lý và kiểm toán, kiểm một lot dư không sang chủ khác. |
| CL35 | test_shared_wallet_competition.py | Hai alpha khác mã chia một ví, phí tối thiểu làm thiếu đúng một đơn vị sau partial. Đảo thứ tự khai báo nhưng giữ priority, rồi đổi chính priority. Kiểm tổng giữ và nhả. |
| CL36 | test_portfolio_sparse_union.py | Lịch lệch, mất nguyên bar một mã lúc rebalance và funding. So dòng thiếu với NaN theo hợp đồng, giá carry chỉ dùng đúng vai trò, kiểm NAV và thời điểm có thể thoát. |
| CL37 | test_split_reversal_packed_turnover.py | Đảo chiều qua zero sau nhiều partial, so gộp với tách khi phí tương đương. Phân bổ phí lần vượt zero, volume và PnL giữa hai episode, giữ phần mở. |
| CL38 | test_win_rate_split_entry.py | Một thắng, một hòa sau phí, một thua sau funding và một vị thế chưa đóng. Tách entry, đảo owner, đọc trước/sau correction. Tính riêng mẫu số và tử số theo đơn vị công bố của từng báo cáo. |
| CL39 | test_financial_correction_reporting.py | Dựng ledger cuối từ fill, fee, bill và correction muộn, chụp trước/sau từng receipt. So đọc trực tiếp, restore và archive khi hỗ trợ, thử thiếu một posting và kiểm không rò kết quả tương lai. |

## Điều kiện nộp từng ID

Viết plan trước attempt với ba giả thuyết có thể bác bỏ, ca thật phân biệt
được đúng sai, ca âm, một biến đổi giữ nguyên kinh tế hoặc prefix, cutoff
và expected bằng số nguyên, Fraction hoặc Decimal. Ghi seed, profile,
public route, source/symbol, clock và giới hạn. Với đường có checkpoint,
cắt quanh sự kiện tranh chấp. Tách route không hỗ trợ thành guard có căn cứ,
không thay bằng simulator khác rồi nhận pass. Ưu tiên ca tối thiểu và gắn
một sai lệch có chủ ý vào bản sao dữ liệu để xác minh oracle bắt được.

Dùng mục 4 của phiếu gốc. Một worker, tối đa một job chạy hoặc chờ.
Mỗi attempt tối đa 1 GiB tăng thêm, chừa 5 GiB và 100.000 inode, chỉ dọn
scratch của chính attempt khi an toàn. Ví dụ cho ID đầu tiên sau preflight
và plan, dùng attempt chưa tồn tại.

```bash
primus-build --lane probe --wait -- bash "$D/roles.sh" CL10 01
```

Bằng chứng gồm hai exit code và JUnit, pin, origin, hash request, danh sách
test_id, trace expected/observed từng clock, log đỏ, report.md, cleanup.json
và sha256sums.txt đã kiểm. Nộp READY, FINDING, PARTIAL hoặc COVERED kèm
đường dẫn và hash. Tách ca kinh tế, guard, sai fixture, thiếu dữ liệu và
lỗi runtime. Đếm lỗi theo nguyên nhân. Không cộng hai bản cài với nhau.
Codex chỉ ACCEPTED sau kiểm độc lập, bản sửa có ca đỏ ban đầu và retest
trên đúng ứng viên. Giữ riêng các claim venue, BB và paper/live.
