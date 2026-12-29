# -*- coding: utf-8 -*-
r"""
MARKET DATA APP - giao dien moi theo mau "Genea" (09/10/2026): nen be sang, dieu huong 3 cap tren dau
trang, the bieu do trang bo goc, mau cam #ed7d31. Khao sat + quy tac dung: design\genea-ui-spec.md.

Chay:   D:\market-data\app\Chay-app.bat      (hoac: python -m streamlit run app.py --server.port 8765)
Deep-link: ?trang=<section>/<sub>/<nav>, vd ?trang=ttck/vn/dong-tien, ?trang=vi-mo/viet-nam/gia-ca
(cac slug cu ?trang=vimo | vn | trai-phieu | kho | excel | khu-vuc van mo dung trang; ?trang=live cu -> Tong quan).

Cau truc: app.py (khung + dieu huong) · ui_genea.py (theme, the, chart Plotly) · data_ext.py (du lieu bo sung)
          data_live.py (overlay hang HOM NAY tu parquet real-time DNSE len cac bieu do lich su + trang thai bo thu; trang Live rieng
          da BO 09/10/2026 theo PV2 "bo ca phan live di" - chi giu cong tac ● LIVE + overlay tren chart)
          pages_ck.py (TTCK Viet Nam) · pages_vimo.py (Vi mo VN + the gioi) · pages_khac.py (Tong quan, CK the gioi,
          Trai phieu, Tin tuc, Kho du lieu, Xuat Excel) · datalib.py (lop du lieu, giu nguyen) · app_legacy.py (giao dien cu).
"""
import os
import sys

import pandas as pd
import streamlit as st

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)


def _nap_lai_code():
    """29/12/2026: Streamlit chi nap lai module khi co phien DANG MO luc code doi; push luc khong ai mo app -> chay code cu mai.
    So mtime cac file .py trong thu muc app o dau moi lan chay, co file doi thi go module cua app de import lai (nhu Streamlit)."""
    moi = {f: os.path.getmtime(os.path.join(APP_DIR, f)) for f in os.listdir(APP_DIR) if f.endswith(".py")}
    if getattr(sys, "_app_mtime", moi) != moi:
        for n in [f[:-3] for f in moi]:
            sys.modules.pop(n, None)
    sys._app_mtime = moi


_nap_lai_code()
st.set_page_config(page_title="Market Data", page_icon="◆", layout="wide", initial_sidebar_state="collapsed")

# STREAMLIT COMMUNITY CLOUD (12/10/2026): co secret RCLONE_CONF / env STREAMLIT_CLOUD=1 -> keo du lieu tu Google Drive ve /tmp
# (rclone), dat MD_ROOT/RT_ROOT/APP_CACHE truoc khi import datalib; tren laptop boot() tra False va khong lam gi (cloud_boot.py).
import cloud_boot  # noqa: E402
try:
    CLOUD = cloud_boot.boot()
except cloud_boot.DriveAuthError as _e:            # 15/10/2026: token Drive het han -> huong dan ro rang thay vi trace do
    st.error(f"**Không kéo được dữ liệu từ Google Drive.** {_e}")
    st.stop()
import datalib as dl  # noqa: E402
import data_live as rt  # noqa: E402
import ui_genea as ui  # noqa: E402

try:                                   # lop nguon LIVE-FIRST (09/10/2026): cap nhat tang dan trong thread nen, khong chan render
    import data_src as src  # noqa: E402
    if os.environ.get("APP_NO_BG") != "1":          # APP_NO_BG=1: tat thread nen (do RAM / test)
        src.start_background()
except Exception:  # noqa: BLE001
    src = None
if not CLOUD and os.environ.get("APP_NO_BG") != "1":   # 18/12/2026: lam nong cache moi trang trong thread nen (laptop; cloud 1 GB RAM)
    try:
        import lam_nong  # noqa: E402
        lam_nong.bat_dau()
    except Exception:  # noqa: BLE001
        pass

ui.inject_css()
# 18/12/2026: lan chay do BAM DIEU HUONG -> an ngay noi dung trang cu (xem ui_genea.CSS_CHUYEN_TRANG); go o cuoi script
CHUYEN_TRANG = bool(st.session_state.pop("_nav_doi", False))
_css_chuyen = st.empty()
if CHUYEN_TRANG:
    _css_chuyen.markdown(ui.CSS_CHUYEN_TRANG, unsafe_allow_html=True)

