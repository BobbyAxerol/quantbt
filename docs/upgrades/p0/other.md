# P0-05–09 · Đối chứng bổ sung theo từng hợp đồng

[Phạm vi P0](README.md) · [22 ca và phép tính](../../../tests/q12116/test_p0_report_and_option_oracles.py) · [Unified plan](../../../upgrade/implement.md)

## Kết quả đối chứng cục bộ

Các hàm kiểm dùng dữ liệu tổng hợp, Python 3.12, core từ source và ELF có SHA-256
`1c6702bedf19e7a0dde4f7f6518111e6f7e504c47424e73ca2d6c107dccc0f72`.
Lượt gọi trực tiếp đạt 22/22 trên cây đang phát triển từ `54b269e`.
Giữ riêng biên nhận pytest và hai bản cài của ứng viên sau tích hợp.
Khi đồng bộ, so lại các thay đổi ở endpoint, backend, điều kiện admission và reporting.
Không chuyển kết quả source thành chứng nhận installed.

| ID và owner | Phạm vi đã đối chiếu | Giới hạn và cách đóng tiếp |
|---|---|---|
| P0-05 Q121 | 7 ca `QuantBTEndpoint.options`, hợp đồng inverse BTC, cash USD và FX cố định. IM được xét sau phí, ngay tại biên và dưới biên. | Mới kiểm mô hình long premium và lệnh mua. Đối chiếu tiếp short, netting, thay đổi FX và settlement theo từng mô hình. Chưa có chứng cứ công thức nội bộ sàn. |
| P0-06 QMS | 2 ca `walk_forward` đọc kết quả đã có witness. Toàn bộ lịch cho đúng một episode. Khi OOS cắt mất đầu kỳ, kết quả episode phải là `unavailable`. | Chưa chạy optimizer hoặc mô phỏng tài khoản mới. Cần chạy fold có funding, reserve, liquidation, kiểm luồng vốn, hồ sơ môi trường và cả `train_test_split`. |
| P0-07 RI | 3 ca `review_regime_funding_vintage` với clock công bố trước, sau và trùng clock nhận. Trước thời điểm cả hai cùng sẵn sàng, rate phải vắng. Đúng mốc đó mới thấy −0,006. | Mục đích `DESCRIPTIVE_ONLY`. Không dùng kết quả này cho selection. RI-10 cần replay đối chứng cùng vốn. FX, membership, archive và các signoff vẫn theo từng claim. Không xem holdout. |
| P0-08 APF | 2 ca NAV long/short trong 6 ngày, kiểm `metrics`, `full_report()`, `show_metrics()`, cộng 2 ca witness dùng chung với P0-06. | Kiểm báo cáo legacy theo ngày có NAV đầy đủ. Không suy rộng sang APF có mark thiếu, dòng tiền ngoài, hoặc khoảng intraday. Cần đối chiếu các trạng thái valuation riêng. |
| P0-09 OMA | 8 ca `portfolio(backend="nautilus", sizing="target_units")` kiểm long và short. Từ chối đúng clock, lệnh bị từ chối không gây phí hoặc thay đổi NAV. | Chỉ kiểm admission tại close. Cần kiểm độc lập thanh lý sau entry, funding, ACK, bảo vệ và quyền giảm khi partial. Không dùng kết quả để xác nhận cưỡng chế margin trên các route khác. |

## Các phép tính phân biệt được lỗi

- **Options**. Một call có ask 0,021 BTC, mark 0,0205 BTC và tỷ giá 100.000 USD/BTC.
  Phí 0,21 USD và spread 50 USD làm IM 2.050 USD cần vốn ban đầu 2.100,21 USD.
  Thêm một put ask 0,032 BTC và mark 0,031 BTC đưa tổng IM lên 5.150 USD.
  Với `atomic_all_or_none`, vốn 5.300,52 USD đủ cho từng chân riêng nhưng thiếu 0,01 USD
  cho cả gói. Không được khớp một chân hoặc thu phí. Vốn 5.300,53 USD khớp cả hai và
  NAV còn 5.150 USD. Đảo thứ tự hai chân cho cùng kết quả. Đây là tính nguyên tử
  của mô phỏng package tại snapshot. Không suy ra khả năng thực thi nguyên tử trên sàn.
