# MAC V0.5 · P10 · Điều khiển vốn theo biên nhận

**Goal.** P10-01–06 và SDK26–36 dùng một financial owner linear gross,
thanh toán bằng đồng quote. Controller giữ funded claim, mandate, lock và
hold theo từng order. Native owner duy trì cash, position và accounting.
[Guide P10](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#16-p10--capital-control-layer-and-receipt-coupling)
· [SDK](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/V05_SDK_ADDENDUM_VI.md).

| WP | Owner và bằng chứng |
| --- | --- |
| P10-01 | MAC. `StaticAllocation` làm tròn xuống theo lượng tử. 1.000.000 cấp 400.000/300.000/200.000, treasury 100.000. Ca 1,01 cấp 0,40/0,30, treasury 0,31. |
| P10-02 | Q121 native account. Snapshot chỉ đọc tại đúng decision/event từ cùng account, gồm wallet, vị thế, orders, IM/MM và completion headroom. Tính hold theo absolute working/filled từ receipt native. |
| P10-03 | MAC. AON recall 50 giữ nguyên claim khi còn 20. Partial cấp đúng 20. Hủy có hiệu lực t12, receipt đến t15. t13 còn hold và recall trả `WAIT`. Lock giữ quyền giảm rủi ro, native nhận lệnh đóng. |
| P10-04 | MAC và Q121. Thứ tự owner cố định, CAS version và digest payload chống thực thi lặp. Quá mandate từ chối trước native. Lỗi tại ingress giữ nguyên vốn và frontier để thử lại. |
| P10-05 | MAC và Q121. Cold restore tại t13 giữ original fill, working hold, pending cancel và funding. Ca continuous và restore đối chiếu từng audit row. Lệnh hủy và bill không ghi lặp. |
| P10-06 | Q121 cash authority. Source withdrawal 100 tại t4, fee 1 và receipt t7 cho cash 899, treasury −50, chênh lệch −1 so với funded claims. Deposit 60 và fee 1 tại t16, receipt t19 cho cash 958, treasury 10, residual −2. Principal có hai flow rows riêng. Roster metrics kiểm TWR và phí cấp/rút theo NAV trước/sau flow. |

**Đối chiếu native.** Một lệnh 4 lot khớp 3 @100, giữ đúng 1 lot và
hold 22. IM thực 60. Tại t13, cash thực 995, client nhận available 996
và reserved 2. Sau khi client nhận hủy t15 và funding −3 t16, phiên đóng
3 @110. Hai phí 2. NAV cuối 1.023, treasury 938, claim 62 và residual +23.
Chuyển claim nội bộ không tạo bút toán hoặc dòng vốn ngoài.
[Actual owner fixture](../../../../tests/test_mac_p10_capital_session.py)
· [Controller oracles](../../../../tests/test_mac_p10_capital.py).

**Lượt đầu và sửa chữa.** Giữ log hai ca thất bại. Fixture đã nhầm available
với available cộng reserved ở t13. Bộ nối cash receipt dùng ID nguồn do
caller khai trong khi native agenda dùng operation ID. Lượt chẩn đoán tiếp
chuyển phép so restore sang từng audit row. Page envelope mang metadata của
instance. [Lượt installed đầu](../../../../.maturin/mac-v05/gate-s/p10/first-installed-attempt/final-direct-seam.xml)
· [Ca đã sửa](../../../../.maturin/mac-v05/gate-s/p10/debug-capital-source-003.log).

**Debt theo owner.** MAC áp dụng mức margin toàn tài khoản làm mức chặn
recall thận trọng cho alpha còn vị thế khi có nhiều owner hoạt động. Q121
cần chứng cứ phân bổ margin native theo owner nếu công bố margin riêng.
Budget per-lot ở seam P10 là đơn vị giữ quyền cấp vốn. P11 chịu trách nhiệm
ghim cận cho lệnh public, giới hạn sửa lệnh đã giữ vốn, cách ly receipt,
khởi tạo policy và báo cáo owner. P12 giữ các topology ngoài phạm vi. APF
trên joint run thuộc P13. Bản native cũ vẫn chạy các route standalone cũ.
MAC capital session cần phương thức native được ghim ở receipt này.

**Exit `LOCAL_PASS_SCOPED`.** Cả hai vai trò installed đạt **216/216 ca**,
gồm 49 seam, 124 native receipt/metrics và 43 source guard mỗi vai trò.
Source `4b5730d7db946043a803a15c46468124ad788037`, tree
`9e2b1494c19e11e3608f67e568617f2c0b5860c7`. Core wheel cùng SHA
`7039b9fe2d230d51ee752913d0cbb033016bc191e19bce4b40e0e94ce040c61a`.
Native ELF `fbfb37fe3196bd62d648b21b0ee41d5523d5f27020b39f338b12434f51b161fa`.
Cleanup thu **460.124.160 byte**, **12.804 inode** và xác minh lại
**108 tệp** giữ lại. Rollback local dùng đúng hai wheel P09, quét lại ABI
và test trước khi dùng. [Biên nhận](receipt.json)
· [Cleanup](../../../../.maturin/mac-v05/gate-s/p10/cleanup.json).
