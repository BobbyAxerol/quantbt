# P0-02 · Đồng hồ hiệu lực BAR1M

BAR1M là lựa chọn tường minh cho chiến lược ra quyết định ở khung lớn và mô phỏng khớp trên từng phút. Dùng [hướng dẫn route](../../ohlcv_execution.md#when-to-use-bar1m) và [fixture tiền mặt](../../../tests/q12116/test_oma_bar1m_public_close.py). Giữ dữ liệu tín hiệu ở khung ban đầu. Cung cấp đủ từng phút nguồn riêng cho lịch sử và cho khoảng khớp bắt đầu tại lúc nến cha đóng. Không lấp phút thiếu bằng giá cũ.

1. Chọn `QuantBTEndpoint.event_driven(input_mode="strategy", backend="rust", profile="audit", accounting_backend="native_currency_v1")`. Truyền `market_inputs=Bar1MCloseInputsV1(...)` vào `simulate` với request và strategy tương thích.
2. Tín hiệu cha phải khả dụng và còn hiệu lực tại lúc nhận, tính cả đầu khoảng và loại trừ cuối khoảng. Nếu dữ liệu có hiệu lực muộn, dùng đúng thời điểm nhận của nguồn. Lỗi `BAR1M_PARENT_RECEIPT` dừng chuẩn bị trước callback.
3. Mỗi nến được nạp cho bộ khớp phải có hiệu lực ở chính lúc đóng nến. Nếu nến A còn hiệu lực qua lúc đóng nến B một nano giây, còn B bắt đầu hiệu lực lúc đó, lớp dữ liệu vẫn liên tục nhưng không thể dùng B để khớp ở thời điểm đóng B. `BAR1M_CLOSE_NOT_EFFECTIVE` từ chối cả yêu cầu trước khi chạy native. Không dời nến về quá khứ, không dùng giá A để khớp thay.
4. Với đường giá mô phỏng, chạy `modeled_path="OHLC"` và `"OLHC"` trên cùng đầu vào, lưu cả hai ledger và các lệnh đổi kết quả. Đăng ký `modeled_arrival_policy="equal_thirds_v1"` khi cần hạn chế lệnh đến muộn vào phần đường giá còn lại. Dữ liệu phút chỉ mô tả bốn mức giá. Hai kịch bản không xác nhận thứ tự thực tế hay biên PnL. Đối chiếu replay có thứ tự khi có dữ liệu phù hợp.

## Trạng thái

Owner OMA. [Ca hồi quy](../../../tests/q12116/test_p0_bar1m_effective_clock.py) kiểm hai cơ chế feedback, mốc +1 và +21 ns quanh receipt +20 ns, phút thứ hai, nhận tín hiệu sớm và biên đúng bằng. Đã kiểm riêng trên source. Còn kiểm native trên cả hai bản cài, bao gồm [restore nhiều phút](../../../tests/q12116/test_oma_bar1m_multi_close.py) và [đường giá](../../../tests/q12116/test_oma_bar1m_modeled_path.py). Giữ nguyên semantics của input hợp lệ, checkpoint và mặc định. Nếu quay lui, giữ nguồn hợp lệ tại từng mốc và ngừng dùng dữ liệu vi phạm, kể cả khi bản trước chấp nhận.
