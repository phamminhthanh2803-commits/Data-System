# -*- coding: utf-8 -*-
"""data_manifest.py — BAN DO DU LIEU cua pipeline: thu muc nao moi buoc doc/ghi, ai la chu (cloud hay laptop),
thu muc nao len Google Drive (07/10/2026).

Quy uoc Drive:  gdrive:pipeline-data/<hub>/<thu-muc>  lap y cau truc D:\\  (hub = market-data | shipping | hah).
  - Code (.py/.md/.ps1/.bat/logs) KHONG len Drive (o repo GitHub); Drive chi giu data (CSV/parquet/json/xlsx/pdf...).
  - Moi thu muc co 1 CHU duy nhat duoc ghi toan bo: cloud (GitHub Actions) hoac laptop. Ben kia chi doc, hoac chi ghi
    vai file liet ke ro (cloud_up_include / laptop_up_include) de 2 ben khong ghi de nhau.
  - bond-pivot: cloud la chu (buoc bonds hang ngay, Market AM). Laptop chi keo data/processed ve (APP_FOLDERS, 29/12/2026) vao
    D:\\market-data\\bond-pivot qua junction D:\\pipeline-data\\market-data\\bond-pivot. File khai tay (config/*, data/spv_parent_map.csv,
    data/press_arranger.csv) sua o laptop thi PHAI chep len Drive, vi ban tren Drive de len ban trong repo khi cloud chay.
  - cangvu-hcm: laptop la chu (Cang vu TP.HCM chan IP nuoc ngoai); cloud chi ghi 3 file enriched (vessel_enrich.py).
  - market-valuation: cloud la chu; laptop chi ghi valuation-region-master/wide.csv (IDX + Bursa bi Cloudflare chan IP My).
  - port-tracker (09/10/2026): cloud la chu store/ (parquet theo cang vu/thang); 2 duong dan HCM (laptop_only) chi laptop ghi, cloud khong sync.
  - realtime (12/10/2026): bo thu DNSE/SSI tren GitHub Actions (realtime-sang/chieu.yml) tu day 8 parquet/ngay len thu muc Drive RIENG
    gdrive:pipeline-data/realtime/<YYYY-MM-DD>/ (dnse_stream.py --push-every, khong qua sync_data up). Laptop: app/data_live.py tu keo
    moi 60 s khi bo thu local khong chay; `sync_data.py app` chi keo ngay gan nhat (APP_REALTIME_DAYS) ve RT_ROOT\\data\\<ngay>.

    python data_manifest.py            # in bang thu muc + buoc
    python data_manifest.py --size     # uoc dung luong tung thu muc se len Drive (doc tu D:\\), canh bao neu > 4 GB
"""
from __future__ import annotations

import fnmatch
import os
import sys
from dataclasses import dataclass, field

HUB_ENV = {"market-data": "MD_ROOT", "shipping": "SHIP_ROOT", "bctc": "BCTC_ROOT", "hah": "HAH_DIR", "realtime": "RT_ROOT",
           "bat-dong-san": "BDS_ROOT"}
LAPTOP_DATA = {"market-data": "D:/pipeline-data/market-data", "shipping": "D:/pipeline-data/shipping", "bctc": "D:/bctc",
               "hah": "D:/pipeline-data/hah", "realtime": "D:/market-data/realtime-lab",
               "bat-dong-san": "D:/bat-dong-san"}   # cay du lieu laptop (mo hinh cloud);
               # bctc van la goc (nganh-ck Excel); realtime = RT_ROOT cua app (data_live.py), app doc RT_ROOT/data/<ngay>
HUB_SRC = {"market-data": "D:/market-data", "shipping": "D:/shipping", "bctc": "D:/bctc",
           "hah": "D:/Database/Logistics/HAH", "realtime": "D:/market-data/realtime-lab",
           "bat-dong-san": "D:/bat-dong-san"}   # nguon goc tren laptop (seed lan dau); bat-dong-san: app bds-tracker doc thang goc
DRIVE_LIMIT_MB = 4000

# loai tru CHUNG moi thu muc (code + log + tam): rclone filter, ap dung ca 2 chieu
CODE_EXCLUDE = ["*.py", "*.pyc", "__pycache__/**", "*.md", "*.ps1", "*.bat", "*.js", ".gitignore", "logs/**", "*.log",
                "*.tmp", "*.bak", "*.err", "desktop.ini", "Thumbs.db"]