# ------------------------------------------------------------ CAY DIEU HUONG
NAV = {
    "tong-quan": ("Tổng quan", {
        "tong-quan": ("Tổng quan", {}),
        "kho": ("Kho dữ liệu", {}),
        "excel": ("Xuất Excel", {}),
    }),
    "ttck": ("Thị trường chứng khoán", {
        "vn": ("Chứng khoán Việt Nam", {"hieu-suat": "Hiệu suất", "dong-tien": "Dòng tiền",
                                        "dinh-gia": "Định giá", "co-tuc": "Cổ tức", "nha-dau-tu": "Nhà đầu tư"}),
        "the-gioi": ("Chứng khoán thế giới", {"chi-so": "Chỉ số", "thanh-khoan": "Thanh khoản",
                                               "khoi-ngoai": "Khối ngoại", "dinh-gia": "Định giá"}),
        "trai-phieu": ("Trái phiếu", {"phat-hanh": "Phát hành", "co-cau": "Cơ cấu & lãi suất",
                                      "gia-loi-suat": "Giá & đường cong lợi suất"}),
    }),
    "vi-mo": ("Vĩ mô", {
        "viet-nam": ("Vĩ mô Việt Nam", {
            "tang-truong": "Tăng trưởng & sản xuất", "gia-ca": "Giá cả", "lai-suat": "Lãi suất & tiền tệ",
            "he-thong-tai-chinh": "Hệ thống tài chính", "tai-khoa": "Tài khoá", "ty-gia": "Tỷ giá",
            "du-tru": "Dự trữ ngoại hối", "thuong-mai": "Thương mại & CCTT", "fdi": "Đầu tư nước ngoài"}),
        "the-gioi": ("Vĩ mô thế giới", {"ty-gia": "Tỷ giá", "lai-suat": "Lãi suất", "gia-ca": "Chỉ số giá",
                                         "tang-truong": "Tăng trưởng & lao động"}),
    }),
    "tin-tuc": ("Tin tức", {                      # 13/10/2026: BCTC moi cong bo (bctc-scan) + lien ket giao dich noi bo
        "tin-nganh": ("Tin theo ngành", {}),      # 11/11/2026: tin RSS phan loai theo nganh (news-rss), ?trang=tin-tuc/tin-nganh&nganh=...
        "watchlist": ("Watchlist", {}),           # 18/11/2026: watchlist ma + canh bao tin (news-alert), chi laptop
        "bctc-moi": ("Báo cáo tài chính mới", {}),
        "noi-bo": ("Giao dịch nội bộ", {}),
    }),
}
# slug cu cua app_legacy -> duong dan moi
CU = {"vimo": "vi-mo/viet-nam/tang-truong", "vn": "ttck/vn/hieu-suat", "khu-vuc": "ttck/the-gioi/chi-so",
      "trai-phieu": "ttck/trai-phieu/phat-hanh", "kho": "tong-quan/kho", "excel": "tong-quan/excel",
      "chart": "ttck/vn/hieu-suat", "tong-quan": "tong-quan/tong-quan",
      "live": "tong-quan/tong-quan"}           # trang Live da bo han (09/10/2026): deep-link cu ?trang=live -> Tong quan


def _doc_query():
    """Doc ?trang= 1 lan dau phien -> dat trang thai dieu huong."""
    if st.session_state.get("_nav_init"):
        return
    st.session_state["_nav_init"] = True
    q = st.query_params.get("trang") or ""
    parts = [p for p in q.split("/") if p]
    if q in CU:                                       # slug cu nguyen ven (vimo, vn, live...) -> duong dan moi
        q = CU[q]
    elif parts and parts[0] not in NAV and parts[0] in CU:   # slug cu kem duoi (live/..., live&lam-moi=) -> duong dan moi
        q = CU[parts[0]]
    parts = [p for p in q.split("/") if p]
    if not parts or parts[0] not in NAV:
        return
    sec = parts[0]
    ui.set_nav("nav_sec", sec)
    subs = NAV[sec][1]
    if len(parts) > 1 and parts[1] in subs:
        ui.set_nav(f"nav_sub_{sec}", parts[1])
        navs = subs[parts[1]][1]
        if len(parts) > 2 and parts[2] in navs:
            ui.set_nav(f"nav_nav_{sec}_{parts[1]}", parts[2])


