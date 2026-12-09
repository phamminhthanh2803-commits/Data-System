# Market Data App — xem toàn bộ dữ liệu thị trường + xuất Excel

App web chạy trên máy (Streamlit), đọc thẳng các master CSV của hub market-data (thư mục `MD_ROOT`,
mặc định `D:\market-data`; bản pipeline mới ở `D:\pipeline-data\market-data`). **Không kéo mạng** khi xem.

**09/10/2026 — giao diện mới theo mẫu "Genea"** (nền be sáng `#faf8f6`, điều hướng 3 cấp trên đầu trang, thẻ biểu đồ
trắng bo góc 12px, cam `#ed7d31`, font Inter, biểu đồ Plotly). Khảo sát + design tokens + kiểm kê thẻ:
`design\genea-ui-spec.md`; ảnh chụp từng trang: `design\screens\`. Giao diện cũ (Bloomberg/Altair) giữ nguyên ở
`app_legacy.py`, vẫn chạy được: `python -m streamlit run app_legacy.py --server.port 8769`.

## Chạy

Nhấn đúp `Chay-app.bat` (cổng 8765) hoặc:

```bat
set MD_ROOT=D:\pipeline-data\market-data
set SHIP_ROOT=D:\pipeline-data\shipping
set BCTC_ROOT=D:\bctc
cd /d D:\market-data\app
python -m streamlit run app.py --server.port 8765
```

Trình duyệt mở `http://localhost:8765`. Lần đầu mất ~1 phút vì dựng cache parquet (`cache\tv-history.parquet`,
`cache\tv-ohlc-vn.parquet` cho nến). Cần `plotly` (đã cài 09/10/2026, không dùng `--user`); `kaleido` tuỳ chọn —
có thì mỗi thẻ thêm nút **⧉ Ảnh**.

**Deep-link** `?trang=<section>/<sub>/<nav>`: `ttck/vn/dong-tien`, `vi-mo/viet-nam/gia-ca`, `ttck/trai-phieu/gia-loi-suat`,
`tong-quan/kho`, `tong-quan/excel`… Slug cũ (`vimo`, `vn`, `trai-phieu`, `kho`, `excel`, `khu-vuc`) vẫn mở đúng trang; `?trang=live` (trang Live đã bỏ) về Tổng quan.

## Điều hướng & nội dung

| Cấp 1 (viên thuốc) | Cấp 2 (tab gạch chân) | Cấp 3 (segment) → các mục / thẻ |
|---|---|---|
| **Tổng quan** | Tổng quan | 6 KPI (có điểm hôm nay LIVE khi công tắc bật) + VN-Index · GTGD · Độ rộng · Khối ngoại · bảng độ tươi 21 bộ dữ liệu · nút xoá cache / chạy pipeline |
| | Kho dữ liệu | mở bất kỳ dataset trong REGISTRY, lọc, vẽ cột, tải · khối **Bộ thu real-time DNSE** (PID, 3 dòng log, Bật/Tắt) |
| | Xuất Excel | tick bảng → 1 file nhiều sheet; Chart Pack |
| **Thị trường chứng khoán** | Chứng khoán Việt Nam | **Hiệu suất**: nến/đường 6 chỉ số + KL · rebase 100 · độ rộng dưới MA · hiệu suất ngành rebase · thay đổi vốn hoá ngành 1D…5Y · bảng hiệu suất cổ phiếu trong ngành · nến từng mã |
| | | **Dòng tiền**: GTGD + MA20/50 · GTGD theo nhà đầu tư (giá trị/tỷ trọng, phiên/tuần/tháng) · bình quân tháng · tự doanh ròng + luỹ kế · khối ngoại ròng + luỹ kế · treemap tự doanh / khối ngoại · KN & TD theo ngành · theo mã · **Giao dịch nội bộ** (CafeF: toàn thị trường / theo mã) · *(chưa có: dòng tiền chủ động, ETF)* |
| | | **Định giá**: P/E, P/B theo rổ · có/không Vingroup · ngũ phân vị P/E, P/B (theo ngành ICB cấp 3) · P/E ngành ICB · P/E-P/B từng mã |
| | | **Cổ tức** (09/12/2026): tỷ suất cổ tức TTM lịch sử từ 12/2017 — KPI 4 rổ vs TB 5 năm · theo rổ (TB ±1σ, bình quân năm) · so với TPCP 10 năm (mức + chênh lệch, kèm lợi suất LN 1/PE) · ngành ICB cấp 2/3 hiện tại vs TB 5 năm (phân vị) · lịch sử theo ngành · so sánh tối đa 6 mã. Nguồn VNDirect `DIVIDEND_YIELD` (valuation/sectors/stocks-wide); bỏ dòng T7/CN (chụp cuối quý). Code `pages_ck.co_tuc` |
| | | **Nhà đầu tư**: TK mở mới ròng VSDC · số dư TK · *(chưa có: margin ×3)* |
| | Chứng khoán thế giới | Chỉ số (rebase + bảng 1D…5Y) · Thanh khoản USD · Khối ngoại 7 thị trường · Định giá 12 thị trường |
| | Trái phiếu | Phát hành (app vs VBMA, theo quý, đáo hạn, top hệ sinh thái/CTCK, chi tiết) · Cơ cấu & lãi suất · Giá & đường cong lợi suất (bond-pivot `yield_curve.py`) |
| **Vĩ mô** | Vĩ mô Việt Nam | 9 navtab: Tăng trưởng & sản xuất · Giá cả · Lãi suất & tiền tệ · Hệ thống tài chính · Tài khoá · Tỷ giá · Dự trữ ngoại hối · Thương mại & CCTT · Đầu tư nước ngoài |
| | Vĩ mô thế giới | Tỷ giá (DXY + 12 nước) · Lãi suất (Mỹ) · Chỉ số giá · Tăng trưởng & lao động |
| **Tin tức** | Báo cáo tài chính mới | (13/10/2026) 6 KPI tiến độ công bố kỳ gần nhất theo sàn + hôm nay/tuần này · **Công bố mới nhất** (bảng HTML, lọc sàn/kỳ/loại/phạm vi, tìm mã, 1W/1M/3M/All, link PDF, CSV/Excel) · **Tiến độ công bố theo ngày** (cột số file/ngày + luỹ kế % DN) · **Theo mã** · bảng dữ liệu vừa cập nhật |
| | Giao dịch nội bộ | liên kết tới thẻ Giao dịch nội bộ (TTCK VN › Dòng tiền) + 20 bản ghi mới nhất |

Thẻ nào spec yêu cầu mà hệ thống chưa có nguồn (PMI, giá dầu/vàng, margin, ETF, đóng góp CPI,
GDP phía chi tiêu, dự toán NSNN, lãi suất điều hành châu Á, thất nghiệp quốc tế) vẫn hiện khung **"Chưa có dữ liệu"**
nhạt kèm ghi chú nguồn dự kiến — không bỏ trống.

## Real-time DNSE — chỉ còn lớp overlay ● LIVE (trang Live đã bỏ 09/10/2026)

PV2 (09/10/2026 chiều): *"bỏ cả phần live đi"* → **không còn trang Live** (pill cấp 1, `?trang=live` về Tổng quan) và không còn các thẻ
riêng trong phiên (KPI strip, Diễn biến/Độ rộng trong phiên, GTGD luỹ kế vs BQ, Toàn sàn, Khối ngoại trong phiên, Ảnh hưởng lên chỉ số,
Bảng giá toàn sàn, Nến 1 phút). `pages_live.py` đã xoá, `data_live.py` chỉ giữ phần overlay + trạng thái bộ thu (code cũ xem git
trước commit "app: bo han trang Live"). Phần **giữ lại** = cách "tích hợp live vào các trang khác":

