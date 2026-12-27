# P0 · Kiểm chéo bản cài ngày 26/12/2026

**PASS_SCOPED, trước tích hợp W.** Core 1.4.0 từ `92f39d291390a002462351250f8ce604dedebd21`, tree `59fc90ca1fb6431b5752b0432a940c984684fdad`. Commit `558935b` chỉ thêm test. CPython 3.12 dùng chung native 0.4.6 đã cài từ 8fec6e1-direct. Chưa dựng lại Rust hay kiểm toàn bộ ABI trên bản ghép.

| Đối tượng | SHA-256 |
|---|---|
| Wheel trực tiếp và wheel từ sdist | `a280eacd112e50034890dfdeb8819cadb316cba738bc0d4497125f228dc5d807` |
| sdist | `c50ac46e05a6df4bb60556aff10fd5d77a6b87dfb425718dbb00f850ab696d72` |
| ELF | `1c6702bedf19e7a0dde4f7f6518111e6f7e504c47424e73ca2d6c107dccc0f72` |
| Manifest local final.hash | `39572a1e82232da7279a9d27cb260e81b0a3edf0c574c687fd22cfa3cc9897d9` |

## Điều kiện sử dụng kết quả

Mỗi vai trò đạt **695 ID** theo module và tên ca có tham số. Hai tập trùng nhau, không lỗi hay bỏ qua. Cả hai bản cài khớp cây package. Kiểm đường dẫn module sau pytest và hash ELF trước khi chạy. Cài vào hai thư mục tách biệt bằng uv offline với cùng môi trường dependency. Đây là kiểm package cục bộ. Giữ riêng lượt cài sạch phát hành.

| Kiểm tra | ID mỗi vai trò | Phạm vi |
|---|---:|---|
| P0 và hồi quy | 404 | JIT bật. Có đủ 28 ID AG đã bàn giao, gồm multiplier và journal lỗi. 36 cảnh báo mỗi lượt. |
| Gap và vốn | 240 | Stop, STOP_LIMIT, IOC/FOK, sức chứa, ưu tiên đóng tại Open |
| [Gap và quay đầu](../../../tests/q12116/test_p0_stop_gap_retrace.py) | 32 | Python/Rust, V4/V5, hai path và hai phía. Entry 100, stop 95/105, Open 90/110, flat và NAV 990 dù sau đó giá hồi |
| Shared theo oracle Claude | 4 | 120 seed 5000–5119 mỗi phía với 3–4 owner, GTD và cancel sát receipt. Vét cạn 5.852 phép chia mỗi phía với 1–3 owner, kiểm bảo toàn lot, realized và phí |
| Timeline AG v2 | 13 | Gap qua run_intrabar_reference, post-only, partial rồi cancel, duplicate, restore và NAV/MM/shortfall. Gồm ca dùng lại helper. Không suy ra mất kết nối ngoài checkpoint hoặc parity TS |
| Amend theo oracle Claude | 2 | 200 lịch mỗi phía. Tăng hoặc giảm tổng lot, partial, hủy, so quyền trước, đúng tick và sau receipt. Tách được hai mô hình sai là hoàn theo tổng cuối và hoàn ngay khi amend. Oracle kiểm kết quả nhận hoặc từ chối và lượng cuối của cả hai chủ, chưa so mọi mã lỗi |

Các nhóm bổ sung dùng JIT tắt. Ca BAR1M OHLC/OLHC ở nhóm chính kiểm cả số dư bị giữ. Với OLHC, 19.905 tiền và hai đơn vị giá 100 gồm một khả dụng và một bị giữ cho NAV 20.105. Không suy ra thứ tự thị trường thực.

Ngoài pytest, chạy 360 fixture expected4 trên mỗi backend native_event và native_vectorized ở từng vai trò. Cả 1.440 lượt khớp, không cần sắp xếp lại rejection. Kiểm số lượng, NAV, phí, funding, defer, từ chối, PnL tổng, PnL từng chân khi chưa thanh lý và chặn ledger sau thanh lý. Mỗi backend trên mỗi vai trò bắt được đột biến NAV đầu kỳ. So số lượng với sai số 1e-9 và tiền 1e-8 theo thang tối thiểu một. Các biến đổi thứ tự chân và tỷ lệ của Claude chỉ có bằng chứng source. Đối chiếu log và manifest f2ad45b cho 6.428 lượt expected3 và 2.468 lượt expected4, không cộng vào bản cài.

## Truy nguyên và tái lập

