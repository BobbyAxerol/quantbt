# P0-02 · Đồng hồ hiệu lực BAR1M

BAR1M là lựa chọn tường minh cho chiến lược ra quyết định ở khung lớn và mô phỏng khớp trên từng phút. Dùng [hướng dẫn route](../../ohlcv_execution.md#when-to-use-bar1m) và [fixture tiền mặt](../../../tests/q12116/test_oma_bar1m_public_close.py). Giữ dữ liệu tín hiệu ở khung ban đầu. Cung cấp đủ từng phút nguồn riêng cho lịch sử và cho khoảng khớp bắt đầu tại lúc nến cha đóng. Không lấp phút thiếu bằng giá cũ.

1. Chọn `QuantBTEndpoint.event_driven(input_mode="strategy", backend="rust", profile="audit", accounting_backend="native_currency_v1")`. Truyền `market_inputs=Bar1MCloseInputsV1(...)` vào `simulate` với request và strategy tương thích.
2. Tín hiệu cha phải khả dụng và còn hiệu lực tại lúc nhận, tính cả đầu khoảng và loại trừ cuối khoảng. Nếu dữ liệu có hiệu lực muộn, dùng đúng thời điểm nhận của nguồn. Lỗi `BAR1M_PARENT_RECEIPT` dừng chuẩn bị trước callback.
3. Mỗi nến được nạp cho bộ khớp phải có hiệu lực ở chính lúc đóng nến. Nếu nến A còn hiệu lực qua lúc đóng nến B một nano giây, còn B bắt đầu hiệu lực lúc đó, lớp dữ liệu vẫn liên tục nhưng không thể dùng B để khớp ở thời điểm đóng B. `BAR1M_CLOSE_NOT_EFFECTIVE` từ chối cả yêu cầu trước khi chạy native. Không dời nến về quá khứ, không dùng giá A để khớp thay.
4. Với đường giá mô phỏng, chạy `modeled_path="OHLC"` và `"OLHC"` trên cùng đầu vào, lưu cả hai ledger và các lệnh đổi kết quả. Đăng ký `modeled_arrival_policy="equal_thirds_v1"` khi cần hạn chế lệnh đến muộn vào phần đường giá còn lại. Dữ liệu phút chỉ mô tả bốn mức giá. Hai kịch bản không xác nhận thứ tự thực tế hay biên PnL. Đối chiếu replay có thứ tự khi có dữ liệu phù hợp.

## Trạng thái

Owner OMA. [Ca hồi quy](../../../tests/q12116/test_p0_bar1m_effective_clock.py) kiểm hai cơ chế feedback, mốc +1 và +21 ns quanh receipt +20 ns, phút thứ hai, nhận tín hiệu sớm và biên đúng bằng. Đã kiểm riêng trên source. Còn kiểm native trên cả hai bản cài, bao gồm [restore nhiều phút](../../../tests/q12116/test_oma_bar1m_multi_close.py) và [đường giá](../../../tests/q12116/test_oma_bar1m_modeled_path.py). Giữ nguyên semantics của input hợp lệ, checkpoint và mặc định. Nếu quay lui, giữ nguồn hợp lệ tại từng mốc và ngừng dùng dữ liệu vi phạm, kể cả khi bản trước chấp nhận.

## Khớp từng phần qua hai phút và kích hoạt bracket

[Ca kiểm hai phút](../../../tests/q12116/test_p0_bar1m_split_activation.py) giữ một lệnh mua GTC 10 lot giá 95. Với `equal_thirds_v1`, nến đầu 100/110/95/100 chỉ chạm 95 tại giây 40 trên OHLC hoặc giây 20 trên OLHC. Lệnh tới đúng điểm chạm hoặc trước 1 ns nhận 4 lot. Chậm 1 ns thì phải đợi phút sau. Mốc giây này do mô hình gán.

Nến sau 95/110/90/100 có dung lượng 13 lot chung. Bracket `full_fill` chỉ kích hoạt sau khi mua đủ 10. TP kích hoạt tại 105 và có thể bán từ bước giá kế tiếp, SL kích hoạt tại 92. Trong fixture không phí, vốn 20.000, người dùng sẽ thấy các kết quả sau khi nhận đủ báo cáo.

| Đến so với lần chạm 95 đầu | Path | Mua phút hai | Bán TP / SL | Tiền cuối | Lot còn giữ cho lệnh thoát |
|---|---|---:|---:|---:|---:|
| −1 ns hoặc 0 | OHLC | 6 | 4 / 3 | 19.747 | 3 |
| −1 ns hoặc 0 | OLHC | 6 | 0 / 7 | 19.687 | 3 |
| +1 ns | OHLC | 10 | 3 / 0 | 19.368 | 7 |
| +1 ns | OLHC | 10 | 0 / 3 | 19.323 | 7 |

Tiền cuối chưa bao gồm giá trị lot còn giữ. Hai policy feedback kiểm riêng số dư client theo từng report hoặc theo cả batch. Nếu lệnh tới giây 19 thì trước khi nhận kết quả phút hai, client ở cả hai path chỉ biết 4 lot và 19.620 tiền. Không đổi path khi restore dù client thấy cùng lịch sử. Checkpoint phải giữ cả các posting chưa công bố. Kiểm này chỉ áp dụng cho cash spot synthetic và bracket đã nêu, chưa bao phủ trailing hoặc latency sàn.

### Trailing

Đường BAR1M với giá mô phỏng chỉ nhận cấu trúc bảo vệ `ActualFillBracket` được khai báo. Nếu truyền `AlgorithmTrailing`, engine từ chối trước phiên bằng `UNSUPPORTED_MODELED_BAR_PATH_PROTECTION`. [Bốn ca kiểm](../../../tests/q12116/test_p0_bar1m_trailing.py) bao phủ OHLC, OLHC và hai chế độ feedback. Không dùng kết quả bracket cố định làm bằng chứng cho trailing. Với chiến lược cần trailing, kiểm riêng route có nguồn trigger theo thứ tự và đồng hồ cập nhật phù hợp.

### A1 · Hủy một phần còn lại tại Close

Trong [fixture TRADE_CLOSE_ONLY](../../../tests/q12116/test_p0_bar1m_cancel_frontier.py), hai lệnh mua 30 và 31 mỗi lệnh cần 4 lot giá 101. Phút thứ nhất khớp 3 lot của lệnh 30. Phút sau chỉ có 4 lot. Phải phân biệt lúc gửi lệnh hủy, lúc lệnh tới engine và vị trí callback trong thứ tự xử lý. Cùng timestamp chưa xác định đủ thứ tự.

| Lệnh hủy 30 | Khớp 30 / 31 trong phút sau | Tiền khả dụng / bị giữ |
|---|---:|---:|
| Gửi trước và đến trước hoặc đúng Close, cả hai policy | 0 / 4 | 19.293 / 0 |
| Callback đúng Close, độ trễ 0, SEQUENTIAL_FEEDBACK | 0 / 4 | 19.293 / 0 |
| Callback đúng Close, độ trễ 0, SEALED_BATCH_FEEDBACK | 1 / 3 | 19.192 / 101 |
| Gửi sau Close 1 ns, độ trễ 0, cả hai policy | 1 / 3 | 19.192 / 101 |

Trong fixture này, callback tuần tự có thể đặt lệnh trước bước khớp cùng mốc. Callback sau khi chốt batch không thể thay đổi bước đã xử lý. Cả hai giữ 7 lot và NAV 19.993. Đối chiếu từng lệnh, tiền khả dụng và phần giữ cho lệnh 31. Phải ghim policy khi so kết quả và khi restore. Bảng chỉ mô tả các mốc đã kiểm, không suy ra độ trễ hay thứ tự của sàn.

### A4 · Hủy sau khớp đủ

[Kiểm tra hai chế độ feedback và khôi phục](../../../tests/q12116/test_p0_late_control.py). Với lệnh gửi trước khi khớp đủ và đến sau 1 ns, cancel đã ở trong hàng đợi có thể trả Canceled với delta 0 theo AlreadyTerminal. Amend cùng lúc bị từ chối ORDER_ALREADY_TERMINAL. Khi gửi tại Close trong SEALED_BATCH_FEEDBACK, mục tiêu đã rời tập working nên cả hai bị từ chối ORDER_NOT_WORKING. Không suy ra lượng đã hủy từ riêng mã phản hồi. Đọc fill và số dư. Cả ba fill được giữ, 7 lot trên tài khoản, tiền khả dụng 19.192 và 101 dành cho lệnh khác. C7 kiểm riêng việc sử dụng phản hồi này trong shared account.

### C-B · Giá khớp ngoài và lệnh đối ứng cùng tài khoản

Trước sửa, với 10 lot mua ở 95 và stop đã kích hoạt 92, giới hạn 91, một bid 92 cùng chủ có thể làm mất lượt bán tại Open 100. Đến Close 71 còn 13 lot và NAV 19.697. Đổi riêng bid về 90 thì bán được 10 lot. Không dùng bản này để chứng nhận bảo vệ trong tình huống trên.

Oracle cho đường giá mô phỏng yêu cầu bán 10 ở 100 trước khi xét mua lại 3 ở 92 nếu còn volume. Khi đó cash 19.774 và NAV 19.987. Tại giá bằng nhau, giữ kiểm tra chống tự khớp theo ưu tiên hiện có vì OHLCV thiếu hàng đợi. Kiểm riêng cả chiều mua, hai chế độ feedback và volume thiếu. Đây là giả định mô phỏng, không suy ra thứ tự khớp thực tế của sàn.

### C-B · Khi nào lệnh cũ còn có thể khớp?

Trên nến phẳng 91, bước hạch toán quote 2 và làm tròn exact, chỉ số lot chẵn mới cho phép ghi sổ. Lệnh mua 3 ở giới hạn 92 khớp được 2 tại 91. Lot còn lại có thể dùng ở một giá khác. Nó không thể là đối ứng của stop bán 10 ở 91 tại lượt này. Nếu phút có 12 lot thanh khoản, kỳ vọng mua 2 rồi bán 10. Nếu chỉ có 3 lot, kỳ vọng mua 2 và không hủy stop vì tự khớp. Đây là oracle cần kiểm lại trên ứng viên sửa.

Ở cùng giá, chỉ xét đối ứng cũ vẫn hoạt động tại lượt xử lý. Khi lệnh cũ đã khớp hết với thị trường, không dùng nó để hủy lệnh mới. Một checkpoint khôi phục đúng cả chuỗi sai vẫn có thể đạt phép kiểm tính lặp lại. Kiểm cả thứ tự fill, khối lượng, receipt, cash và inventory độc lập với restore.

### C-B · Quy tắc đã kiểm trên native 50676411

Khi xét chống tự khớp, dùng giá đang chạm, lượng còn giao dịch được và
thứ tự lệnh. Hai giới hạn giao nhau chưa đủ để hủy lệnh mới. Trong ví dụ
stop bán giới hạn 91 và bid 92 ở trên, tại Open 100 lệnh bán có thể khớp
với thị trường trước khi bid được chạm. Tại cùng giá, phải xét lại phần
còn hoạt động sau khi lệnh cũ đã dùng thanh khoản.

Trong profile này, mỗi revision chỉ thử một lần trong phút, tại giá đầu
tiên đủ điều kiện khi còn volume. Với bước quote 2, làm tròn exact, mỗi
lot tại giá 89 có giá trị 89 đơn vị. Mua 3 lot ở 89 chỉ trả được 2 lot.
Dù giá đi tiếp về 88 và còn volume, revision đó không thử lại trong
cùng phút. Nếu giá đủ điều kiện đầu tiên là 88, cả 3 lot đều trả được.
Lệnh GTC còn hiệu lực có thể thử lại ở phút sau. Amend được chấp nhận
tạo revision mới chỉ được xét từ lúc sửa có hiệu lực.

Đây là giả định mô phỏng. Không dùng hai đường OHLC và OLHC làm cận lãi
lỗ hay suy ra queue của sàn. Khi thay runtime để so quy tắc khớp, phát
lại từ trước quyết định cần kiểm. Một checkpoint có thể giữ quyết định
cũ ngay cả khi thư viện mới đọc được packet.

### Phí của lệnh GTC qua hai phút

[Quy tắc taker và ví dụ số](../../ohlcv_execution.md#which-fee-applies-to-a-resting-limit).
[Đối chứng hai chiều phí](../../../tests/q12116/test_p0_bar1m_fee_side.py)
đặt minimum maker 17, taker 3. Kiểm 12 tổ hợp của hai path, hai feedback
và ba tỷ lệ sát 0 trên mỗi wheel ACK22. Đối chiếu từng bút toán phí, ví
cuối và số dư tại receipt đầu và cuối. Giả định áp dụng cho đường giá
mô phỏng. Không suy ra maker/taker của một fill thực từ OHLC.