- **Công tắc ● LIVE + overlay hàng hôm nay** trên mọi biểu đồ lịch sử (mục *Live TOÀN APP* dưới) — nguồn là bộ thu
  `D:\market-data\realtime-lab\dnse_stream.py` (task "Realtime DNSE", 08:45–15:10 T2–T6, `Chay-realtime.bat`) xuất **mỗi 5 giây** vào
  `realtime-lab\data\<YYYY-MM-DD>\`; app đọc `index_latest`, `index_1m`, `stocks_latest` (toàn sàn ~1.500 mã), **không mở** `realtime.duckdb`.
  Đổi thư mục bằng env `RT_ROOT`.
- **Khối "Bộ thu real-time DNSE"** cuối trang **Kho dữ liệu** (tình trạng nguồn, không phải thẻ live): tiến trình có chạy không (psutil),
  3 dòng log cuối `realtime-lab\logs\realtime_<yyyymmdd>.log`, nút **▶ Bật** (`Start-Process Chay-realtime.bat`) / **■ Tắt** (terminate PID),
  thư mục dữ liệu phiên gần nhất. `pages_khac._bo_thu_realtime`.
- Đơn vị dữ liệu bộ thu: điểm chỉ số; `total_val` chỉ số đã là **tỷ**; `stocks_latest` giá **đồng**, `total_val`/`fr_*` **tỷ**; khối lượng là
  **số cổ phiếu** (DNSE phát /10, bộ thu nhân 10 lúc parse từ 09/10/2026 13:12 — docstring "DON VI KHOI LUONG" trong `dnse_stream.py`).
- Ảnh kiểm chứng sau khi bỏ: `design\screens-bo-live-{tong-quan,hieu-suat,kho}.png` (server 8773, trong phiên 09/10 13:56, LIVE bật,
  render fragment Tổng quan 0,7 s · Hiệu suất 0,9 s · Dòng tiền 1,4 s). Ảnh trang Live cũ (`10-live.png`, `11-live-toan-app-live.png`,
  `12-live-toan-san.png`) chỉ còn giá trị lịch sử.

### Live TOÀN APP (09/10/2026 chiều) — "chart nào live được thì live hết, tải về dùng lịch sử"

- **Công tắc ● LIVE + tần suất 5/15/60 s** ngay dưới header (`ui_genea.live_bar`), nhớ trong `session_state` + query param
  `?live=1|0&tan=5|15|60`. Mặc định **BẬT trong 08:45–15:10 T2–T6, ngoài giờ tự TẮT** (trừ khi người dùng tự bấm). Bật thì trang đang xem
  render trong `st.fragment(run_every=…)` → mọi thẻ tự làm mới; tắt thì như trước.
  `live_state()` chỉ coi là *active* khi có thư mục dữ liệu hôm nay và bộ thu còn phát (trễ < 300 s trong giờ).
- **Lớp overlay hôm nay** (`data_live.with_live(df, kind, **kw)`): lịch sử (cache dài như cũ) + **1 hàng hôm nay** tính từ parquet của bộ thu
  (`stocks_latest` toàn sàn ~1.500 mã, `index_latest`, `index_1m`), thay thế hàng cùng ngày nếu có, gắn `df.attrs["live"] = {ts, hist_end}`.
  Cache ttl 4 s theo mtime file, overlay < 300 ms (độ rộng ~55 ms, hiệu suất ngành ~120 ms), không mở `realtime.duckdb`.

  | `kind` | Hàng hôm nay lấy từ | Dùng ở thẻ |
  |---|---|---|
  | `index_ohlc`, `index_close`, `world_close` | `index_latest` (điểm, cao/thấp, KL, GTGD tỷ) + nến 1 phút đầu (open) | Chỉ số nến, rebase, CK thế giới rebase + bảng 1D…5Y (chỉ VN-Index), Tổng quan VN-Index |
  | `turnover` | GTGD 3 sàn = `total_val` VNINDEX/HNX/UPCOM, MA20/50 tính lại, Nguồn = "LIVE DNSE" | GTGD, Tổng quan GTGD + KPI |
  | `breadth` | giá khớp toàn sàn + 299 phiên trước → % trên/dưới MA20…300, số mã tăng/giảm theo `change` | Độ rộng dưới MA, Tổng quan độ rộng + KPI |
  | `flows_vn`, `net_flows`, `flows_investor` | Σ `fr_net_val` theo sàn (khối ngoại); **tự doanh = NaN (không live)** | Khối ngoại ròng, GTGD theo NĐT, Tổng quan KN |
  | `stock_ohlc`, `stock_flows` | 1 mã trong `stocks_latest` | Giá cổ phiếu, KN theo mã |
  | `valuation` | giá trị cuối × **hệ số vốn hoá** = Σ(giá×CP)/Σ(tham chiếu×CP) của rổ (HOSE/VN30/HNX/UPCoM, loại Vin, ngành, mã) | P/E, P/B theo rổ, có/không Vin, theo ngành ICB, từng mã, KPI P/E |
  | `sector_caps` | chỉ số ngành cuối × hệ số vốn hoá ngành (HOSE) | Hiệu suất ngành rebase |
  | `sector_returns_live`, `stock_returns_live` | `px_with_today()` = ma trận giá + hàng hôm nay → tính lại 1D…5Y | Thay đổi vốn hoá ngành, bảng hiệu suất cổ phiếu |
  | `treemap_add_today`, `sector_flows_add_today` | cộng KN ròng hôm nay theo mã / theo ngành vào kỳ | Bản đồ khối ngoại, KN theo ngành (Cả kỳ) |

- **Trên thẻ**: điểm hôm nay = **dấu tròn rỗng** trên mỗi đường/cột/nến + nhãn **LIVE hh:mm:ss** góc trên phải (`ui_genea.add_live_marker`);
  chân thẻ "● LIVE hh:mm:ss · lịch sử tới dd/mm · tải về không gồm live". Thẻ không live được (vĩ mô, VSDC, trái phiếu, tự doanh, ngũ phân vị,
  thanh khoản USD…) khi LIVE bật ghi **"Lịch sử tới dd/mm"**. `Card.cut` luôn giữ hàng hôm nay dù ô "đến ngày" còn là phiên trước.
- **⤓ CSV / ⤓ Excel**: luôn xuất **lịch sử** (bỏ hàng hôm nay; thẻ tính lại với giá live truyền `df_export=` bản lịch sử), tooltip ghi
  "tới dd/mm, không gồm live". Hàm `rt.mark_live(df, src)` chép attrs sau các phép `diff/rolling/resample` làm mất attrs.
- **Bộ thu phủ toàn sàn** (`dnse_stream.py`, cùng ngày): server DNSE báo `subscriptions_max = 100 stream/kết nối` (không phải 200) và
  **10 kết nối/user** → 1.000 stream. Dùng: market (100: chỉ số + influence + ohlc + session + 56 mã), watch-1/2 (VN30 + F1M × 6 kênh = 96 + 4 mã),
  uni-1…7 (tick_extra 100 mã/kết nối) = **10/10 kết nối, 1.000/1.000 stream** → tick DNSE 5 s cho **toàn bộ HOSE (406) + HNX (299) + ~60 mã UPCOM
  thanh khoản nhất**; ~720 mã UPCOM còn lại + khối ngoại ngoài VN30 + giá tham chiếu/trần/sàn lấy từ **SSI iBoard** (1 request/sàn, 60 s,
  không cần key; REST `/price/instruments` của DNSE không tồn tại nên không lấy được rổ qua API). Xuất thêm
  `data\<ngày>\stocks_latest.parquet` mỗi 5 s (giá **đồng**, `total_val`/`fr_*` **tỷ**, `src` = dnse|ssi, ghi file tạm rồi `os.replace`).
  Test song song bộ thu thật: `--db data/test.duckdb --out data/test` (nhưng 10 kết nối là chung cho cả user → test chỉ nối được phần còn trống).
- Ảnh: `design\screens\11-live-toan-app-*.png`. Lịch sử `indices-master` có thể thiếu phiên gần nhất (pipeline kéo PM) → KPI ±% VN-Index khi live
  dùng `change_pct` của feed, còn đường chỉ số sẽ nối từ phiên lịch sử cuối sang điểm hôm nay.

## Chế độ cloud của lớp live (12/10/2026) — bộ thu trên GitHub Actions, app kéo Drive 60 s

Bộ thu `realtime-lab\dnse_stream.py` chạy trên GitHub Actions (`D:\cloud-deploy\.github\workflows\realtime-sang.yml` 08:25–11:40,
`realtime-chieu.yml` 12:50–15:15, xem README cloud-deploy mục *Realtime*) và đẩy 8 parquet lên `gdrive:pipeline-data/realtime/<YYYY-MM-DD>/`
mỗi 60 s. `data_live.py`: khi **bộ thu local không chạy** (`collector_running()` False), thread nền `ensure_cloud_sync` (khởi động từ
`live_state()`) mỗi `RT_CLOUD_EVERY=60` s `rclone copy <remote>/<hôm nay>/ <RT_ROOT>\data\<hôm nay>\` (chỉ T2–T6 08:30–15:40; rclone tìm env
`RCLONE` → PATH → bản winget). `live_state()` trả thêm `cloud`, `src`, `cloud_sync`; thanh ● LIVE ghi **"nguồn: live 1 phút (cloud) — bộ thu
trên GitHub Actions → Drive, app kéo về mỗi 60 s (lần cuối hh:mm:ss)"**, chân thẻ/nhãn góc chart ghi `live 1 phút (cloud)` cho mọi thẻ
(`with_live` đặt `attrs["live"]["src"]`; `pages_ck` dùng `rt.live_src_1m()`), cho phép trễ tới 450 s (local 300 s). Khối *Bộ thu real-time
DNSE* ở Kho dữ liệu thêm dòng *Nguồn cloud* (hoặc lỗi rclone). `_day_today()`/`days()` chấp nhận thư mục chỉ có `stocks_latest`
(chế độ `only_ssi` trên cloud). Env: `RT_CLOUD=0` tắt hẳn, `RT_CLOUD=1` ép cloud kể cả khi bộ thu local chạy (test), `RT_PUSH_REMOTE` đổi
thư mục Drive. Kiểm chứng 12/10: server 8775, `RT_ROOT` = thư mục rỗng + `RT_CLOUD=1` → app tự kéo Drive, ảnh `design\screens\16-live-cloud.png`
(Tổng quan) + `16-live-cloud-kho.png`, script `design\screens\chup_live_cloud.py`.

### Live 5 s qua tunnel (13/10/2026) — PV2: "đổi thành live 5 s" (app online và laptop)

Bộ thu cloud chạy thêm `--serve-port 8787` (`realtime-lab\serve_live.py`): HTTP server nhỏ phục vụ 8 parquet + **Cloudflare quick tunnel**
(miễn phí, URL `https://*.trycloudflare.com` ngẫu nhiên) → URL ghi `gdrive:pipeline-data/realtime/tunnel.json` (làm mới 5 phút, cuối job `url: null`).
`data_live.py` (dict `TUNNEL`, cùng thread `_cloud_loop`): đọc `tunnel.json` từ Drive (`rclone cat`, cache 60 s) → `GET /index.json` 3 s sống →
mỗi `RT_TUNNEL_EVERY=5` s tải parquet có `mtime` mới hơn bản local (`requests.Session` keep-alive, 4 file song song, timeout 4 s, `.tmp` +
`os.replace`, giữ mtime server) vào `RT_ROOT\data\<hôm nay>\` → overlay như cũ. Nhãn: **"live 5 s (cloud)"** (thanh ● LIVE: *bộ thu trên GitHub
Actions → Cloudflare tunnel, app kéo mỗi 5 s (lần cuối hh:mm:ss)*; chân thẻ/nhãn góc chart cũng ghi vậy; thẻ dùng dữ liệu SSI 60 s — khối ngoại
theo mã/UPCOM — vẫn "live 1 phút (cloud)"). Tunnel lỗi **3 lần liên tiếp** → về Drive 60 s "live 1 phút (cloud)" (`--update`, không đè bản mới hơn),
thử tunnel lại mỗi 2 phút. Công tắc 5/15/60 s trong header giữ nguyên (chỉ là tần suất render fragment; thread kéo luôn 5 s); "trễ" trên thanh =
giờ hiện tại − ts dữ liệu; Kho dữ liệu › *Nguồn cloud* hiện URL tunnel, lần cuối, trễ (giờ nhận − mtime file bộ thu), giây/vòng; stdout app log
`[live] tunnel BAT/TAT/loi`. Token: nếu job cloud đặt secret `RT_TOKEN` thì app cần cùng giá trị ở `st.secrets["RT_TOKEN"]` (Streamlit Cloud →
Settings → Secrets) hoặc env `RT_TOKEN` (laptop) — không có thì tunnel báo *cần RT_TOKEN* và app dùng Drive. Env: `RT_TUNNEL=0` tắt kênh 5 s,
`RT_REMOTE` đổi gốc Drive (test), `RT_TUNNEL_EVERY`.
- **Kiểm chứng 13/10** (không đụng job cloud): bộ thu test local `dnse_stream.py --no-dnse --force --serve-port 8787 --push-remote
  gdrive:pipeline-data/realtime-test` (cloudflared.exe tải từ GitHub releases, env `CLOUDFLARED`) + app cổng 8777 (`RT_CLOUD=1`,
  `RT_REMOTE=gdrive:pipeline-data/realtime-test`, `RT_ROOT` rỗng, `MD_ROOT=D:\pipeline-data\market-data`): thanh LIVE "live 5 s (cloud)",
  1 vòng (index.json + 6 parquet) **0,27–0,30 s** (lần đầu 1,4 s), trễ giờ nhận − mtime **0,5–0,9 s**; khi bộ thu test bị tắt → app báo
  `HTTP 502` 3 lần (15 s) → Drive → bắt URL tunnel mới sau 2 phút (log 09:42:15 TAT → 09:44:27 BAT). Ảnh `design\screens\18-live-5s.png` +
  `18-live-5s-kho.png`, script `design\screens\chup_live_5s.py`.
- **Streamlit Community Cloud** (13/10 09:50): app cloud https://data-system-b4wigzo4ndt7i4iju9ikil.streamlit.app với `tunnel.json` test chép tạm
  lên `realtime/` → thanh LIVE "live 5 s (cloud) — … Cloudflare tunnel, app kéo mỗi 5 s", Kho dữ liệu *trễ 0,4 s, 0,68 s/vòng* → Streamlit Cloud ra
  ngoài tới `*.trycloudflare.com` được. Chưa chắc: quick tunnel không SLA, URL đổi mỗi job (app tự theo trong ≤ 2 phút, lúc đó "live 1 phút (cloud)").

### Không làm mờ UI khi live rerun (13/10/2026) — PV2: "giao diện khi cập nhật mỗi lần của live không nên làm mờ"

Streamlit 1.64 khi fragment/script chạy lại gắn `data-stale="true"` cho mọi `[data-testid="stElementContainer"]` cũ và đổi class emotion sang
`opacity: .33; transition: opacity 1s ease-in .5s` → thẻ/chart mờ đi ~0,5 s sau khi bắt đầu rerun (render fragment 0,7–1,4 s nên thấy rõ, mỗi 5 s
một lần). `ui_genea.CSS` thêm: `[data-stale="true"] { opacity: 1 !important; transition: none !important; }` (chỉ container, **không** `*` để
không đụng opacity của Plotly), bỏ transition `stElementContainer/stVerticalBlock/stHorizontalBlock`, ẩn `[data-testid="stStatusWidget"]`
("Running…"). Đo bằng `design\screens\chup_khong_mo.py` (poll 50 ms trong 12 s): **trước** minOpacity 0,33 / **sau** 1,0; scrollY không đổi
(0 px), status widget không hiện; ảnh `19-khong-mo-truoc.png` / `19-khong-mo-sau.png`. Chart Plotly có `key` cố định nên không remount, không nháy.

## Nguồn live-first (09/10/2026 chiều) — "data nào live được thì kéo live, không đợi pipeline"

PV2: *"mấy data thiếu thì fill live luôn không đợi pull tại pipeline nữa"* và *"các data mà live được không cần historical của
pipeline thì kéo live"*. Module **`data_src.py`** là lớp nguồn live-first: với dữ liệu mà nguồn REST công khai cung cấp được
**cả lịch sử**, app kéo thẳng từ nguồn đó về cache parquet `cache\src\` (cập nhật **tăng dần** trong **thread nền** mỗi lần mở app
và mỗi 30 phút, không chặn render), hôm nay trong phiên vẫn do `data_live.with_live` overlay. Pipeline chỉ còn cho thứ không live
được (vĩ mô, VSDC, trái phiếu, tự doanh theo mã, định giá loại Vin, khu vực…).

| Dataset (REGISTRY) | Nguồn live-first | Lịch sử từ | Pipeline còn dùng cho |
|---|---|---|---|
| `indices` (VNINDEX, VN30, HNXINDEX, UPCOM, + HNX30) | Entrade `chart-api/v2/ohlcs/index` (OHLCV) + VNDirect `vnmarket_prices` (GTGD `accumulatedVal` → triệu VND, value_usd theo fx-master) | VNINDEX 2000 (Entrade), 4 rổ kia 05/2020; GTGD 08/2017 | giai đoạn trước nguồn; chỉ số thế giới/khu vực; VNMidcap/VNSmallcap (tv-history, không có nguồn live) |
| `tv_history` (giá ~1.500 mã) | Entrade `ohlcs/stock` kéo nền (ThreadPool 8, **112 s cho 1.525 mã, 3,5 triệu dòng**) + VNDirect `stock_prices` theo NGÀY cả sàn (3 request/ngày: ngày thiếu + 14 ngày gần nhất để có `ref` giá tham chiếu và GTGD thật) → fallback EOD `stocks_latest` bộ thu | 2012 | mã trước 2012 / sàn nước ngoài; **hệ số điều chỉnh giá** (xem dưới) |
| `flows` (VN) | VNDirect `foreigns` + `proprietary_trading` theo chỉ số | 08/2018, tự doanh 05/2022 (T+1) | khu vực (KOSPI, TAIEX, SET…) |
| khối ngoại theo mã (`foreign_stocks`) | VNDirect `foreigns type:STOCK` theo ngày — **chỉ các ngày sau pipeline** (Vietcap theo mã) | — | toàn bộ lịch sử Vietcap |
| `valuation_wide` | VNDirect `ratios` 4 rổ × 5 chỉ tiêu (cột suy ra + `close/eps_index` tính lại từ indices) | 12/2017 | — (`valuation_adjusted` loại Vin vẫn pipeline) |
| `sectors_wide` | VNDirect `ratios` batch 55 mã ICB — chỉ các ngày sau pipeline | — | lịch sử 55 ngành |
| `insider` (**mới 09/10/2026**, giao dịch nội bộ) | CafeF `GDCoDong.ashx` theo từng mã (curl_cffi impersonate chrome + Referer + X-Requested-With) | 2005 | — (không có pipeline; chỉ cache `cache\src\insider.<ts>.parquet`) |

- **Gộp** (`datalib.load`, `datalib.tv`): nguồn live-first là **chính** — thay hàng cùng ngày của pipeline (pipeline hay dính hàng
  *dở phiên*: VN-Index 07/10 pipeline 1.753,88 / GTGD 505 tỷ vs VNDirect 1.753,39 / 15.226 tỷ; khối ngoại 07/10 pipeline = 0);
  giai đoạn nguồn thiếu nối lịch sử pipeline phía trước; nguồn lỗi/offline → pipeline + lỗi ghi `cache\src\status.json`.
  **Chữ ký hàm / cột trả về không đổi** nên pages_* và `with_live` chạy nguyên; khoá cache `_mtime()` = mtime file pipeline +
  mtime parquet nguồn (cần giờ sửa thật dùng `_raw_mt`).
- **Giá Entrade CHƯA điều chỉnh** (kiểm chứng VNM/FPT/HPG/MWG: tỷ lệ tv-history/Entrade bước thang đúng ngày GDKHQ, = 1 sau sự kiện
  cuối). `datalib.adjust_stock_src`: trong giai đoạn trùng tv-history, hệ số = close_tv/close (làm tròn 4 số, ffill theo mã); bỏ hàng
  tv ở ngày cuối (có thể dở phiên); **sau ngày cuối tv-history** phát hiện sự kiện quyền bằng giá tham chiếu VNDirect (`ref` ≠ close
  hôm trước > 0,4%, chỉ HOSE/HNX — UPCOM tham chiếu là giá bình quân nên không xét) và nhân ngược về quá khứ như TradingView.
  Đối chiếu 2,49 triệu dòng trùng: 99,74% lệch ≤ 0,1%; lệch > 1% tập trung 3 mã SHS/PPS/ANT (TradingView điều chỉnh khác — chưa rõ).
  KL Entrade = **khớp lệnh**; hàng VNDirect cũng lấy `nmVolume` cho nhất quán, GTGD = khớp + thoả thuận. Cache gộp `cache\tv-live.parquet`.
- **Trạng thái**: chip "Nguồn dữ liệu" (header) có dòng `● Live-first: n/6 bộ · đang kéo nền x/1.525 mã · cập nhật hh:mm` + bảng
  `data_src.source_status()`; bảng độ tươi (Tổng quan) và Kho dữ liệu có cột/ghi chú **Nguồn: live-first / pipeline**.
- Chạy tay: `python data_src.py [--full] [--only index_daily,flows_daily,...]`. Phiên hôm nay chỉ được nhận vào lịch sử sau **15:15**
  (trước đó hàng hôm nay là của overlay live). Ảnh: `design\screens\13-live-first-*.png` (server test 8772, MD_ROOT pipeline-data:
  Tổng quan/Hiệu suất/Dòng tiền/Định giá có 08/10 + LIVE 09/10, render ấm 0,5–2 s/trang; lần đầu sau khi nguồn đổi ~10 s để ghép giá).
- Chưa làm: rổ VNMidcap/VNSmallcap (không có rổ trong pipeline → vẫn tv-history, thiếu ngày pipeline chưa kéo); `valuation_adjusted`
  (loại Vin) và `stocks_wide`/`shares` vẫn pipeline; tự doanh theo mã (VNDirect T+1) vẫn pipeline.

### Cache nguồn theo phiên bản (13/10/2026) — sự cố "kẹt ở 09/10"

**Sự cố**: từ 12/10 14:55 mọi dataset live-first lỗi `PermissionError: [WinError 5] Access is denied: ...\cache\src\<name>.parquet.tmp ->
...\<name>.parquet` ở `_write` (`os.replace`): Windows **không cho đè file đang bị tiến trình khác mở** — app Streamlit (cổng 8765) đang giữ
parquet (pyarrow/pandas đọc; cache_resource). Cache kẹt ở 2026-10-09 trong khi pipeline đã tới 12/10 → app laptop *và* app online (dùng bản
seed laptop đẩy lên Drive) đều hiện dữ liệu cũ; thêm nữa `_build_tv_merged` lấy hàng VN "từ ngày đầu nguồn trở đi" từ nguồn nên **hàng
tv-history mới hơn nguồn bị bỏ**. Đã sửa (`data_src.py`, `datalib.py`, `cloud_boot.py`):

- **Ghi theo phiên bản**: mỗi lần ghi là file **mới** `cache\src\<name>.<YYYYmmddHHMMSS>.parquet` (ghi `.tmp` rồi rename sang tên chưa tồn
  tại → không đụng file đang bị khoá; rename lỗi PermissionError hiếm → thử lại 5 lần/0,5 s), rồi cập nhật con trỏ `status.json[name]["file"]`,
  rồi **dọn bản cũ** (`_cleanup`: giữ tối đa `VERSIONS_KEEP = 2` bản, bản đang bị giữ thì bỏ qua — lần chạy sau dọn tiếp; `.tmp` bỏ dở > 10 phút
  cũng xoá; gọi sau mỗi bước `refresh_all` kể cả khi không ghi). Đĩa đầy/lỗi khác vẫn `_fail` như cũ.
- **`data_src.path(name)`** = file hiện hành (con trỏ trong status → thiếu thì `<name>.parquet` cũ → bản mới nhất theo mtime; cache theo mtime
  status.json). Mọi nơi lấy đường dẫn parquet đi qua hàm này: `read/mtime/is_live_first`, `datalib` (`_src_mt`, `_build_tv_merged`,
  `stock_src_ohlc`, `reg_path()` cho `insider` — REGISTRY vẫn ghi `insider.parquet` làm tên logic), `data_ext` (`src._path` giữ làm alias),
  `cloud_boot.src_current_files()`. Cache cũ chỉ có `<name>.parquet` vẫn đọc được.
- **Gộp giá** (`_build_tv_merged`): với mỗi mã, nguồn dùng trong **[ngày đầu, ngày cuối] của nguồn**; ngày **sau** đó mà tv-history có thì
  **giữ hàng pipeline** (giá điều chỉnh TradingView nối tiếp nguồn, chấp nhận lệch nhỏ nếu có sự kiện quyền) → ngày cuối hiển thị =
  max(nguồn, pipeline). `_merge_indices/_flows/_valuation/_sectors` vốn đã giữ hàng pipeline không có trong nguồn (kiểm tra: cắt nguồn về
  06/10 → bản gộp vẫn tới ngày cuối pipeline, 0 hàng pipeline sau 06/10 bị mất; tv gộp tới 09/10 = tv-history).
- **Drive** (`push_src_cache`): chỉ đẩy **bản hiện hành** từng dataset + `status.json`, rồi `rclone delete` bản cũ trên `app-cache/src`;
  `pull_src_cache(names=None)` (cloud lần đầu) đọc `status.json` trên Drive để kéo đúng file hiện hành; `pull_src_cache(names=["stock_daily"],
  newer_only=True)` chỉ kéo khi bản Drive có `last` mới hơn và chỉ thay mục status của dataset đó.
- Kiểm chứng 13/10 (server test 8778 giữ file mở + 1 tiến trình giữ file): `python data_src.py --only index_daily,flows_daily` OK, status
  `last=2026-10-12`, file mới `index_daily.20261013093209.parquet`…; chạy toàn bộ 35 s → 7/7 dataset `last=2026-10-12`; bản `<name>.parquet`
  cũ còn lại vì app 8765 vẫn giữ (xoá được sau khi app đó khởi động lại); app 8778 reload: Tổng quan/Hiệu suất/Dòng tiền/Định giá
  "Cập nhật lần cuối: 12/10/2026", bảng độ tươi Nguồn = live-first, không LỖI; Drive `app-cache/src` = 7 file phiên bản + status.json.
  **Lưu ý**: Streamlit tự nạp lại module khi sửa `data_src.py` → app đang chạy khởi động thêm thread nền (đã chặn bằng kiểm tra thread
  `data_src_bg` còn sống trong `start_background`).

### Giao dịch nội bộ — nguồn CafeF (09/10/2026) — thẻ **"Giao dịch nội bộ"** ở TTCK VN › Dòng tiền › CỔ PHIẾU

PV2 hỏi *"có thể kéo data về giao dịch người nội bộ trên DNSE không"* → DNSE Open API **không có** (docs chỉ market data / orders / accounts /
corporate-action). Nguồn thay thế đã kiểm chứng: **CafeF** `https://cafef.vn/du-lieu/Ajax/PageNew/DataHistory/GDCoDong.ashx?Symbol=FPT&StartDate=&EndDate=&PageIndex=1&PageSize=500`
(GET, JSON `{"Data":{"TotalCount","Data":[…]}}`, cần `curl_cffi` impersonate chrome + header `Referer https://cafef.vn/du-lieu/lich-su-giao-dich-fpt-6.chn`
+ `X-Requested-With: XMLHttpRequest`, 0,1–0,4 s/request). Phạm vi: **cổ đông nội bộ** (HĐQT, BĐH, BKS, KTT…), **người có liên quan** và **cổ đông lớn**;
gồm cả chuyển nhượng / thừa kế / ESOP / góp vốn — không chỉ khớp lệnh trên sàn. Công bố trễ **T+n ngày** sau khi kết thúc giao dịch.