@dataclass
class Folder:
    hub: str
    path: str                              # tuong doi hub ("" = chinh hub, vd hah)
    owner: str = "cloud"                   # 'cloud' | 'laptop': ben duoc rclone sync toan bo thu muc len Drive
    drive: bool = True                     # False: khong len Drive (bond-pivot)
    exclude: list = field(default_factory=list)      # them vao CODE_EXCLUDE (rclone pattern, tuong doi thu muc)
    include: list | None = None            # chi dong bo cac file nay (hah)
    cloud_up_include: list = field(default_factory=list)    # owner=laptop: file cloud van duoc ghi (rclone copy)
    laptop_up_include: list = field(default_factory=list)   # owner=cloud: file laptop van duoc ghi (rclone copy)
    laptop_only: list = field(default_factory=list)         # owner=cloud: duong dan CHI laptop ghi; cloud khong sync (khong ghi de/xoa)
    remote_path: str | None = None         # duong dan Drive rieng (realtime -> gdrive:pipeline-data/realtime, khong theo <hub>/<path>)
    seed: bool = True                      # False: `sync_data.py seed` bo qua (realtime: cloud tu day)
    note: str = ""

    @property
    def key(self) -> str:
        return f"{self.hub}/{self.path}" if self.path else self.hub

    def local_root(self) -> str:
        # Laptop (Windows, khong CLOUD=1) ma chua dat env -> D:\pipeline-data\<hub>, KHONG BAO GIO la cay goc D:\<hub>
        # (07/10/2026: chay `sync_data.py app` tay khong env da copy Drive de len D:\shipping goc - vo hai nhung sai y).
        base = os.environ.get(HUB_ENV[self.hub])
        if not base:
            base = HUB_SRC[self.hub] if (os.environ.get("CLOUD") == "1" or os.name != "nt") else LAPTOP_DATA[self.hub]
        return os.path.normpath(os.path.join(base, self.path)) if self.path else os.path.normpath(base)

    def src_root(self) -> str:
        return os.path.normpath(os.path.join(HUB_SRC[self.hub], self.path)) if self.path else os.path.normpath(HUB_SRC[self.hub])

    def remote(self, base: str) -> str:
        if self.remote_path is not None:
            return f"{base}/{self.remote_path}"
        return f"{base}/{self.hub}/{self.path}" if self.path else f"{base}/{self.hub}"


