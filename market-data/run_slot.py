# -*- coding: utf-8 -*-
"""run_slot.py — RUNNER Python cho cum DU LIEU THI TRUONG & VI MO (D:\\market-data), ban tuong duong Run-Market.ps1 (07/10/2026).

Cung bang buoc, cung logic (When theo thu, Retry, Critical, Stale, Match, status-<Slot>.txt, logs/market_<Slot>_*.log).
Muc dich: 1 code chay duoc ca Windows (Task Scheduler hien tai van goi Run-Market.ps1) lan Linux/cloud (cron).
    python run_slot.py --slot AM
    python run_slot.py --slot PM --only flows,tradingview
    python run_slot.py --slot PM --dry-run
    python run_slot.py --slot PM --skip nganh-ck,bonds     # hoac env CLOUD_SKIP=... (cloud-deploy)
Canh bao: Telegram (env TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID) hoac popup Windows (xem runlib.notify).
Buoc nganh-ck (Excel COM, ghi file OneDrive) windows_only: tren Linux bo qua + ghi log.
"""
import datetime as dt
import os
import sys

HUB = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HUB)
from runlib import BCTC_ROOT, Runner, Step, parse_args  # noqa: E402

today = dt.date.today()
is_mon, is_sat, is_early = today.weekday() == 0, today.weekday() == 5, today.day <= 7
NGANH_CK = os.path.join(BCTC_ROOT, "nganh-chung-khoan")
BCTC_SCAN = os.path.join(BCTC_ROOT, "bctc-scan")          # 13/10/2026: quet BCTC moi cong bo (CafeF, du phong Vietstock) -> app tab Tin tuc

PRESENT_MATCH = "Che do|-> |Da luu|LOI|! "
PRESENT_NOTE = "ban trinh bay dung san cho app Market Data (app/present_market.py) -> present/"

