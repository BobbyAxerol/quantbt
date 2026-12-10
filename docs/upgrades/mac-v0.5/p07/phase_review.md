# MAC V0.5 · P07 · Portfolio close-target

**Goal.** Kiểm cùng một ledger close-target qua route mặc định
`native_portfolio`, route `legacy_portfolio` và runner prepared với
cùng dữ liệu, account, clock và sizing. Portfolio / Numba sở hữu
P07-01–05. Phạm vi gồm sáu mode native theo ma trận, cùng các mode
và sizing legacy được khai báo. [Guide P07](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#13-p07--portfolio-close-target-correctness-existing-default-and-legacy-routes)

| WP | Oracle và biên nhận |
| --- | --- |
| P07-01 · PF01 | Đối chiếu một mã với P02 và giữ qua các route portfolio. Allocation 100, giá 100, multiplier 10 giữ 0,1 hợp đồng, NAV 2.001. Cấu hình multiplier tường minh vẫn ưu tiên. |
| P07-02 · PF02/PF07/PF08 | Kiểm mode, dạng target, lot và neutral hai phía. Tín hiệu signed-net cùng tỷ lệ giữ kết quả +2/−1 sau khi đổi thang. Mẫu số sát triệt tiêu dùng ngưỡng tương đối 1e-12. |
| P07-03 · PF05/PF06/PF09 | Đối chiếu số lượng, NAV, IM/MM, funding, phí và PnL từng mã theo Fraction. Legacy lấy IM/MM từ exposure report và PnL từ sổ từng mã. Bản ghi lịch sử giữ nguyên 39 gap ánh xạ báo cáo và bốn lượt khác hợp đồng. |
| P07-04 · PF08 | Timestamp target trùng được từ chối. Bỏ một cập nhật giữ target theo as-of, còn ô NaN đưa target về flat. Giá carry chỉ dùng valuation và để xác định delta lý thuyết. Mã không đổi vị thế ở nến thiếu giá cho phép mã kia đóng và giữ NAV 1.000. Yêu cầu trade thực sự ở mã thiếu giá vẫn chặn rebalance chung. |
| P07-05 · PF03/PF04 | High vô hạn dùng Close để stress và giữ NAV 200. High 400 hợp lệ gây stress chấm dứt. Ở ngưỡng equity bằng MM, lượt tăng rủi ro bị từ chối trước posting. Với MMR 0 và NAV −120, lệnh giảm hợp lệ đóng hết 8 lot, giữ nguyên deficit. Khoản stress close-target và actual closeout của event có route riêng. |

Corpus cố định có **195 fixture, 274 lượt route, 66 ô mode/sizing, 40
lượt multiplier và 800 phép kiểm Fraction/thuộc tính engine** trên mỗi
wheel. Điểm xuất phát gồm giá public trong archive và fixture ghép từ
BTCUSDT 1m. [Oracle gốc và digest](../../../../.maturin/mac-v05/gate-s/p07/qualification-control-archive.json)
· [Ca hồi quy](../../../../tests/test_mac_p07_portfolio_market_authority.py)
· [Hợp đồng đối với người dùng](../../../endpoint.md#multi-symbol-portfolio)

**Debt và ràng buộc.** Tách biệt target thô, số lượng được chấp nhận và
ledger. Close-target có stress theo range và kết quả kinh tế tại close.
Conditional V4/V5 và helper Rust có điều kiện riêng ở P08. Phần giá
archival giữ đúng phạm vi chứng cứ của từng nguồn. Parity venue, queue,
multi-alpha và các tổ hợp ngoài scope tiếp tục theo guide của owner.

**Exit local.** Hai vai trò đạt **587/587 ca pytest** cùng toàn bộ
corpus và kiểm source guard. Ca portfolio một mã với 20 bps trượt giá và
phí một chiều 0,001 giữ 0,1 hợp đồng, tổng phí 0,22495 và NAV cuối
2.024,32505 ở cả standalone, default portfolio và legacy. Sổ nguồn
ghim test SHA `a69dd45bda2310f3fbb532765c108b784608358e`,
tree `6f60c3f9d257886d56558936436b4aa47c470aa8`.
Cleanup thu thêm **240.939.008 byte** và **13.768 inode** trống, giữ
hash **131** tệp. Giữ log ứng viên đầu thiếu helper legacy và log source
guard trước khi cập nhật inventory từ 1.491 lên 1.492 file.
[Receipt P07](receipt.json)
· [Cleanup](../../../../.maturin/mac-v05/gate-s/p07/cleanup.json)

**Chốt lại ở Gate P.** Sau P07, rà độc lập bổ sung oracle gross/net ở
thang 6e307 và spec cổ phiếu rỗng/thưa. Hai ca này đạt trên cùng ứng
viên Gate P, cùng lượt chạy lại corpus. BTC-USD và ETH-USD dùng 28 giá
Close public trong 14 ngày. BTCUSDT 1m dùng tape đã ghim cho fixture
close-target và ca chronology có đối chứng đổi hậu tố.
[Ứng viên và biên nhận hiện hành](../gate-p/receipt.json)
