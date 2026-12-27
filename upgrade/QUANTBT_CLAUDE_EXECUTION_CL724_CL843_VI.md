# CL724–843 · Kiểm định đối chiếu trên tám nhóm

Bobby duyệt tăng số nhóm ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl724-cl843), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl724-cl843),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL684_CL723_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Quyết định này thay trần bốn nhóm của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi còn 30, 15 và 5. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL724_CL843_VI.md và WAITING khi xong nếu chưa có phiếu mới.

Claude giữ D/pins.sha256, core b0da76d4 và ELF 078bb6e2 trên cả hai vai trò.
Chỉ ghi D và nối CHANNEL. Không sửa Git, source, host, job, không CI,
push, dữ liệu mới, giao dịch hay optimizer. Chỉ một probe và một quick
đã đo dưới 768 MiB, qua Primus, mỗi lượt một worker. Quản lý scratch
tăng tối đa 1 GiB, chừa 5 GiB và 100.000 inode. Dừng cấp thêm lượt
nếu thiếu ngân sách, giữ evidence, báo ngay và tiếp tục review tĩnh.
Áp dụng launcher, kiểm tra trước và sau, cleanup và seal4.py như phiếu trước.
Không sửa tệp sau niêm. Đính chính riêng kèm manifest gốc.

## Tiêu chí

Tối đa 100 ca mỗi ID mỗi vai trò. Mỗi ID có delta so với receipt cũ,
giả định được kiểm, contract, route, profile, owner, clock và oracle độc lập.
Nếu trùng một ca trước, dùng biến thể tương tác mới và dẫn ID cũ.
Ghi từng bước về order, fill, depth, reserve, phí, vị thế và tiền trong phạm vi.
Tách lỗi fixture, guard, giới hạn route, quan sát và sai hợp đồng. Route
không hỗ trợ ghi PARTIAL. Đừng suy diễn điều kiện mới thành bug của pin.
Ghi rõ nguồn policy, ngày và profile nếu dùng OKX hay Binance. Nautilus
chỉ dùng trong giao semantics. Tách giả định đường giá khỏi dữ kiện có
thể quan sát. Với mỗi FINDING, cung cấp đối chứng một biến, sự kiện sai
đầu tiên, số tiền hoặc lot lệch và tác động restore. Người đọc chéo ưu tiên
mọi ca đỏ, ca đối chứng thất bại và ít nhất một mẫu đạt của mỗi nhóm.
Codex tiếp nhận từng biên nhận và tái kiểm bản sửa riêng trên ứng viên.

