# MAC V0.5 · P11 · Gate MAC

**Goal.** P11-01–06 và SDK37–44 đưa hai alpha qua
`QuantBTEndpoint.alpha_portfolio()`. Scope là một account linear gross,
một đồng quote và instrument rời nhau. MAC giữ grant, mandate, receipt
và clock của alpha. Q121 native giữ admission, fill, funding, NAV và audit.
[Guide](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#17-p11--multi-alpha-capital-mvp-gate-mac)
· [SDK](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/V05_SDK_ADDENDUM_VI.md).

| Phạm vi | Bằng chứng |
| --- | --- |
| SDK37–38 | Simple và Advanced cùng digest và trace. Lịch 1h/4h, static grant 400/300, treasury 300. Quote tương lai chỉ đổi NAV 1.030 thành 1.031 sau cutoff. Vốn thiếu bị từ chối trước native. |
| SDK39–40 | Root, alpha và account gắn cùng native output. A khớp 4/5, giữ hold 22 khi hủy đã hiệu lực. Receipt t15 cho partial chuyển 30/31 sang B. A đang lock vẫn reduce-only. Ledger ghi phí A 4/B 2, funding A −4, NAV 990 và residual 0. TWR của A dùng đúng biên `104/110 × 72/74 − 1`. |
| SDK41–42 | Foreign account/alpha, trùng owner qua alias và clock sai bị từ chối. Thiếu mốc native tại biên chuyển vốn trả `FLOW_BOUNDARY_UNAVAILABLE`. MVP dùng audit retention. Score/compact được xét ở P13. |
| SDK43 | JSON export giữ ID trên `2^53` theo chuỗi thập phân. Native report kiểm high command/task/revision và nullable masks. Biên nhận OKX Demo V0.4.3 đã ẩn danh giữ vai trò lịch sử FillReplay. |
| SDK44 | Ví dụ public cấp claim 360/240 và từ chối yêu cầu vượt mức. Hai role ghi cash 996, treasury 400 và NAV 1.026. |

**Cách ly và restore.** Alpha nhận mảng bất biến gồm position, quote,
order receipt và funding đã giao của chính nó. Callback thức ở lịch riêng
hoặc khi receipt riêng đến. Đối chứng cancel và reduce-only chéo owner
đều dừng. Checkpoint sau t13 lưu strategy, policy, claim và receipt
cursor. Cold restore đối chiếu cùng ledger rows, ID và return. Page
metadata ghi account owner của từng phiên.
[Ca joint](../../../../tests/test_mac_p11_joint.py).

**Pilot 4.** Bốn phút cùng lịch từ BTC/ETH SWAP OKX đã lưu ở P00.
Close gốc đi qua quote mô hình với arrival xác định. BTC khớp 2/3 rồi
hủy phần dư. ETH short và cover. Oracle Decimal cho tổng PnL trước phí
0,10980, phí 0,028 và NAV 1.000,08180. Hai vai trò cùng input digest
và trace. [Pilot](../../../../.maturin/mac-v05/gate-s/p11/retained-okx-pilot.py)
· [Ví dụ SDK44](../../../../examples/mac_shared_capital.py).

**Debt theo owner.** MAC dùng cận giữ vốn theo price band và phí cố định.
Đổi định nghĩa hoặc phí giữa phiên cần hợp đồng riêng. Risk theo book dùng
mức chặn thận trọng từ P10. P12 ghi topology ngoài scope. P13 nối native
evidence vào WFO/APF/RI. Parity venue/paper/live giữ điều kiện trong P00.

**Exit `LOCAL_PASS_SCOPED`.** 229 ca pytest mỗi vai trò, cộng Pilot 4 và
ví dụ SDK44. Source `7d71069c998b43c48ee8fba4fdce0ea86f1f64c9`, tree
`a61c6038a58db4a56323b37e781b92f64096d3b9`, native ELF P10
`fbfb37fe3196bd62d648b21b0ee41d5523d5f27020b39f338b12434f51b161fa`.
Lượt đầu giữ log lỗi so account owner instance và ca overlap đặt sai lớp.
Cleanup thu **143.024.128 byte** và **7.978 inode**, giữ hash 91 tệp.
Rollback cài cặp wheel P10. [Biên nhận](receipt.json) ·
[Cleanup](../../../../.maturin/mac-v05/gate-s/p11/cleanup.json).