- **Nautilus**. Một đơn vị giá 100 trả 0,04 mỗi chiều. Tại 1×, vốn 100,03 bị từ chối,
  100,04 được nhận. Tại 25× với maintenance 5%, vốn 5,04 sau phí chạm MM nên bị
  từ chối, 5,05 được nhận. Phân biệt IM cho phép bằng và MM đòi dư địa dương lúc mở.
- **Báo cáo**. Mười đơn vị mở giá 100, đóng giá 105, phí 1 và 1,05. Giá qua 110 và 90,
  NAV cuối lần lượt 10.047,95 và 9.947,95. Oracle Decimal 50 chữ số dựng return từ
  NAV từng ngày. Sharpe dùng độ lệch chuẩn mẫu. Sortino dùng RMS các return âm.
  Omega dùng tổng lãi chia tổng lỗ tuyệt đối. CAGR dùng thời gian thực với năm 365,25 ngày.
  Calmar dùng CAGR chia drawdown sâu nhất. Đổi calendar 365 thành 252 chỉ đổi
  annualization của Sharpe và Sortino trong năm chỉ số này. Fixture chỉ dùng giá
  một điểm trên mỗi nến, không chứng minh chronology của râu nến.
- **Episode**. Từ dữ kiện đã ghi, lãi 20 ở lần đóng đầu và lỗ 80 ở lần đóng cuối,
  phí 0,4 + 0,088 + 0,288, nên chỉ có một episode lỗ 60,776 và win rate bằng 0.
  Khi không có witness, không suy win rate giao dịch từ số ngày lãi hay số fill.

## Tái kiểm

Dùng `primus-build --lane quick -- python -m pytest -q tests/q12116/test_p0_report_and_option_oracles.py`
với môi trường đủ Nautilus, core và native tương thích. Giữ origin, log, JUnit và số skip.
Khi so direct và rebuilt, kiểm module thực nạp ở cả hai phiên, gồm cả source của fixture.
Nếu có chênh lệch, mở lại đúng hàng P0, bảo toàn log, dùng ứng viên trước theo
[quy tắc rollback](README.md). Bộ đối chứng này chỉ thêm test và tài liệu.

## P0-09 · Hệ số hợp đồng của Nautilus

`QuantBTEndpoint.nautilus_validation()` và `QuantBTEndpoint.orders(backend="nautilus")`
qua `BacktestEngineV2._run_nautilus` chỉ hỗ trợ `contract_size=1`. Giá trị khác 1 ở
mã dùng trong phiên gây `ValueError` trước mô phỏng, kể cả khi đặt qua
`InstrumentSpec`. Muốn mô phỏng hợp đồng có hệ số khác 1, chọn route native đã
kiểm cho đúng sản phẩm. Guard ab690b0 chỉ bao phủ hai tuyến trên. Phần mở rộng 90b58ad được ghi bên dưới.

[Ca đối chứng](../../../tests/q12116/test_p0_nautilus_multiplier.py) mở 50 đơn vị
giá 100, giảm về 60, phí 2. Vốn 1.000 thành −1.002 ở hệ số 1 vì hai route này
không cưỡng chế thanh lý. Đây chỉ là đối chứng ledger. Khi tích hợp R025, giữ
lỗi trước khớp cho hệ số sai. Observer chỉ diễn giải các phiên đã qua kiểm tra
và phải loại các mã ngoài phiên khỏi cảnh báo hệ số. Chạy lại cả hai route với
hệ số mặc định, 1, 0,1 và 10 trước khi kế thừa.

### P0-05 · Bán quyền chọn và sát ngưỡng IM

Dùng [ma trận bán một lần và bán tiếp](../../../tests/q12116/test_p0_option_short.py) cho standard_venue_approx. Với call inverse của fixture, IM mỗi lot lấy giá trị lớn hơn giữa 15% index 99.900 USD và 0,0205 BTC quy đổi. Chi phí mỗi lot là 0,000502 BTC gồm spread và phí. Đủ đúng IM sau chi phí thì nhận, thiếu một cent thì từ chối. Khi min_credit không đạt, bid vẫn dành cho gói sau. Tỷ giá là đầu vào cố định theo từng phiên.