- **Kéo** (`data_src.update_insider`, dataset `insider`, cột xem docstring `data_src.py`): `Symbol` rỗng không trả gì → gọi **từng mã**
  (`symbols_all()` 1.525 mã, ThreadPool 6, lỗi/429/5xx → sleep tăng dần rồi thử lại). Lần đầu kéo nền toàn bộ lịch sử: **1.419 mã có dữ liệu,
  67.830 bản ghi, 33 s, 0 lỗi** (09/10/2026). Sau đó tăng dần trong thread nền `start_background` (mỗi 30 phút gọi, nhưng **tối thiểu 2 h
  giữa 2 lần** — `INSIDER_MIN_GAP`, vì mỗi lần vẫn là 1.525 request): từng mã `StartDate = ngày công bố cuối cache − 7 ngày`.
  **Bẫy**: `StartDate`/`EndDate` là **MM/dd/yyyy** (không phải dd/MM) và lọc theo **PublishedDate**; CafeF **cập nhật kết quả tại chỗ**
  (RealBuy/RealSell/RealEndDate điền vào bản ghi đăng ký, PublishedDate giữ nguyên) → mã nào còn **đăng ký mở** (chưa có ngày thực hiện,
  ngày kết thúc ≥ hôm nay − 60 ngày) kéo lại từ ngày công bố của đăng ký đó. Dedup theo `(symbol, nguoi, ngay_dk_bd, kl_dk_mua, kl_dk_ban,
  ngay_cong_bo)` giữ bản mới nhất; bản "Đăng ký" cũ của cùng đăng ký đã có bản "Thực hiện" bị bỏ. Chạy tay:
  `python data_src.py --only insider` (toàn bộ) hoặc `--symbols FPT,HPG` (vài mã, tính lại giá trị cho cả bảng).