FOLDERS: dict[str, Folder] = {f.key: f for f in [
    # ---------------- market-data (cloud la chu)
    Folder("market-data", "market-valuation", laptop_up_include=["valuation-region-master.csv", "valuation-region-wide.csv"],
           note="P/E P/B VN + khu vuc; laptop chi ghi 2 file region (IDX/Bursa)"),
    Folder("market-data", "index-fetcher", note="chi so, khoi ngoai, tu doanh, ICB, tv-history (229 MB), raw/vci_foreign ~440 MB"),
    Folder("market-data", "transmission-fetcher", exclude=["cbtt/**", "sbv_cache/**", "_archive/**", "transmission.xlsx"],
           note="ty gia -> lai suat -> thanh khoan; bo cbtt (811 MB PDF, cong cu rieng) + sbv_cache (backfill)"),
    Folder("market-data", "sbv-fx-ops", note="15/11/2026: swap/forward/giao ngay NHNN trich tu tin bao; data/text = kho than bai (vai MB)"),
    Folder("market-data", "nso-fetcher", note="NSO PX-Web + Bieu so lieu thang (monthly-reports 134 MB, parse lai moi tuan)"),
    Folder("market-data", "macro-fetcher"),
    Folder("market-data", "vsdc-accounts"),
    # 21/10/2026: ban trinh bay dung san cho app Market Data (app/present_market.py, buoc md-present cuoi AM / PM / EOD) ~190 MB:
    # ma tran gia, do rong, GTGD uoc, tv-live, OHLC VN, khoi ngoai theo ma -> app Streamlit Cloud chi doc parquet nay (het RAM 1 GB)
    Folder("market-data", "present", seed=False,
           note="ban trinh bay app Market (px/breadth/turnover_est/tv-live/tv-ohlc-vn/fs parquet + meta.json); cloud dung, khong seed"),
    # cache live-first cua app (data_src.py) tren Drive: CHI DOC o day (buoc md-present AM/PM keo gia + khoi ngoai hom nay).
    # Ghi do data_src.py --push (laptop + market-eod.yml) tu quan ly ban theo phien ban -> owner laptop + khong STEP 'rw' nao
    # => sync_data KHONG bao gio day len / xoa thu muc nay.
    Folder("market-data", "app-cache/src", owner="laptop", seed=False,
           note="cache live-first app (stock_daily, foreign_stocks_tail...): data_src --push ghi, sync_data chi keo ve (md-present)"),
    Folder("market-data", "bond-pivot", exclude=["data/raw/pdfs/**", "logs/**", "tessdata/**", "output/**"],
           note="13/10/2026: cloud chay buoc bonds HANG NGAY (Market AM); Drive = data/processed + data/raw/pdf_text (cache OCR 25 MB)"
                " + ca_bundle + config (~90 MB); PDF tai ve xoa sau OCR nen khong len Drive"),
    # ---------------- bctc (13/10/2026): quet BCTC moi cong bo - cloud la chu; laptop (D:\bctc\bctc-scan) chi nhan ban qua `sync_data.py app`
    Folder("bctc", "bctc-scan", exclude=["pdf/**"],
           note="BCTC moi cong bo (CafeF, du phong Vietstock): data/bctc_congbo.csv + parquet; pdf/ (tai tay --download) o lai may"),
    # ---------------- shipping
    Folder("shipping", "VHBS-ConTex"),
    Folder("hah", "", include=["haian-schedule-master.csv", "haian-portcalls.csv", "haian-voyages.csv", "haian-schedule.csv"],
           note="lich tau HAH (D:/Database/Logistics/HAH): chi 4 CSV, bo xlsx/pdf/ps1/js"),
    Folder("shipping", "cangvu-haiphong", exclude=["raw/**"], note="raw/ (392 MB HTML cache) o lai laptop; data/ 81 MB"),
    Folder("shipping", "cangvu-hcm", owner="laptop", exclude=["raw/**"],
           cloud_up_include=["data/cvhcm_calls_enriched.csv", "data/cvhcm_monthly_operator.csv", "data/cvhcm_monthly_terminal.csv"],
           note="laptop cao (IP VN); cloud chi ghi 3 file enriched tu vessel_enrich.py"),
    Folder("shipping", "cangvu-toanquoc", exclude=["khao-sat/**"]),
    Folder("shipping", "vessel-itinerary"),
    Folder("shipping", "vimawa-sanluong", exclude=["downloads/**"], note="17/10/2026: data/ + raw/ (file goc + cache OCR ~38 MB)"),
    Folder("shipping", "port-tracker", exclude=["cache/**", "*.sqlite", "*.sqlite-wal", "*.sqlite-shm"],
           laptop_only=["store/events/HCM/**", "store/days/HCM.csv"],
           note="kho chia se store/ (parquet 1 cang vu x 1 thang, ~50 MB) cua app Port Tracker: cloud keo 11 cang vu, laptop keo TP.HCM"),
    Folder("shipping", "Alibra-scraper"),
    Folder("shipping", "BCTI-scraper"),
    # ---------------- bat-dong-san (17/10/2026): kho store/ cua scraper batdongsan.com.vn. Thu 17/10 22:19 tu GitHub Actions (IP My):
    # 8/8 request bi Cloudflare chan (bds-am.yml run 39044473983) -> LAPTOP la chu, task "BDS AM" 07:30 chay tren D:\bat-dong-san goc;
    # Drive chi co ban seed 17/10 (khong cap nhat), cloud (workflow_dispatch de thu lai) khong duoc ghi de. Khong nam trong APP_FOLDERS
    # vi app bds-tracker doc thang kho goc (keo Drive ve se de ban cu len ban moi cua laptop).
    Folder("bat-dong-san", "batdongsan-projects/store", owner="laptop", exclude=["*.tmp"],
           note="du an BDS (laptop cao, IP VN): projects/geo_projects/project_changes.parquet + listing_stats/<thang>.parquet + runs.csv ~10 MB"),
    # ---------------- realtime (12/10/2026): thu muc Drive rieng realtime/<YYYY-MM-DD>/, cloud (dnse_stream --push-every) la chu
    Folder("realtime", "data", remote_path="realtime", seed=False, exclude=["*.duckdb", "*.duckdb.wal", "*.tmp"],
           note="8 parquet/ngay cua bo thu DNSE/SSI tren GitHub Actions; app keo ngay gan nhat (data_live.py 60 s / sync_data app)"),
]}

