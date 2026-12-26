# P0 · Quyền giảm vị thế trong tài khoản chung

Owner MAC và Q121. Dùng [SharedNettingV1.from_orders](../../../src/quantbt/alpha_portfolio/shared_netting.py) cho replay đã lên lịch trên một sổ native, có đầy đủ audit. Chính sách này cấp quyền theo lot cho từng alpha, tài khoản, instrument và phía vị thế. Tiền mặt, phí, reserve tiền, giá khớp và quyết định thanh lý vẫn do engine native ghi nhận.

| Chính sách | Nguồn quyền giảm | Quyền dư sau khi hủy |
|---|---|---|
| `opening_only` (mặc định) | Theo [hợp đồng hiện hành](../../alpha_portfolio.md), chia số dư đầu phiên khi có nhiều chủ | Giữ nguyên |
| `received_fills_v1` | Thêm fill mở lệnh thường đã nhận trước lệnh mới | Giữ nguyên |
| `received_release_v1` (opt-in) | Cùng quy tắc nhận fill | Trả lại phần chưa dùng sau xác nhận hủy hoặc hết hạn |
| `received_release_v2` (opt-in) | Như v1 | Thêm phần dư sau khi revision đã khớp hết |

## Cách dùng

```python
from quantbt.alpha_portfolio import SharedNettingV1

plan = SharedNettingV1.from_orders(
    financial_request=request,
    command_owners=((10, "a"), (20, "a"), (30, "a")),
    opening_splits=((0, 0, "a", 5), (0, 0, "b", 3)),
    reduction_policy="received_release_v1",
)
out = plan.simulate()
positions = out.received_lots(23)
```

Xem [fixture tạo request và các đối chứng](../../../tests/q12116/test_p0_received_release.py). Alpha a giữ 5 lot, alpha b giữ 3. Lệnh giảm 10 đặt 5 lot, khớp 2. Lệnh 20 hủy phần dư ở t9, client nhận lúc t12. Lệnh 30 tại t12 chưa có quyền dùng số dư đó. Tại t13 có thể dùng 3 lot. Sau khi nhận fill cuối ở t23, a còn 0 và b vẫn còn 3. Áp dụng đối xứng cho vị thế short.

Mỗi lệnh giữ mức tổng cao nhất đã yêu cầu qua các revision. Với `received_release_v1`, hoàn một lần khi nhận xác nhận hủy (riêng hoặc gộp với fill) hoặc `Expired` với lượng working bằng 0 và có số khớp lũy kế. Không lấy yêu cầu cancel, lệnh bị từ chối hoặc amend giảm lượng làm bằng chứng trả quyền. Đối chiếu khớp lũy kế với các fill gốc trước khi xuất kết quả. Không tái dùng quyền của cây bracket hoặc của chủ khác.

## Thanh lý và giới hạn

Khi `pooled_maintenance=(50,)`, quyền của mỗi chủ có lệnh giảm vẫn phải chừa tổng cap các mandate trên đúng book. Ví dụ stress chung có a giữ 6, b giữ 4, mandate bán 4. Các phần thực phân bổ là −2 và −2. Sau khi nhận xác nhận hủy lệnh giảm chưa khớp, a có thể dùng lại 2 lot. Lệnh 3 lot bị từ chối khi đối soát. Cơ chế bảo thủ này không giải phóng cap theo suy đoán thanh lý đã xong. Quy tắc đóng bảo vệ trước thanh lý trên BAR1M giữ nguyên. Các tổ hợp không được native cho phép vẫn bị chặn.

Đây là kiểm tra khi đối soát replay. Một lịch không hợp lệ gây `OutcomeInvalid` trước khi trả phân bổ. Không dùng API này như bộ chặn lệnh trực tuyến. Kết quả ghim chính sách vào plan identity. Khi quay lại chính sách cũ, tạo plan mới và kiểm lại quyền, không gắn lại biên nhận khác identity.

Đã đối chiếu riêng trên source Python với native ELF `1c6702bedf19`. Còn xác minh trên hai bản cài của ứng viên mới. Chưa chứng nhận mọi tổ hợp hedge, tài khoản nhiều tiền tệ, mandate hoặc thanh lý ở endpoint `alpha_portfolio` khác.

## P0-04 · Thanh lý chung và đối soát

[Ca kiểm trên ledger native](../../../tests/q12116/test_p0_shared_liquidation.py) chia long 10 theo a/b = 6/4 và giữ short 6 trên tài khoản còn lại của pool. Mandate IOC tối đa 4 tại 100 có phí 1, stress tại 80. Với depth 1/2/3/4, tồn a/b lần lượt 6/3, 5/3, 5/2, 4/2. NAV thực 59, MM 60/40/20/0. Mức thiếu maintenance 1 khi chỉ bán được 1 lot là thiếu hụt sau khớp, không phải bankruptcy. Fill tại t5, client thấy từ t8. Cold restore tại t4 cho cùng kết quả.