_doc_query()

# ------------------------------------------------------------ DU LIEU CHUNG
try:
    LAST = dl.last_session()
except Exception:  # noqa: BLE001
    LAST = pd.Timestamp.now().normalize()
ui.set_data_end(LAST)
try:
    FRESH = dl.freshness_df()
    _fr = FRESH.copy()
    _fr["Dữ liệu đến"] = pd.to_datetime(_fr["Dữ liệu đến"]).dt.strftime("%d/%m/%Y")
    NGUON = _fr[["Dataset", "Nhóm", "Nguồn", "Trạng thái", "Dữ liệu đến", "Trễ (ngày)"]]
except Exception:  # noqa: BLE001
    FRESH, NGUON = pd.DataFrame(), None

# ------------------------------------------------------------------ HEADER
try:
    SRC_LINE = src.status_line() if src is not None else ""
    if "lam_nong" in sys.modules and sys.modules["lam_nong"].TRANG_THAI["luc"] is not None:
        _ln = sys.modules["lam_nong"].TRANG_THAI
        SRC_LINE += (f" · làm nóng cache {_ln['luc']:%H:%M} ({_ln['giay']} s, lượt {_ln['lan']}"
                     + (f", {len(_ln['loi'])} lỗi" if _ln["loi"] else "") + ")")
except Exception:  # noqa: BLE001
    SRC_LINE = ""
ui.header(NGUON, len(dl.REGISTRY), extra=SRC_LINE, src_df=dl.source_status_df())

# ---------------------------------------------------------- LIVE TOAN APP (09/10/2026)
# Cong tac ● LIVE (mac dinh BAT 08:45-15:10 T2-T6, ngoai gio tu TAT) + tan suat 5/15/60 s, nho session_state + ?live=1|0&tan=.
# Bat: trang dang xem render trong st.fragment(run_every=...) -> moi the co hang hom nay (data_live.with_live) cap nhat lien tuc.
if "live_on" not in st.session_state:
    _q = st.query_params.get("live")
    st.session_state["live_on"] = (_q == "1") if _q in ("0", "1") else rt.in_session()
    st.session_state["_live_user"] = _q in ("0", "1")
elif not st.session_state.get("_live_user") and not rt.in_session() and st.session_state.get("live_on"):
    st.session_state["live_on"] = False                      # ngoai gio: tu tat (tru khi nguoi dung tu bat)
if "live_freq_all" not in st.session_state:
    st.session_state["live_freq_all"] = {"5": "5 s", "15": "15 s", "60": "60 s"}.get(str(st.query_params.get("tan") or ""), rt.LIVE_DEFAULT_FREQ)


def _live_user_changed():
    st.session_state["_live_user"] = True


LIVE_STATE = rt.live_state()
_c = st.container(key="live_bar")
with _c:
    LIVE_ON, LIVE_F = ui.live_bar(LIVE_STATE, state_fn=rt.live_state, freq_sec=rt.LIVE_FREQ)   # trang thai tu lam moi
if st.session_state.get("_live_prev") is not None and st.session_state["_live_prev"] != LIVE_ON:
    st.session_state["_live_user"] = True
st.session_state["_live_prev"] = LIVE_ON
LIVE_STATE = rt.live_state()                                   # doc lai sau khi cong tac co the vua doi
LIVE_FREQ = rt.LIVE_FREQ.get(LIVE_F or "", 15)
st.query_params["live"] = "1" if LIVE_ON else "0"
st.query_params["tan"] = str(LIVE_FREQ)
ui.set_live(LIVE_STATE["active"], LIVE_STATE["ts"], LAST)
ui.set_data_end(rt.today_ts() if LIVE_STATE["active"] else LAST)