- **Cột dẫn xuất**: `loai` = *Đăng ký* (chưa có RealEndDate) / *Thực hiện*; `rong_thuc` = KL thực mua − bán (như nguồn);
  `kl_rong_tinh` = KL ròng **đã sửa lỗi nhập thừa chữ số** của CafeF theo KL trước/sau (DLR 11/2025 "mua 1.630.016.300 cp" nhưng KL sau
  16.300; RCC "bán 40.961.250" nhưng KL trước 6,24 triệu → sau 1,28 triệu; 574 bản ghi được sửa); `gia_tri_uoc` (tỷ) = `kl_rong_tinh` ×
  **giá đóng cửa ngày kết thúc giao dịch** (`stock_daily` live-first, phiên gần nhất ≤ ngày, tối đa 10 ngày; NaN nếu |KL| > số CP lưu hành
  `vn_screener_meta` hoặc > 2 tỷ cp, hoặc trước 2012 không có giá Entrade — 9.245 bản ghi cũ). Lưu ý giá Entrade giai đoạn xa có thể đã điều chỉnh
  (SAB 12/2017: 85.120 đ, thực tế ~320.000 đ) → giá trị ước các thương vụ cũ thấp hơn thực.
- **Thẻ** (`pages_ck.dong_tien`, key `noi_bo`, toggle **Chế độ**): *Toàn thị trường* — cột mua ròng nội bộ theo ngày thực hiện (cam mua / xám bán,
  gộp phiên/tuần/tháng) + luỹ kế trong kỳ; **Top 15 mua ròng / bán ròng** theo mã trong kỳ (giá trị, KL, số GD, giao dịch lớn nhất);
  **Đăng ký đang chạy** (đăng ký có KL, chưa có kết quả, ngày kết thúc ≥ hôm nay − 3, sắp theo ngày kết thúc, giá trị ước theo giá gần nhất,
  link CafeF); 3 nút CSV. *Theo mã* — ô chọn mã → cột mua/bán thực hiện theo tháng + bảng lịch sử công bố (người, chức vụ, liên quan, ĐK mua/bán,
  thực hiện, KL sau, tỷ lệ, link CafeF) + CSV. Deep-link `?trang=ttck/vn/dong-tien&noibo=ma` mở sẵn chế độ Theo mã.
  Bảng còn thấy ở **Kho dữ liệu** (dataset `insider`, REGISTRY) và **Xuất Excel** (2 bảng "Giao dịch nội bộ…"). Ảnh: `design\screens\15-giao-dich-noi-bo.png`
  (server 8774, cache ấm: dữ liệu thẻ 0,4 s, trang Dòng tiền ~4 s).