Bộ đối soát từ chối vị thế cuối hoặc posting vị thế trùng, kiểm nguồn sự kiện và hai clock giữa operation, posting vị thế và dòng tiền của fill. Năm phép tiêm lỗi sau giải mã kiểm riêng ranh giới đó. Phạm vi không bao gồm clock của reserve ngoài fill, thanh lý lặp tự động hoặc chính sách phân chia khác. Chín ca đạt khi gọi trực tiếp bằng Python với native đã ghim.

## C7 · Hủy đang trên đường tới sàn khi lệnh GTD hết hạn

Với `received_release_v1`, hai báo cáo `Expired` và `Canceled` có thể cùng mô tả một phần dư. Giữ cả hai báo cáo trong lịch sử. Chỉ hoàn phần dư một lần, sau khi nhận xác nhận đầu tiên. Lệnh mới tại đúng mốc nhận chưa được dùng phần dư này.

Ví dụ alpha A có 5 lot, đã giảm 2. GTD hết hạn ở t9 và client nhận tin lúc t12. Yêu cầu hủy gửi t8, đến t10, nhận kết quả t13. Alpha A có thể giảm thêm 3 lot ở t13. Không thể giảm 4 lot ngay cả sau khi nhận cả hai phản hồi. Ba lot của B vẫn thuộc B.

[Ca kiểm hai chiều và biên nhận sai](../../../tests/q12116/test_p0_expiry_cancel_race.py). Ngoại lệ chỉ dành cho lệnh hủy đúng order đã gửi chậm nhất lúc hết hạn, đến từ lúc hết hạn trở đi, có ID riêng, cùng revision và cùng lượng khớp lũy kế. Lặp lại cùng phản hồi hoặc ghi lượng working dương trên báo cáo hủy là lỗi.

## C7 · GTD expiry and an outstanding cancellation

At core `4f2a01465d3df5fbfc66bbb03b67cbeb341d3a6a`, a matching cancellation
in flight at expiry can produce both terminal facts. Release the reduction
right once. Matching requires the same owner, order, revision and quantity
with evidence of the pending cancellation. A working balance on a terminal
receipt is invalid.

Direct wheel and wheel rebuilt from sdist each passed the same 1,544
distinct test IDs, including the 1,526 source regression IDs. No skips or
errors. The interrupted rebuilt run contributes no results. Its replacement
ran from the start. The 18 additional checks include the two schedule
tests. These are not extra samples to add to the installed count.

Both core wheels have SHA256
`4551e694c6e8db0a921d861d6d770249c180bce245d37b84c050b920855e4d97`.
The native ELF was `1c6702bedf19e7a0dde4f7f6518111e6f7e504c47424e73ca2d6c107dccc0f72`.
This evidence covers receipt reconciliation for that pair. Recheck affected
claims after integrating the changed native ledger.

### A reduce-only stop can be rejected before it trades

Reduce-only caps the exposure a fill can create. The gross linear profile also checks
whether the account can fund completion at an eligible adverse price. A market
sell can reach the lower instrument bound and a market buy the upper bound.
An attractive quote at the next match does not waive this check.

[Boundary test](../../../tests/q12116/test_p0_reduce_price_band.py).
With cash 20,000, 800 lots at 100 and no fees, a 25-tick adverse move exhausts
cash exactly. At 26 ticks the market close fails with
`INSUFFICIENT_NATIVE_CURRENCY` and all 800 lots remain. Changing only the
favorable bound has no effect. A limit at the executable quote one tick away
fills in this fixture and leaves 19,200. A limit can remain unfilled across a gap.

Use bounds valid for the instrument at the decision time. Avoid placeholder
ceilings and do not narrow real bounds to force acceptance. Check rejection
receipts, remaining protection and inventory after every trigger. In the shared
short fixture a buy stop for three lots at a quoted 115 succeeded with a ceiling
of 6,700 and failed at 6,800. A triggered child alone proves neither protection
nor closure. This is a simulation admission policy, not a venue guarantee.

## P0-03 · Hoàn quyền sau IOC khớp một phần

Với `received_release_v1`, native có thể gộp phần khớp và phần hủy trong
một báo cáo `Filled` có lý do `IMMEDIATE_REMAINDER_CANCELED`.
Ví dụ A có 5 lot và B có 3 lot. IOC giảm 5 của A khớp 2 tại t3.
Khi nhận báo cáo tại t6, A còn 3 lot. Lệnh gửi tại t6 chưa được dùng lại
quyền này. Từ t7, A có thể giảm 3 lot, còn 3 lot của B vẫn thuộc B.
Không ghi thêm fill hoặc hoàn tiền lần hai. Chính sách `received_fills_v1`
giữ nguyên cách cấp quyền cũ.

Kiểm tổng đã nhận bằng phần khớp cộng phần hủy, lượng working bằng 0,
ID lệnh và revision theo thứ tự báo cáo native. Hủy do khách gửi dẫn
ID yêu cầu hủy. Hết hạn và tự hủy dẫn lệnh thiết lập revision hiệu lực.
Từ chối biên nhận thiếu ID hoặc gắn sang lệnh khác cùng chủ.

