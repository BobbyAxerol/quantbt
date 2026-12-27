# CL844–963 · Kiểm định đối chiếu trên tám nhóm

Bobby duyệt tăng số nhóm ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl844-cl963), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl844-cl963),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL724_CL843_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi còn 30, 15 và 5. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL844_CL963_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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

Kiểm lại hash toàn bộ manifest trước khi gửi. Ghi trạng thái lượt chạy
riêng với trạng thái ID tổng hợp khi bàn giao bổ sung. Dẫn attempt cũ,
giữ cả hai dấu vết. Kiểm riêng TP đã trigger nhưng chưa fill còn working
và TP đã terminal. Tách điều kiện admission khỏi maintenance đang giữ.

| Dải | Owner kiểm | Phạm vi |
|---|---|---|
| CL844–858 | F17 | V4/V5, thứ tự giá và thời hạn |
| CL859–873 | F17 | BAR1M, quyền bảo vệ và trigger-OCO |
| CL874–888 | F15 | Phân bổ giữa alpha và callback |
| CL889–903 | F15 | Funding, FX và phí sau điều chỉnh |
| CL904–918 | F18 | Bảo trì, thanh lý và hedge |
| CL919–933 | F16 | Depth, thuật toán chia lệnh và reserve |
| CL934–948 | F13 | Win rate, PnL và mẫu số |
| CL949–963 | F13 | Đối soát liên endpoint và khôi phục |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL844 | F17 | BUY stop vượt Open rồi quay dưới trigger trước limit, lệch một tick |
| CL845 | F17 | SELL stop-limit gap dưới cả hai ngưỡng, quay về limit hoặc về trigger |
| CL846 | F17 | Hai BUY LIMIT bậc thang, chỉ lệnh sau sinh stop chạm tại Close |
| CL847 | F17 | Entry đoạn cuối, TP trùng High đã qua, đối chứng quay lại TP |
| CL848 | F17 | Short sau Low, stop đúng High cũ khi chạm lần hai |
| CL849 | F17 | Hết hạn ở Open có gap, chỉ dời expiry một đơn vị clock |
| CL850 | F17 | Đổi stop ở Close trước lỗ lịch, giá chỉ chạm mức cũ |
| CL851 | F17 | Hai mã mở khác giờ, AMEND lọt giữa hai Open |
| CL852 | F17 | Cancel sau Open bị khuyết, so thiếu dòng với thiếu quote |
| CL853 | F17 | Đảo hai dòng trùng index, xung đột High ở một mã duy nhất |
| CL854 | F17 | Low cách BUY LIMIT một ULP trên tick 0,25, direct và prepared |
| CL855 | F17 | Lệnh tại close qua ngày UTC, chỉ dời receipt |
| CL856 | F17 | Chia đoạn High xuống Low thành hai điểm trùng giá khi không thêm depth |
| CL857 | F17 | Phản chiếu giá long short với spread cố định và phí mỗi lot |
| CL858 | F17 | Cùng OHLC và cực trị đầu, có hoặc không bật ngược giữa entry và stop |
| CL859 | F17 | TP trigger không fill còn working khi stop xuyên, so với hủy TP trước xuyên |
| CL860 | F17 | TP khớp một lot rồi depth cạn, stop sau đó chỉ có quyền trên phần dư |
| CL861 | F17 | Hai TP cùng trigger, một rejected một working không fill, rồi stop xuyên |
| CL862 | F17 | Toàn bộ TP terminal không fill, kiểm stop với dữ kiện trigger kế tiếp |
| CL863 | F17 | Fill-OCO và trigger-OCO trên cùng print, limit nằm ngoài bid |
| CL864 | F17 | Stop chạm trong lúc ACK hủy TP về muộn một phút, restore giữa hai clock |
| CL865 | F17 | Stop-limit đang chờ quay đầu, TP nhận thêm depth sau khi stop đã thắng |
| CL866 | F17 | Trailing hạ đỉnh bằng amend ngay phút gap, đối chiếu đỉnh mới với cũ |
| CL867 | F17 | Trailing chạm đúng một tick sau partial TP, commission mỗi con |
| CL868 | F17 | Hai bracket khác owner có cùng stop, chỉ một cha có fill trước seal |
| CL869 | F17 | Cha hủy dư và con nhận fill cùng phút, dời riêng ACK cha |
| CL870 | F17 | Maintenance thiếu quote rồi stop chạm trước quote tiếp theo, kiểm khóa lot |
| CL871 | F17 | Dừng tại seal sau TP không fill, restore trước receipt rồi thay Low tương lai |
| CL872 | F17 | Hedge hai bên đối xứng có trailing, chỉ một mark hết hạn trong phút |
| CL873 | F17 | Đáo hạn con ở ranh phút khi không có quote, so quote muộn một ns |
| CL874 | F15 | Một owner giảm về zero rồi tăng lại khi ACK cũ còn trễ, kiểm quyền mới |
| CL875 | F15 | Hai alpha trùng client ID khác mã, callback cancel chỉ tới đúng cặp |
| CL876 | F15 | Hai alpha trùng số revision, reject stale amend trong lúc bên kia khớp |
| CL877 | F15 | Split một alpha thành hai intent, kiểm quota khi cash vừa thiếu đơn vị cuối |
| CL878 | F15 | Đảo tên owner giữ nguyên arrival và tie-break khai báo, so phí và lot |
| CL879 | F15 | Một alpha bị từ chối trước admission, kiểm callback của alpha còn lại |
| CL880 | F15 | Fill hai lần trước lần ACK đầu tiên, đối chiếu số callback theo loại event |
| CL881 | F15 | Callback từ fee correction sau đóng, kiểm không hồi sinh inventory |
| CL882 | F15 | Lặp receipt sau reconnect giữa partial và cancel, không cấp lại quyền |
| CL883 | F15 | Owner nhận snapshot có mark trễ, biến đổi duy nhất NAV chưa nhận |
| CL884 | F15 | Hai owner có cùng instrument khác side, callback bắt nguồn từ funding |
| CL885 | F15 | Đóng hết một phần phân bổ khi owner khác đã treo reduce, kiểm khóa kép |
| CL886 | F15 | Mandate thu hồi inventory trước callback đặt mới, đối chiếu theo cursor |
| CL887 | F15 | Đổi thứ tự payload nhiều mã nhưng giữ sequence toàn account qua restore |
| CL888 | F15 | Mở lại session với alpha bị loại khỏi universe, kiểm reject hoặc snapshot cũ |
| CL889 | F15 | Ví zero, rebate và debit cùng timestamp, thay duy nhất thứ tự bill |
| CL890 | F15 | Cash đủ phí trước funding thiếu một quantum sau funding, so đảo nguồn |
| CL891 | F15 | Rebate nhận trễ qua hai lần đổi FX, khóa rate và clock từng bút toán |
| CL892 | F15 | Funding sửa hai lần sau khi đảo side, truy ngược lot tại fixing gốc |
| CL893 | F15 | Bill cùng ID khác mã, sửa một mã và replay correction trùng |
| CL894 | F15 | Fixing giữa hai partial chung timestamp, thay sequence một đơn vị |
| CL895 | F15 | Sửa rate về zero sau liquidation, kiểm cash và deficit tách biệt |
| CL896 | F15 | Thanh toán âm trên ví phụ và hoàn phí ví chính, không bù FX ngầm |
| CL897 | F15 | Chia phí dưới quantum nhiều lần rồi hoàn một phần, so phần dư khi restore |
| CL898 | F15 | Maker chuyển taker sau amend, đối chiếu phí từng fill và rebate cũ |
| CL899 | F15 | Funding cuối UTC, thay ngày receipt giữ nguyên phiên tính entitlement |
| CL900 | F15 | Funding correction có FX hết hạn đúng cutoff, kiểm rollback cả revision |
| CL901 | F15 | Sửa fee sau archive có hai round trip, kiểm gắn đúng lần đóng |
| CL902 | F15 | Hai settlement cùng số dư khác precision, hoán vị thứ tự fee |
| CL903 | F15 | Bản ghi có funding chưa tới client khi account đã ghi, so hai snapshot |
| CL904 | F18 | NAV bằng MM khi đã giữ vị thế, so mở mới tại cùng ngưỡng và lệch một quantum |
| CL905 | F18 | Mark rơi dưới MM rồi hồi đúng MM khi mandate tới, kiểm quyền tiếp tục |
| CL906 | F18 | Hai side có cùng tổng gross khác net, đối chiếu phân bổ IM sau partial |
| CL907 | F18 | Phí liquidation đẩy pool trở lại dưới MM, thiếu đúng một lot depth |
| CL908 | F18 | Liquidation IOC không fill rồi giá hồi trước retry, kiểm giải phóng khóa |
| CL909 | F18 | Hai mandate cùng dùng quote, mandate đầu giảm thiếu một lot để hồi an toàn |
| CL910 | F18 | Stop đã giữ hết lot khi mandate tới, kiểm không bán quá inventory |
| CL911 | F18 | Một mã stale mark, đổi duy nhất mark mới của mã còn lại cùng ví |
| CL912 | F18 | Haircut một ví phụ đổi tại cutoff khi mark chính giữ nguyên, kiểm stress |
| CL913 | F18 | Hai tỷ giá ngược chiều, kiểm quy ước FX khi collateral âm |
| CL914 | F18 | Lỗ short được bù bởi long cùng mã, so reserve đang khóa và đã hủy |
| CL915 | F18 | Nợ tăng thêm một quantum giữa trigger và IOC, đối chiếu size và phí |
| CL916 | F18 | Thanh lý một chân trước funding receipt nhưng sau fixing, kiểm lot tính bill |
| CL917 | F18 | Hai phiên cùng seed tách tài khoản, chỉ một phiên thiếu collateral |
| CL918 | F18 | Cold restore sau closeout trước release reserve, so NAV và deficit theo ví |
| CL919 | F16 | Slice cuối nhỏ hơn min lot, so gộp phần dư với từ chối có lý do |
| CL920 | F16 | Slice đủ lot nhưng thiếu min notional một tick sau đổi giá |
| CL921 | F16 | Hai slice trùng lịch sau gap, depth chỉ vừa một con và phí |
| CL922 | F16 | Hủy parent giữa ACK và timeout khi một slice còn working |
| CL923 | F16 | Chase chạm cap đúng tick khi quote chỉ đổi size, kiểm mất ưu tiên |
| CL924 | F16 | AMEND marketable sau FOK thiếu một lot, so hàng đợi khi amend rejected |
| CL925 | F16 | Post-only thay giá xuyên ask lúc spread co một tick, so lệnh cũ |
| CL926 | F16 | REPLACE tăng size nhưng IM đủ đúng phần cũ, kiểm phí đã giữ |
| CL927 | F16 | IOC xuyên hai tầng có cùng giá khác ID, replay một update trùng |
| CL928 | F16 | FOK với depth ngoài limit đủ bù phần thiếu, kiểm depth còn lại bằng lệnh sau |
| CL929 | F16 | Hai FOK tranh nhau một lot cuối, hoán vị arrival giữ nguyên book |
| CL930 | F16 | Cancel toàn dư sau fill maker rồi phí taker tới muộn, kiểm release |
| CL931 | F16 | Lệnh iceberg nạp lại khi depth công bố chưa đổi, kiểm quota theo generation |
| CL932 | F16 | GTC qua gap chạm lại cùng quote ID, so refresh bằng sequence mới |
| CL933 | F16 | Reduce-only bị clip do owner khác đóng trước, kiểm phần phí dự trù thừa |
| CL934 | F13 | Gross dương bằng phí đúng một quantum, ghi riêng hòa vốn và mẫu số |
| CL935 | F13 | Hai lần partial khác dấu tạo một episode hòa sau funding |
| CL936 | F13 | Đảo qua zero một fill có phí lẻ, kiểm phân bổ cho lần đóng và mở |
| CL937 | F13 | Một short đã đóng và một long còn mở trên cùng mã, so cutoff receipt |
| CL938 | F13 | Hai owner net zero nhưng mỗi owner có PnL trái dấu, kiểm phạm vi report |
| CL939 | F13 | Rebate muộn đảo dấu giao dịch vừa âm, kiểm bản lưu trước correction |
| CL940 | F13 | FX thay đổi giữa fee và report, so dấu win theo đồng báo cáo |
| CL941 | F13 | Funding entitlement trước entry mới nhưng nhận sau lần đóng thứ hai |
| CL942 | F13 | Liquidation partial rồi tự đóng phần còn lại, kiểm số lần đóng |
| CL943 | F13 | Bankruptcy deficit và cash bằng zero, không mất lệnh thua khỏi mẫu số |
| CL944 | F13 | Giao dịch chỉ có reject hoặc expired xen giữa hai lần thắng |
| CL945 | F13 | Đóng đúng UTC cuối fold, so gộp fold theo số mẫu với trung bình đơn |
| CL946 | F13 | Giá vốn weighted lệch một ULP, dùng phân số độc lập phân loại |
| CL947 | F13 | Hai trade trùng local ID khác instrument, sửa phí một bên sau reconnect |
| CL948 | F13 | Đọc lại archive thiếu một leg, kiểm trạng thái và cấm tự điền win rate |
| CL949 | F13 | V4 và V5 dùng lịch lệch phiên, một mã có ngày nghỉ giữa hai ngày khớp |
| CL950 | F13 | Event và portfolio một mã, đổi lot theo multiplier và phí tối thiểu |
| CL951 | F13 | BAR1M và tick cùng đoạn đơn điệu, gap qua stop tại Open kế tiếp |
| CL952 | F13 | Native event và replay cùng fills, bỏ riêng receipt cuối để kiểm view |
| CL953 | F13 | Candle và Nautilus dùng giá lệch lưới ngay dưới TP, kiểm từ chối trước quote |
| CL954 | F13 | So direct và prepared sau thay đổi duy nhất expiry instrument |
| CL955 | F13 | Hai cache chung lịch khác funding cutoff, kiểm identity và đầu ra |
| CL956 | F13 | Archive account nhiều mã đảo thứ tự file nhưng giữ sequence receipt |
| CL957 | F13 | Restore checkpoint ngay trước lần correction thứ hai có cùng bill ID |
| CL958 | F13 | Đọc lại checkpoint thiếu phần dư phí sau split, kiểm phiên bản tương thích |
| CL959 | F13 | Đối chiếu APF với ledger khi cash hợp lệ nhưng một mark giữa kỳ thiếu |
| CL960 | F13 | RI và APF tại cursor có exposure nhưng NAV mở đến chậm |
| CL961 | F13 | WFO có fold trống ở giữa, kiểm quyền đọc carry khi nối fold kế tiếp |
| CL962 | F13 | Replay cùng tape đổi riêng mark sau cutoff, so prefix của order và snapshot |
| CL963 | F13 | Bỏ một ACK trong lịch sử vẫn khớp cash cuối, kiểm phát hiện sai chuỗi |