# file index-fetcher ma cac buoc KHAC (valuation, nganh-ck) can doc - khong keo raw/vci_foreign 1.600 file
IDX_SMALL = ["indices-master.csv", "flows-master.csv", "fx-master.csv", "tv-history.csv", "raw/vn_screener_meta.csv",
             "raw/vn_icb_vci.csv"]

# buoc md-present (app/present_market.py): gia tv-history + khoi ngoai theo ma (Vietcap parquet + VNDirect CSV) + meta san/nganh
IDX_PRESENT = ["tv-history.csv", "raw/vn_screener_meta.csv", "raw/vn_icb_vci.csv", "raw/vn_foreign_stocks_vci.parquet",
               "raw/vn_foreign_stocks_20*.csv"]
SRC_PRESENT = ["status.json", "stock_daily*.parquet", "foreign_stocks_tail*.parquet"]   # app-cache/src: gia + khoi ngoai live-first

# buoc -> [(thu muc, 'r'|'rw', include hoac None)]  (ten buoc = Step.name trong run_slot.py cua tung hub)
STEP_FOLDERS: dict[str, list] = {
    # market-data AM
    "valuation-vn":     [("market-data/market-valuation", "rw", None), ("market-data/index-fetcher", "r", IDX_SMALL)],
    "macro-vn":         [("market-data/macro-fetcher", "rw", None)],
    "nso":              [("market-data/nso-fetcher", "rw", None)],
    "nso-monthly":      [("market-data/nso-fetcher", "rw", None)],
    "bonds":            [("market-data/bond-pivot", "rw", None)],
    "vsdc-accounts":    [("market-data/vsdc-accounts", "rw", None)],
    "indices":          [("market-data/index-fetcher", "rw", None)],
    # market-data PM
    "transmission":     [("market-data/transmission-fetcher", "rw", None), ("market-data/macro-fetcher", "r", None),
                         ("market-data/index-fetcher", "r", IDX_SMALL)],
    "sbv-fx":           [("market-data/sbv-fx-ops", "rw", None),
                         ("market-data/transmission-fetcher", "r", ["transmission-master.csv"])],
    "flows":            [("market-data/index-fetcher", "rw", None)],
    "foreign-stocks":   [("market-data/index-fetcher", "rw", None)],
    "foreign-vci":      [("market-data/index-fetcher", "rw", None)],
    "prop-stocks":      [("market-data/index-fetcher", "rw", None)],
    "icb-vci":          [("market-data/index-fetcher", "rw", None)],
    "indices-vn":       [("market-data/index-fetcher", "rw", None)],
    "tvhistory":        [("market-data/index-fetcher", "rw", None)],
    "valuation-region": [("market-data/market-valuation", "rw", None), ("market-data/index-fetcher", "r", IDX_SMALL)],
    "tradingview":      [("market-data/market-valuation", "rw", None), ("market-data/index-fetcher", "r", IDX_SMALL)],
    "nganh-ck":         [("market-data/index-fetcher", "r", IDX_SMALL), ("market-data/vsdc-accounts", "r", None),
                         ("market-data/market-valuation", "r", None), ("market-data/transmission-fetcher", "r", None)],
    "msci":             [("market-data/market-valuation", "rw", None)],
    "macro-region":     [("market-data/macro-fetcher", "rw", None)],
    # market-data AM + PM (13/10/2026): quet BCTC moi cong bo; doc danh sach ma + ten DN tu index-fetcher raw
    "bctc-scan":        [("bctc/bctc-scan", "rw", None), ("market-data/index-fetcher", "r", IDX_SMALL)],
    # 21/10/2026: ban trinh bay app Market (cuoi AM / PM; EOD dung SRC_CACHE vua cap nhat cua market-eod.yml nen khong keo app-cache)
    "md-present":       [("market-data/present", "rw", None), ("market-data/index-fetcher", "r", IDX_PRESENT),
                         ("market-data/app-cache/src", "r", SRC_PRESENT)],
    "md-present-pm":    [("market-data/present", "rw", None), ("market-data/index-fetcher", "r", IDX_PRESENT),
                         ("market-data/app-cache/src", "r", SRC_PRESENT)],
    "md-present-eod":   [("market-data/present", "rw", None), ("market-data/index-fetcher", "r", IDX_PRESENT)],
    # shipping AM
    "vhbs":             [("shipping/VHBS-ConTex", "rw", None)],
    "haian":            [("hah", "rw", None)],
    "cvhp":             [("shipping/cangvu-haiphong", "rw", None)],
    "cvhcm-berthmap":   [("shipping/cangvu-hcm", "rw", None)],
    "cvhcm":            [("shipping/cangvu-hcm", "rw", None)],
    "cv-pkh":           [("shipping/cangvu-toanquoc", "rw", None), ("shipping/cangvu-haiphong", "r", None)],
    "cv-aspx":          [("shipping/cangvu-toanquoc", "rw", None)],
    "cv-national":      [("shipping/cangvu-toanquoc", "rw", None), ("shipping/cangvu-haiphong", "r", None),
                         ("shipping/cangvu-hcm", "r", None)],
    "cvhp-vessels":     [("shipping/cangvu-haiphong", "rw", None), ("shipping/cangvu-hcm", "rw", None),
                         ("shipping/cangvu-toanquoc", "r", None),
                         ("shipping/port-tracker", "r", ["store/econdb/vessels.parquet", "store/econdb/vessel_portcalls.parquet"])],
    "itinerary":        [("shipping/vessel-itinerary", "rw", None), ("shipping/cangvu-haiphong", "r", None),
                         ("shipping/cangvu-hcm", "r", None), ("shipping/cangvu-toanquoc", "r", None),
                         # 29/10/2026: lượt ghé toàn cầu EconDB + tuyến dịch vụ (bước econdb chạy trước; rotations của pt-present lượt trước)
                         ("shipping/port-tracker", "r", ["store/econdb/vessel_portcalls.parquet", "store/econdb/ports.parquet",
                                                         "store/present/rotations.parquet"])],
    "vimawa":           [("shipping/vimawa-sanluong", "rw", None)],   # data/ + raw/ (file goc + cache OCR) 16/10/2026
    "alibra":           [("shipping/Alibra-scraper", "rw", None)],
    "port-tracker":     [("shipping/port-tracker", "rw", None)],
    "econdb":           [("shipping/port-tracker", "rw", None),   # store/econdb/ (14/10/2026, can secret ECONDB_TOKEN)
                         ("shipping/cangvu-haiphong", "r", ["data/vessel_master.csv"])],   # 16/10: IMO tau container -> keo luot ghe EconDB
    # bat-dong-san AM (17/10/2026)
    "bds-projects":     [("bat-dong-san/batdongsan-projects/store", "rw", None)],
    # shipping PM
    "bcti":             [("shipping/BCTI-scraper", "rw", None)],
    "port-tracker-pm":  [("shipping/port-tracker", "rw", None)],
    # 26/10/2026: ten tuyen dich vu theo lich tau hang (carrier_services.py): doc lich Hai An + bang tau dung san, ghi store/carrier_services.csv
    "carrier-svc":      [("shipping/port-tracker", "rw", ["store/carrier_services.csv", "store/present/master.parquet"]),
                         ("hah", "r", ["haian-voyages.csv"])],
    # 21/10/2026: dung ban trinh bay store/present (present.py) - can store/ + bang tau + bang ben HCM + cache hai ly
    "pt-present":       [("shipping/port-tracker", "rw", None), ("shipping/cangvu-haiphong", "r", ["data/vessel_master.csv"]),
                         ("shipping/cangvu-hcm", "r", ["terminals_hcm.csv"]), ("shipping/vessel-itinerary", "r", ["data/port_pairs_nm.csv"])],
    "pt-present-pm":    [("shipping/port-tracker", "rw", None), ("shipping/cangvu-haiphong", "r", ["data/vessel_master.csv"]),
                         ("shipping/cangvu-hcm", "r", ["terminals_hcm.csv"]), ("shipping/vessel-itinerary", "r", ["data/port_pairs_nm.csv"])],

}

