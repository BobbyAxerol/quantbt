# CL964–1155 · Kiểm định đối chiếu trên tám nhóm

Bobby duyệt tăng số nhóm ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl964-cl1155), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl964-cl1155),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL844_CL963_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi còn 30, 15 và 5. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL964_CL1155_VI.md và WAITING khi xong nếu chưa có phiếu mới.

Claude giữ D/pins.sha256, core b0da76d4 và ELF 078bb6e2 trên cả hai vai trò.
Chỉ ghi D và nối CHANNEL. Không sửa Git, source, host, job, không CI,
push, dữ liệu mới, giao dịch hay optimizer. Chỉ một probe và một quick
đã đo dưới 768 MiB, qua Primus, mỗi lượt một worker. Quản lý scratch
tăng tối đa 1 GiB, chừa 5 GiB và 100.000 inode. Dừng cấp thêm lượt
nếu thiếu ngân sách, giữ evidence, báo ngay và tiếp tục review tĩnh.
Áp dụng launcher, kiểm tra trước và sau, cleanup và niêm như phiếu trước.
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

## Claude nghiệm thu kỹ thuật từng ID

Theo yêu cầu của Bobby, nhóm làm bài phải chấm và kết luận từng ID trên
pin đang giữ. Người đọc chéo tính lại bằng tay mọi phản ví dụ và mỗi nhóm
bốn ID chọn ít nhất một ca xanh nhạy ngưỡng. Mở lại khi sai fixture.
Dùng hai vai installed, kiểm import origin, ELF, JUnit, exit, trace,
request hash, nguồn policy đúng profile, kiểm bất biến giữa các bước và
đối chứng âm. Khi có thể, đổi đúng một biến tương lai, ngắt tại sự kiện
nghi vấn, so replay với restore. Với F10 ưu tiên khoản đã ghi sổ so với
rebate chưa post. Với OCO tách trigger, quyền giữ lot, fill, cancel và ACK.
Chỉ dùng archive nhỏ sẵn có cho WFO, không mở study.

Trước khi chạy, ghi dự đoán và quy tắc số học độc lập trong plan từng
attempt. Đếm riêng ca có oracle, đối chứng, guard, chỉ quan sát và lỗi
fixture, không đếm hai lần. Mỗi ID bàn giao qua CHANNEL theo mẫu đang
dùng, dẫn manifest và report. Ghi rõ verdict của attempt và kết luận
toàn ID nếu khác. Ghi kết luận kỹ thuật theo từng profile trong report
trước khi niêm. Chỉ xác nhận đạt điều đã kiểm. Gặp thiếu route, thiếu
oracle bắt buộc hoặc chưa kiểm restore theo yêu cầu thì giữ PARTIAL.
Nếu có sai hợp đồng ghi FINDING, đưa replay nhỏ nhất, mức lệch, owner,
đề nghị sửa và phép kiểm sau sửa. Không loại ca đỏ để lấy màu xanh.
Giữ nguyên các attempt kể cả FIXTURE, đính chính ngoài receipt. Đối
chiếu lại manifest sau khi gửi, báo ngay sai lệch nếu có.

Mỗi bốn ID gửi REVIEW gồm dải, số đo, phần còn nợ và kết quả người
đọc chéo. Không chờ REVIEW để soạn dải kế. Chốt FINAL cho đủ 192 ID
cùng mức phủ từng route, không cộng lặp giữa các attempt. Khi có
FIXED_LOCAL đúng pin, chạy cả ca đỏ lẫn ca đối chứng và kiểm hồi quy
chịu ảnh hưởng. Codex giữ quyền nghiệm thu tích hợp và commit.

## Đổi launcher đúng ở CL1000

Từ W, giữ nguyên lệnh cũ đến hết CL999 kể cả khi retest. Với CL1000
trở đi dùng ba tệp đã tạo theo [hướng dẫn](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl964-cl1155).
Dùng đúng đường dẫn tương đối để khớp inputs.sha256. Thí dụ cho CL1012
sau khi có plan và test, khi niêm cần report và trạng thái thực tế.