Trên c15cdef ở FX 123456, cộng cash trước khi trừ mark làm từ chối sai 1 và 10 lot. 4114dfe quy đổi và cộng bằng Decimal trước khi trả equity. Claude phát hiện 6 ca bán tiếp vẫn bị từ chối sai. b41dfdb tính premium và phí cùng ví trong một lần ghi, giữ riêng ví khác, chỉ làm tròn tích mark hoặc floor ở cuối. Không nới ngưỡng IM. Ledger vẫn lưu số binary64 giữa các lần ghi. Kết quả chỉ áp dụng cho mô hình đã kiểm, chưa xác nhận portfolio margin nội bộ của sàn.

### P0-09 · Kiểm hệ số trước khi khớp package

Trên b41dfdb, 15/27 ca của Claude cho thấy hệ số khác 1 bị bỏ qua. Với giá 100 giảm còn 60, long 50 hợp đồng hệ số 10 lỗ 20.000 trước phí. Đường tính theo đơn vị chỉ báo lỗ 2.000. Từ 90b58ad, [các tuyến package](../../../tests/q12116/test_p0_nautilus_package_multipliers.py) và [signal/orders](../../../tests/q12116/test_p0_nautilus_multiplier.py) kiểm cả contract_size và InstrumentSpec của mã sử dụng. Cấu hình hệ số khác 1 bị từ chối. Người dùng cần mô phỏng hệ số khác 1 phải chọn tuyến hỗ trợ đúng hợp đồng.

Điều kiện này áp dụng cho orders trên Candle, DCA, bracket thông thường và Candle, portfolio, basket và basis đã kiểm. Phép thử không xác nhận tự thanh lý. Giữ riêng quyết định admission và kiểm maintenance. AG phải cập nhật kỳ vọng của R025 khi ghép, giữ ca hệ số 1 và ngưỡng vốn. Không dùng lệnh được nhận trong Nautilus làm bằng chứng còn đủ ký quỹ.

### P0-08 · Giá hết hạn tại mốc nạp vốn

Trên `alpha_portfolio().backtest()`, lấy `account_evidence` và chuẩn hóa bằng APF. Một alpha giao dịch 10 lot tại 100 trên vốn 1.000. Mark 110 có tuổi 12 ns tại mốc nạp. Với hạn 12 hoặc 13 ns, NAV trước nạp là 1.100, sau nạp 500 là 1.600. Giá cuối 126 cho NAV 1.760 và lợi nhuận đầu tư bằng `1.10 × 1760/1600 − 1`. Hạn 11 ns làm mất định giá. APF từ chối bằng chứng có nạp tại mốc đó. Khi không nạp, NAV cuối 1.260 vẫn đọc được nhưng lợi nhuận liên kết và drawdown thiếu dữ liệu. Xem [sáu ca biên](../../../tests/q12116/test_p0_apf_mark_age.py).

Hai bản cài runtime `90b58ad` đạt cùng 660 seed độc lập trong các khoảng 0–359, 1000–1149 và 2000–2149. Oracle phân số cho 311 chuỗi đầy đủ, 134 chuỗi thiếu giá, 215 từ chối đúng vì không định giá được khi chuyển vốn. Mỗi vai trò có 36.948 dòng kiểm, gồm 6.476 dòng chặn lợi nhuận và 640 dòng chưa nhận đủ dữ kiện. Giới hạn ở lưới ngày, một đồng tiền, không funding, độ trễ 3 ns. Với kết quả native, dùng summary hoặc đường APF có bằng chứng. Helper metrics.full_report yêu cầu BacktestResult.

### P0-06 · C5 chặn nghiệm thu sổ tiền native