[Ca IOC và FOK](../../../tests/q12116/test_p0_immediate_refund.py) ·
[Ca sai nguồn](../../../tests/q12116/test_p0_terminal_authority.py).
Phạm vi đã kiểm là quyền giảm của lệnh thường theo lịch. Chưa chứng nhận
mọi tổ hợp STP, bracket hoặc thanh lý cùng thời điểm.

## P0-03 · Kết thúc revision sau amend

Chọn `reduction_policy="received_release_v2"` khi cần trả lại phần dư
sau khi khớp hết tổng mới. Ví dụ đã giữ 5, amend xuống 4 và khớp hai
lần mỗi lần 2. Fill cuối nhận lúc t23. Tại t23 chưa dùng được lot còn
lại, t24 có thể dùng 1. Nếu đã khớp 2 rồi amend tổng xuống đúng 2,
báo cáo `Amended` với working 0 xác nhận kết thúc. Quyền dư là 3,
chỉ dùng được sau khi nhận. Yêu cầu hủy trong lúc amend còn chờ có
thể bị từ chối với `ORDER_ACTION_ALREADY_PENDING`. Không hoàn quyền
dựa trên yêu cầu đó.

V1 tiếp tục giữ mức cao nhất nếu khớp hết tổng sửa đổi mà không có hủy
hoặc hết hạn. V2 là opt-in, đổi identity và cần đối soát lại lịch.
[Quy tắc revision và clock](../../../tests/q12116/test_p0_terminal_revision.py)
và [IOC nhiều mức giá](../../../tests/q12116/test_p0_ioc_depth_refund.py)
dùng oracle độc lập của Claude và kiểm biên bổ sung của Codex.

### Hủy đến sau khi lệnh đã kết thúc

Một yêu cầu hủy đang trên đường có thể được xác nhận sau fill cuối
hoặc sau khi FOK tự hủy. Giữ cả hai báo cáo và chỉ hoàn quyền một lần
sau báo cáo kết thúc đầu tiên đủ điều kiện theo policy. Ví dụ V2 giảm 5
xuống 4, gửi hủy t19, khớp đủ 4 ở t20, xác nhận hủy t21. Client nhận
fill ở t23 và ACK ở t24. Có thể dùng 1 lot ở t24. Tại t25 vẫn chỉ có 1 lot.
Nếu trên cùng revision hai báo cáo khác lượng khớp lũy kế, thiếu yêu cầu
hủy đang chờ hoặc trùng ID yêu cầu, lịch bị từ chối.

### Kiểm khôi phục khi funding, fill và hủy cùng nhịp

So streaming với streaming giữ nguyên cả clock và ID của từng bút toán.
Với fixture hai chủ, fixing t6 tính trên 10 lot trước partial cùng tick,
phân bổ funding theo 6 và 4 lot. Chưa tái dùng quyền ngay trong tick nhận
ACK t12. Kiểm checkpoint tại t11, t12, t13 theo cả hai chiều.

Replay một lượt có 20 sự kiện, streaming có thêm 6 quyết định sau feedback.
Khi so chéo, tra ID phát sinh theo clock của chính phiên để so nguyên nhân,
thời điểm và chủ thể. Giữ ID lệnh gốc. Xem
[kiểm tra streaming](../../../tests/q12116/test_p0_shared_stream_clock.py).

### ACK31 · Hai mã khớp lệnh cùng tác động một giá vốn

Q2 tính lại tiền giữ cho lệnh đóng đang chờ theo tài khoản, instrument và
phía vị thế. Sổ khớp từng mã vẫn độc lập. Với sáu lot tăng vị thế tốn 18
và bốn lot đóng có thể khớp riêng lẻ, mỗi lot lãi 2 nhưng phí 3, phải có
22 trước khi tăng. Thiếu tiền thì giữ đường thoát. Không áp quy tắc gộp
này cho spot, instrument khác hay hai phía hedge khác nhau. Giữ ngoại lệ
credit và mandate đã khai báo. Kiểm cả AMEND và ba cách chia thanh khoản.

### ACK32 · Khôi phục sau khi nhật ký kết quả đầy

Nhật ký giữ phần đầu có thể thiếu dòng đóng hoặc đảo chiều. Khi đã mất
dòng, restore dùng số tích lũy trong checkpoint hiện hành, kể cả quy ước
bỏ tag khi toàn bộ bằng 0. Chỉ dựng lại số tích lũy của packet cũ không
tag từ nhật ký đầy đủ. Không suy ra lịch sử đã mất của packet đời cũ.
Kiểm hai chiều, hai clock, giới hạn 1, 2, 3 và 16384. Trường hợp 16384
là đối chứng đủ chỗ. Ca lỗi hạ giới hạn xuống 2, chốt lãi 10 hai lần,
lần cuối bị loại khỏi nhật ký. Khôi phục không được giữ nhầm lãi 10.
