# SBV FX Ops — nghiệp vụ ngoại tệ của NHNN (swap / forward / giao ngay)

Tự động thu thập các nghiệp vụ ngoại tệ NHNN thực hiện với TCTD:

| op_type | Nghiệp vụ |
|---|---|
| `swap` | Hoán đổi ngoại tệ (NHNN mua giao ngay + bán lại kỳ hạn, hoặc ngược lại) |
| `fwd_sell` / `fwd_buy` | NHNN bán / mua ngoại tệ kỳ hạn (kể cả có quyền huỷ ngang) |
| `spot_buy` / `spot_sell` | NHNN mua / bán ngoại tệ giao ngay |
| `sell_unspec` | Bài nói "NHNN bán ngoại tệ can thiệp" nhưng không rõ giao ngay hay kỳ hạn |

## Vì sao lấy từ tin báo

sbv.gov.vn **không đăng** thông báo hay kết quả các nghiệp vụ này (chỉ có OMO, tín phiếu, tỷ giá trung tâm,
giá mua/bán tham chiếu). NHNN gửi thông báo thẳng cho TCTD; báo chí (Thời báo Ngân hàng, TTTC-TT, Vietstock,
CafeF, VnEconomy...) đăng lại kèm tỷ giá, kỳ hạn, quy mô. FiinX MCP cũng không có dataset này (đã dò 15/11/2026).

Giá mua/bán tham chiếu của Sở GD NHNN (trang tỷ giá) **chính là** giá NHNN dùng cho chân giao ngay
(VD 03/11/2026: giá mua tham chiếu 24.399 = tỷ giá chân giao ngay của swap 182 ngày) → lấy từ
`transmission-fetcher` (series `fx_sbv_buy_ref`, `fx_sbv_sell_ref`, `fx_central`), không kéo trùng SBV (WAF).

## Luồng

1. `news.py` — Google News RSS (lọc `after:/before:` theo ngày → backfill được) + Bing News RSS; giải mã link
   Google (batchexecute); chỉ tải bài có tiêu đề dính nghiệp vụ; cache `data/articles.csv` + `data/text/<id>.txt`.
2. `extract.py` — regex trên bản bỏ dấu: mỗi câu nói tới nghiệp vụ + chủ thể NHNN → 1 mention (tỷ giá chân
   giao ngay/kỳ hạn, kỳ hạn, quy mô tối đa / thực hiện / đăng ký, VND bơm, ngày giá trị, đáo hạn).
3. `events.py` — gộp mention cùng nghiệp vụ, ngày cách ≤ 4 ngày, cùng kỳ hạn → sự kiện; mỗi trường lấy giá trị
   nhiều bài nhất (biểu quyết). Áp `sua_tay.csv`. Suy ra chênh lệch lãi suất ngầm định
   `(F/S − 1) × 365 / kỳ hạn` và ngày đáo hạn (ghi `~` khi là suy ra).

## Chạy

```
python run.py                    # hằng ngày (bước sbv-fx, slot PM sau transmission)
python run.py --days 45          # cửa sổ dài hơn
python run.py --backfill 2022-01 # bồi lịch sử theo tháng
python run.py --build            # không kéo mạng, dựng lại đầu ra (sau khi sửa sua_tay.csv)
```

## Lịch chạy (từ 29/12/2026)

- Chạy hằng ngày trên GitHub Actions, workflow Market PM 18:30, bước `sbv-fx` sau `transmission`.
- Dữ liệu nằm ở Drive `gdrive:pipeline-data/market-data/sbv-fx-ops`; laptop kéo về `D:\pipeline-data\market-data\sbv-fx-ops`
  (Local Mini 18:40). Bản ở `D:\market-data\sbv-fx-ops` chỉ là bản gốc của code, CSV ở đó không tự cập nhật.
- `sua_tay.csv` trên Drive đè lên bản trong repo khi cloud chạy, nên sửa xong phải chép lên Drive:
  `rclone copyto sua_tay.csv gdrive:pipeline-data/market-data/sbv-fx-ops/sua_tay.csv`
- Mỗi lần chạy quét lại 14 ngày tin. Nếu nghỉ hơn 14 ngày thì chạy bù bằng `--days N` hoặc `--backfill YYYY-MM`.

## Đầu ra

| File | Nội dung |
|---|---|
| `sbv_fx_events.csv` | 1 dòng/sự kiện: ngày, nghiệp vụ, kỳ hạn, tỷ giá 2 chân, quy mô, n_bai/n_nguon, `can_soat` |
| `sbv_fx_series.csv` | long `date, series_id, value` (sbv_swap_spot_rate, sbv_swap_fwd_rate, sbv_swap_implied_diff, sbv_fwd_sell_rate, sbv_spot_buy_rate...) |
| `sbv_fx_daily.csv` | theo ngày làm việc: tỷ giá trung tâm, giá mua/bán tham chiếu NHNN, giá VCB, dư swap/bán kỳ hạn còn hiệu lực, tỷ giá các nghiệp vụ trong ngày |
| `sbv_fx_mentions.csv` | từng câu trích + url — để soát |
| `sbv_fx_ops.xlsx` | 4 sheet: Su_kien, Theo_ngay, Trich_bai, Bai_bao |

## Sửa tay — `sua_tay.csv`

`event_id,truong,gia_tri,ghi_chu`
- sửa trường: `swap-20261106-6M,size_exec_usd_mn,2000,TBNH 12/11 đã cung ứng gần 50 nghìn tỷ`
- bỏ sự kiện sai: `spot_sell-20250301,loai_bo,1,bài nói NHTM bán`
- thêm sự kiện báo không đưa: `swap-20260210-21D,them,swap` rồi các dòng trường cùng event_id

Chạy `python run.py --build`.

## Giới hạn

- Số liệu là **báo chí đưa lại**, không phải văn bản NHNN: cột `n_bai`, `n_nguon`, `can_soat` cho biết mức tin cậy.
  Sự kiện chỉ 1 bài / có trường mâu thuẫn → xem `sbv_fx_mentions.csv` rồi sửa tay.
- Khối lượng THỰC HIỆN hiếm khi được công bố (NHNN không công bố kết quả) → `du_swap_thuc_hien` thường trống;
  `du_swap_toi_da` là cận trên.