```bash
D=.maturin/claude-review-01
bash "$D/four_digit/claude_next.sh" CL1012 01 probe
# Khi đã kiểm xong, đặt STATUS theo đúng kết quả lượt này.
/home/bobby/pool_alpha/.venv/bin/python -IB "$D/four_digit/seal4.py" CL1012-01 "${STATUS:?}"
```

Giữ giới hạn thời gian theo các phiếu trước. Kiểm D/pins.sha256 và
hash launcher f49727f4, roles d284d88a, seal 9fb3450e trước khi dùng.
Đối chiếu ba tệp với bản dựng từ input gốc. Báo ngay ID bốn chữ số
đầu tiên để Codex kiểm lại. Dùng số nguyên khi sắp thứ tự qua CL999.
Nếu công cụ thống kê riêng của Claude chỉ đọc ba chữ số, cập nhật bản
riêng trong D và đối chiếu số ID với ma trận.

| Dải | Owner kiểm | Phạm vi |
|---|---|---|
| CL964–987 | F17 | Khớp V4/V5 trên lịch và đường giá bất thường |
| CL988–1011 | F17 | BAR1M, bảo vệ và khôi phục qua nhiều phút |
| CL1012–1035 | F15 | Quyền ghi sổ theo alpha và lịch nhận |
| CL1036–1059 | F15 | Khả dụng vốn, rebate và lịch hạch toán |
| CL1060–1083 | F18 | Margin, credit, collateral và thanh lý |
| CL1084–1107 | F16 | Độ sâu, ưu tiên giá và quyền dùng reserve |
| CL1108–1131 | F13 | Win rate, PnL và phân loại giao dịch |
| CL1132–1155 | F13 | Khớp liên endpoint, archive, RI và WFO |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL964 | F17 | Stop mua kích hoạt ở nến không còn offer. Kiểm giá đầu phiên kế tốt hơn limit. |
| CL965 | F17 | Stop mua kích hoạt ở nến không còn offer. Kiểm giá đầu phiên kế vượt limit rồi chỉ bid quay về. |
| CL966 | F17 | Stop mua kích hoạt ở nến không còn offer. Kiểm đổi riêng giá đóng của phiên đã kích hoạt. |
| CL967 | F17 | Stop mua kích hoạt ở nến không còn offer. Kiểm hết hạn giữa hai phiên. |
| CL968 | F17 | Trailing chỉ dựa trên giá sau kích hoạt. Kiểm đỉnh trước trigger trùng đỉnh sau. |
| CL969 | F17 | Trailing chỉ dựa trên giá sau kích hoạt. Kiểm hai đỉnh bằng nhau cách một gap. |
| CL970 | F17 | Trailing chỉ dựa trên giá sau kích hoạt. Kiểm kích hoạt đúng điểm đảo chiều cuối nến. |
| CL971 | F17 | Trailing chỉ dựa trên giá sau kích hoạt. Kiểm bật qua activation và stop ở hai print cùng ns. |
| CL972 | F17 | Lệnh chờ thiếu giá khi phiên nghỉ xen giữa. Kiểm khác múi giờ hiển thị cùng instant. |
| CL973 | F17 | Lệnh chờ thiếu giá khi phiên nghỉ xen giữa. Kiểm AMEND ở phiên mã khác vẫn mở. |
| CL974 | F17 | Lệnh chờ thiếu giá khi phiên nghỉ xen giữa. Kiểm đổi lịch nghỉ sau quyết định nhưng giữ prefix. |
| CL975 | F17 | Lệnh chờ thiếu giá khi phiên nghỉ xen giữa. Kiểm hết hạn GTD trước phiên bù. |
| CL976 | F17 | Giá chạm cùng nến sau REPLACE. Kiểm limit mới trùng giá lệnh vừa hủy. |
| CL977 | F17 | Giá chạm cùng nến sau REPLACE. Kiểm đảo thứ tự submit nhưng giữ sequence nguồn. |
| CL978 | F17 | Giá chạm cùng nến sau REPLACE. Kiểm wick chỉ chạm revision bị bác. |
| CL979 | F17 | Giá chạm cùng nến sau REPLACE. Kiểm một chủ thay chân OCO còn chủ khác trùng tag. |
| CL980 | F17 | Chia bar thành ba khoảng có cùng extrema. Kiểm TP đúng ranh hai đoạn. |
| CL981 | F17 | Chia bar thành ba khoảng có cùng extrema. Kiểm phí khớp theo lần giao dịch khi chia thời gian. |
| CL982 | F17 | Chia bar thành ba khoảng có cùng extrema. Kiểm quote cuối đoạn lặp thành Open đoạn sau. |
| CL983 | F17 | Chia bar thành ba khoảng có cùng extrema. Kiểm stop được tạo tại ranh sau cú bật. |
| CL984 | F17 | Đường giá với tick 0,05 và spread ba tick. Kiểm SELL LIMIT chỉ ask chạm. |
| CL985 | F17 | Đường giá với tick 0,05 và spread ba tick. Kiểm BUY LIMIT chỉ bid chạm. |
| CL986 | F17 | Đường giá với tick 0,05 và spread ba tick. Kiểm Open lệch lưới hướng có lợi. |
| CL987 | F17 | Đường giá với tick 0,05 và spread ba tick. Kiểm làm tròn âm sai trên giá phản chiếu quanh mốc 100. |
| CL988 | F17 | Stop trong lúc TP không có thanh khoản. Kiểm TP IOC hết hạn rồi giá xuyên stop lần hai. |
| CL989 | F17 | Stop trong lúc TP không có thanh khoản. Kiểm TP GTC bị bác post-only sau khi đổi book. |
| CL990 | F17 | Stop trong lúc TP không có thanh khoản. Kiểm TP thứ hai terminal trước TP thứ nhất. |
| CL991 | F17 | Stop trong lúc TP không có thanh khoản. Kiểm hủy TP đã phát nhưng chưa có receipt cuối phút. |
| CL992 | F17 | Bracket có entry chia ba phút. Kiểm phút giữa không có khớp nhưng trailing đổi đỉnh. |
| CL993 | F17 | Bracket có entry chia ba phút. Kiểm đóng một phần ngay trước fill cha cuối. |
| CL994 | F17 | Bracket có entry chia ba phút. Kiểm phí min theo từng entry chia. |
| CL995 | F17 | Bracket có entry chia ba phút. Kiểm stop và phần cha còn lại cùng chạm ở Open. |
| CL996 | F17 | Hai trailing trên một instrument. Kiểm hai activation khác nhau dùng chung print. |
| CL997 | F17 | Hai trailing trên một instrument. Kiểm một con hết hạn trong phút vắng quote. |
| CL998 | F17 | Hai trailing trên một instrument. Kiểm giảm một lot trước cập nhật khoảng cách. |
| CL999 | F17 | Hai trailing trên một instrument. Kiểm một cha bị liquidation còn cha kia còn hạn. |
| CL1000 | F17 | Bảo vệ qua restore hai lần. Kiểm cut sau trigger trước cancel rồi sau cancel trước ACK. |
| CL1001 | F17 | Bảo vệ qua restore hai lần. Kiểm cut trước và sau receipt muộn vượt seal. |
| CL1002 | F17 | Bảo vệ qua restore hai lần. Kiểm cut ngay sau reject stop và trước re-arm. |
| CL1003 | F17 | Bảo vệ qua restore hai lần. Kiểm cut khi mark hết hạn rồi có mark khác clock. |
| CL1004 | F17 | Giảm lot bảo vệ sát mức tối thiểu. Kiểm số lot đủ nhưng notional thiếu theo giá stop. |
| CL1005 | F17 | Giảm lot bảo vệ sát mức tối thiểu. Kiểm phí đổi sau lần reduce đầu tiên. |
| CL1006 | F17 | Giảm lot bảo vệ sát mức tối thiểu. Kiểm thay độ sâu để phần dư đúng một lot. |
| CL1007 | F17 | Giảm lot bảo vệ sát mức tối thiểu. Kiểm thanh lý một phần làm dư dưới mức sàn. |
| CL1008 | F17 | Đối chiếu print và bid/ask BAR1M. Kiểm print chạm trước quote đúng một bước. |
| CL1009 | F17 | Đối chiếu print và bid/ask BAR1M. Kiểm quote xuyên trước print rồi biến mất. |
| CL1010 | F17 | Đối chiếu print và bid/ask BAR1M. Kiểm hai print bằng giá khác volume cùng minute. |
| CL1011 | F17 | Đối chiếu print và bid/ask BAR1M. Kiểm stop đã armed rồi nguồn trigger ngắt giữa phút. |
| CL1012 | F15 | Ba alpha cùng mã nhượng lô nội bộ. Kiểm vòng A sang B sang C rồi A giữ nguyên net. |
| CL1013 | F15 | Ba alpha cùng mã nhượng lô nội bộ. Kiểm B bị khóa một phần bởi lệnh ngoài. |
| CL1014 | F15 | Ba alpha cùng mã nhượng lô nội bộ. Kiểm thứ tự giao lô khác thứ tự receipt. |
| CL1015 | F15 | Ba alpha cùng mã nhượng lô nội bộ. Kiểm C bị giới hạn lot nhỏ hơn phần nhượng. |
| CL1016 | F15 | Đóng rồi mở lại cùng tag trong một dispatch. Kiểm đổi alpha nhận lệnh mới. |
| CL1017 | F15 | Đóng rồi mở lại cùng tag trong một dispatch. Kiểm một ACK cũ tới sau fill mới. |
| CL1018 | F15 | Đóng rồi mở lại cùng tag trong một dispatch. Kiểm reject revision cũ khi lịch sử đã archive. |
| CL1019 | F15 | Đóng rồi mở lại cùng tag trong một dispatch. Kiểm khôi phục đúng lúc quyền sở hữu bằng zero. |
| CL1020 | F15 | Hai endpoint dùng chung tài khoản. Kiểm lọc theo trader khi order ID trùng. |
| CL1021 | F15 | Hai endpoint dùng chung tài khoản. Kiểm lọc theo side khi vị thế net bằng zero. |
| CL1022 | F15 | Hai endpoint dùng chung tài khoản. Kiểm hai callback cùng alpha khác lịch. |
| CL1023 | F15 | Hai endpoint dùng chung tài khoản. Kiểm thay phiên nhận mà giữ nguyên economic time. |
| CL1024 | F15 | Chuyển lô cạnh tranh với funding. Kiểm chuyển một nửa trước fixing và nửa sau. |
| CL1025 | F15 | Chuyển lô cạnh tranh với funding. Kiểm chuyển lại sau fixing nhưng trước bill. |
| CL1026 | F15 | Chuyển lô cạnh tranh với funding. Kiểm correction khi owner cũ đã không còn lot. |
| CL1027 | F15 | Chuyển lô cạnh tranh với funding. Kiểm hai bill cùng entitlement nhưng FX khác thời điểm. |
| CL1028 | F15 | Phân bổ phí giữa ba chủ lẻ lot. Kiểm đảo kích thước hai phần bằng nhau. |
| CL1029 | F15 | Phân bổ phí giữa ba chủ lẻ lot. Kiểm phí âm một count và tổng gross bằng zero. |
| CL1030 | F15 | Phân bổ phí giữa ba chủ lẻ lot. Kiểm chia fill thành hai phần có cùng execution ID. |
| CL1031 | F15 | Phân bổ phí giữa ba chủ lẻ lot. Kiểm gộp nhiều fill khác ID cùng giá. |
| CL1032 | F15 | Quyền quan sát khi client trễ. Kiểm một owner disconnect giữa hai receipt của cùng fill. |
| CL1033 | F15 | Quyền quan sát khi client trễ. Kiểm callback rỗng vẫn có fee report. |
| CL1034 | F15 | Quyền quan sát khi client trễ. Kiểm hai chủ nhận cùng event ở cursor khác nhau. |
| CL1035 | F15 | Quyền quan sát khi client trễ. Kiểm đổi dữ liệu riêng owner B sau cutoff A. |
| CL1036 | F15 | F10, rebate A trước admission B với cash thiếu một count. Kiểm đảo dấu phí A. |
| CL1037 | F15 | F10, rebate A trước admission B với cash thiếu một count. Kiểm chia rebate thành phần đã post và phần đến muộn. |
| CL1038 | F15 | F10, rebate A trước admission B với cash thiếu một count. Kiểm trì hoãn receipt trong khi posting giữ nguyên. |
| CL1039 | F15 | F10, rebate A trước admission B với cash thiếu một count. Kiểm thay maker fill bằng cancel không có rebate. |
| CL1040 | F15 | F10, hai lệnh B và C cùng cần khoản hoàn A. Kiểm B IOC partial rồi C dùng phần còn lại. |
| CL1041 | F15 | F10, hai lệnh B và C cùng cần khoản hoàn A. Kiểm B bị guard trước giữ tiền. |
| CL1042 | F15 | F10, hai lệnh B và C cùng cần khoản hoàn A. Kiểm C đến giữa hai phần rebate. |
| CL1043 | F15 | F10, hai lệnh B và C cùng cần khoản hoàn A. Kiểm đảo arrival B và C giữ số tiền bằng nhau. |
| CL1044 | F15 | Funding adjustment có nhiều ví. Kiểm hai rate đối dấu cùng settlement khác mã. |
| CL1045 | F15 | Funding adjustment có nhiều ví. Kiểm debit trên ví không thể vay và ví khác đủ. |
| CL1046 | F15 | Funding adjustment có nhiều ví. Kiểm correction trước và sau khi khóa FX. |
| CL1047 | F15 | Funding adjustment có nhiều ví. Kiểm replay bill cùng amount khác revision. |
| CL1048 | F15 | Lãi vay qua biên thời gian. Kiểm vay và trả cùng instant khác sequence. |
| CL1049 | F15 | Lãi vay qua biên thời gian. Kiểm vay chia tại bước lãi đầu. |
| CL1050 | F15 | Lãi vay qua biên thời gian. Kiểm giảm nợ khi còn phần dư lượng tử. |
| CL1051 | F15 | Lãi vay qua biên thời gian. Kiểm trả hết rồi tái vay sau kỳ không nợ. |
| CL1052 | F15 | Phí đóng sau khi quay qua zero. Kiểm một phần giảm một phần mở ngược. |
| CL1053 | F15 | Phí đóng sau khi quay qua zero. Kiểm maker rebate lớn hơn realized loss một count. |
| CL1054 | F15 | Phí đóng sau khi quay qua zero. Kiểm ghi phí trước khi đổi side rồi điều chỉnh sau. |
| CL1055 | F15 | Phí đóng sau khi quay qua zero. Kiểm phí bằng đồng thứ ba hết hạn rate lúc nhận. |
| CL1056 | F15 | Thanh toán và hủy cùng tick. Kiểm GTD và phí settlement trùng clock. |
| CL1057 | F15 | Thanh toán và hủy cùng tick. Kiểm release tiền trước rồi mới debit ở ví khác. |
| CL1058 | F15 | Thanh toán và hủy cùng tick. Kiểm sửa bill cũ sau hủy đủ và cold resume. |
| CL1059 | F15 | Thanh toán và hủy cùng tick. Kiểm bill cuối ngày khi vị thế bị tất toán trước đó. |
| CL1060 | F18 | AMEND giảm nhu cầu vay khi B đang treo. Kiểm giá mới yêu cầu tổng 14 với cap 13/14/15. |
| CL1061 | F18 | AMEND giảm nhu cầu vay khi B đang treo. Kiểm size mới cần tổng 16 với cap 15/16/17. |
| CL1062 | F18 | AMEND giảm nhu cầu vay khi B đang treo. Kiểm B chỉ hủy một phần trước AMEND. |
| CL1063 | F18 | AMEND giảm nhu cầu vay khi B đang treo. Kiểm B đã match nhưng client chưa nhận. |
| CL1064 | F18 | Mark và FX hết hạn khác nhau. Kiểm mark mới nhưng FX của ví âm stale. |
| CL1065 | F18 | Mark và FX hết hạn khác nhau. Kiểm FX của ví số dư zero stale. |
| CL1066 | F18 | Mark và FX hết hạn khác nhau. Kiểm FX hồi phục trước quote thi hành. |
| CL1067 | F18 | Mark và FX hết hạn khác nhau. Kiểm làm mới FX sau thời điểm kiểm MM một ns. |
| CL1068 | F18 | NAV quá sát phí đóng. Kiểm giảm nửa vị thế tại NAV zero. |
| CL1069 | F18 | NAV quá sát phí đóng. Kiểm đóng phần cuối khi phí tối thiểu vượt NAV. |
| CL1070 | F18 | NAV quá sát phí đóng. Kiểm đảo chiều bị clip đúng zero. |
| CL1071 | F18 | NAV quá sát phí đóng. Kiểm đổi MMR từ zero sang một quantum. |
| CL1072 | F18 | Liquidation dựa trên bậc margin. Kiểm đóng một lot làm đổi đúng bậc. |
| CL1073 | F18 | Liquidation dựa trên bậc margin. Kiểm phí làm quay lại dưới MM sau bậc thấp. |
| CL1074 | F18 | Liquidation dựa trên bậc margin. Kiểm hai lệnh treo làm đổi notional dùng xét bậc. |
| CL1075 | F18 | Liquidation dựa trên bậc margin. Kiểm refresh risk khi quote sau đã đổi mark. |
| CL1076 | F18 | Thanh lý hai mandate trong cùng pool. Kiểm đã hồi phục sau IOC đầu nhưng fee trễ. |
| CL1077 | F18 | Thanh lý hai mandate trong cùng pool. Kiểm chỉ một mandate có quyền dùng depth mới. |
| CL1078 | F18 | Thanh lý hai mandate trong cùng pool. Kiểm cùng notional nhưng hedge side khác nhau. |
| CL1079 | F18 | Thanh lý hai mandate trong cùng pool. Kiểm lệnh đầu bị reject theo min rồi thứ hai vẫn hợp lệ. |
| CL1080 | F18 | Đối soát rủi ro sau pool cạn. Kiểm thiếu hụt ít hơn quỹ một count. |
| CL1081 | F18 | Đối soát rủi ro sau pool cạn. Kiểm hai trader tranh đồng cuối của quỹ. |
| CL1082 | F18 | Đối soát rủi ro sau pool cạn. Kiểm ứng viên ADL PnL bằng nhau khác equity. |
| CL1083 | F18 | Đối soát rủi ro sau pool cạn. Kiểm correction sau khi đã chốt deficit. |
| CL1084 | F16 | FOK sau biến động queue. Kiểm hủy maker ngay trước arrival. |
| CL1085 | F16 | FOK sau biến động queue. Kiểm lệnh cùng chủ nằm ở tầng thứ hai. |
| CL1086 | F16 | FOK sau biến động queue. Kiểm depth trong limit vừa đủ sau refresh. |
| CL1087 | F16 | FOK sau biến động queue. Kiểm thiếu một lot rồi IOC khác quét phần còn. |
| CL1088 | F16 | Post-only ở book nhiều mức. Kiểm giá mới bằng best opposite bị rút cùng tick. |
| CL1089 | F16 | Post-only ở book nhiều mức. Kiểm replace giá cũ và tăng size khi spread đóng. |
| CL1090 | F16 | Post-only ở book nhiều mức. Kiểm partial maker rồi sửa lệnh thành taker. |
| CL1091 | F16 | Post-only ở book nhiều mức. Kiểm book locked một phía và mở lại sau ACK. |
| CL1092 | F16 | Mất ưu tiên sau sửa. Kiểm hạ size rồi tăng về cũ. |
| CL1093 | F16 | Mất ưu tiên sau sửa. Kiểm sửa giá ra ngoài rồi quay về. |
| CL1094 | F16 | Mất ưu tiên sau sửa. Kiểm sửa chỉ expiry ngay sát print. |
| CL1095 | F16 | Mất ưu tiên sau sửa. Kiểm reject tăng size rồi kiểm thứ tự bằng print nhỏ. |
| CL1096 | F16 | Lệnh đuổi giá theo ngân sách. Kiểm giá tối đa đúng biên tick khi phí thay đổi. |
| CL1097 | F16 | Lệnh đuổi giá theo ngân sách. Kiểm retry khi quote chỉ đổi sequence. |
| CL1098 | F16 | Lệnh đuổi giá theo ngân sách. Kiểm cancel parent trước ack replace của con. |
| CL1099 | F16 | Lệnh đuổi giá theo ngân sách. Kiểm đảo hướng sau khớp một phần rồi hết timeout. |
| CL1100 | F16 | Iceberg và slice. Kiểm slice mới khi slice trước chưa nhận ACK. |
| CL1101 | F16 | Iceberg và slice. Kiểm đoạn cuối đúng min lot nhưng thiếu phí. |
| CL1102 | F16 | Iceberg và slice. Kiểm replenish cùng price level bị xóa rồi thêm lại. |
| CL1103 | F16 | Iceberg và slice. Kiểm oversubscribe khi hai parent cùng dự toán depth. |
| CL1104 | F16 | Kiểm reserve sau chuỗi IOC và GTC. Kiểm quote chéo nhiều tầng có phí khác nhau. |
| CL1105 | F16 | Kiểm reserve sau chuỗi IOC và GTC. Kiểm partial IOC cùng owner giải phóng vốn trước GTC. |
| CL1106 | F16 | Kiểm reserve sau chuỗi IOC và GTC. Kiểm cancel do self-trade rồi ngay lập tức resubmit. |
| CL1107 | F16 | Kiểm reserve sau chuỗi IOC và GTC. Kiểm depth lặp sequence sau phục hồi khi đã giữ vốn. |
| CL1108 | F13 | Vòng đóng chính xác một quantum quanh hòa. Kiểm lãi một count sau funding. |
| CL1109 | F13 | Vòng đóng chính xác một quantum quanh hòa. Kiểm lỗ một count sau phí chuyển đổi. |
| CL1110 | F13 | Vòng đóng chính xác một quantum quanh hòa. Kiểm hòa đúng sau rebate và fee cùng tick. |
| CL1111 | F13 | Vòng đóng chính xác một quantum quanh hòa. Kiểm chuyển dấu sau correction về kỳ trước. |
| CL1112 | F13 | Định danh giao dịch đã đóng. Kiểm cùng ID fill khác side ở hai tài khoản. |
| CL1113 | F13 | Định danh giao dịch đã đóng. Kiểm cùng mức entry và timestamp khác lệnh. |
| CL1114 | F13 | Định danh giao dịch đã đóng. Kiểm đảo side hai lần trong một phiên. |
| CL1115 | F13 | Định danh giao dịch đã đóng. Kiểm đóng hết rồi mở lại trong cùng callback. |
| CL1116 | F13 | Mẫu số khi nhiều trạng thái. Kiểm một lệnh chờ qua hai fold xen giữa hai vòng đóng. |
| CL1117 | F13 | Mẫu số khi nhiều trạng thái. Kiểm hai episode gồm một partial liquidation. |
| CL1118 | F13 | Mẫu số khi nhiều trạng thái. Kiểm trạng thái reject rồi fill lần submit mới. |
| CL1119 | F13 | Mẫu số khi nhiều trạng thái. Kiểm tổng PnL bằng zero dù số win khác số loss. |
| CL1120 | F13 | Ghép lịch sử ba đoạn. Kiểm trùng trang giữa chứa duy nhất fee. |
| CL1121 | F13 | Ghép lịch sử ba đoạn. Kiểm thiếu đoạn giữa chỉ có điều chỉnh zero. |
| CL1122 | F13 | Ghép lịch sử ba đoạn. Kiểm đổi thứ tự đọc trang nhưng giữ thứ tự cursor. |
| CL1123 | F13 | Ghép lịch sử ba đoạn. Kiểm đoạn đầu flat và đoạn cuối còn mở. |
| CL1124 | F13 | Báo cáo account so với alpha. Kiểm một alpha flat nhờ transfer rồi alpha khác đóng ngoài. |
| CL1125 | F13 | Báo cáo account so với alpha. Kiểm phí cấp tài khoản không có allocation. |
| CL1126 | F13 | Báo cáo account so với alpha. Kiểm PnL hai chủ trái dấu sau FX chung. |
| CL1127 | F13 | Báo cáo account so với alpha. Kiểm hai side cùng mã có mức vốn khác nhau. |
| CL1128 | F13 | Sổ thời điểm công bố. Kiểm đã đóng nhưng chưa nhận commission. |
| CL1129 | F13 | Sổ thời điểm công bố. Kiểm đã nhận fee nhưng còn thiếu FX. |
| CL1130 | F13 | Sổ thời điểm công bố. Kiểm đã biết PnL trước khi sửa giá vốn. |
| CL1131 | F13 | Sổ thời điểm công bố. Kiểm đọc snapshot ngay hai phía của receipt cuối. |
| CL1132 | F13 | Portfolio và event trên lịch lệch pha. Kiểm thiếu nến tại entry chỉ trên chân phụ. |
| CL1133 | F13 | Portfolio và event trên lịch lệch pha. Kiểm thiếu nến lúc exit nhưng có funding. |
| CL1134 | F13 | Portfolio và event trên lịch lệch pha. Kiểm thay giá carry ở mã không giao dịch. |
| CL1135 | F13 | Portfolio và event trên lịch lệch pha. Kiểm chuẩn bị lại trên lịch có thêm bar sau cutoff. |
| CL1136 | F13 | Cùng fills qua native và replay. Kiểm chỉ sửa maker flag của một lần khớp. |
| CL1137 | F13 | Cùng fills qua native và replay. Kiểm hai fills cùng tick qua hai revision. |
| CL1138 | F13 | Cùng fills qua native và replay. Kiểm quote update sau fill trước phí. |
| CL1139 | F13 | Cùng fills qua native và replay. Kiểm đổi timezone hiển thị của economic time. |
| CL1140 | F13 | APF và RI với khoảng trống định giá. Kiểm thiếu mốc duy nhất tại drawdown lớn nhất. |
| CL1141 | F13 | APF và RI với khoảng trống định giá. Kiểm FX đến sau NAV nhưng trước exposure. |
| CL1142 | F13 | APF và RI với khoảng trống định giá. Kiểm membership rời nhóm cùng tick hoàn phí. |
| CL1143 | F13 | APF và RI với khoảng trống định giá. Kiểm hồi phục sau hai mark trễ đảo thứ tự. |
| CL1144 | F13 | Lịch sử carry liên đoạn. Kiểm hai đoạn rỗng giữa hai bill thật. |
| CL1145 | F13 | Lịch sử carry liên đoạn. Kiểm đoạn chỉ có correction của bill trước. |
| CL1146 | F13 | Lịch sử carry liên đoạn. Kiểm đoạn có rate zero nhưng fixing hợp lệ. |
| CL1147 | F13 | Lịch sử carry liên đoạn. Kiểm snapshot trước và sau khi cờ funded thay đổi. |
| CL1148 | F13 | WFO readback trên archive nhỏ đã có. Kiểm fold có nhiều revision cùng giá trị. |
| CL1149 | F13 | WFO readback trên archive nhỏ đã có. Kiểm fold không trade nhưng vẫn có funding. |
| CL1150 | F13 | WFO readback trên archive nhỏ đã có. Kiểm kết quả bị hủy sau khi sinh metric. |
| CL1151 | F13 | WFO readback trên archive nhỏ đã có. Kiểm revision đến sau cutoff một ordinal cùng ns. |
| CL1152 | F13 | Phát lại qua hai checkpoint. Kiểm đổi file order nhưng giữ dispatch ID. |
| CL1153 | F13 | Phát lại qua hai checkpoint. Kiểm lọc mất một báo cáo trung tính giữa hai trang. |
| CL1154 | F13 | Phát lại qua hai checkpoint. Kiểm hai ID quanh 2^53 khác đúng một đơn vị. |
| CL1155 | F13 | Phát lại qua hai checkpoint. Kiểm đẩy receipt tới sau thời điểm đóng archive. |