- **Chưa chắc**: 106 mã không có bản ghi (mã mới/UPCOM ít công bố); giá trị toàn thị trường bị chi phối bởi vài thương vụ chuyển nhượng lớn
  (VIC 12/2025 +53 nghìn tỷ, SSH 10/2025 +31,5 nghìn tỷ, HVN→SCIC 9/2025 +29,7 nghìn tỷ) — nên xem *Top 15* hơn là tổng; cùng 1 đợt ESOP CafeF
  đăng mỗi người 1 bản ghi (không trùng); bản ghi "liên quan" không có KL/ngày (2.159 dòng `ngay_dk_bd` rỗng) vẫn giữ trong bảng nhưng không vào chart.

### BCTC mới công bố — tab Tin tức › Báo cáo tài chính mới (13/10/2026) — PV2: "scan Vietstock hoặc CafeF cho BCTC mới"

Dataset `bctc_congbo` (REGISTRY, file pipeline `BCTC_ROOT\bctc-scan\data\bctc_congbo.csv`, bước **bctc-scan** AM 10:30 + PM 18:30 trên cloud;
công cụ + khảo sát nguồn: `D:\bctc\bctc-scan\README.md`, `NGUON.md`). Nguồn chính **CafeF** `FileBCTC.ashx?Symbol=&Type=1&Year=` (theo từng mã,
1.559 mã × 1–2 năm ≈ 1–2 phút, ngày đăng suy từ ObjectId), dự phòng Vietstock `data/GetDocument type=1`. HOSE (`api.hsx.vn mediafiles/5/{secOrgId}`)
và HNX (`NextPageTinCPNY_CBTCPH`) đã có endpoint, chưa dùng.
- `pages_khac._bctc_moi`: `_bctc_df` (cache theo mtime) bỏ trùng chéo nguồn theo (mã, kỳ, loại, phạm vi) giữ bản sớm nhất. Kỳ gần nhất
  `_ky_hien_hanh` = quý vừa kết thúc (13/10 → 2026Q3); mẫu số = số mã mỗi sàn trong `vn_screener_meta` (1.233). Bảng HTML tự dựng
  (`_bctc_html`, class `gn-tbl`, link PDF mở tab mới, tối đa 400 dòng — tải CSV/Excel để lấy đủ). `period_dates` thêm **1W**.
