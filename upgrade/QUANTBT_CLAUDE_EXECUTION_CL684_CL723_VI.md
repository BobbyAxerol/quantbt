# CL684–723 · Đối soát từng lần khớp và tính đầy đủ của lịch sử

Bobby duyệt 23/12/2026 UTC. Đọc AGENTS.md, [kế hoạch](implement.md#cl684-cl723),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl684-cl723),
[nghiệm thu vòng trước](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl644-cl683),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[quy trình](QUANTBT_CLAUDE_EXECUTION_CL644_CL683_VI.md) và
[cleanup](../docs/BUILD_TEST_CLEANUP.md).

Claude nhận qua REVIEW_OWNER.md và CHANNEL.md dưới flock như CL644–683.
ACK SHA phiếu và START. Áp dụng quy trình kiểm, oracle, cleanup, launcher
và seal4.py của phiếu trước, thay số ID và tên FINAL_CL684_CL723_VI.md.
Bốn nhóm soạn độc lập, một probe và tối đa một quick đã đo dưới 768 MiB
qua Primus, mỗi lượt một worker, tăng tối đa 1 GiB, chừa 5 GiB và 100.000 inode.
Giữ core b0da76d4, ELF 078bb6e2 trên hai vai trò và D/pins.sha256. Chỉ
ghi D và nối CHANNEL. Không sửa source, Git, cấu hình, job, CI hay phát hành.
Codex tiếp nhận từng ID và kiểm bản sửa riêng. Bàn giao từng ID, nhắc
khi còn 10 và 5. Kết thúc ghi FINAL, WAITING. Không giả định có lượt kế.
Giữ nguyên mọi file đã niêm, đính chính bằng tệp ngoài thư mục receipt.
Tối đa 100 ca mỗi ID mỗi vai. Tách ô quan sát, fixture hỏng, guard công bố,
sai hợp đồng và lỗi thực. Chỉ chấm khi có oracle độc lập, đọc clock giữa
các bước. Mỗi ID nêu phần khác vòng trước. Thiếu route ghi PARTIAL.

Mỗi nhóm nhận 10 ID khi đã giao xong nhóm cũ. Tối đa bốn nhóm soạn
tính chung cả hai phiếu. Nếu chia lại, ghi người giữ ID trước START.
Dùng [quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md).
Ghi profile, nguồn và ngày nếu viện dẫn OKX hoặc Binance. Nautilus chỉ
đối chiếu hợp đồng tương đồng. Thiếu depth thật thì ghi rõ giả định.
Tại mỗi cutoff, tách số lệnh vào còn treo, lượng bảo vệ ảo, lượng đã cam kết
và lệnh thoát thật. Giữ ID và ordinal cả lúc phát lẫn lúc nhận. Đối chiếu
tổng vị thế, tiền, phí và reserve với sổ tính riêng. Bàn giao sớm ca đỏ nhỏ
nhất và đối chứng thay đúng một biến. Đối chiếu phiếu trước để tránh lặp.

Mỗi nhóm giữ ranh giới rõ với [phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL644_CL683_VI.md).
Khi route cho phép, kiểm cả chiều đối xứng và restore tại ranh giới
quyết định. Đừng tính cùng fixture dưới hai vai trò là hai kịch bản.
Với F13, so lịch sử caller cung cấp với danh sách đoạn độc lập được
ghim trước khi chạy. Tách sai số trên đầu vào đủ đoạn khỏi việc thiếu
chứng cứ về tập đoạn. Không coi chỉ số trên một tập con là kết quả toàn kỳ.
Với F17, ghi đường giá cụ thể, loại dữ liệu dùng kích hoạt và dữ liệu khớp.
Không suy đoán đường giá thật chỉ từ high/low. Không chạy CI hay dùng dữ liệu mới.

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL684 | F17 | Long limit trong gap xuống dưới SL. So entry đã có hiệu lực và entry gửi sau Open, ghi giá và thời điểm thoát khả thi đầu tiên. |
| CL685 | F17 | Short có TP và SL cùng bar, giá quay lại entry nhiều lần. Cố định thứ tự cực trị và thay một đoạn quay đầu sau fill. |
| CL686 | F17 | TP chạm ngay tick entry nhưng khối lượng đúng đủ entry. So khi có thêm một lot độc lập cùng giá trước và sau ACK. |
| CL687 | F17 | Stop đã kích hoạt khi quote bị rút. Giữ trade trigger, đổi riêng giá ask và bid khi depth quay lại. |
| CL688 | F17 | Hai mức TP giá sát nhau bị gộp về cùng tick. Kiểm thứ tự phân bổ trên một lot và lot dư sau hủy. |
| CL689 | F17 | Trailing đổi watermark ở biên 1m, phút sau mở gap qua ngưỡng cũ nhưng chưa qua ngưỡng mới. Đối chiếu long và short. |
| CL690 | F17 | Trigger theo mark chạm trước trade, sau đó trade chạm khi mark đã rời. Ghi loại nguồn được phép và chặn dùng mark làm depth. |
| CL691 | F17 | OCO thắng bằng partial, sibling đang pending cancel. Dời phần khớp kế qua đúng ranh giới cancel effective, giữ nguyên clock client. |
| CL692 | F17 | Lệnh thoát sống qua ranh giới hai bar cùng giá đóng và mở. So quote được nhận lại và hai quote độc lập, kiểm double fill. |
| CL693 | F17 | Đổi riêng volume và wick của phút sau cùng target đã terminal. Kiểm prefix report, phí và trạng thái bracket đã hoàn tất. |
| CL694 | F15 | Hai report tách biệt có cùng economic, available và received. Chỉ đảo source sequence, map từng parent sang callback theo log native. |
| CL695 | F15 | Một slot trước receipt, một slot trùng receipt. Đổi thứ tự cung cấp nhưng giữ lịch hợp lệ, kiểm đúng số lượt transfer và bill. |
| CL696 | F15 | Hai mã thanh toán cùng lúc, mark khác nhau. Bỏ duy nhất receipt không có transfer để kiểm wake đúng nguồn. |
| CL697 | F15 | Một nhượng lot diễn ra khi lệnh bên ngoài vẫn còn partial. Chốt owner tại hai fixing kẹp lần fill cuối và phần phí. |
| CL698 | F15 | Sau khi chủ cũ về zero, mở lại cùng chiều bằng fill mới. Correction cho bill cũ không được chia theo tỷ trọng mới. |
| CL699 | F15 | Bill nhỏ đúng một quantum giữa ba chủ, thay thứ tự đăng ký alpha. Tách quy tắc phân lẻ đã công bố khỏi sai tổng. |
| CL700 | F15 | Hai correction cùng số tiền khác revision. So gửi lại revision và bản mới có giá trị bằng nhau, kiểm không ghi trùng tiền. |
| CL701 | F15 | Hai callback có clock giống nhau, sửa cặp ID nguồn và dispatch cùng lúc trên bản sao. Ghi ranh giới xác thực digest riêng với clock. |
| CL702 | F15 | Transfer tại đúng lần reconnect sau forced close, thay riêng receipt thứ hai từ trước sang sau fixing. Chốt inventory khả dụng từng bước. |
| CL703 | F15 | Hai trader cùng số dư, chỉ một người có pending transfer. Bác gắn nhầm bằng chứng người kia hoặc ghi rõ thiếu binding. |
| CL704 | F18 | Chỉ còn một quantum headroom. IOC mở mã B trùng thời điểm giải phóng reserve do hủy partial mã A. Kiểm trước, tại và sau hiệu lực. |
| CL705 | F18 | Một order giảm dư trên chân short, reset vị thế về zero do closeout rồi mở lại bằng giá vốn khác. Không dùng quyền giảm cũ để tăng short. |
| CL706 | F18 | Hai ví cùng mã, một ví mất collateral sau khi đã qua admission. Đổi riêng số tiền rút quanh ngưỡng, kiểm execution-time guard và depth ví kia. |
| CL707 | F18 | Chi phí maker âm ở mã A phát sinh sau IOC B. Giữ mark và vốn, dời đúng lượt rebate qua thời điểm admission B. |
| CL708 | F18 | Hai khoản funding trái dấu khác instrument trong một pool. Chốt thứ tự bill theo profile trước khi đánh giá thanh lý. |
| CL709 | F16 | FOK bị bác trên mức cuối vì thiếu một lot, thử lệnh kế cùng limit khác owner và đối chiếu depth sau restore. |
| CL710 | F16 | Giá amend ưu tiên tốt hơn nhưng lượng dư dưới minimum sau partial. Kiểm lệnh gốc còn sống khi amend thất bại. |
| CL711 | F16 | Partial qua hai mức phí khác nhau, hủy phần dư ngay khi đủ minimum. Phân biệt tiền đã chi, reserve được nhả và turnover. |
| CL712 | F16 | Lệnh mua bằng quote budget, tick và lot lẻ. Dựng bảng số lot quanh ngưỡng khi trừ phí quote hoặc base. |
| CL713 | F16 | Hai lệnh cùng giá, lệnh trước giảm lượng rồi tăng lại. So quyền ưu tiên khi có đúng một lot ở mức chạm. Chỉ chấm nếu có hợp đồng queue. |
| CL714 | F13 | CL679 với đoạn giữa hòa vốn nhưng thay số lần thắng và thua. Dùng manifest độc lập chốt đầy đủ đoạn, so win rate toàn kỳ và tập con. |
| CL715 | F13 | Hai đoạn trung tính liên tiếp, bỏ một hoặc cả hai. Giữ vị thế, cash và tổng phí, đọc turnover, thời gian giữ và số lần flat. |
| CL716 | F13 | Lặp một đoạn trung tính với source gốc hoặc ID mới. Tách duplicate đã biết với hai vòng thật được quyền tồn tại. |
| CL717 | F13 | Đoạn đầu có rebate bù phí bằng zero. Bỏ prefix và kiểm độ phủ theo khoảng thời gian mà caller yêu cầu. |
| CL718 | F13 | Đoạn cuối mở rồi đóng về đúng cash đầu đoạn. Kiểm thiếu suffix qua time range, không suy từ ending NAV. |
| CL719 | F13 | Hai đoạn có cùng boundary snapshot nhưng lịch sử win/loss khác nhau. Đổi chéo đoạn giữa hai run và kiểm lineage, giữ nguyên vị thế. |
| CL720 | F13 | V2 có funding thật ở cả ba đoạn, đổi đúng một đoạn sang CarryBundle rỗng. So chạy liền, cold restore và lý do từ chối. |
| CL721 | F13 | Hai alpha cùng lệnh tổng, một alpha hòa, một alpha thắng. Kiểm denominator theo closed trade, fill và allocation trong mỗi báo cáo có hỗ trợ. |
| CL722 | F13 | Đảo chiều hai lần qua zero trong cùng ns, fee làm lãi gộp thành lỗ ròng. Chốt thứ tự đóng và dấu PnL sau nối. |
| CL723 | F13 | Rút ngắn trang cuối nhưng giữ tổng tiền, rồi nạp lại page cuối hợp lệ. Kiểm phân biệt page thiếu, segment thiếu và lịch sử đủ. |