- 8518913 đạt 403 ca mỗi vai trò nhưng gói linear Close phát cảnh báo nghỉ dùng của matcher OHLC. Nâng cảnh báo thành lỗi tái hiện được. 92f39d2 tách ngữ cảnh khởi tạo riêng cho LinearPackageArbSpec. Đối chứng unordered vẫn cảnh báo. 74 ca nguồn đạt. Bản cài được dựng lại sau sửa.
- Lượt thử 32 gap đầu có 8 nến short sai envelope do fixture. Engine từ chối đúng. Giữ XML đỏ và sửa High/Low trước lần đo chính thức. AG kiểm độc lập 32/32 trên 558935b.
- AG timeline nháp dùng sai API. Chỉ nhận expected_timeline_v2.json và ag_p0_timeline_v5.xml cho tuyến đã sửa. Chỉ v1 được ghim trước lượt đầu. V2 được lập sau các lượt thử, giữ giá 90 và NAV 990. Bốn ca restore và hai ca partial cancel dùng lại fixture của Codex. Giữ kết quả đỏ trước đó. Phần TS riêng vẫn chờ.
- Tại worktree p0-preci dùng `.maturin/p0/final` làm thư mục biên nhận F. Đối chiếu `sha256sum -c final.hash` trong F và `sha256sum -c sha256` trong F/install. Từ gốc worktree chạy `python3 .maturin/p0/final/join_amend.py` khi còn đủ bàn giao tại thư mục ngang cấp ag-coordination-79-85/P0. join.py giữ kết quả 680 ID trước timeline. join_timeline.py kiểm 693 ID sau timeline. Phần bổ sung amend được ghim trong amend.hash.
- Để chạy mới, cấp scratch riêng, pin lại roster trước khi chạy vì glob P0 tại 558935b đã gồm 32 ca mới. Dùng Primus theo runbook cho build.sh, pair.sh, gap.sh, permanent.sh, shared.sh, timeline.sh, amend.sh và check_claude.py với tham số dist hoặc rebuilt. Không ghi đè biên nhận cũ. Xóa hai cây dựng tái tạo src và sd trong F/install sau kiểm. Dung lượng trống tăng 50.176.000 byte trong cửa sổ cleanup. Giữ logs, XML, artifact và môi trường hiện hành.

## Điều kiện ghép

AG giữ W đến khi R024 thoát. Claude ghép thử R025 với guard mới có 38 đạt và một ca vẫn kỳ vọng cảnh báo. Khi tích hợp phải đổi kỳ vọng signal/orders hệ số 0,1 và 10 sang ValueError trước chạy. Giữ đối chứng hệ số 1 với equity −1.002 và breach. Observer chỉ ghi nhận, không cấp quyền công bố cưỡng chế IM/MM. Kiểm cả endpoint.py, native_event.py, engines.py và các hợp đồng gián tiếp. Chạy lại hai bản cài trên SHA ghép, xác minh ABI, rollback, giới hạn [chín capability](README.md) và bằng chứng R033–036 trước khi trình CI.

### SHA-256 biên nhận và oracle

```text
d38fa28356bf0a37c40db4c3a1562545604b5bd8276fdc3365132fab98faa05e  dist.xml
f7dacfff804c9bd9d09026bb3c46718f332e02f67eb8f168c91d791ebc717961  rebuilt.xml
9a3f9d19bc261dbb8e7542b5ea03214c7200217f445684946cb1195f2419d45c  gap-dist.xml
b0845789a2e6c04164dd1c9eb48d90b6ed4ffca10f12b4711a20e26ecaaa9e3b  gap-rebuilt.xml
cf66a91627576b03b08a1ef1dc8f21864affe85056eb2049acab9ff836c1d358  permanent-dist.xml
9bbc1af30c64ba7107b28ea41c8be09d6dbe59a7c1c57c8909a64e0dff1a6f80  permanent-rebuilt.xml
e7126e951b3b9a4a3d279d4b0af188d138a075ea04aa880536020623f1c2ada0  shared-dist.xml
c758e17cde52fab2fe8bfbc39b98e696b088eeadd032358317dda83390d59dee  shared-rebuilt.xml
790fec5002d71df24f0df3e8a54f0f88015be26bb6804b83d4d83f6a1877b012  timeline-dist.xml
a941b8c6e3d9ab3a5963c8b08d300ac953399e1c6489a04f71b98a48f3a26f43  timeline-rebuilt.xml
afb4951e9fee8d3d4d86773de615d50c11de67c2a9f49cf318a6dac94f65d873  timeline/expected_timeline_v2.json
b81c477ff4f1624ab25e2bf98855f693e316a6df5ae0dab54333966aee60d247  timeline/test_ag_p0_behavioral_timeline.py
420b547106a199c1b99ef406fa357b650b749abc0d0412ccdcdb11e22e1555ac  AG/receipts/ag_p0_timeline_v5.xml
25338fb65ddb77d19627a9d072f8ee2e84466378f4e2de85bb275640cc764c6f  AG/receipts/ag_p0_558935b.xml
08ffb8179eb9a0228de515f241673b35b8707f184053b70f25b8d57f39086a6e  AG/receipts/ag_p0_preci_8518913.xml
497c6266a6578386ee8e2cab673df3ac735291ba1f5b7309b9cf368d7d311c06  Claude/expected4.json
f6f20077d66e3aed88015ff6396ebcdfb8d09f737b806db2b1782ce47b35007b  Claude/engine.py
501cd60397c756128dbe75664b50d40ae70ebf9643721a13023ccb6ff65c0e26  Claude/test_forced_allocation.py
313c66b83d97804ae8b5d61cf6f4dffbff23ef253eff32fe807671bb48c9efd8  Claude/test_reduction_rights_fuzz.py
a17a2d82ab0788a8255c57ed0a207d47431eacedfd33988114ba22d5ce1b7350  amend-dist.xml
891cb881bc62be6f2fc413a69902af5f2456f46b72c3a4d8f31e45f041a02809  amend-rebuilt.xml
9a0847217925c9d33a8ddece3216f5bee2ebdf4a3f3e2b018affdffecba6e3d1  amend.log
e55012724f3143a0088e31275d8b64d73b99d58220ce5d0ca0270662f2e83c20  amend.sh
7ddabacd201d6bcd4e92f6051f7a9e6935d3ea1f4e5723db140a266c5a437104  test_reduction_rights_amend.py
1d2463a85de10179a912925d2c4f29c6925ecf109c72fd9861407cae8effb4ec  join_amend.py
21c911ebae69d0a60bf7ffa2e57499ffef17cb5bc941b9a1fe09ea7d9b5e2963  amend.hash
```