| Dải | Owner kiểm | Phạm vi |
|---|---|---|
| CL724–738 | F17 | V4/V5 và thứ tự chạm giá |
| CL739–753 | F17 | BAR1M, trailing và bảo vệ |
| CL754–768 | F15 | Quyền sở hữu và callback |
| CL769–783 | F15 | Funding, phí và thứ tự ledger |
| CL784–798 | F18 | Maintenance, hedge và thanh lý |
| CL799–813 | F16 | Depth, loại lệnh và vòng đời reserve |
| CL814–828 | F13 | Chính xác win rate và provenance |
| CL829–843 | F13 | Đối soát chéo endpoint và archive |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL724 | F17 | Entry BUY tại Low đúng một tick trước khi đóng. So lệnh gửi sau Low với lệnh có sẵn, ghi giá sớm nhất đủ điều kiện. |
| CL725 | F17 | Short SELL xuất hiện khi giá đã qua High. Đổi High trước lúc đặt và giữ suffix, không cho khớp ngược. |
| CL726 | F17 | Entry và TP cùng giá sau khi lượng tử hóa. Đổi duy nhất một tick của TP, tách guard và fill ngay. |
| CL727 | F17 | LIMIT đang chờ qua khoảng trống calendar. Bar đầu sau gap mở tốt hơn limit và chạm SL, không dùng Close bar cũ để quyết định giá. |
| CL728 | F17 | Hai entry OCO ngược chiều, gap qua một bên rồi quay lại. Đảo thứ tự khai báo, theo dõi cả hai report. |
| CL729 | F17 | OCO có một chân stop-limit đã kích hoạt nhưng chưa fill. Chân kia chạm trước lần hồi về limit, xét trigger-OCO và fill-OCO tách riêng. |
| CL730 | F17 | Amend stop thành mức vừa bị vượt trên đoạn trước. Giữ đường tương lai, kiểm hiệu lực ở Open kế và trigger qua gap. |
| CL731 | F17 | Bar doji cùng O và C, có hai lần trở về Open sau entry. Tách biến động tròn khỏi số lần chạm được dùng. |
| CL732 | F17 | Hai bar kề nhau có cực trị bằng nhau, lệnh hết hạn chính giữa. Kiểm không nhập nhằng giá tại biên với lần chạm cũ. |
| CL733 | F17 | Đổi độ phân giải đường đơn điệu thành nhiều tick, giữ mọi ngưỡng có cùng lần vượt. So fill và PnL khi không thêm quyền dùng volume. |
| CL734 | F17 | Đường cùng H trước L nhưng có và không có pullback qua stop trước TP. Xuất từng kết quả thay vì ép cùng PnL. |
| CL735 | F17 | Giữ OHLC, thay nửa sau sau khi đã đóng đủ bằng SL. Lệnh mở lại chỉ hợp lệ khi có intent mới. |
| CL736 | F17 | Thêm bar rỗng giữa signal và giá chạm. Phân biệt trading halt, missing thật và bar volume zero theo capability. |
| CL737 | F17 | Hai chiến lược dùng cùng client tag trên hai instrument có tick khác nhau. So route direct và prepared với lưới đổi chỗ. |
| CL738 | F17 | Đổi riêng order tape suffix sau lần hủy OCO thắng. Kiểm prefix fill, winner, phí và trạng thái lệnh còn lại ở Python và Rust. |
| CL739 | F17 | Trailing long bật chính tại High phút trước, phút sau mở ở ngưỡng dừng. So bằng ngưỡng và lệch một tick. |
| CL740 | F17 | Trailing theo tỷ lệ, watermark nhích ít hơn một tick stop qua ba phút. Đối chiếu làm tròn từng bước với watermark thật. |
| CL741 | F17 | Stop đã kích hoạt, mất thanh khoản hai phút, giá phục hồi. Không tự biến stop-market thành limit. |
| CL742 | F17 | Partial target khớp trước khi trailing bật. Kiểm lượng còn được phép bảo vệ ở hai locus. |
| CL743 | F17 | Hai child dùng cùng trigger nhưng khác tỷ trọng, entry chỉ khớp một lot. Dựng tổng lượng có thể thoát khi cả hai cùng chạm. |
| CL744 | F17 | Khớp thêm entry sau khi stop đã giảm một phần. Kiểm tái kích hoạt theo policy cumulative và incremental. |
| CL745 | F17 | Parent cancel có hiệu lực khi chưa thấy report lần khớp cuối. So phần lot sinh child ở engine và tại client. |
| CL746 | F17 | Đổi riêng mark sau seal trước client receipt. Kiểm snapshot nào được dùng cho liquidation và báo cáo NAV. |
| CL747 | F17 | Giá chỉ chạm trong phút có dữ liệu chưa khả dụng. Thay đường phút đó và kiểm trước publication không lộ trigger. |
| CL748 | F17 | Chèn phút có Low hợp lệ nhưng High thấp hơn Open. Kiểm từ chối trước khi ghi bất kỳ fill nào. |
| CL749 | F17 | Thiếu cả phút đúng lúc GTD hết hạn. So giao thức giữ lệnh và từ chối dữ liệu, không tự bù giá chạm. |
| CL750 | F17 | Chia phút cuối thành hai đoạn với cùng điểm đóng và volume cộng đúng. Cố định depth riêng tại entry và stop. |
| CL751 | F17 | Wick sát deadline làm phát sinh stop, report sau deadline. Tách terminal tại venue và terminal client, restore ở giữa. |
| CL752 | F17 | Một phút có ba lần qua watermark cùng giá. Đổi số tick lặp không thêm depth, không phát thêm lệnh thay thế giống nhau. |
| CL753 | F17 | Qua ranh giới ngày UTC khi bracket còn sống. Tách rollover, funding và thay đổi session ID, kiểm đúng owner. |
| CL754 | F15 | Ba wake cùng ns, hai nguồn chia sẻ economic_at nhưng available_at khác. So ghép từng nguồn khi đổi thứ tự truyền vào. |
| CL755 | F15 | Một native callback sinh ba transfer cùng dispatch. Kiểm không coi các dòng khác chủ là duplicate. |
| CL756 | F15 | Một cặp alpha trao đổi hai mã theo hai hướng. Tách dấu, quantum và đơn vị lot khi tổng giá trị chuyển bằng nhau. |
| CL757 | F15 | Hai alpha gửi target giữ nguyên sau transfer. Thêm callback trống không được sinh realized PnL hoặc bill mới. |
| CL758 | F15 | Một lần chuyển diễn ra khi còn lô fractional theo multiplier. Kiểm tổng giá trị chuyển theo tick-lot, tránh đổi đơn vị sang base. |
| CL759 | F15 | Dời thời điểm nhận sửa phí xuyên qua quyết định phân bổ lại. Chỉ phí đã nhận được vào thông tin quyết định. |
| CL760 | F15 | Cùng một dispatch, chỉnh riêng received_at trên snapshot bản sao nhưng giữ economic_at. Đối chiếu ranh giới xác thực. |
| CL761 | F15 | Có callback không tạo lệnh trước lần chuyển thật. Xóa callback trống trong oracle, giữ đúng quan hệ nguồn và transfer. |
| CL762 | F15 | Hai actor cùng mã có opening mark khác nhau do nguồn cũ và mới. Kiểm từ chối tham chiếu không hợp lệ từng actor. |
| CL763 | F15 | Ba chủ cùng giảm, tổng giảm lớn hơn tồn thật do partial chưa nhận. So quyền đã commit và quyền hiện hành. |
| CL764 | F15 | Hoán vị khai báo alpha khi cùng reference và giá limit khác nhau. Tách lựa chọn giá nội bộ với giá lệnh ngoài. |
| CL765 | F15 | NAV đến sau quyết định theo hạn mức phần trăm. Thay số NAV tương lai, giữ nguyên số lot đã quyết định. |
| CL766 | F15 | Client restore sau nhận report nhưng trước submit target. Không được ghi hai transfer khi dựng lại callback. |
| CL767 | F15 | Một owner rời rồi trở lại cùng tên sau khi sổ flat. So cách liên kết các phí và bill cũ theo identity. |
| CL768 | F15 | Chuyển quyền trong khi hai mã kết thúc phiên lệch nhau một ns. Không cấp quyền mới cho mã đã đóng. |
| CL769 | F15 | Funding âm đúng t0 với vị thế short mở sẵn, lệnh đóng tại cùng tick. Ghi fixing và thứ tự fill theo dispatch. |
| CL770 | F15 | Đổi chiều qua zero ở đúng mốc funding bằng một fill hoặc hai fill. Chỉ yêu cầu tương đương nếu fixing không xen giữa. |
| CL771 | F15 | Giảm một phần trước fixing và hủy phần dư sau fixing. Tính tiền từ actual lots, tách phần đang được reserve. |
| CL772 | F15 | Hai lần fixing không đổi vị thế nhưng rate đổi dấu. Dời receipt bill đầu sau bill thứ hai, kiểm balance và NAV client. |
| CL773 | F15 | Sửa rate từ số khác zero về zero sau thanh lý. Theo dõi hoàn tiền cho owner cũ khi tài khoản phẳng. |
| CL774 | F15 | Bill của mã A nhận muộn sau khi mã B dùng hết cash. So clock economic, posting và admission từng lần. |
| CL775 | F15 | Ba người nắm giữ, tổng bill âm một đơn vị rồi hoàn lại. Dựng prefix share theo cùng khóa owner qua hai revision. |
| CL776 | F15 | Correction gắn cùng bill nhưng khác settlement. Chặn ghi sai ví hoặc ghi rõ profile thiếu hỗ trợ. |
| CL777 | F15 | Phí thu bằng đồng thứ ba có FX cũ tại fill, FX mới khi report tới. Kiểm lưu rate, dấu và định giá riêng từng clock. |
| CL778 | F15 | Một fill có rebate và phí thanh toán đồng thời. Tổng net bằng zero, vẫn cần chứng cứ riêng từng khoản. |
| CL779 | F15 | Partial cuối thấp hơn fee minimum. So điều kiện thu theo fill và theo order, chỉ chấm mô hình khai báo. |
| CL780 | F15 | Sửa commission sau transfer nội bộ, theo dõi chi phí của owner nhận fill thay vì chủ đang giữ hàng. |
| CL781 | F15 | Gửi lại cùng posting ID với số tiền khác một quantum sau restore. Kiểm không làm đổi phiên đã chốt. |
| CL782 | F15 | Cắt tại thời điểm có cả funding, fee và release collateral. Đối soát bằng tổng các bucket trước và sau từng posting. |
| CL783 | F15 | Chốt hai mã ở hai FX khác nhau về cùng reporting currency. Đảo thứ tự đọc audit không được thay đổi PnL. |
| CL784 | F18 | Equity vừa bằng MM sau trả phí taker, lệnh tăng và giảm ở hai mã. Kiểm eligibility riêng mỗi lệnh và tổng pool. |
| CL785 | F18 | Tồn short và long bằng nhau cùng mã, mark đi qua ngưỡng của một chân. So gross IM và quyền đóng độc lập. |
| CL786 | F18 | Hai mã cùng pool có lợi nhuận trái dấu, chỉ một mark đổi sau cutoff. Kiểm không cứu thanh lý bằng mark tương lai. |
| CL787 | F18 | Mandate đã tạo, khoản nạp đến giữa breach và arrival. Ghi rõ quy tắc tái kiểm shortfall tại lúc IOC tới. |
| CL788 | F18 | Hai mandate tiêu cùng depth, đưa giá mức thứ hai ra ngoài band. Kiểm không cho bên sau dùng lại mức đầu. |
| CL789 | F18 | Thanh lý partial kèm phí làm breach kéo dài một quantum. Đo số lần retry và thời điểm mở mandate mới. |
| CL790 | F18 | Không có depth ở lần cưỡng bức đầu, lệnh thoát tự nguyện khớp trước lần kế. Tránh đóng dư rồi đảo chiều. |
| CL791 | F18 | Giữ nguyên tổng vốn, đổi tỷ trọng giữa hai wallet có haircut khác nhau. Kiểm nguồn định giá từng bucket. |
| CL792 | F18 | Vị thế đã được stop bảo vệ, mandate cưỡng bức tới trước receipt stop. Đối soát tồn khả dụng và tránh hai lần ghi phí. |
| CL793 | F18 | Sửa lệnh tăng khối lượng tại đúng lúc mark hết hạn. Không chiếm thêm reserve nếu nguồn giá không hợp lệ. |
| CL794 | F18 | Tắt MMR trong profile hỗ trợ, phí làm cash âm. Kiểm đường giảm rủi ro và số deficit còn phải báo cáo. |
| CL795 | F18 | Nhiều tier cùng danh nghĩa đúng ngưỡng bậc. Đổi một lot trước và sau partial, ghi công thức áp cho từng bậc. |
| CL796 | F18 | Vay dự kiến từ hai GTC cùng ví, thu hồi credit của đúng một lệnh. Theo dõi lệnh còn được tài trợ sau amend. |
| CL797 | F18 | PnL chưa thực hiện chuyển dấu trong một phút, cùng điểm đóng. Kiểm mark hợp lệ dùng tại từng risk check. |
| CL798 | F18 | Chỉ thay clock reconnect sau bankruptcy. Tổng deficit, tiền bồi hoàn và số lot cưỡng bức phải bất biến trên sổ native. |
| CL799 | F16 | Post-only tại best đối ứng khi snapshot đến đúng giờ submit. Đổi một tick và giữ book, so bác và đứng sổ. |
| CL800 | F16 | Hai lệnh IOC cùng một giá đến cùng ns, cùng một lot thanh khoản. Đảo nguồn theo quy tắc phân xử và kiểm người thắng. |
| CL801 | F16 | FOK qua ba mức, tổng đủ nếu tính cả liquidity đã bị lấy bởi IOC trước. So khi IOC đầu không có quyền khớp. |
| CL802 | F16 | FOK bị bác vì thiếu tiền phí, lệnh sau có đúng tiền. Kiểm không tiêu quote hoặc tạo fee ở ca đầu. |
| CL803 | F16 | Market buy có cap theo quote và nhiều tick giá. Giải phương trình số lot với phí từng mức bằng số nguyên. |
| CL804 | F16 | Khớp maker một phần, amend giá vào spread nhưng chưa crossing. Kiểm giá vốn phần cũ, priority và pending fee. |
| CL805 | F16 | Replace tăng lot vượt vốn một đơn vị. Đảm bảo trạng thái lệnh cũ đúng theo contract atomic hoặc cancel-first. |
| CL806 | F16 | Hai cancel trùng intent, ACK bị đảo thứ tự. Release đúng một lần dù không còn working order. |
| CL807 | F16 | GTD tại chính thời điểm có trade print. Xác định thứ tự expire và match theo scheduler, kiểm trước và sau một ns. |
| CL808 | F16 | Lệnh ice hoặc slice thiếu lot tối thiểu ở đuôi. Tính lượng đã phát, còn chờ và terminal reason, không làm tròn thành lot mới. |
| CL809 | F16 | Basket hai chân có leg sau thiếu đúng phí minimum. Kiểm rollback depth, reserve và posting từng tài sản trong profile atomic. |
| CL810 | F16 | Triangle dùng net output sau rebate. Giữ giá và chỉ đổi đơn vị tính phí, kiểm lot hợp lệ chân kế. |
| CL811 | F16 | Lệnh đuổi giá chỉ đổi quote một tick khi amend trước còn pending. So số lần submit, priority và giữ tiền thừa. |
| CL812 | F16 | Quote mới cùng giá nhưng sequence thấp hơn sau reconnect. Kiểm bỏ stale theo hợp đồng trước khi đo remaining depth. |
| CL813 | F16 | Depth cùng giá xuất hiện ở hai market độc lập, có ticker hiển thị giống nhau. Tách owner của book và quy tắc lot. |
| CL814 | F13 | Đoạn giữa có hai lần đóng hòa và một lần mở lại. Đối soát nhóm win/loss/flat và mẫu số theo episode với manifest. |
| CL815 | F13 | Bỏ đoạn không có fill nhưng có funding bù phí. So net bằng nhau với breakdown gross, cash và số dòng posting. |
| CL816 | F13 | Ba đoạn có cùng opening và closing, xoay thứ tự đoạn. Kiểm ranh giới ordered horizon khi giá trị tài khoản không đổi. |
| CL817 | F13 | Bổ sung đoạn toàn lệnh bị từ chối giữa hai vòng lãi và lỗ. Win rate giữ nguyên, số reject và thời gian hiện diện phải đủ. |
| CL818 | F13 | Một episode bắt đầu trước cửa sổ báo cáo và đóng sau ranh giới đầu. Xác minh quy tắc inclusion và phí mở. |
| CL819 | F13 | Một episode chưa khép tại cuối kỳ. Dời close sang đầu kỳ sau, kiểm không tự chấm thắng bằng unrealized. |
| CL820 | F13 | Cùng mã đóng từng phần lãi rồi lỗ, tổng gross zero nhưng net âm. So số trade thắng với số episode thắng. |
| CL821 | F13 | Đảo chiều ba lần trong cùng lệnh tổng, dư phí lẻ một đơn vị. Dựng lại số tiền allocation đúng dấu trước khi phân loại. |
| CL822 | F13 | Maker rebate biến hòa thành thắng và maker fee biến hòa thành thua trên cùng tape. Kiểm đối xứng long và short. |
| CL823 | F13 | Hai instrument có số vòng 1 và 9, tỷ lệ thắng khác nhau. Đối chiếu mẫu số gộp, không lấy trung bình đơn giản. |
| CL824 | F13 | Thay đổi thứ tự đọc các trang audit giữa hai lần tính. Tách idempotence của report khỏi dedup lúc nhập. |
| CL825 | F13 | Một lần hủy được báo sau terminal fill cùng ID. Không thêm episode hoặc thay giá đóng vì trạng thái đến muộn. |
| CL826 | F13 | Một claim chỉ có các lệnh hết hạn. So null, zero và unsupported cho win rate ở các route có mẫu số rỗng. |
| CL827 | F13 | Kiểm source ID đủ lớn qua ranh 2^53 trong lịch sử nhiều đoạn. Phát hiện alias khi qua JSON hay DataFrame. |
| CL828 | F13 | Kết quả archive thiếu đoạn đã được niêm ngoài archive. So hash theo thứ tự, tách giới hạn xác minh với lỗi tính tiền. |
| CL829 | F13 | Một mã, multiplier khác 1 và phí lẻ. Dùng cùng tape actual fills, so ledger với portfolio một mã trong phần hỗ trợ. |
| CL830 | F13 | Có hai asset dùng cùng lịch nhưng một asset ngừng báo giá. So mark carry hợp lệ với cấm dùng giá carry làm fill. |
| CL831 | F13 | Cùng WFO fold có mở vị thế qua biên. Đối chiếu reset vốn và carry theo đúng policy, không chạy optimizer. |
| CL832 | F13 | Tách order outcome với trade episode khi action gồm hai instrument có PnL trái dấu. So tỷ lệ thắng theo từng đơn vị. |
| CL833 | F13 | Thanh lý chia hai IOC và có fill thủ công xen giữa. Kiểm số episode, số forced fills và tổng phí trong archive. |
| CL834 | F13 | Chuyển trạng thái từ known sang corrected qua receipt. Chụp APF trước và sau, kiểm không sửa prefix theo dữ kiện tương lai. |
| CL835 | F13 | Thử nối tail giống hệt hai lần qua restore và reload archive. Phân biệt retry idempotent và history trùng nguồn bị bác. |
| CL836 | F13 | Hai đoạn có audit đầy đủ nhưng khác tick size tại rollover. Xác nhận không suy diễn cùng đơn vị từ symbol giống nhau. |
| CL837 | F13 | Đổi một instrument ID giữa hai kết quả prepared cùng symbol, cùng giá. Kiểm không gộp nhầm realized hoặc win rate. |
| CL838 | F13 | Cùng clock đóng hai symbol, callback thứ hai dời trễ. So exposure đã biết với return có NAV chưa khả dụng. |
| CL839 | F13 | Cash có ba đồng với FX đến lệch nhau, một nguồn bị sửa trễ. Kiểm reporting cutoff và lineage từng tỷ giá. |
| CL840 | F13 | Phí có native count rất nhỏ và NAV lớn. Phân loại dấu realized từ posting, tránh dùng chênh NAV binary64. |
| CL841 | F13 | Warm và cold restore giữa mark và settlement. So vòng đã đóng với realized được post sau cùng và clock công bố. |
| CL842 | F13 | Một fill có hai trang bằng chứng phí. Thử mất một trang, đảo trang hoặc lặp trang, kiểm báo thiếu thay vì suy phí bằng zero. |
| CL843 | F13 | Đối chiếu cùng kịch bản đầu-cuối qua direct, prepared và archive trong giao chung. Ghi capability, checksum các posting và nêu điểm đầu tiên sai lệch. |
