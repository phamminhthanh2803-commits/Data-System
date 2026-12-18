# -*- coding: utf-8 -*-
"""
lam_nong.py - LAM NONG CACHE du lieu trong thread nen (18/12/2026, PV2: "chuyen tab muot, khong cho pull data tab moi").

Do 18/12: lan dau mo moi trang ton 3-12 s (tong ~170 s cho 29 trang) vi phai doc CSV/parquet + tinh ma tran gia, do rong, bang
do tuoi...; mo lai (cache am) chi 0,2-3 s. Cache lai NGUOI di moi khi pipeline / lop live-first ghi file moi (vcache giu 1 phien ban).
-> Thread nen goi truoc cac ham du lieu dung chung (cung tham so mac dinh nhu cac trang goi) ngay khi server khoi dong va MOI KHI
   phien ban du lieu doi (kiem tra 2 phut/lan; khong doi thi khong lam gi, khong ton CPU/RAM).

CHI chay tren LAPTOP (app.py khong goi khi CLOUD: may Streamlit Cloud 1 GB RAM). Tat: bien moi truong APP_NO_PREWARM=1.
st.cache_data co khoa tinh theo khoa cache -> trang nguoi dung dang mo cung luc se CHO ket qua chu khong tinh trung.
"""
import logging
import os
import threading
import time

import pandas as pd

TEN_THREAD = "lam_nong_cache"
CHU_KY = 120                     # giay giua 2 lan kiem tra phien ban du lieu
TRE_DAU = 8                      # giay cho truoc lan dau: nhuong CPU cho trang dau tien nguoi dung mo
TRANG_THAI = {"lan": 0, "luc": None, "giay": None, "loi": []}


def _viec():
    """(ten, ham) - cac ham du lieu nang nhat theo do 18/12 (cProfile 29 trang), goi dung tham so mac dinh cua trang."""
    import datalib as dl
    import data_ext as dx
    v = [("last_session", dl.last_session), ("freshness", dl.freshness_df), ("turnover", dl.turnover_df),
         ("breadth", dl.breadth_df), ("price_matrix", dl.prices), ("foreign_stocks", dl.foreign_stocks), ("meta", dl.meta)]
    for k in dl.REGISTRY:
        if k not in ("tv_history", "bctc_congbo"):         # tv_history da nam trong price_matrix; BCTC doc ban parquet o duoi
            v.append((f"load:{k}", lambda k=k: dl.load(k)))
    for m in ("YOY", "MOM", "VS_DEC"):
        v.append((f"cpi_nso:{m}", lambda m=m: dl.cpi_nso(m)))
    v.append(("insider_open", lambda: dx.insider_open(pd.Timestamp.now().normalize())))

    def _bctc():
        import pages_khac as pk
        path = dl.reg_path("bctc_congbo")
        pq = pk._bctc_pq()
        pk._bctc_df(max(dl._raw_mt(path), dl._raw_mt(pq) if os.path.exists(pq) else 0.0))
    v.append(("bctc_congbo", _bctc))

    def _duong_cong():                                     # Trai phieu › Gia & duong cong: dung tham so mac dinh cua trang
        import pages_khac as pk
        yall = dl.bond_yields_prepared("thap")
        if not yall.empty:
            pk._duong_cong_cache(str(yall.d.max().date()), 30, "kha", 3, dl._mtime(dl.REGISTRY["bond_yields"][2]))
    v.append(("duong_cong", _duong_cong))
    return v


def _phien_ban():
    import datalib as dl
    out = []
    for v in dl.REGISTRY.values():
        try:
            out.append(dl._mtime(v[2]))
        except Exception:  # noqa: BLE001
            out.append(None)
    try:
        out.append(dl.px_ver())
    except Exception:  # noqa: BLE001
        pass
    return tuple(out)


def chay_mot_luot():
    t0, loi = time.time(), []
    for ten, f in _viec():
        try:
            f()
        except Exception as e:  # noqa: BLE001 - 1 bo du lieu loi khong chan cac bo con lai
            loi.append(f"{ten}: {type(e).__name__}: {str(e)[:100]}")
    TRANG_THAI.update(lan=TRANG_THAI["lan"] + 1, luc=pd.Timestamp.now(), giay=round(time.time() - t0, 1), loi=loi)


def _vong():
    # goi ham cache ngoai script -> Streamlit ghi canh bao "missing ScriptRunContext" moi lan; vo hai, tat cho log gon
    logging.getLogger("streamlit.runtime.scriptrunner_utils.script_run_context").setLevel(logging.ERROR)
    time.sleep(TRE_DAU)
    cu = None
    while True:
        try:
            pb = _phien_ban()
            if pb != cu:
                chay_mot_luot()
                cu = _phien_ban()          # doc lai sau luot: file doi giua chung -> luot sau lam tiep
        except Exception as e:  # noqa: BLE001
            TRANG_THAI["loi"] = [f"vong: {type(e).__name__}: {e}"]
        time.sleep(CHU_KY)


def bat_dau() -> bool:
    """Khoi dong thread lam nong (1 lan / tien trinh). Tra True neu vua khoi dong."""
    if os.environ.get("APP_NO_PREWARM") == "1":
        return False
    if any(t.name == TEN_THREAD and t.is_alive() for t in threading.enumerate()):
        return False                       # Streamlit nap lai module khi sua file -> khong mo thread thu 2
    threading.Thread(target=_vong, name=TEN_THREAD, daemon=True).start()
    return True
