# -*- coding: utf-8 -*-
"""
pages_khac.py - Tong quan (KPI + 4 chart + tinh trang du lieu) · Kho du lieu · Xuat Excel · Chung khoan the gioi ·
Trai phieu (phat hanh, co cau & lai suat, gia & duong cong loi suat) · Tin tuc.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from datetime import date

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data_live as rt
import datalib as dl
import data_ext as dx
import ui_genea as ui


# ================================================================ TONG QUAN
def tong_quan(ctx):
    LAST = ctx["last"]
    to = rt.with_live(dl.turnover_df(), "turnover")
    br = rt.with_live(dl.breadth_df(), "breadth")
    fv = rt.with_live(dl.flows_vn(), "flows_vn")
    val = dl.load("valuation_wide")
    is_live = "live" in to.attrs
    live = to[(to["Phiên"] == "Đang giao dịch")]
    to_c = to[(to["Phiên"] == "Đã đóng cửa")]
    last = to_c.index.max()
    v = val[val.code == "VNINDEX"].sort_values("date")
    pe_last, pb_last = v.pe.dropna().iloc[-1], v.pb.dropna().iloc[-1]
    if is_live:                                   # KPI = hom nay (LIVE), so sanh voi phien dong cua truoc
        ts = to.attrs["live"]["ts"]
        vni = to["VN-Index"].dropna()
        g = to["Toàn thị trường"]
        f_last = fv["KN ròng toàn TT"].dropna()
        br_c = br
        ma20 = to["MA20 toàn TT"].dropna().iloc[-1] if to["MA20 toàn TT"].notna().any() else np.nan
        ratio = rt.ratio_for_index("VNINDEX")
        if pd.notna(ratio):
            pe_last, pb_last = pe_last * ratio, pb_last * ratio
        tag = f"LIVE {ts:%H:%M:%S}"
    else:
        vni = to_c["VN-Index"].dropna()
        g = to_c["Toàn thị trường"]
        f_last = fv.loc[fv.index <= last, "KN ròng toàn TT"].dropna()
        br_c = br[br.index <= last]
        ma20 = to_c["MA20 toàn TT"].iloc[-1]
        tag = f"phiên {last:%d/%m}"
    chg = (vni.iloc[-1] / vni.iloc[-2] - 1) * 100 if len(vni) > 1 else np.nan
    if is_live:                                   # ±% theo tham chieu cua feed (lich su co the thieu phien gan nhat)
        il = rt.index_today()
        if "VNINDEX" in il.index and pd.notna(il.loc["VNINDEX", "change_pct"]):
            chg = float(il.loc["VNINDEX", "change_pct"])
    gma = (g.iloc[-1] / ma20 - 1) * 100 if pd.notna(ma20) else np.nan
    ui.kpi_strip([
        ("VN-Index", ui.fmt_vn(vni.iloc[-1], 2), f"{ui.fmt_vn(chg, 2, dau=True)}% {tag}", np.sign(chg) if pd.notna(chg) else 0),
        ("GTGD (tỷ)" + (" hôm nay" if is_live else ""), ui.fmt_vn(g.iloc[-1], 0), f"{ui.fmt_vn(gma, 0, dau=True)}% so MA20", np.sign(gma) if pd.notna(gma) else 0),
        ("Khối ngoại ròng (tỷ)", ui.fmt_vn(f_last.iloc[-1], 0) if len(f_last) else "—",
         f"20 phiên: {ui.fmt_vn(f_last.tail(20).sum(), 0, dau=True)}" if len(f_last) else "", np.sign(f_last.iloc[-1]) if len(f_last) else 0),
        ("% mã trên MA200", ui.fmt_vn(br_c["% mã trên MA200"].iloc[-1], 1) + "%", f"MA50: {ui.fmt_vn(br_c['% mã trên MA50'].iloc[-1], 0)}%", 0),
        ("% mã tăng (phiên)", ui.fmt_vn(br_c["% mã tăng"].iloc[-1], 0) + "%", f"Tăng − giảm: {int(br_c['Tăng - Giảm'].iloc[-1]):+d}", np.sign(br_c["Tăng - Giảm"].iloc[-1])),
        ("P/E VN-Index" + (" (live)" if is_live else ""), ui.fmt_vn(pe_last, 2), f"P/B {ui.fmt_vn(pb_last, 2)}", 0),
    ])
    if not live.empty and not is_live:
        r = live.iloc[-1]
        ui.callout(f"Phiên {live.index[-1]:%d/%m} đang giao dịch — VN-Index {ui.fmt_vn(r['VN-Index'], 2)}, GTGD tạm tính "
                   f"{ui.fmt_vn(r['Toàn thị trường'], 0)} tỷ (chưa hết phiên).")
    to_v = to if is_live else to_c
    ui.h2("Thị trường")
    a, b = st.columns(2)
    with a:
        with ui.card("VN-Index", "điểm", key="tq_vni", default="1Y", compact=True) as c:
            d = c.cut(to_v[["VN-Index"]])
            c.chart(ui.fig_line(d, "điểm", hover_nd=2), d, ten="VN-Index", height=300)
        with ui.card("Độ rộng: % cổ phiếu trên MA", "% số mã", key="tq_breadth", default="1Y", compact=True) as c:
            d = c.cut(br[["% mã trên MA50", "% mã trên MA200"]])
            fig = ui.fig_line(d, "%", zero=True, hover_nd=1)
            if fig is not None:
                ui.add_hline(fig, 50, color=ui.TOK["gray"])
            c.chart(fig, d, ten="Do rong tren MA", height=300)
    with b:
        with ui.card("Giá trị giao dịch toàn thị trường", "tỷ đồng", key="tq_gtgd", default="1Y", compact=True) as c:
            d = c.cut(to_v[["Toàn thị trường", "MA20 toàn TT", "MA50 toàn TT"]])
            c.chart(ui.fig_bars(d, "Toàn thị trường", "tỷ đồng", sign=False, lines=["MA20 toàn TT", "MA50 toàn TT"], hover_nd=0), d, ten="GTGD", height=300)
        with ui.card("Khối ngoại mua/bán ròng", "tỷ đồng", key="tq_kn", default="1Y", compact=True) as c:
            d = c.cut(fv[["KN ròng toàn TT"]])
            c.chart(ui.fig_bars(d, "KN ròng toàn TT", "tỷ đồng", sign=True, hover_nd=0), d, ten="Khoi ngoai rong", height=300)
    ui.h2("Tình trạng dữ liệu")
    fr = ctx["fresh"]
    with ui.card("Độ tươi của các bộ dữ liệu", f"{len(fr)} bộ · REGISTRY trong datalib.py", key="tq_fresh", controls=False) as c:
        if fr is None or fr.empty:
            c.empty()
        else:
            t = fr.copy()
            t["Dữ liệu đến"] = pd.to_datetime(t["Dữ liệu đến"]).dt.strftime("%d/%m/%Y")
            t["Cập nhật lúc"] = pd.to_datetime(t["Cập nhật lúc"]).dt.strftime("%d/%m %H:%M")
            cols = ["Dataset", "Nhóm", "Nguồn", "Trạng thái", "Dữ liệu đến", "Trễ (ngày)", "Số dòng", "Cập nhật lúc", "Mô tả"]
            t = t[[x for x in cols if x in t.columns]].set_index("Dataset")
            c.table(t, ten="Tinh trang du lieu", height=min(620, 40 + 35 * len(t)))
    with st.expander("⚙️ Dữ liệu: xoá cache / chạy pipeline"):
        c1, c2 = st.columns([1, 3])
        if c1.button("🔄 Xoá cache, nạp lại file", width="stretch"):
            st.cache_data.clear()
            st.rerun()
        slot = c2.selectbox("Slot Run-Market.ps1", ["PM", "AM"], key="slot")
        if c2.button("▶️ Cập nhật dữ liệu (có mạng, vài phút)", width="stretch"):
            cmd = ["powershell", "-NoProfile", "-File", os.path.join(dl.BASE, "Run-Market.ps1"), "-Slot", slot]
            with st.spinner("Đang chạy Run-Market.ps1 ..."):
                r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            st.code((r.stdout or "")[-3000:] or "(không có output)")
            st.cache_data.clear()


# ============================================================== KHO DU LIEU
def kho_du_lieu(ctx):
    ui.h2("Kho dữ liệu — xem & lọc bất kỳ bảng nào")
    keys = sorted(dl.REGISTRY, key=lambda k: (dl.KHOI_THU_TU.get(dl.REGISTRY[k][1].split(" · ")[0], 9), dl.REGISTRY[k][1], dl.REGISTRY[k][0]))
    key = st.selectbox("Dataset", keys, key="kho_ds", format_func=lambda k: f"{dl.REGISTRY[k][1]}  ·  {dl.REGISTRY[k][0]}")
    ten, nhom, path, dcol, ecol, mota = dl.REGISTRY[key]
    with ui.card(ten, nhom, help=mota, key=f"kho_{key}", default="1Y") as c:
        lf = dl.live_first(key)
        ui.note(f"{mota} · <code>{path}</code> · <b>Nguồn: {'live-first (' + dl.src.DATASETS[dl.SRC_KEYS[key]][1] + ')' if lf else 'pipeline'}</b>"
                + (" — hàng cùng ngày lấy từ nguồn live-first, lịch sử pipeline nối phía trước" if lf else ""))
        if key == "tv_history":                       # 21/10/2026 (RAM cloud): chi doc cac ma dang chon, khong nap 3,8 trieu dong
            ents = dl.tv_symbols()
            pick = st.multiselect(f"Lọc {ecol}", ents, default=ents[:5], key=f"kho_pick_{key}")
            d = dl.tv_rows(pick or ents[:5])
            ecol_tv = True
        else:
            d = dl.load(key)
            ecol_tv = False
        if key == "nso_monthly":
            nhom_tx = st.selectbox("Nhóm chỉ tiêu", list(dl.NHOM_NSO_TX), key="kho_nso_nhom")
            d = d[d.group.isin(dl.NHOM_NSO_TX[nhom_tx])]
        if ecol and ecol in d and not ecol_tv:
            ents = sorted(d[ecol].dropna().unique().tolist())
            pick = st.multiselect(f"Lọc {ecol}", ents, default=ents[:5] if len(ents) > 5 else ents, key=f"kho_pick_{key}")
            if pick:
                d = d[d[ecol].isin(pick)]
        if dcol in d and key not in ("nso", "nso_monthly"):
            dd = pd.to_datetime(d[dcol], errors="coerce")
            d = d[(dd >= c.d0) & (dd <= c.d1)]
        st.write(f"**{len(d):,} dòng × {d.shape[1]} cột**".replace(",", "."))
        numc = [x for x in d.columns if pd.api.types.is_numeric_dtype(d[x])]
        if numc and ecol and ecol in d and dcol in d:
            vcol = st.selectbox("Vẽ cột", numc, key=f"kho_col_{key}")
            p = d.pivot_table(index=dcol, columns=ecol, values=vcol, aggfunc="last")
            p.index = pd.to_datetime(p.index, errors="coerce")
            p = p[p.index.notna()].sort_index()
            p.index.name = "Ngày"
            with c.body():
                fig = ui.fig_line(p, vcol)
                if fig is not None:
                    st.plotly_chart(fig, width="stretch", config=ui.PLOTLY_CONFIG)
        c.table(d.tail(500).iloc[::-1].set_index(d.columns[0]), ten=f"Data_{key}", height=420)
    _bo_thu_realtime()


def _bo_thu_realtime():
    """Khoi nho 'Bo thu real-time DNSE' (tinh trang NGUON du lieu, khong phai the live): PID dang chay/khong, 3 dong log cuoi,
    nut Bat/Tat. Bo thu cap hang hom nay cho overlay ● LIVE tren cac bieu do (data_live.with_live). Trang Live rieng da bo 09/10/2026."""
    ui.h2("Nguồn real-time")
    with ui.card("Bộ thu real-time DNSE", "realtime-lab\\dnse_stream.py · task 'Realtime DNSE' 08:45–15:10 T2–T6 · cấp hàng hôm nay cho overlay ● LIVE",
                 key="kho_bo_thu", controls=False) as c:
        pids = rt.collector_pids()
        p, lines = rt.log_tail(3)
        day = rt.latest_day()
        a, b = st.columns([1, 3])
        with a:
            dot = "#12965a" if pids else "#e23b3b"
            st.markdown(f'<div class="gn-kpi"><div class="l">Tiến trình</div><div class="v" style="font-size:16px">'
                        f'<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:{dot};margin-right:6px"></span>'
                        f'{"Đang chạy" if pids else "Không chạy"}</div><div class="d">{"PID " + ", ".join(map(str, pids)) if pids else "—"}</div></div>',
                        unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            if c1.button("▶ Bật", key="kho_bo_thu_start", width="stretch", disabled=bool(pids)):
                st.session_state["_bo_thu_msg"] = rt.start_collector()
            if c2.button("■ Tắt", key="kho_bo_thu_stop", width="stretch", disabled=not pids):
                st.session_state["_bo_thu_msg"] = rt.stop_collector()
            msg = st.session_state.pop("_bo_thu_msg", None)
            if msg:
                st.caption(msg)
        with b:
            if p:
                st.markdown(f'<div class="gn-note">Log mới nhất: <code>{p}</code></div>', unsafe_allow_html=True)
                st.code("\n".join(lines) if lines else "(log trống)", language=None)
            else:
                st.markdown('<div class="gn-note">Chưa có file log trong realtime-lab\\logs\\.</div>', unsafe_allow_html=True)
        with c._foot:  # noqa: SLF001
            cl, tn = rt.CLOUD, rt.TUNNEL
            if cl["on"] and tn["on"]:
                cloud_txt = (f' · <b>Nguồn cloud</b>: bộ thu trên GitHub Actions (realtime-sang/chieu) → Cloudflare tunnel <code>{tn["url"]}</code>'
                             f' → app kéo mỗi {tn["every"]} s' + (f' (lần cuối {tn["last_pull"]:%H:%M:%S}' if tn["last_pull"] else "(")
                             + (f', trễ {tn["lag"]:.1f} s, {tn["fetch_sec"]} s/vòng)' if tn["lag"] is not None else ")")
                             + f' · dự phòng Drive <code>{cl["remote"]}/{cl["day"]}</code> 60 s')
            elif cl["on"]:
                cloud_txt = (f' · <b>Nguồn cloud</b>: bộ thu trên GitHub Actions (realtime-sang/chieu) → Drive <code>{cl["remote"]}/{cl["day"]}</code>'
                             f' → app kéo về mỗi {cl["every"]} s' + (f' (lần cuối {cl["last_sync"]:%H:%M:%S})' if cl["last_sync"] else "")
                             + (f' · tunnel 5 s: <span style="color:#8c8c8c">{tn["err"]}</span>' if tn["err"] else ""))
            elif not pids and cl["err"]:
                cloud_txt = f' · Nguồn cloud (Drive): <span style="color:#e23b3b">{cl["err"]}</span>'
            else:
                cloud_txt = ""
            st.markdown('<div class="gn-note">' + (f"Dữ liệu phiên gần nhất: <code>{rt.DATA}\\{day}</code>" if day else
                        f"Chưa có thư mục dữ liệu phiên nào trong <code>{rt.DATA}</code>") +
                        " · hàng hôm nay trên các biểu đồ (dấu tròn rỗng, nhãn LIVE) lấy từ bộ thu này khi công tắc ● LIVE bật" +
                        cloud_txt + "</div>", unsafe_allow_html=True)


# ================================================================ XUAT EXCEL
def xuat_excel(ctx):
    ui.h2("Xuất Excel nhiều bảng")
    with ui.card("Chọn bảng → 1 file Excel nhiều sheet", "cột đầu là ngày; quét vùng rồi Insert > Chart", key="xl", default="1Y") as c:
        d0, d1 = c.d0, c.d1
        months = c.months

        def cut(df):
            return c.cut(df)
        CHON = {
            "Giá trị giao dịch VN (ngày)": lambda: cut(dl.turnover_df()),
            "Chỉ số VN (đóng cửa)": lambda: cut(dx.index_close(list(dx.VN_INDEX_TEN))),
            "Khối ngoại VN (ngày)": lambda: cut(dl.flows_vn()),
            "Khối ngoại châu Á (tháng, USD)": lambda: dl.flows_region_df(d0, d1),
            "Độ rộng thị trường": lambda: cut(dl.breadth_df()),
            "Dưới MA50/200/300": lambda: cut(dl.breadth_df())[[x for x in dl.breadth_df().columns if "MA50" in x or "MA200" in x or "MA300" in x]],
            "Vốn hoá nhóm quy mô": lambda: dl.sectors(since=d0.strftime("%Y-%m-%d"), end=d1.strftime("%Y-%m-%d"))[1],
            "Chỉ số ngành (rebase 100)": lambda: dl.sectors(since=d0.strftime("%Y-%m-%d"), end=d1.strftime("%Y-%m-%d"))[0],
            "Tổng kết ngành": lambda: dl.sector_summary(months=months, end=d1),
            "Hiệu suất ngành 1D…5Y": lambda: dx.sector_returns(ctx["last"]),
            "Tăng trưởng EPS toàn TT": lambda: cut(dl.eps_market_df().pivot_table(index="Ngày", columns="code", values="Tăng trưởng EPS (%)", aggfunc="last")),
            "Định giá thị trường VN (P/E)": lambda: cut(dl.load("valuation_wide").pivot_table(index="date", columns="code", values="pe", aggfunc="last")),
            "Thanh khoản khu vực (USD)": lambda: cut(dl.load("indices").pivot_table(index="date", columns="index_code", values="value_usd", aggfunc="last")),
            "Tài khoản NĐT (VSDC)": lambda: cut(dx.vsdc_new()),
            "CPI theo nhóm hàng (yoy)": lambda: cut(dl.cpi_nso("YOY")),
            "Tỷ giá & dự trữ": lambda: cut(dl.tm(["fx_central", "fx_vcb_sell", "fx_free_sell", "fx_reserves", "fx_import_cover"])),
            "Lãi suất & OMO": lambda: cut(dl.tm(["ib_on", "ib_1w", "ib_1m", "ib_3m", "policy_refinance", "omo_net_outstanding", "deposit_12m_avg"])),
            "Xuất nhập khẩu": lambda: cut(dl.trade_nso()),
            "Giao dịch nội bộ toàn TT (CafeF, ngày)": lambda: cut(dx.insider_market()),
            "Giao dịch nội bộ - bản ghi (CafeF)": lambda: dx.insider_all().set_index("ngay_cong_bo").pipe(cut),
        }
        pick = st.multiselect("Bảng", list(CHON), default=list(CHON)[:6], key="xl_pick")
        if st.button("📦 Tạo file Excel", type="primary"):
            with st.spinner("Đang dựng ..."):
                sheets = {}
                for i, k in enumerate(pick):
                    try:
                        sheets[f"{i + 1:02d}_{k[:26]}"] = CHON[k]()
                    except Exception as e:  # noqa: BLE001
                        st.warning(f"{k}: {e}")
                if sheets:
                    st.session_state["xlsx"] = dl.to_excel(sheets)
                    st.session_state["xlsx_n"] = len(sheets)
        if "xlsx" in st.session_state:
            st.success(f"Đã dựng {st.session_state['xlsx_n']} sheet.")
            st.download_button("⤓ Tải file Excel", st.session_state["xlsx"], file_name=f"MarketData_{date.today():%Y%m%d}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
    with ui.card("Chart Pack (file Excel có sẵn biểu đồ)", "", key="chartpack", controls=False) as c:
        cp = os.path.join(dl.BASE, "chart-pack", "Chart_Pack_TTCK.xlsx")
        if os.path.exists(cp):
            c1, c2 = st.columns([1, 2])
            if c1.button("🔁 Cập nhật sheet GTGD trong Chart Pack"):
                r = subprocess.run([sys.executable, os.path.join(dl.BASE, "chart-pack", "add_sheet.py")], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
                st.code((r.stdout or "") + (r.stderr or "")[-800:])
            ui.note(f"<code>{cp}</code> — cập nhật {pd.Timestamp(os.path.getmtime(cp), unit='s'):%d/%m %H:%M}")
            with open(cp, "rb") as f:
                c2.download_button("⤓ Tải Chart Pack", f.read(), file_name="Chart_Pack_TTCK.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        else:
            c.empty("Chưa có Chart_Pack_TTCK.xlsx", f"Chạy chart-pack để tạo file tại {cp}")


# ========================================================== CK THE GIOI
def ck_the_gioi(ctx, nav):
    idx = dl.load("indices")
    TEN = {"VNINDEX": "VN-Index", "KOSPI": "KOSPI", "TAIEX": "TAIEX", "SET": "SET", "JCI": "JCI", "SSEC": "Shanghai", "N225": "Nikkei 225",
           "SP500": "S&P 500", "NASDAQ": "Nasdaq", "DJI": "Dow Jones", "HSI": "Hang Seng", "CSI300": "CSI 300", "FBMKLCI": "KLCI", "KOSDAQ": "KOSDAQ"}
    codes_all = sorted(idx.index_code.unique())
    if nav == "chi-so":
        ui.h2("Chỉ số")
        with ui.card("Hiệu suất chỉ số thế giới", "rebase 100 đầu kỳ", help="indices-master: VN + châu Á + Mỹ.", key="tg_rebase",
                     chips=codes_all, chip_default=["VNINDEX", "KOSPI", "TAIEX", "SET", "JCI", "SSEC", "N225", "SP500"], chip_multi=True,
                     chip_fmt=lambda k: TEN.get(k, k), default="YTD") as c:
            p = idx[idx.index_code.isin(c.chip)].pivot_table(index="date", columns="index_code", values="close", aggfunc="last")
            p.columns = [TEN.get(x, x) for x in p.columns]
            p.index.name = "Ngày"
            p = c.cut(rt.with_live(p, "world_close"))
            d = rt.mark_live(ui.rebase100(p), p)
            fig = ui.fig_line(d, "rebase 100", hover_nd=1)
            if fig is not None:
                ui.add_hline(fig, 100, color=ui.TOK["gray"])
            c.chart(fig, d, ten="Chi so the gioi rebase 100")
        with ui.card("Hiệu suất chỉ số theo nhiều khung", "%", help="Biến động giá đóng cửa đến phiên gần nhất của mỗi chỉ số.", key="tg_perf", controls=False) as c:
            p = idx.pivot_table(index="date", columns="index_code", values="close", aggfunc="last").sort_index().ffill(limit=10)

            def _perf(p):
                END = p.index.max()
                out = pd.DataFrame(index=p.columns)
                for h in dx.HORIZONS:
                    p0 = dx._p_at(p, END, h)
                    out[h] = (p.loc[END] / p0 - 1) * 100 if p0 is not None else np.nan
                out.index = [TEN.get(x, x) for x in out.index]
                out.index.name = "Chỉ số"
                return out.round(2)
            out_hist = _perf(p)
            p2 = rt.with_live(p, "world_close")
            if "live" in p2.attrs:                 # chi VN-Index co hang hom nay; chi so khac giu gia cuoi (ffill)
                p2 = p2.ffill(limit=1)
                out = _perf(p2)
                c.table(out, ten="Hieu suat chi so the gioi", html=True, pct_cols=dx.HORIZONS, df_export=out_hist, live_ts=p2.attrs["live"]["ts"])
                ui.note("Hàng hôm nay chỉ có VN-Index live; các chỉ số khác dùng giá đóng cửa gần nhất.")
            else:
                c.table(out_hist, ten="Hieu suat chi so the gioi", html=True, pct_cols=dx.HORIZONS)
    elif nav == "thanh-khoan":
        ui.h2("Thanh khoản")
        with ui.card("Giá trị giao dịch quy USD", "triệu USD / phiên, bình quân 20 phiên", help="indices-master.value_usd.", key="tg_liq",
                     chips=sorted(idx[idx.value_usd.notna()].index_code.unique()), chip_default=["VNINDEX", "KOSPI", "TAIEX", "SET", "JCI", "FBMKLCI"],
                     chip_multi=True, chip_fmt=lambda k: TEN.get(k, k), default="1Y") as c:
            v = idx[idx.index_code.isin(c.chip)].pivot_table(index="date", columns="index_code", values="value_usd", aggfunc="last")
            v.columns = [TEN.get(x, x) for x in v.columns]
            v.index.name = "Ngày"
            d = c.cut(v.rolling(20).mean())
            c.chart(ui.fig_line(d, "triệu USD", zero=True, hover_nd=0), d, ten="Thanh khoan USD")
    elif nav == "khoi-ngoai":
        ui.h2("Khối ngoại")
        with ui.card("Khối ngoại mua/bán ròng theo tháng", "triệu USD", help="7 thị trường (VN, Hàn, Đài, Indo, Thái, Malaysia), quy USD.", key="tg_kn",
                     toggles={"Hiển thị": ["Theo tháng", "Luỹ kế"]}, default="1Y") as c:
            fr = dl.flows_region_df(c.d0, c.d1)
            fr.index = pd.to_datetime(fr.index, format="%m/%Y")
            fr.index.name = "Tháng"
            d = fr.cumsum() if c.toggle["Hiển thị"] == "Luỹ kế" else fr
            fig = ui.fig_line(d, "triệu USD", zero=True, hover_nd=0, colors={"Việt Nam (HOSE)": ui.TOK["orange"], "EM Châu Á (tổng)": ui.TOK["ink"]})
            c.chart(fig, d, ten="Khoi ngoai khu vuc")
    else:
        ui.h2("Định giá")
        vr = dl.load("valuation_region_wide")
        cds = sorted(vr.code.unique())
        with ui.card("Định giá thị trường khu vực", "lần", help="P/E, P/B 12 thị trường (TradingView, SET, SSE, JPX, MSCI).", key="tg_val",
                     chips=cds, chip_default=[x for x in ["TV_VN", "TV_KR", "TV_TW", "TV_TH", "TV_ID", "TV_CN"] if x in cds], chip_multi=True,
                     toggles={"Chỉ tiêu": ["P/E", "P/B", "ROE"]}, default="3Y") as c:
            ct = {"P/E": "pe", "P/B": "pb", "ROE": "roe_ttm"}[c.toggle["Chỉ tiêu"]]
            p = vr[vr.code.isin(c.chip)].pivot_table(index="date", columns="code", values=ct, aggfunc="last")
            p.index.name = "Ngày"
            d = c.cut(p * (100 if ct == "roe_ttm" else 1))
            c.chart(ui.fig_line(d, "%" if ct == "roe_ttm" else "lần", hover_nd=2), d, ten=f"{c.toggle['Chỉ tiêu']} khu vuc")
        with ui.card("Snapshot định giá mới nhất", "", key="tg_snap", controls=False) as c:
            snap = vr.sort_values("date").groupby("code").last()[["date", "pe", "pb", "roe_ttm", "div_yield", "marketcap"]]
            snap["date"] = pd.to_datetime(snap["date"]).dt.strftime("%d/%m/%Y")
            c.table(snap.sort_values("pe").round(2), ten="Snapshot dinh gia khu vuc")


# =============================================================== TRAI PHIEU
def _bond_filter(b0, key):
    nam_min, nam_max = int(b0.nam_ph.min()), int(b0.nam_ph.max())
    with st.expander("Bộ lọc (năm phát hành, loại, ngành, CTCK bảo lãnh) — mặc định toàn thị trường", expanded=False):
        f1, f2, f3 = st.columns([2, 1.3, 1.3])
        nam = f1.slider("Năm phát hành", nam_min, nam_max, (max(nam_min, 2017), nam_max), key=f"{key}_nam")
        loai = f2.multiselect("Loại", ["Riêng lẻ trong nước", "Quốc tế (USD)"], default=["Riêng lẻ trong nước", "Quốc tế (USD)"], key=f"{key}_loai")
        ng = f3.multiselect("Ngành", dl.NGANH_TP, default=[], key=f"{key}_ng")
        g1, g2 = st.columns(2)
        top_ctck = b0.groupby("ctck_bao_lanh").gia_tri_ty.sum().sort_values(ascending=False)
        ctck = g1.multiselect("CTCK bảo lãnh / thu xếp", list(top_ctck.index), default=[], key=f"{key}_ctck")
        tc = g2.multiselect("Độ tin cậy CTCK", ["cao", "kha", "thap", "proxy"], default=[], key=f"{key}_tc")
    b = b0[(b0.nam_ph >= nam[0]) & (b0.nam_ph <= nam[1]) & b0.loai.isin(loai or list(b0.loai.unique()))]
    if ng:
        b = b[b.nganh.isin(ng)]
    if ctck:
        b = b[b.ctck_bao_lanh.isin(ctck)]
    if tc:
        b = b[b.do_tin_cay.isin(tc)]
    return b if len(b) else b0


def trai_phieu(ctx, nav):
    LAST = ctx["last"]
    if nav == "gia-loi-suat":
        return _duong_cong(ctx)
    b0 = dl.bonds_df()
    b = _bond_filter(b0, nav)
    ls_all = dl.lai_suat_bq(b.assign(k=1), "k")
    ui.kpi_strip([
        ("Số lô TP", f"{len(b):,}".replace(",", "."), "", 0),
        ("Giá trị phát hành", f"{ui.fmt_vn(b.gia_tri_ty.sum() / 1e3, 0)} ngh.tỷ", "", 0),
        ("Đang lưu hành", f"{ui.fmt_vn(b.gia_tri_luu_hanh_ty.sum() / 1e3, 0)} ngh.tỷ", "", 0),
        ("Đã mua lại", f"{ui.fmt_vn(b.gt_mua_lai_luy_ke_ty.sum() / 1e3, 0)} ngh.tỷ", "", 0),
        ("Lãi suất BQ gia quyền", f"{ui.fmt_vn(ls_all.iloc[0], 2)}%" if len(ls_all) else "—", "", 0),
        ("Tổ chức phát hành", f"{b.to_chuc_phat_hanh.nunique():,}".replace(",", "."), "", 0),
    ])
    nam_max = int(b0.nam_ph.max())
    if nav == "phat-hanh":
        ui.h2("Quy mô phát hành")
        with ui.card("Giá trị phát hành theo năm: app so với VBMA", "tỷ đồng", help="HNX CBIS chỉ có phát hành riêng lẻ trong nước (+ TP USD quy đổi); "
                     "phần ra công chúng lấy từ báo cáo VBMA. ◆ = tổng trong nước theo VBMA.", key="tp_nam", controls=False) as c:
            full = b0[b0.nam_ph.between(2019, nam_max)]
            app_nam = full.pivot_table(index="nam_ph", columns="loai", values="gia_tri_ty", aggfunc="sum").reindex(columns=["Riêng lẻ trong nước", "Quốc tế (USD)"])
            vb = dl.VBMA_NAM.set_index("Năm")
            dd = pd.DataFrame({"Riêng lẻ trong nước (app)": app_nam["Riêng lẻ trong nước"], "Ra công chúng (VBMA)": vb["VBMA công chúng"],
                               "Trái phiếu USD (app, quy đổi)": app_nam["Quốc tế (USD)"]}).fillna(0)
            dd = dd[dd.index.notna()]
            dd.index = dd.index.astype(int).astype(str)
            dd.index.name = "Năm"
            fig = ui.fig_stack(dd, "tỷ đồng", colors={"Riêng lẻ trong nước (app)": ui.TOK["orange"], "Ra công chúng (VBMA)": ui.TOK["gray"],
                                                    "Trái phiếu USD (app, quy đổi)": ui.TOK["orange_light"]})
            vt = vb[["VBMA tổng trong nước"]].dropna()
            vt.index = vt.index.astype(int).astype(str)
            vt = vt[vt.index.isin(dd.index)]
            if fig is not None and len(vt):
                fig.add_trace(go.Scatter(x=vt.index, y=vt["VBMA tổng trong nước"], mode="markers", name="VBMA tổng trong nước",
                                         marker=dict(symbol="diamond", size=12, color=ui.TOK["ink"]), hovertemplate="%{y:,.0f}<extra>VBMA tổng</extra>"))
            bang = pd.DataFrame({"App riêng lẻ (tỷ)": app_nam["Riêng lẻ trong nước"], "VBMA riêng lẻ (tỷ)": vb["VBMA riêng lẻ"]})
            bang["Chênh app – VBMA (%)"] = (bang["App riêng lẻ (tỷ)"] / bang["VBMA riêng lẻ (tỷ)"] - 1) * 100
            bang["VBMA công chúng (tỷ)"] = vb["VBMA công chúng"]
            bang["VBMA tổng trong nước (tỷ)"] = vb["VBMA tổng trong nước"]
            bang = bang.loc[bang.index.isin(range(2021, nam_max + 1))].round(1)
            bang.index.name = "Năm"
            c.chart(fig, dd, last=b0.ngay_phat_hanh.max(), ten="Phat hanh theo nam")
            with c.body():
                st.dataframe(bang, width="stretch")
        with ui.card("Phát hành theo quý", "tỷ đồng", help="Theo bộ lọc hiện tại; chồng theo loại.", key="tp_quy", periods=["3Y", "5Y", "All"], default="5Y") as c:
            q = b.pivot_table(index="quy_ph", columns="loai", values="gia_tri_ty", aggfunc="sum").fillna(0)
            q.index = pd.PeriodIndex(q.index, freq="Q").to_timestamp(how="end").normalize()      # cuoi quy
            q.index.name = "Quý"
            d = c.cut(q)
            c.chart(ui.fig_stack(d, "tỷ đồng", colors={"Riêng lẻ trong nước": ui.TOK["orange"], "Quốc tế (USD)": ui.TOK["gray"]}), d, ten="Phat hanh theo quy")
        ui.h2("Đáo hạn & tổ chức")
        with ui.card("Áp lực đáo hạn phần đang lưu hành", "tỷ đồng", help="Giá trị còn lưu hành theo năm đáo hạn, 10 năm tới, chồng theo ngành.", key="tp_daohan", controls=False) as c:
            dhn = (b[(b.gia_tri_luu_hanh_ty > 0) & (b.nam_dh >= LAST.year) & (b.nam_dh <= LAST.year + 10)]
                   .pivot_table(index="nam_dh", columns="nganh", values="gia_tri_luu_hanh_ty", aggfunc="sum").reindex(columns=dl.NGANH_TP).fillna(0))
            dhn = dhn.loc[:, dhn.sum() > 0]
            dhn.index = dhn.index.astype(int).astype(str)
            dhn.index.name = "Năm"
            c.chart(ui.fig_stack(dhn, "tỷ đồng"), dhn, last=b0.ngay_phat_hanh.max(), ten="Dao han theo nganh")
        a1, a2 = st.columns(2)
        with a1:
            with ui.card("Top hệ sinh thái theo giá trị phát hành", "tỷ đồng", key="tp_hst", controls=False) as c:
                top = b.groupby("parent_group").gia_tri_ty.sum().sort_values(ascending=False).head(15)
                c.chart(ui.fig_hbar(top, "tỷ đồng", sign=False, nd=0), top.to_frame("tỷ"), last=b0.ngay_phat_hanh.max(), ten="Top he sinh thai")
        with a2:
            with ui.card("Top CTCK bảo lãnh / thu xếp", "tỷ đồng, độ tin cậy cao/khá", key="tp_ctck", controls=False) as c:
                tc_ok = b[b.do_tin_cay.isin(["cao", "kha"])]
                src = tc_ok if len(tc_ok) else b
                topc = src.groupby("ctck_bao_lanh").gia_tri_ty.sum().sort_values(ascending=False).head(15)
                c.chart(ui.fig_hbar(topc, "tỷ đồng", sign=False, color=ui.TOK["brown"], nd=0), topc.to_frame("tỷ"), last=b0.ngay_phat_hanh.max(), ten="Top CTCK")
        with ui.card("Chi tiết từng lô", "500 lô gần nhất theo bộ lọc", key="tp_chitiet", controls=False) as c:
            cot = ["ma_tp", "to_chuc_phat_hanh", "ma_ck", "parent_group", "nganh", "loai", "ngay_phat_hanh", "ngay_dao_han", "gia_tri_ty",
                   "gia_tri_luu_hanh_ty", "lai_suat", "ky_han", "tinh_trang", "ctck_bao_lanh", "do_tin_cay"]
            ct = b[[x for x in cot if x in b]].sort_values("ngay_phat_hanh", ascending=False)
            c.table(ct.head(500).set_index("ma_tp"), ten="Trai phieu chi tiet", height=420)
    else:
        ui.h2("Cơ cấu theo ngành")
        with ui.card("Cơ cấu phát hành theo ngành", "tỷ đồng", help="9 ngành kiểu VBMA do pipeline gán (classify_issuers.py).", key="tp_nganh",
                     toggles={"Hiển thị": ["Giá trị", "Tỷ trọng"]}, controls=False) as c:
            cn = b.pivot_table(index="nam_ph", columns="nganh", values="gia_tri_ty", aggfunc="sum").reindex(columns=dl.NGANH_TP).fillna(0)
            cn = cn.loc[:, cn.sum() > 0]
            cn.index = cn.index.astype(int).astype(str)
            cn.index.name = "Năm"
            c.chart(ui.fig_stack(cn, "tỷ đồng", normalize=c.toggle["Hiển thị"] == "Tỷ trọng"), cn, last=b0.ngay_phat_hanh.max(), ten="Co cau nganh")
            ty = (cn.div(cn.sum(axis=1), axis=0) * 100).round(1)
            rows = []
            for y, v in dl.VBMA_NGANH.items():
                if str(y) in ty.index:
                    for k, pct in v.items():
                        rows.append({"Năm": y, "Ngành": k, "App (%)": ty.loc[str(y), k] if k in ty else np.nan, "VBMA (%)": pct})
            if rows:
                ui.note("Đối chiếu VBMA (riêng lẻ): " + " · ".join(f"{r['Năm']} {r['Ngành']} app {ui.fmt_vn(r['App (%)'], 1)}% / VBMA {ui.fmt_vn(r['VBMA (%)'], 1)}%" for r in rows))
        ui.h2("Lãi suất phát hành")
        with ui.card("Lãi suất phát hành bình quân gia quyền", "%/năm", help="Gia quyền theo giá trị phát hành; ◆ = VBMA toàn thị trường (năm).", key="tp_ls",
                     chips=dl.NGANH_TP, chip_default=["Ngân hàng", "Bất động sản"], chip_multi=True, toggles={"Tần suất": ["Quý", "Năm"]}, controls=False) as c:
            cot_t = "quy_ph" if c.toggle["Tần suất"] == "Quý" else "nam_ph"
            parts = [dl.lai_suat_bq(b, cot_t).rename("Toàn thị trường")]
            for g in c.chip:
                parts.append(dl.lai_suat_bq(b[b.nganh == g], cot_t).rename(g))
            ls = pd.concat(parts, axis=1)
            ls.index = ls.index.astype(int).astype(str) if cot_t == "nam_ph" else ls.index.astype(str)
            ls.index.name = "Kỳ"
            fig = ui.fig_line(ls, "%/năm", hover_nd=2, markers=True, colors={"Toàn thị trường": ui.TOK["ink"]})
            if fig is not None:
                fig.update_xaxes(type="category")
                if cot_t == "nam_ph":
                    vbl = dl.VBMA_NAM[["Năm", "VBMA LS BQ (%)"]].dropna()
                    vbl["Kỳ"] = vbl["Năm"].astype(int).astype(str)
                    vbl = vbl[vbl["Kỳ"].isin(ls.index)]
                    fig.add_trace(go.Scatter(x=vbl["Kỳ"], y=vbl["VBMA LS BQ (%)"], mode="markers", name="VBMA toàn TT",
                                             marker=dict(symbol="diamond", size=12, color=ui.TOK["down"])))
            c.chart(fig, ls.round(2), last=b0.ngay_phat_hanh.max(), ten="Lai suat phat hanh BQ")
        with ui.card("Từng lô phát hành: lãi suất theo thời gian", "%/năm, bong bóng = giá trị", help="Tối đa 3.000 lô lớn nhất theo bộ lọc.",
                     key="tp_bubble", controls=False) as c:
            sc = b[b.lai_suat.notna() & (b.lai_suat > 0) & (b.gia_tri_ty > 0)].copy()
            if len(sc) > 3000:
                sc = sc.nlargest(3000, "gia_tri_ty")
            sc = sc.rename(columns={"ngay_phat_hanh": "Ngày phát hành", "lai_suat": "Lãi suất", "gia_tri_ty": "Giá trị (tỷ)", "nganh": "Ngành"})
            fig = ui.fig_bubble(sc, "Ngày phát hành", "Lãi suất", "Giá trị (tỷ)", "Ngành", text="to_chuc_phat_hanh", unit="%/năm", ylim=[0, 18])
            c.chart(fig, sc[["ma_tp", "to_chuc_phat_hanh", "Ngành", "Ngày phát hành", "Lãi suất", "Giá trị (tỷ)", "ky_han"]].set_index("ma_tp"),
                    last=b0.ngay_phat_hanh.max(), ten="Lai suat tung lo")
        with ui.card("Lãi suất BQ gia quyền theo năm × ngành", "%/năm", key="tp_ls_bang", controls=False) as c:
            bang_ls = b[b.lai_suat.notna() & (b.lai_suat > 0) & (b.gia_tri_ty > 0)]
            piv = bang_ls.groupby(["nam_ph", "nganh"]).apply(lambda x: np.average(x.lai_suat, weights=x.gia_tri_ty)).unstack().reindex(columns=dl.NGANH_TP)
            piv["Toàn thị trường"] = dl.lai_suat_bq(bang_ls, "nam_ph")
            piv.index = piv.index.astype(int)
            piv.index.name = "Năm"
            c.table(piv.round(2).iloc[::-1], ten="Lai suat nam x nganh")


@st.cache_data(show_spinner="Đang dựng đường cong lợi suất ...")
def _duong_cong_cache(as_of, window, tin_cay, min_bond, mt):
    return dl.duong_cong(pd.Timestamp(as_of).date(), window, tin_cay, min_bond)


# ---- dia hinh 3D: moi lat cat = 1 duong cong, tinh san o bond-pivot/scripts/yield_curve_ts.py (29/12/2026)
TPCP_TEN = "Trái phiếu Chính phủ"
TPCP_KY = {0.25: "3 tháng", 0.5: "6 tháng", 1: "1 năm", 2: "2 năm", 3: "3 năm", 5: "5 năm", 7: "7 năm", 10: "10 năm", 15: "15 năm"}
KY_TEN = {"0.1-0.5N": "Dưới 0,5 năm", "0.5-1N": "0,5–1 năm", "1-2N": "1–2 năm", "2-3N": "2–3 năm", "3-5N": "3–5 năm",
          "5-7N": "5–7 năm", "7-10N": "7–10 năm", ">10N": "Trên 10 năm"}
MAU_YTM = [[0, "#fbe9d8"], [.25, "#f0c08f"], [.5, "#e08a45"], [.75, "#b3551c"], [1, "#5e2c0f"]]


def _lat_cat(ts, che_do, nganh):
    """-> (YTM ngay x ky han, so ma ngay x ky han hoac None). Ngay nao / o nao thieu ma thi NaN (khong noi suy)."""
    ngay = pd.DatetimeIndex(sorted(ts[ts.che_do == che_do].ngay_moc.unique()))
    if nganh == TPCP_TEN:
        p = dl.load("tpcp_curve").pivot_table(index="ngay", columns="ky_han_nam", values="spot_nam").sort_index()
        return p.reindex(ngay, method="ffill", limit=5)[[k for k in TPCP_KY if k in p.columns]].rename(columns=TPCP_KY), None
    g = ts[(ts.che_do == che_do) & (ts.nganh == nganh) & (ts.ve == 1)]
    ky = [k for k in KY_TEN if k in set(g.ky_han)]
    z, n = (g.pivot(index="ngay_moc", columns="ky_han", values=v).reindex(index=ngay, columns=ky).rename(columns=KY_TEN) for v in ("ytm", "n_bond"))
    return z, n


def _fig_dia_hinh(z, n, kieu, tuan):
    """Mat dia hinh (cu o sau -> moi o truoc) hoac ban do nhiet."""
    ngay, x = z.index, list(range(z.shape[1]))
    y, c = list(range(len(ngay))), len(ngay) - 1
    lo, hi = np.nanpercentile(z.values, [5, 95])
    chu = [["" if pd.isna(v) else f"{d:%d/%m/%Y}<br>{k}: <b>{ui.fmt_vn(v, 2)}%</b>" + (f"<br>{int(n.iat[i, j])} trái phiếu" if n is not None else "")
            for j, (k, v) in enumerate(h.items())] for i, (d, h) in enumerate(z.iterrows())]
    mau = dict(colorscale=MAU_YTM, colorbar=dict(orientation="h", thickness=10, len=0.5, x=0.5, xanchor="center", y=-0.02, yanchor="top",
                                                         ticksuffix="%", outlinewidth=0))
    thang = [i for i in range(1, len(ngay)) if ngay[i].month != ngay[i - 1].month and ngay[i].month % (6 if tuan else 2) == 1 and i < c * 0.94]
    moc, nhan = thang + [c], [f"{ngay[i]:%m/%y}" for i in thang] + [f"{ngay[c]:%d/%m/%Y}"]
    if kieu == "Bản đồ nhiệt":
        fig = go.Figure(go.Heatmap(x=list(z.columns), y=y, z=z.values, text=chu, hoverinfo="text", zmin=lo, zmax=hi, hoverongaps=False, **mau))
        fig.update_traces(colorbar_y=-0.09)
        fig.update_layout(height=600, hovermode="closest", margin=dict(l=6, r=6, t=16, b=70), plot_bgcolor="#d5d9de",
                          yaxis=dict(tickvals=moc, ticktext=nhan, showgrid=False, range=[-0.5, c + 0.5]), xaxis=dict(range=[-0.5, len(x) - 0.5]))
        return fig
    fig = go.Figure(go.Surface(
        x=x, y=y, z=z.values, text=chu, hoverinfo="text", connectgaps=False, cmin=lo, cmax=hi, showlegend=False,
        lighting=dict(ambient=0.72, diffuse=0.55, specular=0.06, roughness=0.9),
        contours=dict(x=dict(show=True, color="#6b3a1c", width=1, start=0, end=len(x) - 1, size=1, highlight=False),
                      y=dict(show=True, color="#7d4a28", width=1, start=0, end=c, size=4 if tuan else 5), z=dict(highlight=False)), **mau))
    truoc = int(ngay.get_indexer([ngay[-1] - pd.DateOffset(years=1)], method="nearest")[0])
    for i, m, ten in ((truoc, "#2a78d6", "12 tháng trước"), (c, ui.TOK["ink"], "Mới nhất")):
        h = z.iloc[i]
        fig.add_trace(go.Scatter3d(x=x, y=[i] * len(x), z=[None if pd.isna(v) else v + (hi - lo) * 0.006 for v in h], mode="lines+markers",
                                   name=f"{ten} ({ngay[i]:%d/%m/%Y})", line=dict(color=m, width=6), marker=dict(size=3, color=m), hoverinfo="skip"))
    truc = dict(gridcolor=ui.TOK["rule_soft"], zeroline=False, showspikes=False, title=dict(text=""), tickfont=dict(size=11, color=ui.TOK["ink2"]))
    mat = dict(eye=dict(x=-2.2, y=0, z=0.45)) if kieu == "3D dọc thời gian" else dict(eye=dict(x=1.25, y=-1.9, z=0.95))
    fig.update_layout(height=640, margin=dict(l=0, r=0, t=8, b=44), legend=dict(orientation="v", x=0.01, y=0.99, yanchor="top", font=dict(size=12)),
                      scene=dict(aspectmode="manual", aspectratio=dict(x=1.05, y=1.65, z=0.62), dragmode="turntable",
                                 camera=dict(center=dict(x=0, y=0, z=-0.18), **mat),
                                 xaxis=dict(truc, tickvals=x, ticktext=list(z.columns)),
                                 yaxis=dict(truc, autorange="reversed", tickvals=moc, ticktext=nhan),
                                 zaxis=dict(truc, ticksuffix="%", range=[np.floor(np.nanmin(z.values)), np.ceil(np.nanmax(z.values))])))
    return fig


def _dia_hinh():
    """The dia hinh 3D theo NGANH (PV2: khong can tung ma)."""
    if not os.path.exists(dl.REGISTRY["yield_curve_ts"][2]):
        ui.card_empty("Đường cong theo thời gian", "%/năm", "Chưa có yield_curve_ts.csv — chạy pipeline bonds.", key="yc_ts_none")
        return
    ts = dl.load("yield_curve_ts")
    co = set(ts[ts.ve == 1].nganh)
    chips = [n for n in [dl._yc().TOAN_TT, dl._yc().TRU_NH] + dl.NGANH_TP if n in co] + [TPCP_TEN]
    with ui.card("Đường cong theo thời gian", "YTM %/năm", key="yc_ts", controls=False, chips=chips, chip_default="Bất động sản", chip_label="Ngành",
                 toggles={"Nhịp": ["Từng ngày", "Từng tuần"], "Kiểu": ["3D", "3D dọc thời gian", "Bản đồ nhiệt"]}) as c:
        tuan = c.toggle["Nhịp"] == "Từng tuần"
        z, n = _lat_cat(ts, "tuan" if tuan else "ngay", c.chip)
        if z.empty or not z.shape[1]:
            c.empty("Ngành này giao dịch quá thưa để vẽ từng ngày. Chọn «Từng tuần».")
            return
        with c.body():
            st.plotly_chart(_fig_dia_hinh(z, n, c.toggle["Kiểu"], tuan), width="stretch", key="fig_yc_ts",
                            config={"displaylogo": False, "responsive": True, "modeBarButtons": [["toImage"]]})
            cach = ("Phiên gần nhất tính tới mỗi mốc." if c.chip == TPCP_TEN else
                    f"Mỗi {'tuần' if tuan else 'ngày'} một đường cong, bình quân theo giá trị lô của giao dịch trong {'30 ngày' if tuan else '5 phiên'} gần nhất. "
                    f"{'Ô xám' if c.toggle['Kiểu'] == 'Bản đồ nhiệt' else 'Chỗ hở'} là {'tuần' if tuan else 'ngày'} có dưới 3 mã giao dịch.")
            huong = "Hàng trên cùng là mới nhất." if c.toggle["Kiểu"] == "Bản đồ nhiệt" else (
                "Cũ bên trái, mới bên phải." if c.toggle["Kiểu"] == "3D dọc thời gian" else "Cũ ở phía sau, mới ở phía trước.") + " Kéo chuột để xoay, lăn để phóng to."
            ui.note(f"{huong} {cach} Không phụ thuộc các ô chọn ở đầu trang.")
        z.index.name = "Ngày"
        c.export(z.round(3), ten=f"Duong cong theo thoi gian {c.chip}")


def _duong_cong(ctx):
    ui.callout("Giá giao dịch <b>sàn TPDN riêng lẻ HNX</b> (từ 19/07/2023, giá gộp) → YTM từng giao dịch → đường cong theo ngành tại as-of và 1/3/6/12 tháng "
               "trước. YTM bucket = bình quân gia quyền theo giá trị lô, đã cắt điểm phân tán (1,5·IQR).")
    yall = dl.bond_yields_prepared("thap")
    if yall.empty:
        ui.card_empty("Đường cong lợi suất TPDN", "", "Chưa có bond_yields.csv — chạy pipeline bonds.", key="yc_none")
        return
    d_last = yall.d.max().date()
    k1, k2, k3, k4 = st.columns([1.2, 1, 1.4, 0.8])
    as_of = k1.date_input("As-of", value=d_last, min_value=yall.d.min().date(), max_value=d_last, format="DD/MM/YYYY", key="yc_asof")
    window = k2.selectbox("Cửa sổ (ngày GD trước mốc)", [20, 30, 45, 60, 90], index=1, key="yc_win")
    tin_cay = k3.selectbox("Độ tin cậy YTM tối thiểu", ["kha", "cao", "thap"], index=0, key="yc_tc",
                           format_func=lambda v: {"cao": "cao — chỉ lãi cố định", "kha": "cao + kha (mặc định)", "thap": "tất cả"}[v])
    min_bond = k4.number_input("Tối thiểu bond/bucket", 2, 10, 3, key="yc_minb")
    long, fit, charts, wide = _duong_cong_cache(str(as_of), int(window), tin_cay, int(min_bond), dl.yields_ver())
    if long.empty:
        ui.card_empty("Đường cong lợi suất TPDN", "", "Không đủ giao dịch trong cửa sổ đã chọn.", key="yc_none2")
        return
    yc = dl._yc()
    MOC_NHAN = {m: ("Hiện tại" if m == "0M" else m + " trước") + " (%s)" % pd.Timestamp(d).strftime("%d/%m/%y")
                for m, d in long.drop_duplicates("moc").set_index("moc").ngay_moc.items()}
    MAU = {"12M": "#f0c9a8", "6M": "#e9ad7c", "3M": "#ed7d31", "1M": "#b3551c", "0M": "#7a4a2a"}
    long["Mốc"] = long.moc.map(MOC_NHAN)

    def _curve_fig(nganh):
        sub = long[long.nganh == nganh].sort_values("ky_han_tb")
        if sub.empty:
            return None
        fig = go.Figure()
        for m, _ in yc.MOC:
            if m in charts.get(nganh, {}):
                g, tpc, d_moc = charts[nganh][m]
                fig.add_trace(go.Scatter(x=g.ttm_nam, y=g.ytm, mode="markers", name=MOC_NHAN[m], legendgroup=m, showlegend=False,
                                         marker=dict(color=MAU[m], opacity=0.3, size=np.clip(np.sqrt(g.w_lo.fillna(1)) * 1.2, 4, 22)),
                                         text=g.ma_gd + " — " + g.to_chuc_phat_hanh.astype(str).str[:40],
                                         hovertemplate="%{text}<br>Kỳ hạn %{x:.2f}N · YTM %{y:.2f}%<extra></extra>"))
        for m, _ in yc.MOC:
            s = sub[sub.moc == m]
            if len(s):
                fig.add_trace(go.Scatter(x=s.ky_han_tb, y=s.ytm, mode="lines+markers", name=MOC_NHAN[m], legendgroup=m,
                                         line=dict(color=MAU[m], width=2.2), marker=dict(size=7),
                                         customdata=np.stack([s.n_bond, s.spread_bps.fillna(0)], axis=1),
                                         hovertemplate="%{x:.2f}N · YTM %{y:.2f}% · %{customdata[0]} bond · spread %{customdata[1]:.0f} bps<extra>" + MOC_NHAN[m] + "</extra>"))
        m0 = charts.get(nganh, {}).get("0M")
        if m0 and m0[1]:
            tpc = pd.DataFrame({"x": m0[1][0], "y": m0[1][1]})
            tpc = tpc[(tpc.x >= 0.1) & (tpc.x <= 20)]
            fig.add_trace(go.Scatter(x=tpc.x, y=tpc.y, mode="lines", name="TPCP spot (as-of)", line=dict(color=ui.TOK["ink2"], width=1.5, dash="dash"),
                                     hovertemplate="%{x:.2f}N · %{y:.2f}%<extra>TPCP</extra>"))
        ylo = max(0.0, float(sub.ytm.min()) - 3)
        fig.update_layout(height=360, hovermode="closest", xaxis=dict(type="log", range=[np.log10(0.1), np.log10(20)], title="Kỳ hạn còn lại (năm)",
                                                                       tickvals=[0.25, 0.5, 1, 2, 3, 5, 7, 10, 15], ticktext=["0,25", "0,5", "1", "2", "3", "5", "7", "10", "15"]),
                          yaxis=dict(title="YTM (%/năm)", range=[ylo, float(sub.ytm.max()) + 3]))
        return fig

    ui.h2("Đường cong theo ngành")
    nganh_co = [n for n in [yc.TOAN_TT, yc.TRU_NH] + dl.NGANH_TP if n in set(long.nganh)]
    chon = st.multiselect("Ngành", nganh_co, default=nganh_co[:4], key="yc_nganh")
    ui.note("Chấm = từng bond trong cửa sổ (kích thước ~ giá trị lô); đường = YTM bình quân gia quyền theo bucket kỳ hạn; nét đứt = spot TPCP. Nhạt → đậm = 12M trước → hiện tại.")
    for i in range(0, len(chon), 2):
        cols = st.columns(2)
        for j, ng in enumerate(chon[i:i + 2]):
            with cols[j]:
                with ui.card(ng, "YTM %/năm", key=f"yc_{ui.slug(ng)}", controls=False) as c:
                    sub = long[long.nganh == ng]
                    c.chart(_curve_fig(ng), sub.set_index("ngay_moc")[["moc", "ky_han", "ky_han_tb", "n_bond", "ytm", "ytm_median", "spread_bps"]],
                            last=pd.Timestamp(as_of), ten=f"Duong cong {ng}")
    ui.h2("Đường cong theo thời gian")
    _dia_hinh()
    ui.h2("Bảng dịch chuyển")
    with ui.card("YTM bình quân gia quyền theo ngành × bucket kỳ hạn", "% và thay đổi (bps) so với các mốc", key="yc_wide", controls=False) as c:
        c.table(wide.set_index(["nganh", "ky_han"]), ten="Dich chuyen duong cong")
        if len(fit):
            fw = fit.pivot_table(index=["nganh", "ky_han_nam"], columns="moc", values="ytm_fit")
            fw = fw.reindex(columns=[m for m, _ in yc.MOC if m in fw.columns])
            with c.body():
                st.markdown("**Tại kỳ hạn chuẩn (nội suy giữa các bucket)**")
                st.dataframe(fw.round(2), width="stretch")
    ui.h2("Giá & YTM từng mã")
    gan = yall[yall.d >= pd.Timestamp(as_of) - pd.Timedelta(days=90)]
    top = gan.groupby("ma_gd").gt_ty.sum().sort_values(ascending=False)
    ten_ma = yall.drop_duplicates("ma_gd").set_index("ma_gd").to_chuc_phat_hanh
    ma = st.selectbox("Mã trái phiếu (sắp theo GTGD 90 ngày)", list(top.index), format_func=lambda m: "%s — %s" % (m, str(ten_ma.get(m, ""))[:60]), key="yc_ma")
    h = yall[yall.ma_gd == ma].sort_values("d").set_index("d")
    info = h.iloc[-1]
    ls_ky = info.get("lai_suat_ky")         # lai suat ky chua phien gan nhat (VSDC), khac lai suat phat hanh voi trai phieu tha noi / ket hop
    ls_ky = f"đang tính {ui.fmt_vn(ls_ky, 2)}%" if pd.notna(ls_ky) and abs(ls_ky - info.lai_suat) > 0.005 else ""
    ui.kpi_strip([("Ngành", str(info.nganh), "", 0), ("Lãi suất PH", f"{ui.fmt_vn(info.lai_suat, 2)}%", ls_ky, 0),
                  ("Đáo hạn", pd.Timestamp(info.ngay_dao_han).strftime("%d/%m/%Y") if pd.notna(info.ngay_dao_han) else "—", "", 0),
                  ("Giá BQ gần nhất", f"{ui.fmt_vn(info.gia_bq_pct, 1)}% MG", "", 0), ("YTM gần nhất", f"{ui.fmt_vn(info.ytm, 2)}%", "", 0),
                  ("Độ tin cậy", str(info.do_tin_cay_ytm), str(info.loai_lai_suat) if pd.notna(info.loai_lai_suat) else "", 0)])
    ser = h[["gia_bq_pct", "ytm", "spread_bps"]].rename(columns={"gia_bq_pct": "Giá BQ (% mệnh giá)", "ytm": "YTM (%)", "spread_bps": "Spread (bps)"})
    ser.index.name = "Ngày"
    a1, a2 = st.columns(2)
    with a1:
        with ui.card(f"{ma} — giá bình quân ngày", "% mệnh giá (giá gộp)", key="yc_gia", controls=False) as c:
            c.chart(ui.fig_line(ser[["Giá BQ (% mệnh giá)"]], "% MG", hover_nd=1, markers=True), ser, ten=f"{ma} gia", height=300)
    with a2:
        with ui.card(f"{ma} — YTM theo ngày", "%/năm", key="yc_ytm", controls=False) as c:
            c.chart(ui.fig_line(ser[["YTM (%)"]], "%/năm", hover_nd=2, markers=True), ser, ten=f"{ma} YTM", height=300)
    with ui.card(f"{ma} — giao dịch", "300 giao dịch gần nhất", key="yc_bang_ma", controls=False) as c:
        bang_ma = h.reindex(columns=["ma_gd", "kl", "gt_ty", "gia_bq_pct", "gia_cuoi_pct", "lai_suat_ky", "ytm", "ytm_gia_cuoi", "tpcp_spot", "spread_bps",
                                     "ttm_nam", "mo_hinh_cf", "do_tin_cay_ytm"]).iloc[::-1]
        c.table(bang_ma.head(300), ten=f"{ma} giao dich", height=360)
    ui.h2("TPCP benchmark")
    tp = dl.load("tpcp_curve")
    with ui.card("Đường cong spot TPCP tại các mốc", "%/năm", key="yc_tpcp", controls=False) as c:
        if tp.empty:
            c.empty()
        else:
            moc_ngay = long.drop_duplicates("moc").set_index("moc").ngay_moc
            tps = tp.assign(ngay=tp.ngay.dt.strftime("%Y-%m-%d"))
            out = {}
            for m, _ in yc.MOC:
                if m in moc_ngay:
                    tpc = yc.tpcp_curve_on(tps, pd.Timestamp(moc_ngay[m]).date())
                    if tpc:
                        out[MOC_NHAN[m]] = pd.Series(tpc[1], index=[f"{x:g}N" for x in tpc[0]])
            d = pd.DataFrame(out)
            d.index.name = "Kỳ hạn"
            fig = ui.fig_line(d, "%/năm", hover_nd=2, markers=True, colors={MOC_NHAN[m]: MAU[m] for m in MAU if m in MOC_NHAN})
            if fig is not None:
                fig.update_xaxes(type="category")
            c.chart(fig, d.round(3), last=pd.Timestamp(as_of), ten="TPCP cac moc")
    with ui.card("Spot TPCP theo thời gian", "%/năm", key="yc_tpcp_ts", default="1Y") as c:
        ky = c.cut(dx.tpcp_series())
        c.chart(ui.fig_line(ky, "%/năm", hover_nd=2), ky, ten="TPCP spot chuoi", height=300)


# ================================================================== TIN TUC (13/10/2026: BCTC moi cong bo - bctc-scan)
LOAI_TEN = {"quy": "Quý", "soat_xet": "Soát xét", "kiem_toan": "Kiểm toán", "khac": "Khác"}
PV_TEN = {"hop_nhat": "Hợp nhất", "rieng": "Riêng", "cong_ty_me": "Công ty mẹ", "khong_ro": "—"}
SAN = ["HOSE", "HNX", "UPCOM"]
PN_TOG = {"Phân ngành": ["Cấp 2", "Cấp 1", "Cấp 3"]}          # 03/11/2026: cùng phân ngành ICB Vietcap như trang Hiệu suất
UOC = "~"                                                    # gio_dang "~" = ngày ước (bctc_scan: CafeF migrate / file đăng bù)
UOC_TIP = "Ngày ước = cuối kỳ + hạn nộp (quý 30 / bán niên 45 / năm 90 ngày): nguồn không còn ngày đăng gốc (CafeF chuyển hệ thống 03/2023, file đăng bù)"
KY_RE = re.compile(r"\d{4}(Q[1-4]|H1|FY)")


def _pn(c):
    return (int(str(c.toggle.get("Phân ngành", "Cấp 2"))[-1]), True)


def _nganh_map(pn) -> pd.Series:
    """mã -> ngành theo phân ngành của app (ICB Vietcap cấp pn[0], tách Vingroup); mã chưa có ICB -> nhóm TradingView."""
    s = dl.nganh_ma(pn)
    try:
        s = dl.meta(pn)["nhom"].combine_first(s)
    except Exception:  # noqa: BLE001
        pass
    return s


def _ky_sort(ky: str):
    """Khoá sắp kỳ mới -> cũ: (năm, tháng cuối kỳ, quý trước soát xét trước kiểm toán)."""
    m = KY_RE.fullmatch(str(ky))
    if not m:
        return (0, 0, 9)
    p = m.group(1)
    return (int(str(ky)[:4]), {"Q1": 3, "Q2": 6, "Q3": 9, "Q4": 12, "H1": 6, "FY": 12}[p], {"FY": 0, "H1": 1}.get(p, 2))


def _ngay_html(ngay, gio, small=True) -> str:
    if str(gio) == UOC:
        return f'<span title="{UOC_TIP}" style="color:var(--ink-3)">~{ngay:%d/%m/%Y}</span>'
    return f'{ngay:%d/%m/%Y}' + (f' <small style="color:var(--ink-3)">{gio}</small>' if small and gio else "")


def _ky_hien_hanh(today: pd.Timestamp) -> str:
    """Quý gần nhất đã kết thúc: 13/10/2026 -> 2026Q3; tháng 1-3 -> Q4 năm trước."""
    q = (today.month - 1) // 3
    return f"{today.year - 1}Q4" if q == 0 else f"{today.year}Q{q}"


BCTC_COLS = ["symbol", "exchange", "ten_dn", "ky", "loai", "pham_vi", "ngay_cong_bo", "gio_dang", "tieu_de", "url_pdf", "url_nguon", "nguon",
             "nguon_khac", "url_pdf_khac"]
BCTC_CAT = ["ten_dn", "ky", "loai", "pham_vi", "gio_dang", "url_nguon", "nguon", "nguon_khac", "Loại", "Phạm vi"]   # không groupby các cột này


def _bctc_pq() -> str:
    return os.path.join(os.path.dirname(dl.reg_path("bctc_congbo")), "bctc_congbo_latest.parquet")


@st.cache_resource(show_spinner="Đang nạp lịch sử công bố BCTC ...", max_entries=1)
def _bctc_df(mt: float) -> pd.DataFrame:
    """bctc_congbo đã chuẩn hoá: ngày Timestamp, tên loại/phạm vi, bỏ trùng chéo nguồn (CafeF + Vietstock + HOSE cùng mã/kỳ/loại/phạm vi
    -> giữ bản sớm nhất; file đã gộp sẵn từ bctc_scan, cột nguon_khac/url_pdf_khac = các nguồn khác cũng có file).
    03/11/2026: lịch sử từ 2000 (~160k dòng) -> đọc parquet (nhanh 4x) + cột category (RAM 220 -> ~80 MB), cache_resource (không chép
    mỗi lần chạy lại; mọi chỗ dùng chỉ lọc / assign ra bảng mới, KHÔNG sửa tại chỗ)."""
    pq = _bctc_pq()
    try:
        d = pd.read_parquet(pq, columns=BCTC_COLS) if os.path.exists(pq) else dl.load("bctc_congbo")
    except Exception:  # noqa: BLE001 - parquet thiếu cột / hỏng -> CSV
        d = dl.load("bctc_congbo")
    if d is None or d.empty:
        return pd.DataFrame()
    d = d.copy()
    for c in BCTC_COLS:
        if c != "ngay_cong_bo":
            d[c] = d[c].fillna("").astype(str) if c in d else ""
    d["ngay_cong_bo"] = pd.to_datetime(d["ngay_cong_bo"], errors="coerce")
    d = d.dropna(subset=["ngay_cong_bo"])
    d = d.sort_values(["ngay_cong_bo", "gio_dang"]).drop_duplicates(["symbol", "ky", "loai", "pham_vi"], keep="first")
    d["Loại"] = d["loai"].map(LOAI_TEN).fillna(d["loai"])
    d["Phạm vi"] = d["pham_vi"].map(PV_TEN).fillna(d["pham_vi"])
    d = d.sort_values(["ngay_cong_bo", "gio_dang"], ascending=False).reset_index(drop=True)
    return d.astype({c: "category" for c in BCTC_CAT})


_NGUON_BADGE = {"cafef": ("CafeF", "#e8f1fb", "#1f5fa8"), "vietstock": ("Vietstock", "#e6f4ea", "#1e7a3b"), "hose": ("HOSE", "#fdf3ec", "#b3551c")}


def _bctc_badge(nguon: str, url_nguon: str, nguon_khac: str = "", url_pdf_khac: str = "") -> str:
    """Badge nguồn chính (CafeF / Vietstock / HOSE, link trang nguồn) + tooltip liệt kê nguồn khác cũng có file (PDF link nhỏ)."""
    ten, bg, fg = _NGUON_BADGE.get(str(nguon), (str(nguon) or "—", "var(--surface-2)", "var(--ink-3)"))
    khac = [x.strip() for x in str(nguon_khac or "").split(",") if x.strip()]
    urls = [u.strip() for u in str(url_pdf_khac or "").split("|")]
    tip = ("Sớm nhất: " + ten + (" · cũng có ở " + ", ".join(_NGUON_BADGE.get(k, (k,))[0] for k in khac) if khac else "")).replace('"', "'")
    style = f"display:inline-block;padding:1px 7px;border-radius:999px;font-size:11px;font-weight:600;background:{bg};color:{fg};line-height:16px"
    b = f'<span style="{style}" title="{tip}">{ten}</span>'
    if str(url_nguon).startswith("http"):
        b = f'<a href="{url_nguon}" target="_blank" rel="noopener" style="text-decoration:none">{b}</a>'
    extra = ""
    for i, k in enumerate(khac):
        u = urls[i] if i < len(urls) else ""
        kt = _NGUON_BADGE.get(k, (k,))[0]
        extra += (f' <a href="{u}" target="_blank" rel="noopener" style="color:var(--ink-3);font-size:11px" title="PDF {kt}">+{kt[:2]}</a>'
                  if u.startswith("http") else f' <span style="color:var(--ink-3);font-size:11px" title="{kt}">+{kt[:2]}</span>')
    return b + extra


def _bctc_html(t: pd.DataFrame, limit: int = 400) -> str:
    co_ng = "Ngành" in t.columns
    h = ['<div class="gn-tblwrap" style="max-height:560px;overflow:auto"><table class="gn-tbl"><thead><tr>'
         '<th>Ngày</th><th>Mã · tên</th>' + ('<th style="text-align:left">Ngành</th>' if co_ng else "") +
         '<th style="text-align:left">Sàn</th><th style="text-align:left">Kỳ</th>'
         '<th style="text-align:left">Loại</th><th style="text-align:left">Phạm vi</th><th style="text-align:left">Tiêu đề</th><th>File</th></tr></thead><tbody>']
    tt = t.head(limit).rename(columns={"Loại": "loai_t", "Phạm vi": "pv_t", "Ngành": "nganh_t"})
    for r in tt.itertuples(index=False):
        link = (f'<a href="{r.url_pdf}" target="_blank" rel="noopener">PDF</a>' if str(r.url_pdf).startswith("http") else "—")
        src = _bctc_badge(r.nguon, r.url_nguon, getattr(r, "nguon_khac", ""), getattr(r, "url_pdf_khac", ""))
        ten = str(r.ten_dn)[:38]
        ng = f'<td style="text-align:left"><small>{str(r.nganh_t)[:28]}</small></td>' if co_ng else ""
        h.append(f'<tr><td>{_ngay_html(r.ngay_cong_bo, r.gio_dang)}</td>'
                 f'<td><b>{r.symbol}</b> <small>{ten}</small></td>{ng}<td style="text-align:left">{r.exchange}</td>'
                 f'<td style="text-align:left"><b>{r.ky}</b></td><td style="text-align:left">{r.loai_t}</td>'
                 f'<td style="text-align:left">{r.pv_t}</td>'
                 f'<td style="text-align:left;white-space:normal;min-width:260px">{str(r.tieu_de)[:90]}</td><td>{link} <small>{src}</small></td></tr>')
    h.append("</tbody></table></div>")
    if len(t) > limit:
        h.append(f'<div class="gn-note">Hiện {limit}/{len(t)} dòng — tải CSV/Excel để lấy đủ.</div>')
    return "".join(h)


def _bctc_export(t: pd.DataFrame) -> pd.DataFrame:
    cols = ["ngay_cong_bo", "gio_dang", "symbol", "exchange", "ten_dn"] + (["Ngành"] if "Ngành" in t.columns else []) +         ["ky", "Loại", "Phạm vi", "tieu_de", "url_pdf", "url_nguon", "nguon", "nguon_khac", "url_pdf_khac"]
    out = t[cols].copy()
    out = out.astype({c: str for c in cols if out[c].dtype.name == "category"})
    out.columns = ["Ngày", "Giờ", "Mã", "Sàn", "Tên DN"] + (["Ngành"] if "Ngành" in t.columns else []) +         ["Kỳ", "Loại", "Phạm vi", "Tiêu đề", "PDF", "Nguồn (trang)", "Nguồn", "Nguồn khác", "PDF nguồn khác"]
    out["Giờ"] = out["Giờ"].replace(UOC, "ước")
    return out.set_index("Ngày")


def _bctc_moi(ctx):
    ui.h2("Báo cáo tài chính mới công bố")
    path = dl.reg_path("bctc_congbo")
    if not os.path.exists(path):
        try:                                     # 03/11/2026: phien cloud boot truoc ban parquet chi keo CSV -> tu keo file thieu tu Drive
            import cloud_boot
            if cloud_boot.is_cloud():
                with st.spinner("Đang kéo lịch sử công bố BCTC từ Drive ..."):
                    cloud_boot.pull_folder("bctc/bctc-scan", ["/data/bctc_congbo_latest.parquet"])
        except Exception:  # noqa: BLE001
            pass
    if not os.path.exists(path):
        ui.card_empty("BCTC mới công bố", "", f"Chưa có <code>{path}</code> — chạy <code>python D:\\bctc\\bctc-scan\\bctc_scan.py --full</code> "
                      "(bước <b>bctc-scan</b> AM/PM) hoặc kéo dữ liệu cloud về.", key="bctc_trong")
        return
    d = _bctc_df(max(dl._raw_mt(path), dl._raw_mt(_bctc_pq()) if os.path.exists(_bctc_pq()) else 0.0))
    if d.empty:
        ui.card_empty("BCTC mới công bố", "", "File rỗng — chạy lại bctc_scan.py --full.", key="bctc_trong")
        return
    today = pd.Timestamp.now().normalize()
    ky_hh = _ky_hien_hanh(today)
    try:
        san_ma = dl.meta()["exchange"]
    except Exception:  # noqa: BLE001
        san_ma = pd.Series(dtype=str)
    tong = san_ma.value_counts()
    tong = {s: int(tong.get(s, 0)) for s in SAN}
    tong_all = sum(tong.values()) or 1
    pub = d[(d["loai"] == "quy") & (d["ky"] == ky_hh)]
    # tử số cùng tập với mẫu số: mã đang niêm yết, sàn theo danh sách niêm yết (sàn ghi trong file BCTC có thể cũ -> >100%)
    pub_ny = pub[pub["symbol"].isin(san_ma.index)]
    n_hh = pub_ny["symbol"].nunique() if len(san_ma) else pub["symbol"].nunique()
    n_san = pub_ny["symbol"].drop_duplicates().map(san_ma).value_counts()
    hom_nay = d[d["ngay_cong_bo"] == today]
    tuan = d[d["ngay_cong_bo"] >= today - pd.Timedelta(days=today.weekday())]
    kpi = [(f"Đã công bố {ky_hh}", f"{n_hh}/{tong_all}", f"{n_hh / tong_all * 100:.1f}% DN niêm yết", 0)]
    for s in SAN:
        n = int(n_san.get(s, 0))
        kpi.append((f"{s} · {ky_hh}", f"{n}/{tong[s]}", f"{(n / tong[s] * 100) if tong[s] else 0:.1f}%", 0))
    kpi.append(("Công bố hôm nay", f"{len(hom_nay)}", f"{hom_nay['symbol'].nunique()} DN · {today:%d/%m}", 1 if len(hom_nay) else 0))
    kpi.append(("Tuần này", f"{len(tuan)}", f"{tuan['symbol'].nunique()} DN · từ T2 {today - pd.Timedelta(days=today.weekday()):%d/%m}", 0))
    ui.kpi_strip(kpi)

    # ---- (b) cong bo moi nhat: bang + bo loc
    with ui.card("Công bố mới nhất", "1 dòng = 1 file BCTC",
                 help="3 nguồn gộp (bước bctc-scan AM 10:30 + PM 18:30): CafeF FileBCTC.ashx + Vietstock GetDocument + HOSE api.hsx.vn (chỉ mã HOSE). "
                      "Mỗi BCTC (mã/kỳ/loại/phạm vi) giữ 1 dòng với ngày+giờ công bố SỚM NHẤT; badge = nguồn sớm nhất (bấm mở trang nguồn), "
                      "PDF = file của nguồn đó, '+Ca/+Vi/+HO' = nguồn khác cũng có file (bấm mở PDF đó). Kỳ: 2026Q3 quý · 2026H1 soát xét bán niên · "
                      "2025FY kiểm toán năm. Phạm vi '—' = công ty không có công ty con (BCTC duy nhất). Ngành = phân ngành ICB Vietcap "
                      "(nút Cấp 1/2/3, tách Vingroup) như trang Hiệu suất. Ngày '~' = ngày ước (file cũ không còn ngày đăng gốc).",
                 key="bctc_moi_nhat", periods=["1W", "1M", "3M", "1Y", "3Y", "All"], default="1M", toggles=PN_TOG, end=today) as c:
        d = d.assign(**{"Ngành": d["symbol"].map(_nganh_map(_pn(c))).fillna("Chưa phân ngành")})
        with c.body():
            f0, f1, f2, f3, f4, f5 = st.columns([1.6, 1.0, 1.2, 1.1, 1.1, 1])
            nganh = f0.multiselect("Ngành", sorted(d["Ngành"].unique()), default=[], key=f"bctc_nganh_{_pn(c)[0]}", placeholder="Tất cả")
            san = f1.multiselect("Sàn", SAN, default=[], key="bctc_san", placeholder="Tất cả")
            kys = sorted(d["ky"].unique(), reverse=True)
            ky = f2.multiselect("Kỳ", kys, default=[], key="bctc_ky", placeholder="Tất cả")
            loai = f3.multiselect("Loại", list(LOAI_TEN.values()), default=[], key="bctc_loai", placeholder="Tất cả")
            pv = f4.multiselect("Phạm vi", list(PV_TEN.values()), default=[], key="bctc_pv", placeholder="Tất cả")
            ma = f5.text_input("Tìm mã", "", key="bctc_ma", placeholder="FPT, VNM…").strip().upper()
        t = d[(d["ngay_cong_bo"] >= c.d0) & (d["ngay_cong_bo"] <= c.d1)]
        if nganh:
            t = t[t["Ngành"].isin(nganh)]
        if san:
            t = t[t["exchange"].isin(san)]
        if ky:
            t = t[t["ky"].isin(ky)]
        if loai:
            t = t[t["Loại"].isin(loai)]
        if pv:
            t = t[t["Phạm vi"].isin(pv)]
        if ma:
            mas = [x.strip() for x in ma.replace(";", ",").split(",") if x.strip()]
            t = t[t["symbol"].isin(mas)] if len(mas) > 1 else t[t["symbol"].str.startswith(mas[0])]
        if t.empty:
            c.empty("Không có công bố trong khung / bộ lọc đã chọn")
        else:
            c.markdown(_bctc_html(t))
            c.export(_bctc_export(t), ten="BCTC moi cong bo")
            with c._foot:
                st.markdown(f'<div class="gn-note">{len(t)} file · {t["symbol"].nunique()} DN · {c.d0:%d/%m/%Y} – {c.d1:%d/%m/%Y} · '
                            f'cập nhật lần cuối {d["ngay_cong_bo"].max():%d/%m/%Y}</div>', unsafe_allow_html=True)

    # ---- (c) tien do theo ngay
    with ui.card("Tiến độ công bố theo ngày", f"cột: số file/ngày · đường: luỹ kế % DN đã công bố BCTC quý {ky_hh}",
                 help="Cột = số BCTC (mọi kỳ, mọi loại) công bố mỗi ngày (ngày sớm nhất trong 3 nguồn). Đường phải = luỹ kế số DN đã có BCTC quý của kỳ gần nhất "
                      "chia tổng DN niêm yết 3 sàn (theo vn_screener_meta).",
                 key="bctc_tien_do", periods=["1M", "3M", "6M", "All"], default="3M", end=today) as c:
        t = d[(d["ngay_cong_bo"] >= c.d0) & (d["ngay_cong_bo"] <= c.d1)]
        if t.empty:
            c.empty()
        else:
            daily = t.groupby("ngay_cong_bo").size().rename("Số công bố")
            idx = pd.date_range(min(daily.index.min(), pub["ngay_cong_bo"].min()) if len(pub) else daily.index.min(), c.d1, freq="D")
            daily = daily.reindex(idx, fill_value=0)
            daily = daily[daily.index >= pd.Timestamp(c.d0)]
            if len(pub):
                first = pub_ny.groupby("symbol")["ngay_cong_bo"].min()
                cum = first.value_counts().sort_index().cumsum().reindex(daily.index, method="ffill").fillna(0)
                daily = daily.to_frame()
                daily[f"Luỹ kế % DN {ky_hh}"] = cum / tong_all * 100
            else:
                daily = daily.to_frame()
            daily.index.name = "Ngày"
            fig = ui.fig_bars(daily, "Số công bố", "file", sign=False, cum=(f"Luỹ kế % DN {ky_hh}" if len(pub) else None), hover_nd=0)
            if fig is not None and len(pub):
                fig.update_layout(yaxis2=dict(title=dict(text="% DN"), range=[0, 100]))
            c.chart(fig, daily, ten="Tien do cong bo BCTC", last=d["ngay_cong_bo"].max(),
                    note_text=f"{ky_hh}: {n_hh} DN đã công bố ({n_hh / tong_all * 100:.1f}%) · mới nhất {d['ngay_cong_bo'].max():%d/%m/%Y}")

    # ---- (d) theo nganh (03/11/2026): % DN da cong bo 1 ky theo nganh + danh sach DN trong nganh
    with ui.card("Theo ngành", "% DN trong ngành đã công bố BCTC của kỳ đã chọn",
                 help="Mẫu số = mã đang niêm yết trên sàn đã chọn (vn_screener_meta) chia theo phân ngành ICB Vietcap của app (Cấp 1/2/3, "
                      "tách Vingroup). Tử số = mã có ít nhất 1 file BCTC đúng kỳ (Quý: 2026Q3 · Soát xét bán niên: 2026H1 · Kiểm toán năm: 2025FY). "
                      "Kỳ cũ: mẫu số vẫn là danh sách niêm yết hiện tại nên tỷ lệ chỉ để tham khảo. Bảng dưới: từng DN của ngành đã chọn, "
                      "ngày công bố sớm nhất theo phạm vi (bấm ngày mở PDF), DN chưa công bố xếp cuối theo vốn hoá.",
                 key="bctc_theo_nganh", toggles=PN_TOG, controls=False) as c:
        pn = _pn(c)
        nmap = _nganh_map(pn)
        kys_n = sorted([k for k in d["ky"].unique() if KY_RE.fullmatch(k)], key=_ky_sort, reverse=True)
        try:
            m = dl.meta(pn)
        except Exception:  # noqa: BLE001
            m = pd.DataFrame(columns=["exchange"])
        with c.body():
            g1, g2, g3 = st.columns([1.0, 2.0, 1.4])
            kk = "bctc_ng_ky"
            if kk not in st.session_state or st.session_state[kk] not in kys_n:
                st.session_state[kk] = ky_hh if ky_hh in kys_n else (kys_n[0] if kys_n else "")
            ky_n = g1.selectbox("Kỳ", kys_n, key=kk)
            san_n = g3.multiselect("Sàn", SAN, default=[], key="bctc_ng_san", placeholder="Cả 3 sàn")
            uni = m[m["exchange"].isin(san_n or SAN)].copy()
            uni["nganh"] = uni.index.to_series().map(nmap).fillna("Chưa phân ngành")
            pub_k = d[(d["ky"] == ky_n) & (d["loai"] != "khac")]
            uni["da"] = uni.index.isin(set(pub_k["symbol"]))
            g = uni.groupby("nganh")["da"].agg(["sum", "size"])
            g["pct"] = g["sum"] / g["size"] * 100
            g = g.sort_values(["pct", "size"], ascending=[False, False])
            ds_ng = list(g.index)
            kn = f"bctc_ng_nganh_{pn[0]}"
            if kn not in st.session_state or st.session_state[kn] not in ds_ng:
                st.session_state[kn] = "Ngân hàng" if "Ngân hàng" in ds_ng else (ds_ng[0] if ds_ng else None)
            ng_chon = g2.selectbox("Ngành", ds_ng, key=kn,
                                   format_func=lambda x: f"{x} · {int(g.loc[x, 'sum'])}/{int(g.loc[x, 'size'])} DN")
        if g.empty:
            c.empty()
        else:
            tong = g[["sum", "size"]].sum()
            s = g["pct"].copy()
            s.index = [f"{k} ({int(g.loc[k, 'sum'])}/{int(g.loc[k, 'size'])})" for k in g.index]
            s.loc[f"Toàn thị trường ({int(tong['sum'])}/{int(tong['size'])})"] = tong["sum"] / max(1, tong["size"]) * 100
            fig = ui.fig_hbar(s, "% DN đã công bố", sign=False, color=ui.TOK["orange"], highlight=s.index[-1], nd=0)
            if fig is not None:
                fig.update_xaxes(range=[0, 112])
            # tải về = toàn bộ DN mọi ngành (cột Ngành) × ngày/PDF theo phạm vi của kỳ đã chọn
            c.chart(fig, g, ten=f"BCTC {ky_n} theo nganh", df_export=_nganh_export(uni, pub_k),
                    note_text=f"{ky_n}: {int(tong['sum'])}/{int(tong['size'])} DN ({tong['sum'] / max(1, tong['size']) * 100:.1f}%) đã công bố · "
                              f"phân ngành ICB cấp {pn[0]} · {', '.join(san_n) if san_n else 'cả 3 sàn'} · tải về = mọi DN, mọi ngành")
            if ng_chon:
                c.markdown(_nganh_html(uni[uni["nganh"] == ng_chon], pub_k, ng_chon, ky_n))

    # ---- (e) theo ma: lich su theo ky (ma tran pham vi) hoac danh sach file
    with ui.card("Theo mã", "lịch sử công bố BCTC của 1 doanh nghiệp", key="bctc_theo_ma",
                 help="Lịch sử từ 2000 (bctc_scan --since): Vietstock có từ ~2002, HOSE từ 2010, CafeF đủ kỳ nhưng file trước 03/2023 không còn "
                      "ngày đăng gốc. 'Theo kỳ' = mỗi dòng 1 kỳ, cột = phạm vi (bấm ngày mở PDF); 'Danh sách file' = mọi file. "
                      "Ngày '~' = ngày ước (cuối kỳ + hạn nộp).",
                 toggles={"Kiểu": ["Theo kỳ", "Danh sách file"]}, controls=False) as c:
        with c.body():
            ds = sorted(d["symbol"].unique())
            k = "bctc_ma_chon"
            if k not in st.session_state:
                st.session_state[k] = "FPT" if "FPT" in ds else ds[0]
            c1, c2 = st.columns([1.2, 4])
            m1 = c1.selectbox("Mã", ds, key=k)
            h = d[d["symbol"] == m1]
            ten = h["ten_dn"].iloc[0] if len(h) else ""
            ng1 = h["Ngành"].iloc[0] if len(h) and "Ngành" in h else ""
            kq = [x for x in h["ky"].unique() if KY_RE.fullmatch(x)]
            tu = min(kq, key=_ky_sort) if kq else "—"
            c2.markdown(f'<div class="gn-title" style="margin-top:28px"><h3>{m1}</h3><span class="unit">{ten} · {h["exchange"].iloc[0] if len(h) else ""}'
                        f'{" · " + ng1 if ng1 else ""} · {len(h)} file · {h["ky"].nunique()} kỳ (từ {tu}) · '
                        f'mới nhất {h["ngay_cong_bo"].max():%d/%m/%Y}</span></div>', unsafe_allow_html=True)
        if h.empty:
            c.empty()
        elif c.toggle.get("Kiểu") == "Danh sách file":
            c.markdown(_bctc_html(h, limit=1000))
            c.export(_bctc_export(h), ten=f"BCTC {m1}")
        else:
            c.markdown(_ky_matrix_html(h))
            c.export(_bctc_export(h), ten=f"BCTC {m1}")


PV_COT = [("hop_nhat", "Hợp nhất"), ("cong_ty_me", "Công ty mẹ / Riêng"), ("khong_ro", "Không tách phạm vi")]


def _pv_cot(pv: str) -> str:
    return "cong_ty_me" if pv in ("cong_ty_me", "rieng") else pv


def _o_file(r) -> str:
    """1 ô: ngày (link PDF, tooltip = tiêu đề) + 2 chữ đầu nguồn sớm nhất."""
    ngay = _ngay_html(r.ngay_cong_bo, r.gio_dang, small=False)
    if str(r.url_pdf).startswith("http"):
        tip = str(r.tieu_de)[:120].replace('"', "'")
        ngay = f'<a href="{r.url_pdf}" target="_blank" rel="noopener" title="{tip}">{ngay}</a>'
    src = _NGUON_BADGE.get(str(r.nguon), (str(r.nguon),))[0]
    return f'{ngay} <small style="color:var(--ink-3)">{src[:2]}</small>'


def _cell(f: pd.DataFrame) -> str:
    if f.empty:
        return '<td style="text-align:left"><span style="color:var(--ink-3)">—</span></td>'
    return '<td style="text-align:left">' + "<br>".join(_o_file(r) for r in f.sort_values(["ngay_cong_bo", "gio_dang"]).itertuples(index=False)) + "</td>"


@st.cache_data(show_spinner=False, max_entries=64)           # 18/12/2026: ~3,4 s/lần vẽ (576 ô) -> chỉ dựng 1 lần / mã / phiên bản dữ liệu
def _ky_matrix_html(h: pd.DataFrame) -> str:
    """Lịch sử 1 mã: dòng = kỳ (mới -> cũ), cột = phạm vi; file loại 'khác' (giải trình, công văn...) gom cột cuối."""
    h = h.assign(_pv=h["pham_vi"].map(_pv_cot))
    kys = sorted(h["ky"].unique(), key=_ky_sort, reverse=True)
    xx = h[h["loai"] != "khac"]
    co = [p for p, _ in PV_COT if (xx["_pv"] == p).any()]
    co_khac = (h["loai"] == "khac").any()
    rows = ['<div class="gn-tblwrap" style="max-height:620px;overflow:auto"><table class="gn-tbl"><thead><tr><th>Kỳ</th>'
            '<th style="text-align:left">Loại</th>' + "".join(f'<th style="text-align:left">{t}</th>' for p, t in PV_COT if p in co) +
            ('<th style="text-align:left">Khác</th>' if co_khac else "") + "</tr></thead><tbody>"]
    for ky in kys:
        x = h[h["ky"] == ky]
        b = x[x["loai"] != "khac"]
        loai = ", ".join(sorted(b["Loại"].unique())) if len(b) else "—"
        cells = "".join(_cell(b[b["_pv"] == p]) for p in co) + (_cell(x[x["loai"] == "khac"]) if co_khac else "")
        rows.append(f'<tr><td><b>{ky or "?"}</b></td><td style="text-align:left">{loai}</td>{cells}</tr>')
    rows.append("</tbody></table></div>")
    return "".join(rows)


def _nganh_html(u: pd.DataFrame, pub_k: pd.DataFrame, nganh: str, ky: str) -> str:
    """DN trong 1 ngành × phạm vi cho 1 kỳ: đã công bố (sớm -> muộn) rồi chưa công bố (vốn hoá lớn -> nhỏ)."""
    p = pub_k[pub_k["symbol"].isin(u.index)]
    p = p.assign(_pv=p["pham_vi"].map(_pv_cot))
    co = [q for q, _ in PV_COT if (p["_pv"] == q).any()] or ["hop_nhat"]
    first = p.groupby("symbol")["ngay_cong_bo"].min()
    ten = p.groupby("symbol")["ten_dn"].first().astype(str).replace("", None).combine_first(dl.icb().get("ten", pd.Series(dtype=str)))
    cap =u["market_cap_basic"] if "market_cap_basic" in u else pd.Series(index=u.index, dtype=float)
    da = first.sort_values().index.tolist()
    chua = cap.reindex([s for s in u.index if s not in first.index]).sort_values(ascending=False, na_position="last").index.tolist()
    rows = [f'<div class="gn-note" style="margin:6px 0">{nganh} · {ky}: <b>{len(da)}/{len(u)}</b> DN đã công bố</div>'
            '<div class="gn-tblwrap" style="max-height:560px;overflow:auto"><table class="gn-tbl"><thead><tr><th>Mã · tên</th>'
            '<th style="text-align:left">Sàn</th><th>Vốn hoá (tỷ)</th>' +
            "".join(f'<th style="text-align:left">{t}</th>' for q, t in PV_COT if q in co) + "</tr></thead><tbody>"]
    for sym in da + chua:
        f = p[p["symbol"] == sym]
        tn = str(ten.get(sym, "") if pd.notna(ten.get(sym, "")) else "")[:34]
        vh = cap.get(sym)
        vh = ui.fmt_vn(vh / 1e9, 0) if pd.notna(vh) else "—"
        cells = ("".join(_cell(f[f["_pv"] == q]) for q in co) if len(f) else
                 f'<td style="text-align:left;color:var(--ink-3)" colspan="{len(co)}">Chưa công bố</td>')
        rows.append(f'<tr><td><b>{sym}</b> <small>{tn}</small></td><td style="text-align:left">{u.loc[sym, "exchange"]}</td>'
                    f'<td>{vh}</td>{cells}</tr>')
    rows.append("</tbody></table></div>")
    return "".join(rows)


def _nganh_export(u: pd.DataFrame, pub_k: pd.DataFrame) -> pd.DataFrame:
    p = pub_k[pub_k["symbol"].isin(u.index)]
    p = p.assign(_pv=p["pham_vi"].map(_pv_cot))
    out = pd.DataFrame(index=u.index)
    out.index.name = "Mã"
    out["Ngành"] = u["nganh"]
    out["Sàn"] = u["exchange"]
    if "market_cap_basic" in u:
        out["Vốn hoá (tỷ)"] = (u["market_cap_basic"] / 1e9).round(0)
    for q, t in PV_COT:
        f = p[p["_pv"] == q].sort_values("ngay_cong_bo").drop_duplicates("symbol").set_index("symbol")
        if len(f):
            out[f"Ngày {t}"] = f["ngay_cong_bo"].reindex(out.index).dt.strftime("%d/%m/%Y")
            out[f"PDF {t}"] = f["url_pdf"].reindex(out.index)
    out["Đã công bố"] = out.index.isin(p["symbol"])
    return out.sort_values(["Ngành", "Đã công bố"], ascending=[True, False])


def tin_tuc(ctx, sub="bctc-moi"):
    if sub == "tin-nganh":                       # 11/11/2026: tin RSS theo nganh (pages_tin.py)
        import pages_tin
        pages_tin.tin_nganh(ctx)
        return
    if sub == "watchlist":                       # 18/11/2026: watchlist + canh bao tin (news-alert)
        import pages_tin
        pages_tin.watchlist(ctx)
        return
    if sub == "noi-bo":
        ui.h2("Giao dịch nội bộ")
        ui.callout('Thẻ <b>Giao dịch nội bộ</b> (CafeF GDCoDong, live-first) đặt tại <a href="?trang=ttck/vn/dong-tien&noibo=ma" target="_self">'
                   'Thị trường chứng khoán › Chứng khoán Việt Nam › Dòng tiền</a> — toàn thị trường, top mua/bán ròng, đăng ký đang chạy, theo mã.')
        try:
            ins = dx.insider_all()
        except Exception:  # noqa: BLE001
            ins = pd.DataFrame()
        with ui.card("Công bố giao dịch nội bộ gần nhất", "20 bản ghi mới nhất theo ngày công bố", key="tin_noi_bo", controls=False) as c:
            if ins is None or ins.empty:
                c.empty(note_text="Chưa có cache CafeF (data_src insider).")
            else:
                t = ins.sort_values("ngay_cong_bo", ascending=False).head(20)
                c.table(t.reset_index(drop=True), ten="Giao dich noi bo moi nhat")
        return
    _bctc_moi(ctx)
    fr = ctx["fresh"]
    with ui.card("Dữ liệu vừa cập nhật", "bộ dữ liệu có số liệu mới trong 7 ngày", key="tin_data", controls=False) as c:
        if fr is None or fr.empty:
            c.empty()
        else:
            t = fr.copy()
            t["Cập nhật lúc"] = pd.to_datetime(t["Cập nhật lúc"])
            t = t[t["Cập nhật lúc"] >= pd.Timestamp.now() - pd.Timedelta(days=7)].sort_values("Cập nhật lúc", ascending=False)
            t["Cập nhật lúc"] = t["Cập nhật lúc"].dt.strftime("%d/%m %H:%M")
            t["Dữ liệu đến"] = pd.to_datetime(t["Dữ liệu đến"]).dt.strftime("%d/%m/%Y")
            c.table(t[["Dataset", "Dữ liệu đến", "Cập nhật lúc", "Trạng thái"]].set_index("Dataset"), ten="Du lieu vua cap nhat")