Đã tái hiện trên cả hai bản cài 90b58ad với ELF 1c6702bedf19. Khi đơn vị tiền là 1 và half_even, mua 1 tại 94 hoặc 92, mua thêm 5 tại 93 rồi bán 3 tại 97. Giá vốn là 559/6 hoặc 557/6. Lãi 23/2 và 25/2 cùng phải ghi 12. Thực tế ghi 11 và 13. Nếu bán tiếp 5 tại 97, lãi lũy kế 22 và 26 thay vì 24. Nếu mua thêm 48 tại 100, phí 2 mỗi fill, mark 100, IM 20% cho 51 lot là 1.020. Với vốn 996 và giá đầu 94, NAV dự tính 1.020,5 phải nhận nhưng bị từ chối. Với vốn 994 và giá đầu 92, NAV dự tính 1.019,5 phải từ chối nhưng lại nhận.

Không dựa vào kết quả sizing hoặc tối ưu ở biên này. Cần kiểm ngay tại posting, trước khi so IM. Phải phân biệt chính xác điểm giữa với hai giá lân cận và bảo toàn giá vốn qua partial, đảo chiều và restore. Lỗi ở tài khoản dùng chung của route đã kiểm. Phạm vi các sản phẩm khác đang xác minh.

#### C5b · Đối chứng độc lập bằng fill_replay

Lỗi cũng xảy ra khi không chạy WFO. Trên route `fill_replay(accounting_backend="native_currency_v1", report_level="audit")`, sai 34/48 ca ở cả hai vai trò. Oracle giữ tổng giá vốn bằng phân số, lấy phần ứng với lot đóng và làm tròn half_even một lần cho mỗi posting. Đối chiếu toàn bộ chuỗi after_realized_native_count, kể cả sau khi về flat.

| Giá thoát lần đầu | Số ca lệch trong 16 ca |
|---|---:|
| 96.999999999999999 | 8 |
| 97 | 12 |
| 97.000000000000001 | 14 |

Ma trận kết hợp hai hướng, giá vào 92 hoặc 94, hai bộ (lot, multiplier, cash quantum) là (1, 1, 1) và (0.001, 10, 0.01), sau partial thì tăng lại vị thế hoặc đảo chiều. Trong 34 ca lệch, 20 ca thuộc nhánh đảo chiều, 14 ca thuộc nhánh tăng lại. Cả ba mức thoát khác nhau trên tape thập phân có cùng biểu diễn binary64. Không được lấy giá đã chiếu sang binary64 làm đầu vào duy nhất của phép quyết định làm tròn.

#### C5c và C5d · Quyết định ở biên tiền hạch toán

C5c tái hiện hai quyết định IM sai qua chiến lược `event_driven` và bốn sai lệch đảo chiều qua AccountSession. Ngắt riêng tại t22 trước đóng một phần và t32 trước đảo chiều. Cold restore và chạy liền cho cùng chuỗi posting, cả hai cùng lệch oracle. Đây là lỗi tính tiền trước khi xét khôi phục.

C5d kiểm hai quyết định độc lập trên số dư chưa kết chuyển, khi dữ liệu mark đã đủ điều kiện ở thời điểm hành động.

- Với OKX, vị thế long 25 lot giá vốn 90,4 hoặc short 25 lot giá vốn 89,6 và mark 90 đều lỗ 10. Sau trừ 3 tiền sẵn có và hạn mức miễn 2, số cần bù là 5. Quote đổi 6 phải bị chặn. Cả hai hướng đều đã chuyển 6 trên ELF 1c6702bedf19.
- Với Binance ADL, đối tác 22 short 5 lot tại 120,3 và mark 100 có lãi 101,5. Làm tròn half_even cho 102, cộng 200 cash cho equity 302. Engine nhận cặp 101/301 và từ chối 102/302. Ở giá 120,9 sai theo chiều ngược lại. Phải kiểm cả chấp nhận đúng và từ chối sai trước khi chia lot.

Các ca trên dùng quy tắc hạch toán của profile mô phỏng. Không suy rộng thành thứ tự ADL thực của sàn. Khi bắt đầu bằng giá vốn hoặc mark chỉ có binary64, cần công bố cách diễn giải giá đầu vào. Không thể khôi phục chữ số thập phân đã mất ở thượng nguồn.

### F8 · Tên mã trong cấu hình Nautilus

