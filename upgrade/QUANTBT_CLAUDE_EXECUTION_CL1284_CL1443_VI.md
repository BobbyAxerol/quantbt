# CL1284–1443 · Kiểm định đối chiếu trên tám nhóm

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl1284-cl1443), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl1284-cl1443),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL1156_CL1283_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi còn 30, 15 và 5. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL1284_CL1443_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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
đọc chéo. Không chờ REVIEW để soạn dải kế. Chốt FINAL cho đủ 160 ID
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

Ưu tiên F19 ở CL1404–1423. Hai nhóm đã tái hiện CL1256. Hợp đồng
[ID đã dùng khi nhập journal](../docs/upgrades/q121-08/public-order-contract.md)
áp dụng cả khi đổi tài khoản trong cùng journal. So ID nguồn và ID
operation độc lập. Đối chiếu journal có nhập với journal mới độc lập,
fill thường với correction liên kết đúng và chạy liền với chuyển phiên.
Đánh dấu nơi đầu tiên ghi sai. Đo cash, phí, lot, revision, operation
đã áp dụng và khả năng tiếp tục sau khi bị từ chối. Không tự quy định
rollback cả batch nếu hợp đồng chỉ bảo đảm từng operation. Vòng đã
được chứng minh ở CL1256 hoặc CL9256 phải có tương tác mới hoặc dẫn
lại biên nhận đúng phạm vi. Không tính lượt bổ sung thành ID mới.

Giữ riêng các câu hỏi hợp đồng. Không phỏng đoán phần nội bộ venue.
Gửi đối chứng nhỏ nhất trước. Mỗi nhóm chốt dải đang chạy rồi tự nhận
dải tiếp, đọc chéo phần còn lại khi đợi Primus. Không mở thêm slot.
Dùng một mã receipt cho đúng một ID, ghi rõ ca kiểm lại và không sửa
kết quả gốc sau niêm. Với CL889, chấm riêng mốc posting và receipt.