# thu muc app local doc (Run-Local-Mini keo ve D:\pipeline-data moi toi de app Streamlit + port-tracker dung)
APP_FOLDERS = [("market-data/market-valuation", None), ("market-data/index-fetcher", IDX_SMALL + ["raw/vn_foreign_stocks_vci.parquet",
               "raw/vn_prop_stocks.csv", "raw/vn_foreign_stocks_*.csv", "reports/**"]),
               ("market-data/transmission-fetcher", None), ("market-data/sbv-fx-ops", None),
               ("market-data/nso-fetcher", ["nso_master.csv", "nso_monthly_master.csv",
               "nso_catalog.csv", "nso_timeseries.xlsx", "monthly_reports_index.csv"]), ("market-data/macro-fetcher", None),
               ("market-data/vsdc-accounts", None),
               ("market-data/bond-pivot", ["data/processed/**"]),   # 29/12/2026: truoc do laptop dung yen tu 12/10 -> app local + Nganh_BDS doc so cu
               ("shipping/VHBS-ConTex", None), ("hah", None),
               ("shipping/cangvu-haiphong", None), ("shipping/cangvu-hcm", None), ("shipping/cangvu-toanquoc", None),
               ("shipping/vessel-itinerary", None), ("shipping/Alibra-scraper", None), ("shipping/BCTI-scraper", None),
               ("shipping/port-tracker", None), ("bctc/bctc-scan", None)]   # bat-dong-san: khong (laptop la chu, app doc kho goc)