Khi giao dịch `ETHUSDT-PERP.BINANCE`, cấu hình `{"ETHUSDT": 10}` cũng áp dụng cho mã đó. Adapter chỉ hỗ trợ hệ số 1 nên từ chối trước khớp, kể cả khi tên đầy đủ được khai báo thêm với hệ số 1. Kiểm cả chiều ngược lại, tên dạng `ETH/USDT`, cấu hình qua InstrumentSpec và trường hợp mã thật lấy từ NautilusBackendConfig. Một mã không liên quan trong bảng cấu hình không làm thay đổi hệ số của mã đang chạy.

### C5 · Đối chứng số học tách riêng

Kiểm đoạn Rust từ `MAX_COUNT` đến hết `CostBasisV1::after_fill` của bản dự thảo với SHA256 tệp `7e6e1468a4abad1a53ae11416ecc6a0265134d4c44641049c95b9e2913ed0181`. Python Fraction giữ tổng giá trị còn lại theo lot, dùng nghịch đảo giá cho hợp đồng inverse. Mỗi lần giảm trừ giá vốn theo tỷ lệ, khi đảo chiều mở phần dư theo giá mới. So với Rust sau từng giao dịch, kể cả khi số tiền bằng 0.

- Seed 873523, 96 chuỗi mỗi loại linear và inverse, mỗi chuỗi 80 giao dịch. Tính cả 528 ca chia với số dư sát nửa đơn vị và số đếm ở biên 2^53 − 1.
- Cả 15.888 dòng khớp từng byte trên năm chế độ Exact, TowardZero, Floor, Ceiling, HalfEven, kể cả kết quả từ chối. Probe dùng kiểu bao cho đầu vào và lỗi. Chín cảnh báo về phạm vi hiển thị đều thuộc các kiểu bao này.
- Phép thử chỉ kiểm trị số với lượng và thang giá đã cấp. Chưa kiểm lỗi chuyển đổi qua FFI, hạch toán tài khoản hoặc khôi phục sau correction. Kết quả này không đóng A9.

### C5 · Khôi phục tài khoản danh mục trên join5

Với `AccountSession`, giữ checkpoint cùng manifest của phiên, bản cài core, đúng tệp native và dữ liệu đầu vào tương ứng. Hai bản native có cùng mô tả ABI vẫn có thể tính lãi khác nhau. Nếu cần quay lui, khôi phục bộ cũ cùng checkpoint cũ. Muốn đánh giá lịch sử bằng quy tắc làm tròn mới, phát lại từ đầu với bản mới. Không thay nhãn của checkpoint để tiếp tục một phiên qua hai cách tính.

Trên hai bản core, 24 checkpoint của ELF 50676411 khôi phục đúng ở t2/12/22/32. Mua 1 ở 92, 93 hoặc 94 rồi mua 5 ở 93. Sau hai lần bán 3 và 5 ở 97, lãi từng lần làm tròn half-even là 12 và 12. Tổng phí 8, cash 1.016, NAV 1.010, vị thế −2, IM 40 và MM 10. Trên ELF 1c6702be, hai lần ghi sổ là 13/13, 12/12 hoặc 11/11. Khôi phục 24 checkpoint bằng bản cũ tái tạo cả sai lệch cũ. Thêm 12 checkpoint lưu trước đó đọc được với bộ rollback ban đầu.

Bốn lượt đọc chéo trong kế hoạch ban đầu dừng ở CHECKPOINT_BINDING. Giữ nguyên lỗi. [RunManifest](../../../src/quantbt/alpha_portfolio/_binding.py) định danh cả ELF. Kiểm âm sau đó xác nhận 48 lần từ chối qua hai chiều và 24 lần từ chối khi đọc 12 checkpoint lưu bằng hai bộ core với ELF mới. Đây là giới hạn tương thích. [Hai ca đổi nhãn](../../../tests/q12116/test_p0_portfolio_checkpoint_owner.py) kiểm cả trạng thái bên trong trước và sau khi đã gửi lệnh. Cùng ca hồi quy P09, đạt 3/3 trên mỗi bản cài.