# ----------------------------------------------------------- DIEU HUONG 3 CAP
SEC = ui.nav(list(NAV), "nav_sec", default="tong-quan", kind="pills", fmt=lambda k: NAV[k][0])
subs = NAV[SEC][1]
SUB = NAVK = None
with st.container(border=True, key="khung_noi_dung"):
    if subs:
        SUB = ui.nav(list(subs), f"nav_sub_{SEC}", kind="subtab", fmt=lambda k: subs[k][0])
        navs = subs[SUB][1]
        if navs:
            NAVK = ui.nav(list(navs), f"nav_nav_{SEC}_{SUB}", kind="segment", fmt=lambda k: navs[k])
    st.query_params["trang"] = "/".join(p for p in (SEC, SUB, NAVK) if p)

    def _render():
        import time as _t
        _t0 = _t.time()
        stt = rt.live_state()                                  # moi lan fragment chay lai: trang thai + gio du lieu moi
        if LIVE_ON and CO_LIVE and bool(stt["active"]) != bool(LIVE_STATE["active"]):
            st.rerun(scope="app")                              # 13/10: bo thu vua co/mat du lieu -> dat lai tan suat + live_bar
        ui.set_live(stt["active"], stt["ts"], LAST)
        ctx = {"last": LAST, "fresh": FRESH, "live": stt}
        if SEC == "tong-quan":
            import pages_khac as pk
            {"tong-quan": pk.tong_quan, "kho": pk.kho_du_lieu, "excel": pk.xuat_excel}[SUB](ctx)
        elif SEC == "ttck":
            if SUB == "vn":
                import pages_ck as pc
                {"hieu-suat": pc.hieu_suat, "dong-tien": pc.dong_tien, "dinh-gia": pc.dinh_gia, "co-tuc": pc.co_tuc,
                 "nha-dau-tu": pc.nha_dau_tu}[NAVK](ctx)
            elif SUB == "the-gioi":
                import pages_khac as pk
                pk.ck_the_gioi(ctx, NAVK)
            else:
                import pages_khac as pk
                pk.trai_phieu(ctx, NAVK)
        elif SEC == "vi-mo":
            import pages_vimo as pv
            if SUB == "viet-nam":
                pv.viet_nam(ctx, NAVK)
            else:
                pv.the_gioi(ctx, NAVK)
        else:
            import pages_khac as pk
            pk.tin_tuc(ctx, SUB)
        if stt["active"] and CO_LIVE:
            st.markdown(f'<div class="gn-note" style="text-align:right">● LIVE · render lúc {rt.now_vn():%H:%M:%S} '
                        f'({_t.time() - _t0:.1f} s) · dữ liệu bộ thu {stt["ts"]:%H:%M:%S}</div>', unsafe_allow_html=True)

    # chi cac trang co the live moi chay trong fragment (Tong quan, TTCK VN, CK the gioi);
    # vi mo / trai phieu / kho / excel / tin tuc khong co diem hom nay -> render thuong (chan the ghi "Lich su toi dd/mm")
    CO_LIVE = (SEC == "tong-quan" and SUB == "tong-quan") or (SEC == "ttck" and SUB in ("vn", "the-gioi"))
    if LIVE_STATE["active"] and CO_LIVE:
        st.fragment(run_every=LIVE_FREQ)(_render)()
    elif LIVE_ON and CO_LIVE:                                  # 13/10: bat LIVE nhung bo thu chua co du lieu -> kiem tra lai 30 s
        st.fragment(run_every=30)(_render)()
    else:
        _render()
    if CHUYEN_TRANG:
        _css_chuyen.empty()                                    # het chuyen trang: LIVE rerun sau do giu noi dung ro nhu cu

_cb = ""
if CLOUD:
    _ci = cloud_boot.info()
    _mk = _ci.get("marker") or {}
    _cb = (f' · <b>Cloud</b>: dữ liệu kéo từ Google Drive lúc {_mk.get("time", "?")} ({_mk.get("mb", 0):.0f} MB, '
           f'làm mới mỗi {cloud_boot.REFRESH_SEC // 60} phút)' + (f' · lỗi: {_ci["error"]}' if _ci.get("error") else ""))
st.markdown(f'<div class="gn-note" style="margin-top:10px">Phiên gần nhất: {LAST:%d/%m/%Y} · '
            f'Dữ liệu đọc từ <code>{dl.BASE}</code> · Giao diện cũ: <code>app_legacy.py</code>{_cb}</div>',
            unsafe_allow_html=True)
if CLOUD:
    dl.mem_guard()                               # 21/10/2026: RAM > MEM_GUARD_MB (850) -> xoá cache, tránh Cloud tắt app ("Error running app")
    cloud_boot.trim_memory()                     # tra RAM tam ve he dieu hanh (may cloud 1 GB)