- Streamlit Cloud: `cloud_boot.APP_DATA` nhận mục dạng `"<hub>/<thư mục>"` (`bctc/bctc-scan`) → kéo về `<base>/bctc/...` (= `BCTC_ROOT`).
- Ảnh: `design\screens\20-bctc-moi.png` (server 8779). Số liệu 13/10/2026: 10.381 file / 1.463 DN trong 400 ngày; 2026Q3 mới 4 DN.

## Giải phẫu 1 thẻ (`ui_genea.card`)

```
Tiêu đề (H3)  đơn vị nhạt  (?)                       [chip đối tượng · pills góc phải]
[1M 3M 6M YTD 1Y 3Y 5Y All]  [từ ngày] [đến ngày]     [toggle Nến|Đường …]  [⤓ CSV] [⤓ Excel] [⧉ Ảnh*]
(legend) ──── biểu đồ Plotly cao 380 ────
Cập nhật lần cuối: dd/mm/yyyy · ghi chú kỳ
```

- Period + 2 ô ngày nhớ theo `key` của thẻ trong `st.session_state` (`per_<key>`, `d0_<key>`, `d1_<key>`); bấm period
  đặt lại 2 ô ngày, sửa ngày thì period về trống.
- Chart: template Plotly `genea` (nền trong suốt, lưới `#ece8e4`, chữ trục 11px `#8c8c8c`, bảng màu cam/nâu/xám,
  nến xanh `#12965a` / đỏ `#e23b3b`, KL soft, legend trên, số kiểu VN `1.234,5`).
- Bảng %: `html_pct_table` (Mã đậm + tên nhỏ, % canh phải xanh/đỏ, "—" khi thiếu) hoặc `st.dataframe`.

## Cấu trúc module

