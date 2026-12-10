# MAC V0.5 · P06 · Sản phẩm và chiến lược standalone

**P06-01–05 đạt local.** Hai vai trò cài đạt **438/438 ca mỗi vai trò**
trên core/ELF P05 với test SHA `a91c4e4`. Mỗi vai trò cũng chạy 4 đối
chiếu QuantLib và 2 ca triangle R4 archival. Q121 product/package và
OMA giữ contract riêng theo sản phẩm.
[Guide P06](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#12-p06--standalone-specialized-routes-gate-s) ·
[Receipt P06](receipt.json)

| WP | Kết quả |
| --- | --- |
| P06-01 | Python V4 DCA opt-in hủy safety khi exit flat. OHLC khớp base và TP, NAV 1.003. OLHC khớp base, safety và TP, NAV 1.007. Đổi Close sau entry và chạy lại cùng endpoint giữ đường giá, trạng thái flat, fees và reset. Legacy static giữ cảnh báo về safety còn chờ. |
| P06-02 | Inverse/delivery và cash-settled options ghi đúng tiền native, exercise/expiry, premium và FX clock ở `R:19.01`. Oracle tích phân payoff và QuantLib khớp Black-76 call/put, linear/inverse, giá và Greeks theo input khai báo. Physical/American unsupported giữ guard theo profile. |
| P06-03 | Legs dùng giá quan sát, đúng multiplier, carry/funding, net proceeds và effects theo receipt. Đối chiếu Nautilus ở phần route có hợp đồng tương thích. |
| P06-04 | R4 triangle gần cash sweep dùng đúng 99 B net và kết 1.000,98 USDT. Bỏ thanh khoản chân cuối giữ 900 USDT và 99 B cùng trạng thái incomplete. Atomic FOK có ca rollback reserve/cash/depth và restore riêng. |
| P06-05 | Kiểm API, installed origins, refusal và từng native product profile. `R:19.02` giữ điều kiện riêng cho generalized recorded external authority. |

QuantLib 1.44 được ghim theo wheel công khai và cài riêng vào hai consumer
P06. Phép đối chiếu dùng Black-76 European đã khai, cùng đầu vào giá,
volatility, thời hạn và discount. Dữ liệu venue và IV surface nội bộ theo
authority của từng claim.
[QuantLib file đã ghim](https://pypi.org/project/QuantLib/1.44/#quantlib-1.44-cp39-abi3-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl) ·
[Oracle tích phân](../../../../tests/test_mac_p06_black76_integral.py) ·
[Ca DCA](../../../../tests/test_mac_p06_dca_cycle.py)

Cleanup thu hồi **231.092.224 byte** và đối chiếu lại 72 file. Giữ wheel
QuantLib, R4 gốc, receipts, và log lượt đầu thiếu fixture options. Sau
khi nạp đúng fixture của repo, toàn bộ options roster đạt. Bước tiếp là
đối chiếu lại bằng chứng P00–P04 trên đúng ứng viên Gate S.
[Cleanup](../../../../.maturin/mac-v05/gate-s/p06/cleanup.json)
