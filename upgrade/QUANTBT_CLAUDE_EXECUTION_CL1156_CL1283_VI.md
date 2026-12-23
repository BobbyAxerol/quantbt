# CL1156–1283 · Kiểm định đối chiếu trên tám nhóm

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl1156-cl1283), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl1156-cl1283),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL964_CL1155_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi còn 30, 15 và 5. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL1156_CL1283_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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
đọc chéo. Không chờ REVIEW để soạn dải kế. Chốt FINAL cho đủ 128 ID
cùng mức phủ từng route, không cộng lặp giữa các attempt. Khi có
FIXED_LOCAL đúng pin, chạy cả ca đỏ lẫn ca đối chứng và kiểm hồi quy
chịu ảnh hưởng. Codex giữ quyền nghiệm thu tích hợp và commit.

## Trọng tâm sau khi nhận lại phiên

Chốt các lượt dở trước khi nhận dải mới. Dùng D/four_digit theo
[hướng dẫn CL1000+](QUANTBT_CLAUDE_EXECUTION_CL964_CL1155_VI.md#đổi-launcher-đúng-ở-cl1000)
từ W, giữ hash launcher f49727f4, roles d284d88a và seal 9fb3450e.
Kiểm trước và sau khi niêm. Giữ cùng ID khi đổi attempt. Đặt helper
đã được test khác ghim ở đường dẫn ổn định và ghi rõ phụ thuộc.
Nếu hết hạn mức, khi quay lại đọc CHANNEL, so manifest và JUnit hai
vai với plan gốc rồi chỉ chạy phần thiếu. Tách số ID khỏi số attempt.

Ưu tiên REFUSEDUNWIND, STPSTOP, F10, LATEFX và LIQCASH. Với mỗi
kết quả chưa rõ quy tắc, dẫn hợp đồng trên đúng pin hoặc ghi rõ chưa có
quy tắc. Đo hai phương án bằng một biến. Ghi riêng kết quả sổ và trạng
thái phía client, gồm phần rủi ro không còn bảo vệ và thời điểm sớm
nhất có thể biết. Với CL958 kiểm hash toàn gói và so trạng thái kinh tế
riêng. Không coi thời gian CPU là biến kinh tế. Nếu không có artifact
cũ, giữ thiếu bằng chứng tương thích. Không tải thêm dữ liệu.

| Dải | Owner kiểm | Phạm vi |
|---|---|---|
| CL1156–1171 | F17 | V5, thời gian quan sát và nến có gap |
| CL1172–1187 | F17 | BAR1M, trạng thái bảo vệ khi có lỗi |
| CL1188–1203 | F15 | Quyền sở hữu, vốn và lịch callback |
| CL1204–1219 | F10 | Sức mua ở thời điểm admission |
| CL1220–1235 | F18 | Thanh lý, mark và điều kiện chi trả |
| CL1236–1251 | F16 | Tài sản bị giữ, thanh khoản và thứ tự hàng đợi |
| CL1252–1267 | F13 | Lịch sử giao dịch và tính đủ của bằng chứng |
| CL1268–1283 | F13 | Định giá nhiều nguồn, APF và RI |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL1156 | F17 | CL855, tín hiệu mang nhãn lệch Close một ns. Kiểm V5 MARKET trên lịch nghỉ qua đêm, đối chiếu Open hợp lệ đầu tiên. |
| CL1157 | F17 | CL855, tín hiệu mang nhãn lệch Close một ns. Kiểm V5 AMEND chỉ giá cũ được chạm tại Open kế, ghi revision. |
| CL1158 | F17 | CL855, tín hiệu mang nhãn lệch Close một ns. Kiểm V5 CANCEL đến sau Open khi lệnh gốc có thể khớp ngay. |
| CL1159 | F17 | CL855, tín hiệu mang nhãn lệch Close một ns. Kiểm hai tín hiệu khác ns bị chuẩn hóa về cùng nhãn, giữ thứ tự nguồn. |
| CL1160 | F17 | CL844, entry vượt trigger ở gap. Kiểm stop đã armed trước gap đồng thời rơi đúng hạn lệnh. |
| CL1161 | F17 | CL844, entry vượt trigger ở gap. Kiểm chỉ wick sau gap chạm limit cũ sau khi revise trigger. |
| CL1162 | F17 | CL844, entry vượt trigger ở gap. Kiểm phiên mới duy nhất có nến zero volume, tách quyền kích hoạt và quyền fill. |
| CL1163 | F17 | CL844, entry vượt trigger ở gap. Kiểm thêm một mã có lịch mở giữa hai nến, kiểm lệnh không chạy theo lịch mã phụ. |
| CL1164 | F17 | CL856, phân đoạn giá qua hai nến. Kiểm giữa hai nến xuất hiện hủy sau High nhưng trước pullback. |
| CL1165 | F17 | CL856, phân đoạn giá qua hai nến. Kiểm lệnh mới sinh từ Close ở cực trị, không dùng volume nến trước. |
| CL1166 | F17 | CL856, phân đoạn giá qua hai nến. Kiểm đổi điểm chia một tick quanh trigger, giữ nguyên thứ tự print. |
| CL1167 | F17 | CL856, phân đoạn giá qua hai nến. Kiểm bước giá lẻ làm hai điểm cùng hiển thị một giá, kiểm giá so thật. |
| CL1168 | F17 | Q-WORKINGQTY, tách khối lượng yêu cầu và khả dụng. Kiểm lệnh FILLED sau hai lần amend giảm liên tiếp. |
| CL1169 | F17 | Q-WORKINGQTY, tách khối lượng yêu cầu và khả dụng. Kiểm lệnh partial rồi expire với phần dư dưới lot. |
| CL1170 | F17 | Q-WORKINGQTY, tách khối lượng yêu cầu và khả dụng. Kiểm OCO hủy sibling khi sibling đã bị clip. |
| CL1171 | F17 | Q-WORKINGQTY, tách khối lượng yêu cầu và khả dụng. Kiểm REPLACE thất bại và lệnh cũ còn sống qua Close, đối chiếu ID. |
| CL1172 | F17 | CL746/910, hủy bảo vệ trước liquidation bị từ chối. Kiểm bác IOC vì thiếu cash rồi nạp đủ ngay trước stop xuyên. |
| CL1173 | F17 | CL746/910, hủy bảo vệ trước liquidation bị từ chối. Kiểm bác IOC do giá ngoài band rồi phút sau mở gap qua stop. |
| CL1174 | F17 | CL746/910, hủy bảo vệ trước liquidation bị từ chối. Kiểm hủy bảo vệ ở seal khi chưa sinh child, kiểm cả hai view. |
| CL1175 | F17 | CL746/910, hủy bảo vệ trước liquidation bị từ chối. Kiểm tái lập bảo vệ sau reject, thử lần xuyên thứ hai trong cùng path. |
| CL1176 | F17 | CL868, stop bị STP_CANCEL_TAKER. Kiểm lệnh tự đối ứng bị hủy một ns sau reject, đếm lần retry. |
| CL1177 | F17 | CL868, stop bị STP_CANCEL_TAKER. Kiểm lệnh tự đối ứng khớp ngoài một phần rồi stop quay lại. |
| CL1178 | F17 | CL868, stop bị STP_CANCEL_TAKER. Kiểm thêm print khác mã cùng ns, giữ nguyên book xung đột. |
| CL1179 | F17 | CL868, stop bị STP_CANCEL_TAKER. Kiểm so ngân sách 2 và 12 khi chưa có sự kiện mở quyền mới. |
| CL1180 | F17 | CL861/862, TP không đủ minimum. Kiểm sau reject TP nhỏ có thêm entry làm đủ minimum. |
| CL1181 | F17 | CL861/862, TP không đủ minimum. Kiểm price band làm thay đổi min notional nhưng không đổi lot. |
| CL1182 | F17 | CL861/862, TP không đủ minimum. Kiểm hai TP cùng bị bác, stop khác mức vẫn đủ size. |
| CL1183 | F17 | CL861/862, TP không đủ minimum. Kiểm một TP bị bác, một TP đã partial, cắt ngay trước revision. |
| CL1184 | F17 | CL859, hủy child khi task còn sống. Kiểm hủy TP và hết hạn mandate cùng clock, so dời riêng expiry. |
| CL1185 | F17 | CL859, hủy child khi task còn sống. Kiểm client request hủy thay vì exchange reject sau khi TP triggered. |
| CL1186 | F17 | CL859, hủy child khi task còn sống. Kiểm hai TP trùng limit khác tỷ lệ, hủy đúng một child. |
| CL1187 | F17 | CL859, hủy child khi task còn sống. Kiểm cold resume sau ACK hủy khi controller chuẩn bị gửi replacement. |
| CL1188 | F15 | CL877, cận vốn của alpha. Kiểm chia cùng notional thành ba phần ở biên làm tròn phí. |
| CL1189 | F15 | CL877, cận vốn của alpha. Kiểm đổi riêng upper band khi fill thực không đổi. |
| CL1190 | F15 | CL877, cận vốn của alpha. Kiểm hai mã khác hệ số contract dùng chung budget, đảo mã có hệ số lớn. |
| CL1191 | F15 | CL877, cận vốn của alpha. Kiểm chỉ một owner có fee discount, đo vốn giữ trước fill. |
| CL1192 | F15 | CL742, yêu cầu vượt phần đang sở hữu. Kiểm một owner cố bán lot do owner khác vừa mua chưa có receipt. |
| CL1193 | F15 | CL742, yêu cầu vượt phần đang sở hữu. Kiểm owner đã nhượng lot rồi phát reduce cùng batch. |
| CL1194 | F15 | CL742, yêu cầu vượt phần đang sở hữu. Kiểm hai owner cùng đòi lot cuối do rounding sau partial. |
| CL1195 | F15 | CL742, yêu cầu vượt phần đang sở hữu. Kiểm lệnh nhắm vào lot đang bị stop của owner khác giữ. |
| CL1196 | F15 | CL881/759, sửa phí sau chuyển quyền. Kiểm đổi fee bằng posting thật khi owner cũ đã thoát. |
| CL1197 | F15 | CL881/759, sửa phí sau chuyển quyền. Kiểm trùng correction ID trên fill khác và nguồn gốc khác. |
| CL1198 | F15 | CL881/759, sửa phí sau chuyển quyền. Kiểm credit cũ được hoàn về account trước khi phân bổ, kiểm tổng. |
| CL1199 | F15 | CL881/759, sửa phí sau chuyển quyền. Kiểm chỉ có route funding thay cho fee, chứng minh guard riêng cho fee. |
| CL1200 | F15 | CL762/768, vòng đời quyền trên nhiều cohort. Kiểm thay mốc hết hạn quyền giữa hai phần fill cùng order. |
| CL1201 | F15 | CL762/768, vòng đời quyền trên nhiều cohort. Kiểm cohort thứ hai nhận mark cũ đã hết hiệu lực. |
| CL1202 | F15 | CL762/768, vòng đời quyền trên nhiều cohort. Kiểm một cohort rỗng cùng mã với cohort có vị thế, kiểm mẫu số. |
| CL1203 | F15 | CL762/768, vòng đời quyền trên nhiều cohort. Kiểm chuyển owner ở mốc kết thúc rồi kiểm từng ACK cũ qua restore. |
| CL1204 | F10 | CL889, rebate của A chưa post khi nhận B. Kiểm đặt B chiều bán với IM đối xứng, đảo riêng clock A. |
| CL1205 | F10 | CL889, rebate của A chưa post khi nhận B. Kiểm split rebate 800 thành 300 đã post và 500 còn treo, kiểm ngưỡng thiếu 1. |
| CL1206 | F10 | CL889, rebate của A chưa post khi nhận B. Kiểm A và B cùng đồng quote nhưng khác account, chỉ A có rebate. |
| CL1207 | F10 | CL889, rebate của A chưa post khi nhận B. Kiểm thay khả năng fill A bằng hủy sau admission B, so prefix và B. |
| CL1208 | F10 | CL890, rebate của lệnh đang xét. Kiểm đặt maker giảm vị thế rồi mở ngược, chỉ phần mở thiếu phí. |
| CL1209 | F10 | CL890, rebate của lệnh đang xét. Kiểm khoản rebate đủ đúng một quantum sau làm tròn xuống. |
| CL1210 | F10 | CL890, rebate của lệnh đang xét. Kiểm đổi post-only thành taker không đổi lot, so dự phòng và actual. |
| CL1211 | F10 | CL890, rebate của lệnh đang xét. Kiểm lệnh có khả năng chỉ khớp một phần trước khi tính rebate, kiểm cận. |
| CL1212 | F10 | F10, hai khoản tiền cạnh tranh với release. Kiểm cùng principal nhưng A bị đổi revision làm giảm rebate dự kiến. |
| CL1213 | F10 | F10, hai khoản tiền cạnh tranh với release. Kiểm cancel A giải phóng IM tách riêng thời điểm post phí. |
| CL1214 | F10 | F10, hai khoản tiền cạnh tranh với release. Kiểm B có FOK đủ hay thiếu depth một lot, kiểm reserve sau bác. |
| CL1215 | F10 | F10, hai khoản tiền cạnh tranh với release. Kiểm C dùng vốn ngay sau B bị từ chối, kiểm số tiền còn cho C. |
| CL1216 | F10 | F10, sự kiện đến muộn. Kiểm receipt trước thời điểm lấy snapshot nhưng sau posting B, kiểm client. |
| CL1217 | F10 | F10, sự kiện đến muộn. Kiểm trễ fee correction tới sau admission rồi so timeline funding. |
| CL1218 | F10 | F10, sự kiện đến muộn. Kiểm đổi số âm rebate thành zero, giữ nguyên mọi mốc và đo delta. |
| CL1219 | F10 | F10, sự kiện đến muộn. Kiểm khôi phục sau khi A đã post nhưng client chưa nhận, gửi B với clock mới. |
| CL1220 | F18 | CL788, thanh lý vượt tiền trả lỗ. Kiểm giữ depth bốn lot, thử cash chịu lỗ đúng một hai ba lot. |
| CL1221 | F18 | CL788, thanh lý vượt tiền trả lỗ. Kiểm giá đổi một tick làm size khả thi giảm trong khi mandate giữ nguyên. |
| CL1222 | F18 | CL788, thanh lý vượt tiền trả lỗ. Kiểm phí có minimum khiến hai IOC nhỏ đắt hơn một IOC lớn. |
| CL1223 | F18 | CL788, thanh lý vượt tiền trả lỗ. Kiểm bổ sung tiền sau reject trước mandate kế, chống ghi đôi lỗ. |
| CL1224 | F18 | CL794/904, NAV quanh zero. Kiểm đồng thời giảm hai mã lỗ và lãi, chỉ đảo thứ tự arrival. |
| CL1225 | F18 | CL794/904, NAV quanh zero. Kiểm đóng hết kèm rebate trả sau một tick, kiểm quyền dùng rebate. |
| CL1226 | F18 | CL794/904, NAV quanh zero. Kiểm một lot reduce-only và một lot lật chiều khi cash âm, tách hai chân. |
| CL1227 | F18 | CL794/904, NAV quanh zero. Kiểm mark về dương ngay sau reject và gửi lại cùng client tag. |
| CL1228 | F18 | CL1064, FX cũ khi cần giảm rủi ro. Kiểm đóng vị thế làm nợ ví stale giảm về zero. |
| CL1229 | F18 | CL1064, FX cũ khi cần giảm rủi ro. Kiểm giảm mã khác không liên quan tới ví stale, so ví trống. |
| CL1230 | F18 | CL1064, FX cũ khi cần giảm rủi ro. Kiểm FX cũ chỉ dùng cho phí chưa thu, kiểm quyền đóng miễn phí. |
| CL1231 | F18 | CL1064, FX cũ khi cần giảm rủi ro. Kiểm mark mới đến trước khi FX được sửa, kiểm release khi đủ hai nguồn. |
| CL1232 | F18 | CL911, báo cáo khi không thể tính MM. Kiểm một ví collateral rất nhỏ có FX unavailable, ghi lý do mỗi lần đánh giá. |
| CL1233 | F18 | CL911, báo cáo khi không thể tính MM. Kiểm tape chỉ có quote mới nhưng thiếu mark, so với mark thật cùng timestamp. |
| CL1234 | F18 | CL911, báo cáo khi không thể tính MM. Kiểm lần đánh giá hụt nằm giữa hai lần hợp lệ, xem lịch sử tại từng cutoff. |
| CL1235 | F18 | CL911, báo cáo khi không thể tính MM. Kiểm cùng dấu hiệu stale khi IM đủ xa và khi thiếu MM một count. |
| CL1236 | F16 | CL933, quyền dùng reserve của lệnh reduce đã clip. Kiểm lệnh trước nhả chỗ nhưng vốn bị lệnh khác tiêu trước lần khớp. |
| CL1237 | F16 | CL933, quyền dùng reserve của lệnh reduce đã clip. Kiểm phần clip được phục hồi trong khi tier phí tăng. |
| CL1238 | F16 | CL933, quyền dùng reserve của lệnh reduce đã clip. Kiểm đổi ưu tiên bằng amend của chính lệnh trước, kiểm size khả dụng. |
| CL1239 | F16 | CL933, quyền dùng reserve của lệnh reduce đã clip. Kiểm restore sau release trước khi depth tái xuất hiện. |
| CL1240 | F16 | CL919/920, giới hạn lệnh con. Kiểm slice bị bác vì giá đổi rồi giá quay lại trước deadline. |
| CL1241 | F16 | CL919/920, giới hạn lệnh con. Kiểm thêm fill muộn của slice đã timeout, kiểm phần còn phép gửi. |
| CL1242 | F16 | CL919/920, giới hạn lệnh con. Kiểm parent hết hạn khi dư bằng đúng ngưỡng notional mới. |
| CL1243 | F16 | CL919/920, giới hạn lệnh con. Kiểm thay người sở hữu commission sau child đầu, so cận phần dư. |
| CL1244 | F16 | CL869, quyền hủy trong cùng giao dịch. Kiểm amend vừa có hiệu lực thì STP chặn child còn treo. |
| CL1245 | F16 | CL869, quyền hủy trong cùng giao dịch. Kiểm cancel/replace tại cùng giá sau FOK thiếu một lot của đối thủ. |
| CL1246 | F16 | CL869, quyền hủy trong cùng giao dịch. Kiểm cancel pending trùng GTD và fill maker ở đúng mức min. |
| CL1247 | F16 | CL869, quyền hủy trong cùng giao dịch. Kiểm đối chiếu hai revision có cùng số lot nhưng priority khác. |
| CL1248 | F16 | Depth sau cập nhật lặp. Kiểm hai tầng dùng cùng sequence snapshot khác order ID, xóa một tầng. |
| CL1249 | F16 | Depth sau cập nhật lặp. Kiểm đổi size bằng delta zero sau partial, kiểm không hồi lot. |
| CL1250 | F16 | Depth sau cập nhật lặp. Kiểm đưa quote cũ trở lại sau khi book đã trống, kiểm generation. |
| CL1251 | F16 | Depth sau cập nhật lặp. Kiểm cancel native maker sau print trùng khi đối thủ còn phần dư chờ. |
| CL1252 | F13 | CL817, nối đoạn không có fill. Kiểm đoạn có cả reject và expire đúng tại ranh phiên. |
| CL1253 | F13 | CL817, nối đoạn không có fill. Kiểm đoạn trung tính có phí hủy thật nếu route hỗ trợ. |
| CL1254 | F13 | CL817, nối đoạn không có fill. Kiểm hai đoạn trung tính liền kề đảo thứ tự vẫn cùng cash. |
| CL1255 | F13 | CL817, nối đoạn không có fill. Kiểm bỏ đoạn không fill nhưng có chuyển quyền, kiểm tính đủ. |
| CL1256 | F13 | CL827, nguồn trùng qua lịch sử. Kiểm source ID lớn trùng nhưng segment khác chỉ có correction. |
| CL1257 | F13 | CL827, nguồn trùng qua lịch sử. Kiểm hai source ID cách một đơn vị qua nullable Int64 tại ranh 2^53. |
| CL1258 | F13 | CL827, nguồn trùng qua lịch sử. Kiểm cùng source ID trên mã khác với thứ tự arrival đảo. |
| CL1259 | F13 | CL827, nguồn trùng qua lịch sử. Kiểm duplicate sau khi đọc archive từng trang từ cuối về đầu. |
| CL1260 | F13 | CL958, checkpoint và trạng thái tương đương. Kiểm đổi mỗi thống kê thời gian chạy, so ledger và ID logic. |
| CL1261 | F13 | CL958, checkpoint và trạng thái tương đương. Kiểm phiên có phần dư khác dưới một count rồi thêm fill làm lộ chênh lệch. |
| CL1262 | F13 | CL958, checkpoint và trạng thái tương đương. Kiểm hai trạng thái cùng cash và lot nhưng hàng đợi priority khác. |
| CL1263 | F13 | CL958, checkpoint và trạng thái tương đương. Kiểm bản cũ thực nếu có, đối chiếu kết quả sau một lần đóng tiếp. |
| CL1264 | F13 | CL1108, mẫu số win rate sau phân bổ. Kiểm đảo chiều với phí lẻ và funding sửa muộn ở vòng đầu. |
| CL1265 | F13 | CL1108, mẫu số win rate sau phân bổ. Kiểm chỉ một vòng có tỷ giá phí còn thiếu lúc report. |
| CL1266 | F13 | CL1108, mẫu số win rate sau phân bổ. Kiểm phí được hoàn một count đúng lúc đóng vòng hai. |
| CL1267 | F13 | CL1108, mẫu số win rate sau phân bổ. Kiểm gộp tuần có hòa vốn, lỗ và lệnh chỉ bị reject, đối chiếu tỷ lệ toàn kỳ. |
| CL1268 | F13 | CL839/891, revision FX cũ nhận muộn. Kiểm nguồn duy nhất có hai economic time rồi sửa bản cũ, log cả ba mốc. |
| CL1269 | F13 | CL839/891, revision FX cũ nhận muộn. Kiểm hai nguồn ưu tiên khác nhau sửa cùng mốc, thay duy nhất source priority. |
| CL1270 | F13 | CL839/891, revision FX cũ nhận muộn. Kiểm sửa rate cũ sau khi rate mới hết hạn, kiểm stale theo clock nào. |
| CL1271 | F13 | CL839/891, revision FX cũ nhận muộn. Kiểm chuỗi nghịch đảo và trực tiếp cùng cặp ở hai wallet, so định giá độc lập. |
| CL1272 | F13 | CL962, quyết định phụ thuộc NAV. Kiểm hạ risk bằng mark mới ngay sau cutoff, chỉ đổi một owner. |
| CL1273 | F13 | CL962, quyết định phụ thuộc NAV. Kiểm cùng NAV tổng nhưng hai nguồn FX khác tuổi, đo capability và lý do. |
| CL1274 | F13 | CL962, quyết định phụ thuộc NAV. Kiểm thay đổi riêng ngày nghỉ của ví phụ sau cutoff rồi đọc lại prefix. |
| CL1275 | F13 | CL962, quyết định phụ thuộc NAV. Kiểm dời mark của tài sản đã đóng sang sau receipt, không hồi exposure. |
| CL1276 | F13 | APF và RI ở thời điểm sửa dữ kiện. Kiểm vòng đầu có PnL nhưng NAV trễ qua ranh cohort. |
| CL1277 | F13 | APF và RI ở thời điểm sửa dữ kiện. Kiểm rút vốn giữa correction cũ và mark mới, kiểm denominator. |
| CL1278 | F13 | APF và RI ở thời điểm sửa dữ kiện. Kiểm bản sửa làm thay đổi peak chưa được công bố, so drawdown từng cursor. |
| CL1279 | F13 | APF và RI ở thời điểm sửa dữ kiện. Kiểm giữ nguyên số liệu cuối chỉ đổi sequence nguồn trùng clock. |
| CL1280 | F13 | Đối soát liên route cùng dữ liệu. Kiểm V4/V5 và BAR1M trên ba phút đơn điệu có một gap, so thời điểm đủ điều kiện. |
| CL1281 | F13 | Đối soát liên route cùng dữ liệu. Kiểm native replay và history segment cùng order nhưng thêm một reject không đổi cash. |
| CL1282 | F13 | Đối soát liên route cùng dữ liệu. Kiểm portfolio và event khi tín hiệu flat tới sau mark stale, so lý do từ chối. |
| CL1283 | F13 | Đối soát liên route cùng dữ liệu. Kiểm archive cũ đọc sau khi lịch phí thay đổi, xác minh dùng đúng phiên bản. |