STEPS = [
    # ---- AM 10:30
    Step("AM", "valuation-vn", "market-valuation/run_daily.py", "market-valuation", when=True, critical=True,
         note="P/E, P/B, EPS thi truong VN (VNDirect) + nganh + tung ma + dieu chinh"),
    Step("AM", "macro-vn", "macro-fetcher/fetch_macro.py", "macro-fetcher", when=is_mon, match="."),
    # 07/10/2026: PX-Web NSO song lai o pxweb.nso.gov.vn (form ASP.NET -> JSON-stat): nien giam (nam) + CPI thang;
    # keo lai het moi tuan vi NSO sua so cu (So bo -> chinh thuc). nso-monthly chi tai Excel "Bieu so lieu" bao cao KT-XH thang.
    Step("AM", "nso", "nso-fetcher/fetch_nso.py", "nso-fetcher", when=is_mon, match="Da luu|Tong|LOI|XONG|X ",
         note="NSO PX-Web 11 CSDL kinh te -> nso_master.csv + nso_catalog.csv + nso_timeseries.xlsx"),
    Step("AM", "nso-monthly", "nso-fetcher/fetch_monthly_reports.py", "nso-fetcher", when=is_mon, match="Da luu|Tong|LOI|X "),
    # 13/10/2026: hang ngay, tren cloud (~2-7 phut). 29/12/2026: critical - run_pipeline exit 1 khi co buoc con loi hoac check_data.py thay so sai/cu
    Step("AM", "bonds", "bond-pivot/scripts/run_pipeline.py", "bond-pivot", when=True, critical=True, match=r"\] "),
    Step("AM", "vsdc-accounts", "vsdc-accounts/pull_vsdc_accounts.py", "vsdc-accounts", when=is_mon, match="Da luu|LOI|! |X "),
    Step("AM", "indices", "index-fetcher/fetch_indices.py", "index-fetcher", when=is_sat, retry=3, critical=True,
         stale={"file": "index-fetcher/indices-master.csv", "days": 6,
                "groups": ["VN=source:vnstock", "Global=source:yahoo", "KhuVuc=source:!vnstock,yahoo"]}),
    # 13/10/2026: BCTC moi cong bo toan thi truong (CafeF FileBCTC.ashx theo tung ma, ~1-2 phut; cloud chay duoc - probe 12/10 cafef OK)
    Step("AM", "bctc-scan", os.path.join(BCTC_SCAN, "bctc_scan.py"), BCTC_SCAN, when=True, retry=2, retry_wait=120,
         match="Che do|Tong|Da luu|LOI|-> |! ", note="BCTC quy/soat xet/kiem toan moi dang (CafeF) -> bctc-scan/data/bctc_congbo.csv -> app Tin tuc"),
    # 21/10/2026: ban trinh bay dung san cho app Market (ma tran gia, do rong, khoi ngoai theo ma...) -> present/ - app Streamlit Cloud
    # chi doc parquet nho thay vi nap tv-history 3,8 trieu dong + khoi ngoai 5 trieu dong (het RAM 1 GB). CUOI slot (sau moi buoc du lieu).
    Step("AM", "md-present", "app/present_market.py", "app", when=True, match=PRESENT_MATCH, note=PRESENT_NOTE),
    # ---- PM 18:30 (sau khi TQ/HK/Han/Dai/Thai/Indo/Malaysia/Nhat dong cua; SBV da dang so trong ngay)
    Step("PM", "transmission", "transmission-fetcher/fetch_all.py", "transmission-fetcher", when=True, retry=3, retry_wait=90,
         critical=True, match="Che do|Master:|Bao cao|Tong|X |! ",
         stale={"file": "transmission-fetcher/transmission-master.csv", "days": 4, "groups": []}),
    # 15/11/2026: nghiep vu ngoai te NHNN (swap / ban-mua ky han / mua-ban giao ngay) trich tu tin bao (Google News + Bing),
    # vi sbv.gov.vn khong dang thong bao/ket qua. Sau transmission de lay gia mua/ban tham chieu NHNN cung ngay.
    Step("PM", "sbv-fx", "sbv-fx-ops/run.py", "sbv-fx-ops", when=True, retry=2, retry_wait=120,
         match="Che do|Bai moi|-> |XONG|! ", note="swap/forward/giao ngay NHNN -> sbv-fx-ops/sbv_fx_events.csv + daily"),
    Step("PM", "flows", "index-fetcher/fetch_flows.py", "index-fetcher", when=True),
    Step("PM", "foreign-stocks", "index-fetcher/fetch_foreign_stocks.py", "index-fetcher", when=True, match="Che do|-> |Da luu|Khong",
         note="khoi ngoai mua/ban theo tung ma (VNDirect, du phong) -> app tab Khoi ngoai chia theo nhom nganh"),
    # 18/09/2026: nguon CHINH khoi ngoai theo ma = Vietcap IQ (lich su tu 2000, tach thoa thuan);
    # hang ngay chi keo 10 phien gan nhat moi ma (~1600 request, 8 luong). Backfill: --full.
    Step("PM", "foreign-vci", "index-fetcher/fetch_foreign_vci.py", "index-fetcher", when=True,
         extra_args=("--recent", "10"), match="Che do|Da luu|-> |! "),
    Step("PM", "prop-stocks", "index-fetcher/fetch_prop_stocks.py", "index-fetcher", when=True, match="Che do|-> |Da luu|Khong",
         note="tu doanh CTCK theo tung ma (VNDirect, tu 05/2022) -> app Soi dong tien"),
    Step("PM", "icb-vci", "index-fetcher/fetch_icb_vci.py", "index-fetcher", when=True, match="Che do|-> |Da luu|LOI",
         note="phan nganh ICB 4 cap (Vietcap, 1 request) -> app chia dong tien KN/TD theo nganh"),
    # 17/09/2026: GTGD chinh thuc (VCI) cua 4 chi so VN phai cap nhat MOI NGAY sau dong cua (buoc 'indices' chi chay T7).
    Step("PM", "indices-vn", "index-fetcher/fetch_indices.py", "index-fetcher", when=True,
         extra_args=("--only", "VNINDEX,VN30,HNXINDEX,UPCOM"), match="Che do|Tong|Da luu|LOI"),
    Step("PM", "tvhistory", "index-fetcher/tv_history.py", "index-fetcher", when=True, match="-> |da luu|KHONG"),
    Step("PM", "valuation-region", "market-valuation/region.py", "market-valuation", when=True),
    Step("PM", "tradingview", "market-valuation/tv_region.py", "market-valuation", when=True, match="TV_|LOI|->"),
    Step("PM", "nganh-ck", os.path.join(NGANH_CK, "update_nganh_daily.py"), NGANH_CK, when=True, match="-> |! |LOI|tbl_|Table2",
         windows_only=True,
         note="file nganh CK IB&Brokerage_Nganh.xlsx: dinh gia + LNST TTM tu gia TradingView, so TK VSDC (sau tvhistory)"),
    Step("PM", "msci", "market-valuation/msci_region.py", "market-valuation", when=is_early),
    Step("PM", "bctc-scan", os.path.join(BCTC_SCAN, "bctc_scan.py"), BCTC_SCAN, when=True, retry=2, retry_wait=120,
         match="Che do|Tong|Da luu|LOI|-> |! ", note="lan 2 trong ngay: BCTC dang buoi chieu (mua cong bo 20-30 hang thang)"),
    Step("PM", "macro-region", "macro-fetcher/fetch_macro_region.py", "macro-fetcher", when=is_mon, match="."),
    Step("PM", "md-present-pm", "app/present_market.py", "app", when=True, match=PRESENT_MATCH, note=PRESENT_NOTE),   # sau tvhistory/foreign-vci
    # ---- EOD 15:20 (market-eod.yml, 21/10/2026): sau khi data_src.py --push day gia + khoi ngoai hom nay len Drive
    Step("EOD", "md-present-eod", "app/present_market.py", "app", when=True, match=PRESENT_MATCH, note=PRESENT_NOTE),
]


def main(argv=None) -> int:
    a = parse_args("PM", argv)
    r = Runner(root=HUB, prefix="market", title="Market Data", slot=a.slot,
               default_match="Che do|LOI|Tong|Da luu|->|Master|XONG|Bao cao|! |X ",
               with_stale=True, alert=True, clean_txt=True)
    r.run(STEPS, a.only, dry_run=a.dry_run, skip=a.skip)
    return 0          # nhu ps1: luon exit 0 (trang thai o status-<Slot>.txt)


if __name__ == "__main__":
    sys.exit(main())
