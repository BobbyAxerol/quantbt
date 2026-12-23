# CL1444–1603 · Kiểm định đối chiếu trên tám nhóm

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl1444-cl1603), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl1444-cl1603),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL1284_CL1443_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi còn 30, 15 và 5. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL1444_CL1603_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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

Ưu tiên F20. Từ CL1412, giữ nguyên order, giá, số tiền, operation và clock.
Chỉ đổi source_event_id nhất quán trên những hàng tham chiếu cùng nguồn.
Xác định theo schema nơi phải nối order với report và posting. So ledger với
closed_outcomes và with_action_fx_basis. Chứng minh đối chứng thiếu liên kết
bị chặn riêng. Với F19, định rõ miền duy nhất của từng ID trước khi kết luận.
Với FX, ghi tuổi, cutoff, giới hạn công bố và tách trường hợp chưa có policy.
Nhóm F14 kiểm cả tương tác F16 khi có hỗ trợ. Không suy diễn STP của venue.

| Dải | Owner kiểm | Phạm vi |
|---|---|---|
| CL1444–1463 | F17 | V4/V5 và quyền thoát sau thay đổi lệnh cha |
| CL1464–1483 | F17 | BAR1M và quyền bảo vệ qua ranh giới phút |
| CL1484–1503 | F15 | Đối soát inventory và quyền theo alpha |
| CL1504–1523 | F10 | Rebate, ngân sách và quyền dùng tiền |
| CL1524–1543 | F18 | Hiệu lực FX và ranh giới margin |
| CL1544–1563 | F14 | Depth đầu phiên, post-only và chống tự khớp |
| CL1564–1583 | F19 | Nhật ký nhập, trùng ID và hiệu lực rollback |
| CL1584–1603 | F20 | Liên kết order, report và bút toán |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL1444 | F17 | LIMIT cha khớp hai phần có bảo vệ. Kiểm TP lot đầu trước fill sau. |
| CL1445 | F17 | LIMIT cha khớp hai phần có bảo vệ. Kiểm SL lot đầu trước fill sau. |
| CL1446 | F17 | LIMIT cha khớp hai phần có bảo vệ. Kiểm fill sau đúng giá TP trước. |
| CL1447 | F17 | LIMIT cha khớp hai phần có bảo vệ. Kiểm hủy phần dư giữa hai chạm. |
| CL1448 | F17 | Thay lệnh cha khi TP đã hoạt động. Kiểm giữ giá giảm số lot. |
| CL1449 | F17 | Thay lệnh cha khi TP đã hoạt động. Kiểm dời giá qua tick vừa đi. |
| CL1450 | F17 | Thay lệnh cha khi TP đã hoạt động. Kiểm ID mới nhận ACK cũ muộn. |
| CL1451 | F17 | Thay lệnh cha khi TP đã hoạt động. Kiểm thay bị từ chối rồi chạm stop. |
| CL1452 | F17 | Trailing kích hoạt cách TP dưới một tick. Kiểm long đi ngang ba tick. |
| CL1453 | F17 | Trailing kích hoạt cách TP dưới một tick. Kiểm short đi ngang ba tick. |
| CL1454 | F17 | Trailing kích hoạt cách TP dưới một tick. Kiểm gap hai tick lúc mở. |
| CL1455 | F17 | Trailing kích hoạt cách TP dưới một tick. Kiểm quay về mức kích hoạt sau giảm vị thế. |
| CL1456 | F17 | Hai OCO tranh một lot còn trống. Kiểm đảo ưu tiên bằng giờ đến. |
| CL1457 | F17 | Hai OCO tranh một lot còn trống. Kiểm tái dùng tên nhóm sau flat. |
| CL1458 | F17 | Hai OCO tranh một lot còn trống. Kiểm restore trước ACK chân thua. |
| CL1459 | F17 | Hai OCO tranh một lot còn trống. Kiểm cùng trigger khác giá limit. |
| CL1460 | F17 | Lượng thoát sát mức tối thiểu sau phí. Kiểm TP giảm một bước sau fill. |
| CL1461 | F17 | Lượng thoát sát mức tối thiểu sau phí. Kiểm SL làm tròn lên quá tồn. |
| CL1462 | F17 | Lượng thoát sát mức tối thiểu sau phí. Kiểm đóng tay lot cuối rồi chạm TP. |
| CL1463 | F17 | Lượng thoát sát mức tối thiểu sau phí. Kiểm tái nhập trước ACK TP cũ. |
| CL1464 | F17 | Entry cuối phút sau cực trị. Kiểm đảo hai cực trị trước khi khớp. |
| CL1465 | F17 | Entry cuối phút sau cực trị. Kiểm chạm TP lần hai tại close. |
| CL1466 | F17 | Entry cuối phút sau cực trị. Kiểm chạm SL lần hai tại close. |
| CL1467 | F17 | Entry cuối phút sau cực trị. Kiểm cả hai cực trị không lặp. |
| CL1468 | F17 | Stop limit kích hoạt trước giờ nghỉ. Kiểm mở lại vượt limit rồi quay về. |
| CL1469 | F17 | Stop limit kích hoạt trước giờ nghỉ. Kiểm thiếu đúng phút chạm. |
| CL1470 | F17 | Stop limit kích hoạt trước giờ nghỉ. Kiểm amend khi đã trigger chưa khớp. |
| CL1471 | F17 | Stop limit kích hoạt trước giờ nghỉ. Kiểm cancel ở phút đầu sau nghỉ. |
| CL1472 | F17 | Hai alpha cùng đặt TP ở mức tối thiểu. Kiểm một alpha đã giảm tay. |
| CL1473 | F17 | Hai alpha cùng đặt TP ở mức tối thiểu. Kiểm một alpha vừa bị thanh lý. |
| CL1474 | F17 | Hai alpha cùng đặt TP ở mức tối thiểu. Kiểm ngắt sau trigger trước seal. |
| CL1475 | F17 | Hai alpha cùng đặt TP ở mức tối thiểu. Kiểm min lot thay đổi ở phút kế. |
| CL1476 | F17 | Funding đúng lúc đổi phút có trailing. Kiểm đỉnh mới chỉ sau fixing. |
| CL1477 | F17 | Funding đúng lúc đổi phút có trailing. Kiểm đáy mới chỉ sau fixing. |
| CL1478 | F17 | Funding đúng lúc đổi phút có trailing. Kiểm receipt phí đến sau cập nhật đỉnh. |
| CL1479 | F17 | Funding đúng lúc đổi phút có trailing. Kiểm ngắt trước receipt rồi sửa stop. |
| CL1480 | F17 | Hai đường giá chung tiền tố đến entry. Kiểm đi vòng qua TP trước high. |
| CL1481 | F17 | Hai đường giá chung tiền tố đến entry. Kiểm đi vòng qua SL trước low. |
| CL1482 | F17 | Hai đường giá chung tiền tố đến entry. Kiểm lặp close bằng open kế. |
| CL1483 | F17 | Hai đường giá chung tiền tố đến entry. Kiểm đổi volume cuối sau khi chốt fill. |
| CL1484 | F15 | A chuyển lot còn giá vốn lẻ sang B. Kiểm B đang flat rồi thoát nửa. |
| CL1485 | F15 | A chuyển lot còn giá vốn lẻ sang B. Kiểm B đang cùng chiều rồi đảo. |
| CL1486 | F15 | A chuyển lot còn giá vốn lẻ sang B. Kiểm B đang ngược chiều về zero. |
| CL1487 | F15 | A chuyển lot còn giá vốn lẻ sang B. Kiểm B chuyển tiếp sang C trước ACK. |
| CL1488 | F15 | Phí nhận muộn sau chuyển quyền. Kiểm phí mở A đã hết inventory. |
| CL1489 | F15 | Phí nhận muộn sau chuyển quyền. Kiểm phí đóng một phần B. |
| CL1490 | F15 | Phí nhận muộn sau chuyển quyền. Kiểm rebate A sau khi B đã thoát. |
| CL1491 | F15 | Phí nhận muộn sau chuyển quyền. Kiểm đính chính phí sau archive. |
| CL1492 | F15 | Funding quanh thời điểm chuyển lot. Kiểm fixing trước chuyển một ns. |
| CL1493 | F15 | Funding quanh thời điểm chuyển lot. Kiểm fixing sau chuyển một ns. |
| CL1494 | F15 | Funding quanh thời điểm chuyển lot. Kiểm payment sau hai lần chuyển. |
| CL1495 | F15 | Funding quanh thời điểm chuyển lot. Kiểm correction sau khi cả hai flat. |
| CL1496 | F15 | Hai alpha chung tên lệnh ở mã khác. Kiểm đổi thứ tự nạp owner. |
| CL1497 | F15 | Hai alpha chung tên lệnh ở mã khác. Kiểm đảo thứ tự báo cáo cùng clock. |
| CL1498 | F15 | Hai alpha chung tên lệnh ở mã khác. Kiểm chuyển quyền một mã rồi hủy mã kia. |
| CL1499 | F15 | Hai alpha chung tên lệnh ở mã khác. Kiểm trùng số trade ở hai mã. |
| CL1500 | F15 | Thanh lý khi nhiều alpha có tồn cùng phía. Kiểm A có lot bị giữ B còn trống. |
| CL1501 | F15 | Thanh lý khi nhiều alpha có tồn cùng phía. Kiểm A và B cùng có TP. |
| CL1502 | F15 | Thanh lý khi nhiều alpha có tồn cùng phía. Kiểm chuyển lot ngay sau IOC thiếu depth. |
| CL1503 | F15 | Thanh lý khi nhiều alpha có tồn cùng phía. Kiểm restore giữa phí và phân bổ lỗ. |
| CL1504 | F10 | Rebate chỉ có sau lần khớp thứ hai. Kiểm lần đầu thiếu IM một đơn vị. |
| CL1505 | F10 | Rebate chỉ có sau lần khớp thứ hai. Kiểm lần đầu vừa đủ IM. |
| CL1506 | F10 | Rebate chỉ có sau lần khớp thứ hai. Kiểm lần hai không bao giờ đến. |
| CL1507 | F10 | Rebate chỉ có sau lần khớp thứ hai. Kiểm bỏ phần dư trước khi sinh rebate. |
| CL1508 | F10 | Hai maker tranh cùng hạn mức. Kiểm một rebate bằng đúng phí taker. |
| CL1509 | F10 | Hai maker tranh cùng hạn mức. Kiểm khác đồng phí không có FX. |
| CL1510 | F10 | Hai maker tranh cùng hạn mức. Kiểm credit đến sau khi từ chối lệnh kia. |
| CL1511 | F10 | Hai maker tranh cùng hạn mức. Kiểm credit đến trước khi xét lệnh kia. |
| CL1512 | F10 | Amend khi dự kiến nhận rebate. Kiểm tăng một lot sát biên. |
| CL1513 | F10 | Amend khi dự kiến nhận rebate. Kiểm giảm một lot đúng min. |
| CL1514 | F10 | Amend khi dự kiến nhận rebate. Kiểm đổi giá thành marketable. |
| CL1515 | F10 | Amend khi dự kiến nhận rebate. Kiểm post-only bị từ chối còn lệnh cũ. |
| CL1516 | F10 | Rebate bù phí khi đảo qua zero. Kiểm phần đóng có lời phần mở thiếu IM. |
| CL1517 | F10 | Rebate bù phí khi đảo qua zero. Kiểm phần đóng lỗ hết tiền. |
| CL1518 | F10 | Rebate bù phí khi đảo qua zero. Kiểm hai mức giá hai vai trò phí. |
| CL1519 | F10 | Rebate bù phí khi đảo qua zero. Kiểm cùng giá chia ba fill lẻ. |
| CL1520 | F10 | Đảo bút toán rebate sau khi flat. Kiểm đảo một phần trước lệnh mới. |
| CL1521 | F10 | Đảo bút toán rebate sau khi flat. Kiểm đảo hết sau mở lại. |
| CL1522 | F10 | Đảo bút toán rebate sau khi flat. Kiểm trùng correction sau restore. |
| CL1523 | F10 | Đảo bút toán rebate sau khi flat. Kiểm đảo sang đồng settlement sai. |
| CL1524 | F18 | FX đổi giữa nhận lệnh và giữ IM. Kiểm hết hạn trước reserve một ns. |
| CL1525 | F18 | FX đổi giữa nhận lệnh và giữ IM. Kiểm hết hạn đúng lúc reserve. |
| CL1526 | F18 | FX đổi giữa nhận lệnh và giữ IM. Kiểm nhận FX mới sau reserve. |
| CL1527 | F18 | FX đổi giữa nhận lệnh và giữ IM. Kiểm đính chính cũ có clock nhận mới. |
| CL1528 | F18 | Hai ví cùng settlement tham chiếu. Kiểm chỉ FX ví không sử dụng hết hạn. |
| CL1529 | F18 | Hai ví cùng settlement tham chiếu. Kiểm đổi FX ví trả phí sau fill. |
| CL1530 | F18 | Hai ví cùng settlement tham chiếu. Kiểm haircut thay đổi khi nợ khác ví. |
| CL1531 | F18 | Hai ví cùng settlement tham chiếu. Kiểm đảo thứ tự định giá ví. |
| CL1532 | F18 | Mark và FX cập nhật cùng timestamp. Kiểm mark dẫn FX theo sequence. |
| CL1533 | F18 | Mark và FX cập nhật cùng timestamp. Kiểm FX dẫn mark theo sequence. |
| CL1534 | F18 | Mark và FX cập nhật cùng timestamp. Kiểm checkpoint giữa hai cập nhật. |
| CL1535 | F18 | Mark và FX cập nhật cùng timestamp. Kiểm thiếu thứ tự và hai kết quả khác nhau. |
| CL1536 | F18 | MM sau funding và phí liquidation. Kiểm haircut làm hụt một đơn vị. |
| CL1537 | F18 | MM sau funding và phí liquidation. Kiểm FX phục hồi trước IOC. |
| CL1538 | F18 | MM sau funding và phí liquidation. Kiểm phí ghi sau IOC từng phần. |
| CL1539 | F18 | MM sau funding và phí liquidation. Kiểm lệnh giảm đến giữa breach và IOC. |
| CL1540 | F18 | Tái sử dụng FX khi đọc báo cáo. Kiểm đổi rate sau khi trade đã đóng. |
| CL1541 | F18 | Tái sử dụng FX khi đọc báo cáo. Kiểm archive trước receipt FX. |
| CL1542 | F18 | Tái sử dụng FX khi đọc báo cáo. Kiểm mở lại cùng mã ở ví khác. |
| CL1543 | F18 | Tái sử dụng FX khi đọc báo cáo. Kiểm thiếu rate cho một khoản phí duy nhất. |
| CL1544 | F14 | Nạp sẵn book một phía trước lệnh đầu. Kiểm post-only chạm đúng best. |
| CL1545 | F14 | Nạp sẵn book một phía trước lệnh đầu. Kiểm post-only xuyên hai mức. |
| CL1546 | F14 | Nạp sẵn book một phía trước lệnh đầu. Kiểm amend từ ngoài vào best. |
| CL1547 | F14 | Nạp sẵn book một phía trước lệnh đầu. Kiểm đổi best ngay trước khi xét. |
| CL1548 | F14 | Một mức giá có cả lệnh mình và bên khác. Kiểm lệnh mình xếp trước. |
| CL1549 | F14 | Một mức giá có cả lệnh mình và bên khác. Kiểm lệnh mình xếp sau. |
| CL1550 | F14 | Một mức giá có cả lệnh mình và bên khác. Kiểm một maker vừa giảm size. |
| CL1551 | F14 | Một mức giá có cả lệnh mình và bên khác. Kiểm restore sau khi hủy maker của mình. |
| CL1552 | F14 | FOK gặp thanh khoản tự khớp. Kiểm lọc xong thiếu đúng một lot. |
| CL1553 | F14 | FOK gặp thanh khoản tự khớp. Kiểm lọc xong vừa đủ ở mức cuối. |
| CL1554 | F14 | FOK gặp thanh khoản tự khớp. Kiểm hủy maker rồi IOC kế tiếp. |
| CL1555 | F14 | FOK gặp thanh khoản tự khớp. Kiểm trùng owner khác subaccount. |
| CL1556 | F14 | IOC quét hai mức sau replace. Kiểm giữ giá nhưng mất ưu tiên. |
| CL1557 | F14 | IOC quét hai mức sau replace. Kiểm mất một mức do cancel. |
| CL1558 | F14 | IOC quét hai mức sau replace. Kiểm giới hạn giá ở tick kế. |
| CL1559 | F14 | IOC quét hai mức sau replace. Kiểm cùng giá nhưng thay đổi chủ. |
| CL1560 | F14 | Nạp lại book sau mất kết nối. Kiểm snapshot cũ tới sau delta. |
| CL1561 | F14 | Nạp lại book sau mất kết nối. Kiểm snapshot lặp sequence. |
| CL1562 | F14 | Nạp lại book sau mất kết nối. Kiểm delta xóa mức vừa fill. |
| CL1563 | F14 | Nạp lại book sau mất kết nối. Kiểm gap sequence rồi post-only. |
| CL1564 | F19 | Phát lại đúng một posting sau checkpoint. Kiểm cùng ID và cùng tiền. |
| CL1565 | F19 | Phát lại đúng một posting sau checkpoint. Kiểm cùng ID đổi dấu tiền. |
| CL1566 | F19 | Phát lại đúng một posting sau checkpoint. Kiểm cùng ID đổi ví. |
| CL1567 | F19 | Phát lại đúng một posting sau checkpoint. Kiểm cùng ID đổi clock. |
| CL1568 | F19 | Va chạm ID giữa fill và khoản phí. Kiểm cùng nguồn khác operation. |
| CL1569 | F19 | Va chạm ID giữa fill và khoản phí. Kiểm cùng operation khác nguồn. |
| CL1570 | F19 | Va chạm ID giữa fill và khoản phí. Kiểm ID số sát 2^53. |
| CL1571 | F19 | Va chạm ID giữa fill và khoản phí. Kiểm ID hoán vị chéo hai namespace. |
| CL1572 | F19 | Nhập hai trang audit có giao nhau. Kiểm lặp hàng cuối trang trước. |
| CL1573 | F19 | Nhập hai trang audit có giao nhau. Kiểm trùng sau một trang trống. |
| CL1574 | F19 | Nhập hai trang audit có giao nhau. Kiểm bản sửa đến trước hàng gốc. |
| CL1575 | F19 | Nhập hai trang audit có giao nhau. Kiểm trùng hàng sau khi sắp lại clock. |
| CL1576 | F19 | Hai tài khoản có cùng số nguồn. Kiểm cùng instrument khác ví. |
| CL1577 | F19 | Hai tài khoản có cùng số nguồn. Kiểm khác instrument cùng settlement. |
| CL1578 | F19 | Hai tài khoản có cùng số nguồn. Kiểm cùng order khác owner. |
| CL1579 | F19 | Hai tài khoản có cùng số nguồn. Kiểm trùng ID trong một tài khoản đối chứng. |
| CL1580 | F19 | Packet lỗi ở giữa hai posting hợp lệ. Kiểm đọc cash ngay sau lỗi. |
| CL1581 | F19 | Packet lỗi ở giữa hai posting hợp lệ. Kiểm thử lại packet đã sửa. |
| CL1582 | F19 | Packet lỗi ở giữa hai posting hợp lệ. Kiểm so checkpoint trước và sau lỗi. |
| CL1583 | F19 | Packet lỗi ở giữa hai posting hợp lệ. Kiểm kiểm không tái dùng reserve sai. |
| CL1584 | F20 | Một fill duy nhất và hai namespace ID. Kiểm nguồn bằng operation làm đối chứng. |
| CL1585 | F20 | Một fill duy nhất và hai namespace ID. Kiểm chỉ tăng ID nguồn một. |
| CL1586 | F20 | Một fill duy nhất và hai namespace ID. Kiểm chỉ giảm ID nguồn một. |
| CL1587 | F20 | Một fill duy nhất và hai namespace ID. Kiểm nguồn cách operation một nghìn. |
| CL1588 | F20 | Giữ order và nguồn đổi riêng operation. Kiểm operation lớn hơn nguồn. |
| CL1589 | F20 | Giữ order và nguồn đổi riêng operation. Kiểm operation nhỏ hơn nguồn. |
| CL1590 | F20 | Giữ order và nguồn đổi riêng operation. Kiểm operation sát biên số chính xác. |
| CL1591 | F20 | Giữ order và nguồn đổi riêng operation. Kiểm operation thiếu liên kết thật. |
| CL1592 | F20 | Hai partial cùng order có báo cáo riêng. Kiểm ID nguồn không liên tiếp. |
| CL1593 | F20 | Hai partial cùng order có báo cáo riêng. Kiểm đảo thứ tự số ID giữ clock. |
| CL1594 | F20 | Hai partial cùng order có báo cáo riêng. Kiểm operation thứ hai bằng nguồn đầu. |
| CL1595 | F20 | Hai partial cùng order có báo cáo riêng. Kiểm nguồn thứ hai bằng operation đầu. |
| CL1596 | F20 | Đọc outcome khi đóng rồi đảo chiều. Kiểm long với nguồn tách biệt. |
| CL1597 | F20 | Đọc outcome khi đóng rồi đảo chiều. Kiểm short với nguồn tách biệt. |
| CL1598 | F20 | Đọc outcome khi đóng rồi đảo chiều. Kiểm đóng về zero trước lần mở mới. |
| CL1599 | F20 | Đọc outcome khi đóng rồi đảo chiều. Kiểm đảo qua zero trong một fill. |
| CL1600 | F20 | So chuỗi đọc tài khoản cùng posting. Kiểm đọc trước khi thêm FX basis. |
| CL1601 | F20 | So chuỗi đọc tài khoản cùng posting. Kiểm thêm FX đơn vị rồi đọc. |
| CL1602 | F20 | So chuỗi đọc tài khoản cùng posting. Kiểm archive rồi nạp lại liên kết. |
| CL1603 | F20 | So chuỗi đọc tài khoản cùng posting. Kiểm bỏ một report làm đối chứng âm. |
