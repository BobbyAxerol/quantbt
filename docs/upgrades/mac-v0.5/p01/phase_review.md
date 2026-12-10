# MAC V0.5 · P01 · Canonical inputs, identity và chi phí

**Bobby đã duyệt exit P01-01–05 trên runtime `8e56e2a` ngày 10/12/2026.**
Wheel trực tiếp và wheel dựng lại từ sdist đều đạt **542 ca pytest**
gồm 505 hồi quy và 37 ca PF08. Hai vai trò chạy **10 ca R4 gốc** và đối
chiếu kết quả ledger, calendar, refusal trên cùng ELF native.
[Biên nhận SHA/tree, test và artifact](receipt.json) · [Phê duyệt exit](exit_review.json)

Bobby duyệt P01-01–05 cùng ma trận P00 tại `b176516`. Nền phát hành
là `v1.3.0` (`9604f11`). Nền kỹ thuật trước sửa là NEXT-07 `d05872d`,
đã ghép trong MAC. Chủ sở hữu là Q121 schema, ledger và market preparation.
SDK của P01 chỉ kế thừa các cổng input, precision và cost đã đăng ký.
[Guide P01](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#7-p01--canonical-inputs-event-identity-and-cost-normalization) ·
[Quyết định P00](../p00/phase_review.md) · [Ma trận đã duyệt](../p00/scope.json)

## Kết quả theo work package

| Gate | Route, owner và phép kiểm | Kết quả và bằng chứng |
| --- | --- | --- |
| P01-01 · G02–G04 | FillReplay V2 DataFrame và typed tape, Q121 schema và Rust ledger. ID giữ `uint64`, sequence là `int64` không âm. | Hai ID **9007199254740992 / 9007199254740993** và hai sequence sát nhau giữ đúng qua route công khai. Có đối chứng `u64::MAX`, tên và code theo trục instrument, cùng biên overflow. [Roster identity](../../../../tests/test_fill_replay_v2_identity.py) |
| P01-02 · G05–G07 | FillReplay V2, OrderIntent, OrderCommand và writer số. | Duplicate fill và sequence sai bị từ chối. Duplicate funding giữ bút toán đầu, ghi reject mã 12 ở dòng lặp và giữ cash tại lần reject. Hiện nhận dạng dòng chuẩn hóa tách khỏi fingerprint trace thu gọn. Bản sửa chặn cột mơ hồ trước khi chạy ledger và giữ snapshot sau khi sửa dữ liệu nguồn. [Validation](../../../../tests/test_r3_order_validation_and_pct_equity_cost.py) · [Contract](../../../contracts/v1_1_linear_accounting_fill_replay_v2.md) |
| P01-03 · R4-F08 | `pct_equity` Numba legacy và Rust scalar, Q121 execution/cost. | Cùng NAV gốc **1.000**. Phí 1% cho **5 + 5,50**, NAV **1.039,50**. Hai alias tương đương cho cùng kết quả và alias mâu thuẫn bị từ chối. Ở giá phẳng, NAV lần lượt **1.000 / 990 / 980** với chi phí zero / chỉ trượt giá / cả phí và trượt giá. Rust xuất chuỗi fee. Numba legacy đối chiếu chi phí từ chuỗi NAV và vị thế với oracle giá cố định. [Ca chuẩn](../../../../tests/test_r3_order_validation_and_pct_equity_cost.py) |
| P01-04 · G40/G45/G46 | CalendarPlanV2, prepared market cache, compiled tape, V4/V5 public Python và Rust. | Cùng thời điểm ở ms/ns có cùng khóa và bản đồ. Lịch thật khác dù trùng integer tick nguồn có khóa khác. Prepared caller lệch **1 ns** bị từ chối. Funding mask lỗi, overflow, cutoff và tuyến V3 đã retire giữ hành vi đã đăng ký. G45 chứng minh kiểm đầu vào và độ chính xác cho ca P01. Độ ổn định số của accounting và portfolio theo các phase sở hữu. [Calendar](../../../../tests/test_phase58_market_calendar_instrument_v2.py) · [Clocks và mask](../../../../tests/q12116/test_chronological_input_funding_replacement.py) · [Tape](../../../../tests/q12116/test_r3_d_tape.py) · [Routing](../../../../tests/q12116/test_event_chronology_public_routing.py) |
| P01-05 · R4 before/after | Chạy nguyên `identity_probe.py` trong archive R4 qua wheel release và cả hai wheel ứng viên. Thêm oracle chi phí và input bằng fixture tổng hợp có biên nhận riêng. | Wheel release tái hiện funding **3**, NAV **996,25**. Đối chứng typed và cả hai wheel ứng viên ghi đủ **3 + 6 = 9**, phí **0,75**, NAV **990,25**, hai accepted funding và zero rejected. Kết quả CP312 release trùng JSON R4 gốc CP313 ở cả 10 ca. [R4 archive chain](../p00/baseline_findings.json) · [Oracle và artifact](receipt.json) |

## Sai lệch phát hiện trên NEXT-07 và cách chuyển

- **Snapshot fill/funding.** Đổi DataFrame nguồn sau `from_frame` từng đổi ID
  đầu thành `7`, giá thành `80`, phí thành `8` và funding rate thành
  `0,05`. Bản dựng mới giữ ID gốc, giá `100`, phí `0,25` và rate
  `0,01`. Khi cần thay đổi input, dựng lại tape từ frame mới.
- **Symbol và cột trùng.** Hai cột `symbol` từng dồn hai fill thành
  **+3** ở instrument có tên `symbol`. Tương tự funding nhận hai dòng
  nhưng không ghi phí funding cho các vị thế ở AAA/BBB. Mapping `1`
  và `"1"` từng dẫn đến mức giá cuối ghi đè. Bản mới từ chối các alias
  mơ hồ. Chọn một cột cho mỗi trường và một tên chuẩn cho mỗi instrument.
- **Prepared calendar.** Cùng clock thực từng cho hash khác ở ms/ns.
  Hash của nến ms lại trùng với lịch ns ở một thời điểm khác vì code
  dùng số tick của dtype làm ns. Code mới chuẩn hóa UTC ns trước khi
  lập map và khóa cache. Dựng lại prepared handle từ nguồn đã ghim nếu
  producer cũ dùng index ms/us/s. Với index ns hiện hành, hash vẫn theo
  công thức trước. V4 dùng clock Open đã khai báo, V5 dùng clock Close.

## Budget và cleanup

Một slot `primus-build`, thời gian tối đa 175 giây mỗi roster và RSS
tối đa 1 GiB. Peak RSS đo được **506.872 KiB**. Ba đường dẫn scratch đã
kiểm quyền sở hữu và process trước khi xóa. Sau cleanup có thêm
**434.036.736 byte** và **20.817 inode** trống. Đã đối chiếu lại 178 file
giữ lại, source, wheel, sdist và ELF. Cài offline lại trước khi chạy lại.
[Inventory](../../../../.maturin/mac-v05/p01/approved/inventory.json) ·
[Cleanup](../../../../.maturin/mac-v05/p01/approved/cleanup.json) ·
[Overlap theo tip](../../../../.maturin/mac-v05/p01/approved/overlap-review.json)

## Phạm vi bằng chứng và các cổng tiếp theo

- PF08 đã chạy lại mức ingress direct/prepared và universe. PF09 đã chạy
  lại receipt phí legacy portfolio. Sizing, reversal, và kế toán lot
  đầy đủ tiếp tục theo P02. So sánh một và nhiều instrument theo P07.
- Bản ghi V0.4.3 và R3 là chứng cứ lịch sử theo manifest P00. P01 dùng
  chính archive R4 cùng fixture tổng hợp cục bộ. Dữ liệu HMD và venue
  giữ biên bản nguồn và cổng theo profile.
- Bobby đã duyệt trọn **P02-01–05** trong Goal `mac-v05-standalone-gate-s`. Q121 sizing/accounting kiểm
  unit/notional/fraction, multiplier và lot, pre-trade NAV, direct/prepared
  và reset. Oracle chốt gồm `1000 × .5 / 100 = 5` tại multiplier 1 và ca
  đảo chiều `+3 @100 → −5 @110` với phí `0.85`, realized `30`,
  còn `−2`, NAV `1029.15`. Mỗi route ghi requested, accepted, actual hoặc
  modeled transition theo capability. [P02 trong unified plan](../../../../upgrade/implement.md#mac-v05-p02)