```
app  app.py          khung trang: header ◆ Market Data + chip "Nguồn dữ liệu: N bộ", cây NAV 3 cấp, ?trang=, gọi module trang
  ui_genea.py     tokens + CSS, nav(), card() / Card (chart, table, empty, export), template Plotly, fig_line/bars/stack/
                  hbar/candle/treemap/group_bars/band/bubble, fmt_vn, html_pct_table, kpi_strip
  data_ext.py     dữ liệu bổ sung trên datalib: OHLC VN (cache parquet), hiệu suất ngành/mã 1D…5Y, GTGD theo nhà đầu tư,
                  treemap, ngũ phân vị, TPCP spot/snapshot, CAR, NSNN niên giám, VSDC
  data_live.py    đọc parquet realtime-lab\data\<ngày>\ (retry + fallback) → overlay hàng hôm nay (with_live, ov_*), live_state,
                  trạng thái/bật/tắt bộ thu (trang Live + pages_live.py đã bỏ 09/10/2026)
  data_src.py     lớp nguồn LIVE-FIRST: Entrade/VNDirect/EOD bộ thu + CafeF (giao dịch nội bộ) → cache\src\*.parquet, thread nền cập nhật tăng dần,
                  source_status(); datalib.load/tv gộp (xem mục "Nguồn live-first")
  pages_ck.py     TTCK Việt Nam: hieu_suat · dong_tien · dinh_gia · nha_dau_tu
  pages_vimo.py   Vĩ mô VN (9 navtab) + thế giới (4)
  pages_khac.py   Tổng quan · Kho dữ liệu (+ khối Bộ thu real-time) · Xuất Excel · CK thế giới · Trái phiếu (3 navtab) · Tin tức
  datalib.py      LỚP DỮ LIỆU: REGISTRY 22 dataset (+ gộp nguồn live-first; `insider` chỉ có parquet cache\src), cache, độ rộng, MA, ngành, GTGD, flows, bonds, NSO, tm()
  app_legacy.py   giao diện cũ (Bloomberg, Altair, xuat_excel.py) — không sửa
  xuat_excel.py   chỉ app_legacy dùng (xuất data + chart Excel kiểu Altair)
  design\         genea-ui-spec.md (spec), screens\*.png (ảnh chụp), screens\chup.sh (chụp lại bằng headless Chrome)
  cache\          parquet cache, xoá được, tự dựng lại
```

## Thêm 1 thẻ mới

```python
with ui.card("Tên thẻ", "đơn vị", help="giải thích ?", key="ten_the",
             chips=["A", "B"], chip_default="A",            # tuỳ chọn, pills góc phải (chip_multi=True cho đa chọn)
             toggles={"Kiểu": ["Nến", "Đường"]},            # tuỳ chọn, segment bên phải hàng điều khiển
             periods=ui.PERIODS, default="1Y") as c:        # PERIODS_MACRO cho chuỗi tháng/quý
    d = c.cut(dl.ham_nao_do())                              # cắt theo c.d0 / c.d1; c.chip, c.toggle["Kiểu"]
    c.chart(ui.fig_line(d, "đơn vị"), d, ten="ten file")    # tự thêm nút CSV/Excel + "Cập nhật lần cuối"
```
Không có dữ liệu: `ui.card_empty("Tên", "đơn vị", "ghi chú nguồn dự kiến", key=...)`. Thêm dataset mới: 1 dòng trong
`REGISTRY` (datalib.py) → Kho dữ liệu, chip nguồn, bảng độ tươi tự có.

## Ghi chú số liệu

- **GTGD** lấy từ `indices-master.value` (VCI `accumulatedValue`, triệu VND → tỷ).
  Phiên nào VCI chưa có thì bù bằng `close × KL` từng mã (TradingView) — cột `Nguồn`
  ghi rõ dòng nào là ước tính.
- Phiên **đang giao dịch** được tách riêng (cột `Phiên`): KPI ở trang Tổng quan luôn
  dùng phiên đã đóng cửa, số intraday chỉ hiện ở dòng thông báo.
- **Chỉ số ngành / vốn hoá nhóm** tính lại theo đúng kỳ đang xem (rổ cổ phiếu có giá
  ở cả đầu và cuối kỳ). Nếu cố định rổ từ một mốc xa thì các mã lên sàn sau (VHM, VPL…)
  bị loại khỏi cả chuỗi và hiệu suất ngành sai.
- **Nhóm quy mô** (top 30 / 31-100 / còn lại) là xấp xỉ theo thứ hạng vốn hoá HOSE
  cuối kỳ, không phải rổ chính thức VN30/VNMidcap/VNSmallcap (4 chỉ số đó vẽ riêng).
- Giá là **giá điều chỉnh** TradingView, nên MA và hiệu suất không gãy vì chia tách.
- **Tăng trưởng EPS** dùng `eps_index` (EPS quy về **điểm chỉ số**, đã chia divisor) nên so
  sánh được theo thời gian; `ln_ttm` là tổng lợi nhuận sau thuế 12 tháng của rổ, nhạy với
  thay đổi cấu phần rổ. Tăng trưởng tính **đúng ngày cùng kỳ năm trước**, không phải
  `shift(250)`. Nguồn valuation-wide có vài **điểm gai 1 ngày** (VN30 ln_ttm 03/11/2025 vọt
  gấp đôi rồi về ngay) → `datalib.despike()` bỏ điểm lệch >30% so với cả điểm trước lẫn sau;
  bước nhảy thật (đổi rổ) vẫn giữ vì nó kéo dài.
- **Trái phiếu — phạm vi dữ liệu**: HNX CBIS chỉ có **phát hành riêng lẻ trong nước**, khớp
  VBMA gần tuyệt đối (2023: 309.138 vs 309.229 tỷ · 2024: 435.704 vs 435.704 · 2025: 574.557 vs
  574.556). Con số VBMA hay được trích (2024: 468.618 tỷ, 2025: 629.910 tỷ) **cộng thêm ra công
  chúng** — app không có từng lô, lấy tổng năm từ báo cáo thường niên VBMA (`datalib.VBMA_NAM`).
- **Trái phiếu — 2 lỗi dữ liệu nguồn đã sửa trong `datalib.bonds_clean()`**: (1) 23 lô **USD**
  bị nhân mệnh giá USD như VND nên gần bằng 0 → quy đổi theo tỷ giá bình quân tháng phát
  hành (2025: 875 triệu USD ≈ 23.000 tỷ, khớp VBMA quốc tế); (2) 5 lô **VietBank 2020** nhập
  lãi suất dạng điểm cơ bản (520–800) → chia 100.
- **Ngành trái phiếu** gán theo tên tổ chức + hệ sinh thái (`datalib.phan_nganh_tp`), chia 9
  nhóm như VBMA. Đối chiếu riêng lẻ 2024: ngân hàng 64,4% (VBMA 64,4%), BĐS 22,0% (21,9%);
  2025: 64,1% (64,1%), 24,0% (25,6%). Lãi suất BQ riêng lẻ 2024 7,24% (VBMA 7,2%), 2025 7,40%
  (7,4%).
- **Trái phiếu**: nguồn là `bond-pivot\data\processed\market_issuance_timeline.csv`
  (toàn thị trường, HNX CBIS), không phải file riêng của từng CTCK. Cột `ctck_bao_lanh`
  đi kèm `do_tin_cay`: *cao/khá* lấy từ PDF công bố, *proxy* chỉ suy từ tổ chức lưu ký —
  nên bảng xếp hạng CTCK mặc định chỉ lấy *cao/khá*.
- **Vĩ mô** đọc từ `transmission-fetcher\transmission-wide.csv` (180 chuỗi, đã gộp theo
  `series_id`) + `nso-fetcher\nso_monthly_master.csv` (CPI, XNK, IIP, bán lẻ, FDI của Cục Thống kê, 2023+) + `nso-fetcher\nso_master.csv` (niên giám PX-Web, tab Niên giám NSO) + `macro-fetcher\macro_vn_master.csv` (IMF: chỉ còn chỉ số CPI mức, dự trữ, lịch sử trước 2023). Phải dùng bản *wide* vì SBV đổi cách
  viết tên chuỗi giữa chừng (`LNH binh quan qua dem` → `LNH binh quan Qua đêm`) làm 1 chỉ tiêu
  bị tách thành 2 dòng trong file long; `series_id` thì không đổi. Tên hiển thị tiếng Việt lấy
  từ `datalib.TM_TEN`.
- **Widget TradingView miễn phí không nhúng được mã Việt Nam và phần lớn chỉ số**
  (SPX, DJI, N225…). Vì vậy chart VN dùng `dchart.vndirect.com.vn` — cùng nền TradingView,
  dữ liệu VN, cho nhúng. Nếu khung nhúng trống thì trình duyệt đang chặn iframe: bấm link
  *“Mở trong tab mới”* ngay dưới biểu đồ.

