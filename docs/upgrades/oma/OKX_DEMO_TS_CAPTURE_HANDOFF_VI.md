# Bàn giao cho TS để thu trace OKX Demo cho QuantBT OMA

Nhờ TS chạy **một phiên OKX Demo Trading** và gửi lại trace đã ẩn danh. QuantBT sẽ dùng trace này để đối chiếu vòng đời lệnh, thứ tự nhận phản hồi, fill, phí, số dư và khả năng khôi phục sau reconnect. Kết quả áp dụng cho đúng instrument, tài khoản Demo và cấu hình đã quan sát.

## Môi trường

- Dùng API key **Demo Trading**, header REST `x-simulated-trading: 1` và WebSocket private Demo của OKX. Ghi host và môi trường đã dùng vào manifest. [Tài liệu OKX Demo](https://www.okx.com/docs-v5/en/#overview-demo-trading-services)
- Chọn một mã linear SWAP đang hỗ trợ trong Demo, ví dụ `BTC-USDT-SWAP`. Dùng cỡ lệnh nhỏ nhất hợp lệ theo instrument. Giữ cấu hình tài khoản và leverage hiện có, ghi lại account mode, position mode, `tdMode` và leverage thực dùng.
- Bắt đầu ghi log trước khi đăng ký WS `orders`. Sau khi nhận subscribe ACK, chụp trạng thái REST ban đầu gồm pending orders, balance và position của phạm vi đã chọn. Lưu instrument definition hiệu lực tại thời điểm chạy, gồm `tickSz`, `lotSz`, `minSz`, contract multiplier, đơn vị size và settlement currency.

## Kịch bản cần chạy

| Ca | Thao tác | Dữ liệu cần thấy |
| --- | --- | --- |
| **GTC và reconnect** | Đặt một lệnh LIMIT GTC. Khi lệnh đang working, gửi amend giá hoặc lượng, rồi chờ trạng thái hiệu lực. Ngắt và kết nối lại WS một lần khi lệnh vẫn working, đăng ký lại `orders` và đọc REST pending orders. Sau đó cancel lệnh và chụp trạng thái cuối. | Request và ACK của place/amend/cancel, cập nhật trạng thái trên WS hoặc REST, giá/lượng có hiệu lực, lượng đã fill/còn lại, mốc disconnect/reconnect và trạng thái lệnh trước/sau. Ghi riêng ACK yêu cầu và thời điểm sàn xác nhận thay đổi hiệu lực. |
| **IOC và phí** | Chạy một lệnh IOC với khối lượng Demo tối thiểu hợp lệ để thu một fill. Nếu có nhiều fill hoặc IOC còn phần dư, lưu từng fill và trạng thái kết thúc của phần dư. Ghi cả giao dịch đóng vị thế Demo nếu có thực hiện trong phiên. | Từng fill với ID, giá, lượng, thời gian sàn, phí có dấu, currency và maker/taker nếu sàn trả. Lưu `no-fill`, reject và partial nếu chúng xảy ra. Khi thiếu fill, ghi `NOT_OBSERVED` cho phép đối chiếu phí. |

WS `orders` gửi cập nhật mới sau subscribe. Dùng REST pending orders để xác định lệnh đang mở sau reconnect và REST fills để bù khoảng mất kết nối. Kênh WS `fills` riêng có điều kiện truy cập theo cấp tài khoản. `orders` cùng REST fills đủ cho gói đầu. [OKX orders và fills](https://www.okx.com/docs-v5/en/#order-book-trading-trade-ws-order-channel)

Nếu tiện, lưu BBO hoặc depth và mark price quanh IOC để hỗ trợ đối chiếu giá theo điều kiện thị trường. Nếu phiên có funding bill, lưu thêm bill/ledger row, rate, vị thế tại mốc funding và timestamp nguồn. Gói đầu có thể bàn giao ngay sau hai ca trên.

## Gói bàn giao lại cho QuantBT

Tên file dưới đây là gợi ý. TS có thể dùng định dạng xuất hiện tại nếu giữ đủ dữ liệu và ghép được các bản ghi.

| File gợi ý | Nội dung bắt buộc |
| --- | --- |
| `manifest.json` | `run_id`, `venue=OKX`, `environment=demo`, instrument và thông số tick/lot/contract/currency, account ID đã ẩn danh, cấu hình account/margin/position/leverage, host và kênh đã dùng, thời gian bắt đầu/kết thúc UTC, phiên bản TS/client, đơn vị timestamp, phạm vi được phép dùng để đối chiếu nội bộ và SHA-256 cho từng file đã ẩn danh. |
| `trace.jsonl` | Bản gốc request/response và frame WS đã ẩn danh, mỗi dòng một record có `case_id`, loại bản ghi, endpoint/kênh, connection ID, số thứ tự ghi cục bộ và payload. Bao gồm place/amend/cancel, ACK, update, fill, disconnect, reconnect và subscribe ACK. Lưu thời điểm client gửi request, nhận response hoặc nhận frame UTC, cùng trường thời gian gốc của sàn như `cTime`, `uTime` và `fillTime` khi có. |
| `snapshots.jsonl` | REST pending orders, fills, balances và positions ở đầu/cuối phiên và quanh reconnect. Lưu cửa sổ truy vấn fills và mốc gửi/nhận REST để xác định phạm vi đã lấy. Ghi rõ lỗi hoặc trường hợp snapshot thiếu. |
| `summary.md` | Một dòng cho mỗi ca ghi `OBSERVED`, `PARTIAL`, `NOT_OBSERVED` hoặc `FAILED`. Ghi thứ tự thực tế theo thời gian, ID đã ẩn danh của lệnh/fill, phiên reconnect, lệnh hoặc vị thế còn lại, điều bất thường và chỗ tra log. |

Giữ `ordId`, `clOrdId`, `reqId`, `tradeId` và `instId` khi sàn trả. Nếu ẩn danh ID, dùng một ánh xạ ổn định giữa WS và REST để nối đúng lệnh và fill. Giữ mã trạng thái, mã lỗi, giá, lượng, fee/currency và dấu của số tiền như sàn trả. Lưu message trùng và các trường còn thiếu để QuantBT kiểm dedup và reconciliation. Timestamp gốc của sàn giữ nguyên độ phân giải. Thứ tự logger là thứ tự client quan sát được. Bỏ API key, secret, passphrase, chữ ký, cookie và header xác thực trước khi đóng gói.

## Khi bàn giao xong

Gửi lại **đường dẫn nội bộ có quyền đọc**, `run_id`, mã instrument, thời gian UTC, trạng thái mỗi ca và mục còn thiếu. Đính kèm manifest và các file đã ẩn danh. Các ca thu được một phần vẫn có thể bàn giao, giữ nguyên verdict theo thực tế.

QuantBT sẽ kiểm ACK và trạng thái hiệu lực theo từng revision, ghép fill theo ID giữa WS/REST, đối chiếu giá/lượng/phí với biến động cash và position, rồi kiểm trạng thái sau reconnect và việc ghi nhận trùng fill. Kết quả chỉ dùng để nghiệm thu profile OKX Demo đã quan sát. Các kết luận về production, funding, thanh lý và cross/hedge cần bằng chứng theo từng phạm vi.