# realtime: khong nam trong APP_FOLDERS (khong copy ca thu muc) - sync_data.do_app chi keo APP_REALTIME_DAYS ngay gan nhat
APP_REALTIME_DAYS = 1


# ---------------------------------------------------------------------------------------------- tien ich
def _match(rel: str, pat: str) -> bool:
    """So khop gan dung rclone: 'x/**' = thu muc x bat ky cap (hoac goc neu co '/'), '*.py' = ten file."""
    rel = rel.replace("\\", "/")
    p = pat.lstrip("/")
    anchored = pat.startswith("/")
    if p.endswith("/**"):
        d = p[:-3]
        return rel.startswith(d + "/") if anchored else (rel.startswith(d + "/") or ("/" + d + "/") in ("/" + rel))
    if "/" in p:
        return fnmatch.fnmatch(rel, p) if anchored else (fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(rel, "*/" + p))
    return fnmatch.fnmatch(os.path.basename(rel), p)


def folder_size(f: Folder, root: str | None = None) -> tuple[int, int]:
    """(bytes, so file) se len Drive tu thu muc nguon, ap dung include/exclude."""
    root = root or f.src_root()
    if not os.path.isdir(root):
        return 0, 0
    ex = CODE_EXCLUDE + f.exclude
    tot = n = 0
    for dp, dirs, files in os.walk(root):
        rel_dir = os.path.relpath(dp, root).replace("\\", "/")
        rel_dir = "" if rel_dir == "." else rel_dir
        dirs[:] = [d for d in dirs if not any(_match((rel_dir + "/" + d if rel_dir else d) + "/x", p) for p in ex if p.endswith("/**"))]
        for fn in files:
            rel = rel_dir + "/" + fn if rel_dir else fn
            if f.include is not None and not any(_match(rel, p) for p in f.include):
                continue
            if any(_match(rel, p) for p in ex):
                continue
            try:
                tot += os.path.getsize(os.path.join(dp, fn))
                n += 1
            except OSError:
                pass
    return tot, n


def main() -> int:
    size = "--size" in sys.argv
    print(f"{'thu muc':34} {'chu':7} {'Drive':5} {'MB':>8} {'file':>7}  ghi chu")
    total = 0
    for f in FOLDERS.values():
        mb = nf = 0
        if size and f.drive:
            b, nf = folder_size(f)
            mb = b / 1e6
            total += mb
        print(f"{f.key:34} {f.owner:7} {'co' if f.drive else 'KHONG':5} {mb:8.0f} {nf:7}  {f.note}")
    if size:
        print(f"\nTONG len Drive: {total:,.0f} MB (gioi han {DRIVE_LIMIT_MB} MB){'  !!! VUOT' if total > DRIVE_LIMIT_MB else '  OK'}")
    print("\nBuoc -> thu muc:")
    for s, lst in STEP_FOLDERS.items():
        print(f"  {s:17} " + "; ".join(f"{k} [{m}{' 1 phan' if inc else ''}]" for k, m, inc in lst))
    return 0


if __name__ == "__main__":
    sys.exit(main())