## Chạy trên Streamlit Community Cloud (12/10/2026)

Hướng dẫn bấm-deploy từng bước: `D:\cloud-deploy\HUONG-DAN-STREAMLIT-CLOUD.md` (share.streamlit.io → repo Data-System, main file
`market-data/app/app.py`, Python 3.12, 1 secret `RCLONE_CONF` = base64 `rclone.conf`). Cơ chế:

- **`cloud_boot.py`** chạy đầu `app.py` (sau `st.set_page_config`, trước `import datalib`). Cloud = có `st.secrets["RCLONE_CONF"]`
  hoặc env `STREAMLIT_CLOUD=1` **và** `MD_ROOT` chưa có dữ liệu local (laptop: `boot()` trả False, không làm gì; `CLOUD_BOOT=0` tắt hẳn).
  Khi cloud: tải rclone Linux về `~/.local/bin` (Windows dùng bản winget để test), ghi `~/.config/rclone/rclone.conf` từ secret
  (0600), kéo `APP_DATA` (chỉ file app đọc: index-fetcher 5 file + raw 5, market-valuation 8, transmission 2, nso 3, macro 2, vsdc 1,
  bond-pivot `data/processed/**`, + `app-cache/src` cache live-first) về `MD_ROOT` (mặc định `/tmp/pipeline-data/market-data`),
  đặt env `MD_ROOT / SHIP_ROOT / BCTC_ROOT / RT_ROOT (= repo market-data/realtime-lab) / APP_CACHE / SRC_CACHE`, chép code phụ
  (`bond-pivot/scripts`, `market-valuation/*.py`) từ repo, dựng sẵn 3 parquet giá, ghi marker `.cloud_boot.json`; `st.status` tiến độ
  lần đầu; thread nền `rclone copy` lại mỗi 30 phút (`CLOUD_REFRESH_SEC`). `rclone_cmd()` / `remote()` dùng chung cho `data_live`
  (realtime/<ngày>). Chạy tay không cần Streamlit: `STREAMLIT_CLOUD=1 RCLONE_CONF=<b64> MD_ROOT=<trống> python cloud_boot.py --pull`.
- **`requirements.txt`** (thư mục app) = thư viện cho Streamlit Cloud; `.streamlit/config.toml` theme có cả ở gốc repo cloud-deploy.
- **Laptop → Drive**: thread nền `data_src` sau mỗi lần `refresh_all()` gọi `cloud_boot.push_src_cache()` đẩy bản parquet **hiện hành**
  của từng dataset + `status.json` lên `gdrive:pipeline-data/market-data/app-cache/src` (xoá bản cũ trên Drive; tắt: `SRC_CACHE_PUSH=0`)
  → cloud mở lần đầu có ngay `stock_daily` 3,5 triệu dòng, không kéo nền 1.525 mã Entrade trên máy 1 GB.
- **Cloud tự làm mới (13/10/2026)** — không chỉ dựa seed: `app.py` vẫn gọi `src.start_background()` (chỉ `APP_NO_BG=1` mới tắt; cloud_boot
  **không** đặt biến này). Trên cloud thread nền (`data_src._bg_loop`, 30 phút) gọi `refresh_all(only=LIGHT)` với **6 bộ nhẹ**
  `index_daily, flows_daily, valuation_daily, sectors_tail, foreign_stocks_tail, insider` kéo thẳng từ nguồn; **chỉ `stock_daily`** (nặng,
  3,5 triệu dòng) dựa seed: mỗi vòng `pull_src_cache(names=["stock_daily"], newer_only=True)` kéo lại từ Drive khi laptop đã đẩy bản có
  ngày cuối mới hơn (laptop đẩy sau mỗi `refresh_all`). Ghi đè: `SRC_BG_ONLY=all` (cloud tự kéo cả stock_daily) hoặc danh sách
  `SRC_BG_ONLY=index_daily,flows_daily`. Trạng thái trong `status.json["_run"]`: `pushed` / `push_error` (laptop), `seed_pulled` /
  `seed_files` / `seed_error` (cloud).
- **RAM (vì cloud ~1 GB)** — đo trên laptop bằng psutil RSS tiến trình streamlit (Windows, gồm phần allocator giữ lại), mở lần lượt
  Tổng quan → Hiệu suất → Dòng tiền → Định giá → Vĩ mô, `APP_NO_BG=1` (tắt thread live-first để đo sạch):

  | | trước 12/10 | sau |
  |---|---|---|
  | đỉnh RSS 5 trang | **2.248 MB** (Dòng tiền) | **1.017 MB** |
  | RSS thường trú sau 5 trang | 1.325 MB | 923 MB |
  | từng trang (đỉnh / thường trú) | TQ 1.048/703 · HS 1.308/987 · DT 2.248/1.215 · ĐG 1.231/1.207 · VM 1.355/1.325 | TQ 914/504 · HS 811/594 · DT 1.017/819 · ĐG 829/811 · VM 923/923 |
  | thread nền `update_stock_daily` 30 phút/lần | concat + dedup + ghi lại 3,5 triệu dòng (~+1 GB) | không phiên mới → chỉ đọc 3 cột, không ghi |
  | giả lập cloud (kéo Drive + dựng cache + trang đầu) | — | đỉnh 1.168 MB, sau 5 trang 1.091 / thường trú 930 |

  Đã sửa (chữ ký hàm / cột trả về giữ nguyên): `load_tv` + `load_tv_merged` bỏ `st.cache_data` (parquet trên đĩa là cache; trước đây
  giữ 2 bản 3,5 triệu dòng thường trú + copy mỗi lần gọi); CSV→parquet bằng pyarrow theo khối (`tv_csv_to_parquet`, đỉnh ~400 MB thay
  vì ~700); `price_matrix` → `_price_matrix_full` **`st.cache_resource`** 1 bản từ 2015 (`max_entries=1`), cắt theo `since`;
  `_foreign_stocks` 5 triệu dòng → `cache_resource` + float32 + dựng bằng pyarrow theo row group (~200 MB thay vì ~330 + copy 500 MB
  mỗi lần gọi, đỉnh dựng 587 thay vì 2,5 GB); OHLC từng mã đọc parquet bằng bộ lọc pyarrow (`data_ext._ohlc_one`) thay vì giữ 3,3 triệu
  dòng; `_build_tv_merged` ghép theo nhóm 200 mã + `ParquetWriter` (kết quả y hệt, kiểm tra diff = 0); `data_src.read(columns=)`,
  `_write` so sánh bằng metadata parquet; `freshness` dùng `tv_meta()`; `insider` `_last_close` chỉ đọc 3 cột 60 ngày.
  `cloud_boot.trim_memory()` (gc + `malloc_trim` Linux + pool pyarrow) gọi cuối mỗi lần render trên cloud.
  **Chưa chắc**: số trên là RSS Windows (mimalloc/CRT giữ lại bộ nhớ đã free); Linux glibc + jemalloc (decay 0) thường trả về tốt hơn
  nhưng chưa đo trên Streamlit Cloud thật; nếu bị OOM xem mục 7 hướng dẫn.
- Kiểm chứng giả lập (12/10): kéo lần đầu **556 MB / 64 file / 62 s**, trang Tổng quan sẵn sàng sau 81 s, 5 trang chính 6–11 s/trang,
  không traceback, nhãn nguồn live-first/pipeline đúng; ảnh `design\screens-cloud-boot.png` (+ `17-cloud-boot-dong-tien.png`),
  script `design\screens\chup_cloud_boot.py`. `APP_NO_BG=1` tắt thread live-first (đo RAM / test).