| Dải | Owner kiểm | Phạm vi |
|---|---|---|
| CL1284–1303 | F17 | Lịch thực thi, lệnh có điều kiện và quyền sửa |
| CL1304–1323 | F17 | Bảo vệ và khả năng thoát sau sự cố BAR1M |
| CL1324–1343 | F15 | Phân bổ lot, quyền ra lệnh và chuyển tài khoản |
| CL1344–1363 | F10 | Thời điểm được dùng tiền và phí khi xét lệnh |
| CL1364–1383 | F18 | Ngưỡng thanh lý, collateral và nguồn định giá |
| CL1384–1403 | F16 | Điều kiện khớp và bảo toàn depth sau sự kiện |
| CL1404–1423 | F19 | CL1256, tính duy nhất của posting xuyên phiên |
| CL1424–1443 | F13 | PnL, win rate và lịch sử valuation |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL1284 | F17 | V4/V5 qua phiên có nến giao nhau. Kiểm mã A mở đúng Close của B, callback B đặt A. |
| CL1285 | F17 | V4/V5 qua phiên có nến giao nhau. Kiểm đổi UTC offset nhưng giữ nano giây tuyệt đối cho amend. |
| CL1286 | F17 | V4/V5 qua phiên có nến giao nhau. Kiểm lịch nghỉ lệch giữa index và từng mã ở lần hủy thứ hai. |
| CL1287 | F17 | V4/V5 qua phiên có nến giao nhau. Kiểm thêm bar tương lai trên mã phụ, so thứ tự action trước gap. |
| CL1288 | F17 | Đổi loại lệnh tại giá vượt trigger. Kiểm stop-limit thành limit sau Open nhưng trước Low. |
| CL1289 | F17 | Đổi loại lệnh tại giá vượt trigger. Kiểm limit mới giữ số lot cũ đang bị partial. |
| CL1290 | F17 | Đổi loại lệnh tại giá vượt trigger. Kiểm hai lần replace quanh cùng một print, lệnh giữa bị reject. |
| CL1291 | F17 | Đổi loại lệnh tại giá vượt trigger. Kiểm khôi phục sau ACK cũ rồi đặt lại bằng ID mới. |
| CL1292 | F17 | Cụm OCO có hai chủ và hai mã. Kiểm ID nhóm trùng, revision một chủ hỏng khi chỉnh lot. |
| CL1293 | F17 | Cụm OCO có hai chủ và hai mã. Kiểm tên nhóm trùng sau khi cả hai sibling đã terminal. |
| CL1294 | F17 | Cụm OCO có hai chủ và hai mã. Kiểm hai cha cùng client tag nhưng khác session, kiểm chéo cancel. |
| CL1295 | F17 | Cụm OCO có hai chủ và hai mã. Kiểm một sibling kích hoạt trên giá mark, sibling kia dựa trên trade. |
| CL1296 | F17 | Giá chạm qua lưới không đối xứng. Kiểm tick 0,125 và giá sai nửa tick sát SL. |
| CL1297 | F17 | Giá chạm qua lưới không đối xứng. Kiểm giá stop hợp lệ nhưng limit lệch một ULP. |
| CL1298 | F17 | Giá chạm qua lưới không đối xứng. Kiểm hai mã khác precision, cùng giá float nhưng tick count khác. |
| CL1299 | F17 | Giá chạm qua lưới không đối xứng. Kiểm spread ba tick khi mark đúng midpoint, kiểm không lấy midpoint làm fill. |
| CL1300 | F17 | Tape sau chuẩn bị lại. Kiểm đổi thứ tự symbol giữ priority công bố. |
| CL1301 | F17 | Tape sau chuẩn bị lại. Kiểm hai expiry cách nhau một ns cùng Open, cache dùng lại. |
| CL1302 | F17 | Tape sau chuẩn bị lại. Kiểm giữ OHLC nhưng thay nguồn volume giữa hai generation. |
| CL1303 | F17 | Tape sau chuẩn bị lại. Kiểm nến mất Close giữa chuỗi, wick chạm đúng revision đã bị bác. |
| CL1304 | F17 | CL910, phần tồn sau khi mandate không khớp. Kiểm khôi phục sau zero bid trước reversal đầu phút. |
| CL1305 | F17 | CL910, phần tồn sau khi mandate không khớp. Kiểm một lot khớp rồi cạn bid, kiểm stop phần dư có còn quyền. |
| CL1306 | F17 | CL910, phần tồn sau khi mandate không khớp. Kiểm phút sau có thanh khoản mới nhưng chỉ đủ cho TP. |
| CL1307 | F17 | CL910, phần tồn sau khi mandate không khớp. Kiểm đổi seal feedback khi có cancel con đúng cùng timestamp. |
| CL1308 | F17 | CL868, STP làm stop phải đợi. Kiểm đối ứng của cùng tài khoản hết hạn ngay sau trigger. |
| CL1309 | F17 | CL868, STP làm stop phải đợi. Kiểm đối ứng được sửa thành không marketable ở clock kế. |
| CL1310 | F17 | CL868, STP làm stop phải đợi. Kiểm đổi account của đối ứng giữ nguyên owner tag và giá. |
| CL1311 | F17 | CL868, STP làm stop phải đợi. Kiểm báo cáo reject STP tới client sau khi vị thế đã flat. |
| CL1312 | F17 | CL861, phân biệt retry hữu ích và lặp. Kiểm lot thiếu đúng một được bổ sung qua entry kế tiếp. |
| CL1313 | F17 | CL861, phân biệt retry hữu ích và lặp. Kiểm reject do min price rồi trigger chạm lại sau nến rỗng. |
| CL1314 | F17 | CL861, phân biệt retry hữu ích và lặp. Kiểm tăng trần lệnh giữ nguyên trần microstep, đo số callback. |
| CL1315 | F17 | CL861, phân biệt retry hữu ích và lặp. Kiểm đổi duy nhất ngân sách retry ở cùng mức depth, kiểm fallback protective. |
| CL1316 | F17 | Hai nguồn thanh khoản cùng giá. Kiểm quote hết hạn trước stop nhưng trade tiếp tục. |
| CL1317 | F17 | Hai nguồn thanh khoản cùng giá. Kiểm nguồn stop còn hạn trong khi mark đánh giá risk hết hạn. |
| CL1318 | F17 | Hai nguồn thanh khoản cùng giá. Kiểm cùng trade id nhận lặp trước và sau receipt. |
| CL1319 | F17 | Hai nguồn thanh khoản cùng giá. Kiểm thứ tự kích hoạt trailing và activation child ở giá gap qua cả hai. |
| CL1320 | F17 | Thoát nhiều bước sau partial. Kiểm child chờ một lot và mandate muốn đóng toàn bộ. |
| CL1321 | F17 | Thoát nhiều bước sau partial. Kiểm hủy child lúc marketable nhưng report fill về sau. |
| CL1322 | F17 | Thoát nhiều bước sau partial. Kiểm một bracket thiếu min còn bracket kia đủ min trên cùng book. |
| CL1323 | F17 | Thoát nhiều bước sau partial. Kiểm chỉ thay policy feedback giữa hai replay cùng quote, so kinh tế tại seal. |
| CL1324 | F15 | Thay alpha khi journal đang mở. Kiểm chuyển quyền sau partial trước acknowledge. |
| CL1325 | F15 | Thay alpha khi journal đang mở. Kiểm rút một alpha giữ pending funding, không chuyển claim cũ. |
| CL1326 | F15 | Thay alpha khi journal đang mở. Kiểm đổi tên nhìn thấy của alpha giữ nguyên owner ID. |
| CL1327 | F15 | Thay alpha khi journal đang mở. Kiểm chuyển quyền sau khi order terminal nhưng còn fee adjustment. |
| CL1328 | F15 | Resource trước và sau bù trừ. Kiểm quyền sở hữu thực bằng zero, vẫn có order treo từ trước. |
| CL1329 | F15 | Resource trước và sau bù trừ. Kiểm nhận lot qua transfer khi đang có lệnh reduce bị clip. |
| CL1330 | F15 | Resource trước và sau bù trừ. Kiểm chuyển đúng số lượng chưa được bảo vệ sau partial TP. |
| CL1331 | F15 | Resource trước và sau bù trừ. Kiểm hai transfer cạnh tranh cùng một count còn lại sau rounding. |
| CL1332 | F15 | Quyền callback bị trễ. Kiểm hai alpha cùng clock, một bên không nhận fee report. |
| CL1333 | F15 | Quyền callback bị trễ. Kiểm ngắt riêng bên mua sau khi transfer đã commit. |
| CL1334 | F15 | Quyền callback bị trễ. Kiểm callback cũ muốn sửa revision đã hết hiệu lực trên owner mới. |
| CL1335 | F15 | Quyền callback bị trễ. Kiểm confirmation trùng ID qua hai lần mở session, so hiệu ứng ngoài. |
| CL1336 | F15 | Funding và phần dư của nhiều chủ. Kiểm ba owner chia hai count qua hai lần correction trái dấu. |
| CL1337 | F15 | Funding và phần dư của nhiều chủ. Kiểm một chủ net zero tại fixing nhưng có lot lúc trả. |
| CL1338 | F15 | Funding và phần dư của nhiều chủ. Kiểm chia cùng 7 lot theo 2/2/3 rồi 3/2/2, kiểm người giữ remainder. |
| CL1339 | F15 | Funding và phần dư của nhiều chủ. Kiểm sửa bill cũ sau khi toàn bộ lot đã chuyển hai lần. |
| CL1340 | F15 | Tách tài khoản cùng instrument. Kiểm cùng local order ID khác account, chỉ một bên bị liquidation. |
| CL1341 | F15 | Tách tài khoản cùng instrument. Kiểm hai account dùng cùng currency nhưng khác precision khai báo. |
| CL1342 | F15 | Tách tài khoản cùng instrument. Kiểm một report có source thuộc account khác trong cùng journal. |
| CL1343 | F15 | Tách tài khoản cùng instrument. Kiểm hai journal độc lập có cùng số ID tiền, kiểm không chặn chéo. |
| CL1344 | F10 | Rebate chưa ghi của A đối với B. Kiểm maker A partial trước và sau B, chỉ phần đầu đủ một nửa. |
| CL1345 | F10 | Rebate chưa ghi của A đối với B. Kiểm B dùng toàn bộ vốn trừ đúng minimum fee và một count. |
| CL1346 | F10 | Rebate chưa ghi của A đối với B. Kiểm A đang chờ nhưng bị chuyển sang taker sau admission B. |
| CL1347 | F10 | Rebate chưa ghi của A đối với B. Kiểm lệnh A đóng vị thế trong khi B tăng vị thế khác mã. |
| CL1348 | F10 | Khả dụng tiền của ba lệnh nối tiếp. Kiểm B reject rồi C dùng đúng số dư sau khi A thực khớp. |
| CL1349 | F10 | Khả dụng tiền của ba lệnh nối tiếp. Kiểm B partial ghi phí trước khi C kiểm IM, rebate A đến sau. |
| CL1350 | F10 | Khả dụng tiền của ba lệnh nối tiếp. Kiểm A và C hai khoản hoàn khác dấu do correction chen giữa. |
| CL1351 | F10 | Khả dụng tiền của ba lệnh nối tiếp. Kiểm ba arrival cùng ns nhưng có dispatch sequence được khai báo. |
| CL1352 | F10 | Phí trong margin theo giá biên. Kiểm giá dự toán và giá thực lệch một tick quanh bậc phí. |
| CL1353 | F10 | Phí trong margin theo giá biên. Kiểm min fee tính theo từng fill khi tách lệnh tại cùng giá. |
| CL1354 | F10 | Phí trong margin theo giá biên. Kiểm rebate đồng thứ ba thiếu FX, thử tài trợ lệnh đồng quote. |
| CL1355 | F10 | Phí trong margin theo giá biên. Kiểm chiết khấu hết hạn giữa reserve và lần khớp đầu. |
| CL1356 | F10 | CL890, phân biệt preview và posting. Kiểm rebate của chính lệnh IOC không fill vì hết depth. |
| CL1357 | F10 | CL890, phân biệt preview và posting. Kiểm maker rebate chỉ đủ phần IM của leg mở khi đảo chiều. |
| CL1358 | F10 | CL890, phân biệt preview và posting. Kiểm ngắt sau reserve trước khớp, mark đổi làm thiếu tiền. |
| CL1359 | F10 | CL890, phân biệt preview và posting. Kiểm đổi fee âm về zero khi không có bất kỳ fill nào, kiểm cash thực. |
| CL1360 | F10 | Tiền nạp, khoản vay và hoàn phí. Kiểm deposit tới trước receipt rebate nhưng sau admission. |
| CL1361 | F10 | Tiền nạp, khoản vay và hoàn phí. Kiểm hạn mức vay bị giảm đồng thời cash được release. |
| CL1362 | F10 | Tiền nạp, khoản vay và hoàn phí. Kiểm trả nợ một phần bằng tiền mới trước khi có correction phí. |
| CL1363 | F10 | Tiền nạp, khoản vay và hoàn phí. Kiểm tiền dự báo đã nằm ở ví khác không cho phép chuyển tự động. |
| CL1364 | F18 | Dư nợ ít hơn một đơn vị thanh toán. Kiểm trả hết tại đúng mốc cộng lãi, kiểm phần dư. |
| CL1365 | F18 | Dư nợ ít hơn một đơn vị thanh toán. Kiểm nợ bị đóng trong khi nợ phí ở currency khác còn mở. |
| CL1366 | F18 | Dư nợ ít hơn một đơn vị thanh toán. Kiểm hai khoản cùng principal nhưng kỳ lãi khác nhau sau restore. |
| CL1367 | F18 | Dư nợ ít hơn một đơn vị thanh toán. Kiểm thanh lý một phần sinh thêm shortfall sau phần phí cuối. |
| CL1368 | F18 | Sự kiện liquidation bị chặn. Kiểm thanh lý hai lot có cash nhưng lệnh bốn lot không đủ. |
| CL1369 | F18 | Sự kiện liquidation bị chặn. Kiểm không có quote đúng kỳ, quote quay lại sau recovery. |
| CL1370 | F18 | Sự kiện liquidation bị chặn. Kiểm chỉ có lệnh tự đối ứng ở giá thực thi tốt nhất. |
| CL1371 | F18 | Sự kiện liquidation bị chặn. Kiểm mandate bị hủy sau khi nhận fill nhưng trước khi charge phí. |
| CL1372 | F18 | Tài khoản hedge mất một nguồn giá. Kiểm mark cùng mã nhưng khác side dùng chung clock. |
| CL1373 | F18 | Tài khoản hedge mất một nguồn giá. Kiểm chỉ một side có fee currency stale, kiểm đóng bên còn lại. |
| CL1374 | F18 | Tài khoản hedge mất một nguồn giá. Kiểm haircut thay đổi ở ví collateral thứ ba có số dư một count. |
| CL1375 | F18 | Tài khoản hedge mất một nguồn giá. Kiểm đích ADL không còn lot ở thời điểm thực thi sau khi xếp hạng. |
| CL1376 | F18 | CL1229, ví stale không liên quan. Kiểm ví chỉ giữ reserve đã yêu cầu hủy chưa ACK. |
| CL1377 | F18 | CL1229, ví stale không liên quan. Kiểm ví không có lot nhưng còn lãi phải trả. |
| CL1378 | F18 | CL1229, ví stale không liên quan. Kiểm ví vừa về zero nhờ funding trước khi kiểm risk. |
| CL1379 | F18 | CL1229, ví stale không liên quan. Kiểm ví có giá trị báo cáo làm tròn zero nhưng balance khác zero. |
| CL1380 | F18 | Điểm chuyển giữa hai bậc rủi ro. Kiểm partial làm tổng vượt bậc rồi reduce ở cùng tick. |
| CL1381 | F18 | Điểm chuyển giữa hai bậc rủi ro. Kiểm hai order đang chờ khiến gross chạm đúng bậc, hủy một order. |
| CL1382 | F18 | Điểm chuyển giữa hai bậc rủi ro. Kiểm giá mark đi qua bậc không có giao dịch rồi quay lại. |
| CL1383 | F18 | Điểm chuyển giữa hai bậc rủi ro. Kiểm phí rebate được sửa sau khi đã cắt, kiểm không hồi sinh vị thế. |
| CL1384 | F16 | FOK trước hai IOC liên tiếp. Kiểm đủ volume toàn sổ nhưng thiếu sau STP ở tầng giữa. |
| CL1385 | F16 | FOK trước hai IOC liên tiếp. Kiểm đủ lot nhưng thiếu notional ở giá limit sau clip. |
| CL1386 | F16 | FOK trước hai IOC liên tiếp. Kiểm quote thay đổi khi đang chờ arrival, so với snapshot gửi. |
| CL1387 | F16 | FOK trước hai IOC liên tiếp. Kiểm giữ nguyên depth nhưng TTL hết hạn ở clock receipt. |
| CL1388 | F16 | Priority của lệnh GTC. Kiểm thay trigger không thay limit sau khi lệnh đã kích hoạt. |
| CL1389 | F16 | Priority của lệnh GTC. Kiểm giảm size về đúng lượng đã khớp, thử print mới. |
| CL1390 | F16 | Priority của lệnh GTC. Kiểm amend hai lần liên tiếp, lần sau thiếu reserve. |
| CL1391 | F16 | Priority của lệnh GTC. Kiểm lệnh bị từ chối thay thế vì self-cross sau gap. |
| CL1392 | F16 | Chase sau một lần mất nguồn. Kiểm có bid nhưng ask vắng qua hai lần retry. |
| CL1393 | F16 | Chase sau một lần mất nguồn. Kiểm giá tốt mới nằm ngoài band rồi trở lại trong band. |
| CL1394 | F16 | Chase sau một lần mất nguồn. Kiểm ngay lúc đổi giá đến cap thì phần còn lại dưới min. |
| CL1395 | F16 | Chase sau một lần mất nguồn. Kiểm đổi clock hủy cũ đúng lúc thay giá mới, kiểm lot đang khóa. |
| CL1396 | F16 | Algo chia nhỏ cùng tham chiếu. Kiểm hai parent dùng cùng lịch với ngân sách đối ứng một lần. |
| CL1397 | F16 | Algo chia nhỏ cùng tham chiếu. Kiểm child cuối đủ lot nhưng không đủ tiền sau phí slice trước. |
| CL1398 | F16 | Algo chia nhỏ cùng tham chiếu. Kiểm partial đi trước timeout, ACK muộn qua ranh slice kế. |
| CL1399 | F16 | Algo chia nhỏ cùng tham chiếu. Kiểm đổi volume sau cutoff một slice, so trước và sau lần tính target. |
| CL1400 | F16 | Phục hồi book. Kiểm restore sau FOK thất bại trước IOC kế tiếp. |
| CL1401 | F16 | Phục hồi book. Kiểm restore sau xóa level cuối rồi thêm cùng giá khác generation. |
| CL1402 | F16 | Phục hồi book. Kiểm restore giữa fill maker và release phí dư. |
| CL1403 | F16 | Phục hồi book. Kiểm restore giữa hai trade cùng giá có ID kề nhau trên 2^53. |
| CL1404 | F19 | Nguồn đã dùng, operation mới. Kiểm sau một lần đổi owner, fill khác giá dùng lại nguồn cũ. |
| CL1405 | F19 | Nguồn đã dùng, operation mới. Kiểm sau hai lần đổi owner, fill khác side dùng nguồn đầu tiên. |
| CL1406 | F19 | Nguồn đã dùng, operation mới. Kiểm đổi account của fill mới nhưng cùng journal nhập. |
| CL1407 | F19 | Nguồn đã dùng, operation mới. Kiểm đổi mã của fill mới nhưng journal giữ nguyên nguồn. |
| CL1408 | F19 | Operation đã dùng, nguồn mới. Kiểm giữ nguyên payload đổi riêng economic time. |
| CL1409 | F19 | Operation đã dùng, nguồn mới. Kiểm đổi số lot khi nguồn mới chỉ cách một ID. |
| CL1410 | F19 | Operation đã dùng, nguồn mới. Kiểm operation cũ từng thuộc report, lần mới qua operations. |
| CL1411 | F19 | Operation đã dùng, nguồn mới. Kiểm operation cũ từ operations, lần mới qua recorded report. |
| CL1412 | F19 | Ranh giữa correction hợp lệ và fill mới. Kiểm sửa fee có predecessor và revision liên tiếp. |
| CL1413 | F19 | Ranh giữa correction hợp lệ và fill mới. Kiểm sửa fee đúng nguồn nhưng bỏ predecessor. |
| CL1414 | F19 | Ranh giữa correction hợp lệ và fill mới. Kiểm gửi fill thường thay correction cùng số tiền và nguồn. |
| CL1415 | F19 | Ranh giữa correction hợp lệ và fill mới. Kiểm correction hợp lệ rồi tái dùng ID gốc cho một fill khác. |
| CL1416 | F19 | Tính nguyên tử khi trùng trong batch. Kiểm đặt duplicate đầu rồi fill hợp lệ trên mã khác. |
| CL1417 | F19 | Tính nguyên tử khi trùng trong batch. Kiểm đặt duplicate sau fill hợp lệ cùng clock. |
| CL1418 | F19 | Tính nguyên tử khi trùng trong batch. Kiểm chèn duplicate giữa hai posting có FX khác nhau. |
| CL1419 | F19 | Tính nguyên tử khi trùng trong batch. Kiểm retry chỉ với ID mới sau reject, so state và checkpoint trước lỗi. |
| CL1420 | F19 | Tập ID cần bảo toàn sau restore. Kiểm ID 2^53 và 2^53+1 qua hai journal nối tiếp. |
| CL1421 | F19 | Tập ID cần bảo toàn sau restore. Kiểm ID sát trần namespace công bố, một hợp lệ một bị chặn. |
| CL1422 | F19 | Tập ID cần bảo toàn sau restore. Kiểm restore ngay trước lần import thứ hai, so với chạy không ngắt. |
| CL1423 | F19 | Tập ID cần bảo toàn sau restore. Kiểm restore khi origin đã terminal và chỉ còn lịch sử phí. |
| CL1424 | F13 | CL828, thời điểm nhìn thấy khoảng trống. Kiểm thiếu đoạn giữa chỉ có hòa vốn, tổng cash như cũ. |
| CL1425 | F13 | CL828, thời điểm nhìn thấy khoảng trống. Kiểm thiếu đoạn chỉ có realized và khoản hoàn ngược. |
| CL1426 | F13 | CL828, thời điểm nhìn thấy khoảng trống. Kiểm đoạn đến lại muộn sau khi báo cáo sơ bộ đã được đọc. |
| CL1427 | F13 | CL828, thời điểm nhìn thấy khoảng trống. Kiểm thay bằng đoạn cùng cash khác nguồn, so manifest ngoài. |
| CL1428 | F13 | CL891, sửa FX cũ sau FX mới. Kiểm một correction trên mốc cũ và một update thật cùng arrival. |
| CL1429 | F13 | CL891, sửa FX cũ sau FX mới. Kiểm sửa hai lần mốc cũ, cutoff giữa hai lần. |
| CL1430 | F13 | CL891, sửa FX cũ sau FX mới. Kiểm chỉ dùng FX cho phí, NAV có nguồn riêng không đổi. |
| CL1431 | F13 | CL891, sửa FX cũ sau FX mới. Kiểm đảo chiều cặp FX khi có rate mới rồi sửa rate ngược cũ. |
| CL1432 | F13 | Phân loại thắng giữa hai account. Kiểm gộp lãi một count và lỗ một count khác số round trip. |
| CL1433 | F13 | Phân loại thắng giữa hai account. Kiểm một account chỉ có vị thế mở bị force reject. |
| CL1434 | F13 | Phân loại thắng giữa hai account. Kiểm cùng mã hai side đóng khác clock, phí một side trễ. |
| CL1435 | F13 | Phân loại thắng giữa hai account. Kiểm một bên đổi đồng báo cáo, so tỷ lệ trước và sau quy đổi. |
| CL1436 | F13 | Restore report theo thời điểm khả dụng. Kiểm hồi phục trước bill sửa rồi xuất archive ở hai cutoff. |
| CL1437 | F13 | Restore report theo thời điểm khả dụng. Kiểm hồi phục sau correction nhưng client chưa nhận. |
| CL1438 | F13 | Restore report theo thời điểm khả dụng. Kiểm hồi phục khi hai vị thế cùng side có nguồn ID kề nhau. |
| CL1439 | F13 | Restore report theo thời điểm khả dụng. Kiểm hồi phục tại thời điểm vừa đổi membership nhưng mark cũ hết hạn. |
| CL1440 | F13 | Đối chiếu giá và số dư qua nhiều endpoint. Kiểm chỉ đổi giá sau cutoff của lệnh bị hủy, APF giữ nguyên history. |
| CL1441 | F13 | Đối chiếu giá và số dư qua nhiều endpoint. Kiểm cùng trade tape có rebate late, so ledger và exposure ở từng receipt. |
| CL1442 | F13 | Đối chiếu giá và số dư qua nhiều endpoint. Kiểm thêm dòng mark không làm thay đổi giá, so mẫu số win và PnL. |
| CL1443 | F13 | Đối chiếu giá và số dư qua nhiều endpoint. Kiểm cùng snapshot cuối khác đường giá giữa kỳ, kiểm drawdown và trạng thái missing. |
