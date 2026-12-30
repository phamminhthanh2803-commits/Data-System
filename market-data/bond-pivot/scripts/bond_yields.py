# -*- coding: utf-8 -*-
"""Tinh LOI SUAT DAO HAN (YTM) cho tung giao dich trai phieu rieng le + spread so
voi TPCP, ghep nganh/he sinh thai tu fact table.

Input : data/processed/bond_prices.csv      (pull_prices.py)
        data/processed/bond_detail.csv      (ma_gd <-> ma_tp)
        data/processed/bond_master.csv      (menh gia, coupon, ky tra lai, dao han)
        data/processed/ttph.csv             (loai lai suat: co dinh / tha noi / ket hop)
        data/processed/market_issuance_timeline.csv (nganh, parent_group)
        data/processed/tpcp_curve.csv       (benchmark, pull_tpcp_curve.py)
        data/processed/vsdc_rights.csv      (ngay dang ky cuoi cung tung ky lai, pull_vsdc_rights.py)
        data/processed/vsdc_coupon.csv      (lai suat that tung ky, pull_vsdc_coupon.py)
Output: data/processed/bond_yields.csv      (1 dong = 1 ma x 1 ngay co giao dich)

Mo hinh dong tien (gia tren san = GIA THANH TOAN = gia gop/dirty):
  * dinh ky (Dinh ky - Cuoi ky / Dau ky / Khac co ky tra lai): coupon = menh_gia x
    lai_suat x (thang_ky/12) tai cac moc lui tu ngay dao han; goc tra cuoi.
  * mot lan khi den han / ky tra lai >= ky han: 1 dong tien = menh_gia x
    (1 + lai_suat x so_nam_tu_phat_hanh)  (lai don, khong nhap goc).
  * zero coupon (lai_suat = 0): 1 dong tien = menh_gia.
  YTM = lai suat hieu dung nam (annual effective, ACT/365) giai bang bisection.
  NGAY DANG KY CUOI CUNG (29/12/2026): giao dich SAU ngay nay khong con huong ky lai sap tra -> bo ky do khoi dong tien
  (ghi_chu sau_ngay_chot). Kiem tren gia that: phien cuoi truoc khi gia roi = dung ngay chot. Truoc day van cong ky lai do nen
  YTM vot len trong ~2 tuan truoc ngay tra (VHM12401: 12,4% -> 24,4%). Cac ghi_chu bi loai khoi duong cong (yield_curve.py):
    thieu_ngay_chot  = con <= 21 ngay toi ky lai ma VSDC khong co thong bao -> khong biet gia gom lai hay khong, khong doan
    gia_con_gom_lai  = sau ngay chot nhung gia van gom ky lai (2 ben tu thoa thuan): YTM bo lai lech > 2 diem % so voi trung vi
                       60 ngay truoc ngay chot cua chinh ma do, trong khi YTM gom lai lech chua bang 1/3
    chua_ro_ky_lai   = ky lai gan nhat da qua ma VSDC khong co thong bao tra: giu neu gia cho thay da tra (YTM sat trung vi truoc
                       do hon so voi khi coi lai con cong don), con lai loai - co the la tra gop chua cong bo (NTJ12601, MAD12602)
    lai_ky_dau_uu_dai = tha noi / ket hop ma lai suat dang dung chua cao hon 1 diem % so voi TPCP cung ky han (MAR12601: 4% cho lo 10 nam 10.196 ty): lai do khong
                       dai dien cho cac ky sau nen YTM tinh ra vo nghia
  LICH TRA LAI: lui tu ngay dao han; neu ky cong bo o VSDC khop lich tien tu ngay phat hanh hon thi dung lich tien
  (VIC12501, VHM12607...: ngay dao han khong tron so ky).
  TRA GOP NHIEU KY (29/12/2026): VSDC cong bo 1 thong bao cho nhieu ky (TOC12502, ATL12501: ky 1 + 2 tra cung ngay 25/06/2026)
  -> don lai cac ky do ve ngay tra gop (gop_ky). Kiem tren gia that: gia khong roi o moc giua, chi roi 2 ky lai o ngay tra gop.
  Truoc day coi ky 1 da tra nen YTM thap con 3-4% trong khi dung la ~9%.
  LAI SUAT TUNG KY CUA TRAI PHIEU THA NOI / KET HOP (30/12/2026): HNX chi cong bo lai suat PHAT HANH (dung cho ky dau); cac ky sau
  lay lai suat THAT tu thong bao tra lai VSDC (vsdc_coupon.csv). Tai moi ngay giao dich dung lai suat cua ky chua ngay do, giu
  nguyen cho cac ky con lai (khong doan lai suat tham chieu tuong lai). Cot lai_suat_ky = lai suat da dung, ghi_chu:
    lai_vsdc            = VSDC da cong bo lai suat ky chua ngay giao dich
    lai_vsdc_ky_truoc   = ky nay VSDC chua cong bo (bao ~2 tuan truoc ngay tra) -> dung lai suat ky gan nhat da cong bo
    coupon_proxy_ky_dau = da qua ky dau ma chua co thong bao nao -> van la lai suat phat hanh (do_tin_cay_ytm = thap, khong vao duong cong)
  Con lai do_tin_cay_ytm = kha (lai cac ky sau con doi). Mot lan khi den han / Khac -> thap.
  Outlier (ytm < 0 hoac > 40%, gia < 50% hoac > 250% menh gia) giu lai nhung
  ghi_chu = outlier -> yield_curve.py loai khi dung duong cong.
"""
import csv
import os
import re
import sys
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hnx_common import write_file_safe

PRICES = "data/processed/bond_prices.csv"
DETAIL = "data/processed/bond_detail.csv"
MASTER = "data/processed/bond_master.csv"
TTPH = "data/processed/ttph.csv"
TIMELINE = "data/processed/market_issuance_timeline.csv"
TPCP = "data/processed/tpcp_curve.csv"
RIGHTS = "data/processed/vsdc_rights.csv"
COUPON = "data/processed/vsdc_coupon.csv"
OUT = "data/processed/bond_yields.csv"

FIELDS = ["ngay", "ma_gd", "ma_tp", "to_chuc_phat_hanh", "parent_group", "nganh",
          "nganh_chi_tiet", "ma_ck", "gia_tri_luu_hanh_ty", "gia_tri_ph_ty",
          "loai_lai_suat", "phuong_thuc_tra_lai",
          "ky_tra_lai_thang", "lai_suat", "ngay_phat_hanh", "ngay_dao_han", "ttm_nam",
          "menh_gia", "kl", "gt_ty", "gia_bq_pct", "gia_cuoi_pct", "ytm", "ytm_gia_cuoi",
          "tpcp_spot", "spread_bps", "mo_hinh_cf", "do_tin_cay_ytm", "ghi_chu",
          "ky_lai_toi", "ngay_dkcc", "lai_suat_ky"]

YTM_LO, YTM_HI = -0.5, 2.0          # khoang tim nghiem (-50% .. +200%)
OUT_YTM_LO, OUT_YTM_HI = 0.0, 40.0  # ngoai khoang -> outlier
OUT_P_LO, OUT_P_HI = 50.0, 250.0
KHOP_KY = 7                         # ngay: ky cong bo o VSDC trung voi moc lich tinh ra
LOAI = "outlier|thieu_ngay_chot|gia_con_gom_lai|chua_ro_ky_lai|lai_ky_dau_uu_dai"     # giong yield_curve.LOAI
VSDC_TU = date(2023, 10, 1)         # thong bao VSDC day du tu day
UU_DAI = 1.0                        # diem %: lai suat dang dung - TPCP cung ky han; MAR12601 0-0,2, ma thap ke tiep (ngan hang quoc doanh) tu 1,3
CHOT_XA = 21                        # ngay: 95% ky lai co ngay chot cach ngay tra khong qua 21 ngay


def parse_months(s):
    """'3 Tháng' -> 3, '1 Năm' -> 12, '' -> None."""
    if not isinstance(s, str):
        return None
    m = re.match(r"\s*(\d+)\s*(Th[áa]ng|N[ăa]m|Ng[àa]y)", s, re.I)
    if not m:
        return None
    n, u = int(m.group(1)), m.group(2).lower()
    if u.startswith("ng"):
        return max(1, round(n / 30))
    return n if u.startswith("th") else n * 12


def to_date(s):
    if not isinstance(s, str) or not s:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            pass
    return None


def add_months(d, k):
    """d + k thang (giu ngay, lui ve cuoi thang neu can)."""
    m = d.month - 1 + k
    y = d.year + m // 12
    m = m % 12 + 1
    import calendar
    day = min(d.day, calendar.monthrange(y, m)[1])
    return date(y, m, day)


def schedule(issue, maturity, months):
    """Cac moc tra lai lui tu dao han ve sau ngay phat hanh (tang dan)."""
    out, k = [], 0
    while True:
        d = add_months(maturity, -k * months)
        if issue and d <= issue:
            break
        out.append(d)
        k += 1
        if k > 600:
            break
    return sorted(out)


def schedule_tien(issue, maturity, months):
    """Cac moc tra lai tien tu ngay phat hanh, moc cuoi = ngay dao han."""
    out, k = [], 1
    while k <= 600:
        d = add_months(issue, k * months)
        if d >= maturity:
            break
        out.append(d)
        k += 1
    if out and (maturity - out[-1]).days <= KHOP_KY:
        out.pop()
    return out + [maturity]


def load_rights():
    """{ma_gd: [(ngay_dkcc, ky_den | None, ky_tu | None)]} cua cac thong bao tra lai."""
    out = {}
    for r in csv.DictReader(open(RIGHTS, encoding="utf-8-sig")):
        if r["loai"] == "lai" and r["ngay_dkcc"]:
            out.setdefault(r["ma_gd"], []).append((to_date(r["ngay_dkcc"]), to_date(r["ky_den"]), to_date(r["ky_tu"])))
    return out


def load_coupon():
    """-> ({ma_gd: [(ky_tu, ky_den, ngay_dkcc, lai_suat binh quan ky, [(lai suat, so ngay) tung doan])]},
           {ma_gd: cac lai suat VSDC da tra (chi dong khop cong thuc)})."""
    out, khop = {}, {}
    for r in csv.DictReader(open(COUPON, encoding="utf-8-sig")):
        if not r["lai_suat"]:
            continue
        if r["kiem"] == "khop":
            khop.setdefault(r["ma_gd"], set()).add(float(r["lai_suat"]))
        doan = [(float(a), int(n)) for a, n in (x.split("x") for x in r["chi_tiet"].split("|") if x)]
        out.setdefault(r["ma_gd"], []).append((to_date(r["ky_tu"]), to_date(r["ky_den"]), to_date(r["ngay_dkcc"]), float(r["lai_suat"]), doan))
    return out, khop


def dat_ky(ds, tb, months):
    """Thong bao khong ghi ky trong tieu de -> suy ky tu lich: ky lai gan nhat trong 45 ngay sau ngay chot. Sap theo ky."""
    out = []
    for tu, den, ngay, ls, doan in tb:
        if not den:
            sau = [d for d in ds if 0 < (d - ngay).days <= 45]
            if not sau:
                continue
            tu, den = add_months(sau[0], -months), sau[0]
        out.append((tu, den, ls, doan))
    return sorted(out, key=lambda x: (x[1], x[0]))


def lai_suat_tai(t, tb, ky_dau, coupon):
    """-> (lai suat tra cho ky chua t, lai suat giu cho cac ky sau, ghi_chu). tb = dat_ky(); ky_dau = ngay tra lai dau tien."""
    for tu, den, ls, doan in tb:
        if tu <= t < den:
            if not doan:
                return ls, ls, "lai_vsdc"
            tong, n_ky, qua = 0.0, sum(n for _, n in doan), 0           # lai suat doi giua ky: chi biet toi doan chua t
            for a, n in doan:
                if (t - tu).days < qua + n:
                    return (tong + a * (n_ky - qua)) / n_ky, a, "lai_vsdc"
                tong, qua = tong + a * n, qua + n
            return ls, doan[-1][0], "lai_vsdc"
    truoc = [x for x in tb if x[1] <= t]
    if truoc:
        _, _, ls, doan = truoc[-1]
        a = doan[-1][0] if doan else ls
        return a, a, "lai_vsdc_ky_truoc"
    return coupon, coupon, "" if t < ky_dau else "coupon_proxy_ky_dau"


def khop_ky(ds, tb):
    """Ghep thong bao VSDC vao lich -> ({ky lai: ngay chot}, [(ngay chot, ky_den) khong khop moc nao])."""
    chot, lech = {}, []
    for ngay, den, _ in tb:
        if den:
            d = min(ds, key=lambda x: abs((x - den).days))
            if abs((d - den).days) > KHOP_KY:
                lech.append((ngay, den))
                continue
        else:                                   # tieu de khong ghi ky: ky lai gan nhat trong 45 ngay sau ngay chot
            sau = [x for x in ds if 0 < (x - ngay).days <= 45]
            if not sau or sau[0] in chot:
                continue
            d = sau[0]
        chot[d] = max(ngay, chot.get(d, ngay))
    return chot, lech


def gop_ky(ds, cf, tb, par, coupon, months):
    """Thong bao VSDC gom nhieu ky (dai hon 1,5 ky) -> don lai cac moc nam giua ve ngay tra gop. Moc giua co thong bao rieng thi giu nguyen."""
    rieng = [den for _, den, _ in tb if den]
    for _, den, tu in tb:
        if not den or not tu or den > ds[-1] or (den - tu).days < months * 30.44 * 1.5:
            continue
        le = timedelta(days=KHOP_KY)
        giua = [i for i, d in enumerate(ds) if tu + le < d < den - le and not any(abs((d - x).days) <= KHOP_KY for x in rieng)]
        if not giua:
            continue
        lai = float(cf[giua].sum())
        ds, cf = [d for i, d in enumerate(ds) if i not in giua], np.delete(cf, giua)
        j = min(range(len(ds)), key=lambda i: abs((ds[i] - den).days))
        if abs((ds[j] - den).days) <= KHOP_KY:
            cf[j] += lai
        else:                                   # ngay tra gop khong trung moc nao (MAR12601): lai theo so ngay, ky sau tinh tu ngay do
            j = next(i for i, d in enumerate(ds) if d > den)
            goc = par if j == len(ds) - 1 else 0.0
            cf[j] = goc + par * coupon / 100 * (ds[j] - den).days / 365.0
            ds, cf = ds[:j] + [den] + ds[j:], np.insert(cf, j, par * coupon / 100 * (den - tu).days / 365.0)
    return ds, cf


def build_cf(issue, maturity, par, coupon, months, pttl, tb=()):
    """-> (dates list, amounts ndarray, mo_hinh, tin_cay_base, {ky lai: ngay chot}, [thong bao khong khop lich])."""
    ds, cf, model, tin_cay = _build_cf(issue, maturity, par, coupon, months, pttl)
    if not model.startswith("dinh_ky"):
        return ds, cf, model, tin_cay, {}, []
    ds, cf = gop_ky(ds, cf, tb, par, coupon, months)
    chot, lech = khop_ky(ds, tb)
    if lech and issue:
        ds2 = schedule_tien(issue, maturity, months)
        cf2 = np.full(len(ds2), par * coupon / 100 * months / 12.0)
        dau = ds2[-2] if len(ds2) > 1 else issue
        if abs((add_months(dau, months) - ds2[-1]).days) > KHOP_KY:         # ky cuoi le
            cf2[-1] = par * coupon / 100 * (ds2[-1] - dau).days / 365.0
        cf2[-1] += par
        ds2, cf2 = gop_ky(ds2, cf2, tb, par, coupon, months)
        chot2, lech2 = khop_ky(ds2, tb)
        if len(lech2) < len(lech):
            ds, cf, chot, lech = ds2, cf2, chot2, lech2
    return ds, cf, model, tin_cay, chot, lech


def _build_cf(issue, maturity, par, coupon, months, pttl):
    """-> (dates list, amounts ndarray, mo_hinh, tin_cay_base)."""
    yrs_total = (maturity - issue).days / 365.0 if issue else None
    single = (pttl or "").startswith("Một lần") or months is None or \
        (yrs_total and months >= yrs_total * 12 - 0.5)
    if coupon <= 0:
        return [maturity], np.array([par], float), "zero_coupon", "cao"
    if single:
        if not yrs_total:
            return [maturity], np.array([par], float), "khong_xd", "thap"
        return [maturity], np.array([par * (1 + coupon / 100 * yrs_total)], float), "lai_don_den_han", "thap"
    ds = schedule(issue, maturity, months)
    cf = np.full(len(ds), par * coupon / 100 * months / 12.0)
    cf[-1] += par
    return ds, cf, "dinh_ky_%dm" % months, "cao"


def solve_ytm(price, t_years, cf):
    """price = sum cf/(1+y)^t  -> y (annual effective) bang bisection."""
    def f(y):
        return float(np.sum(cf / np.power(1.0 + y, t_years))) - price
    lo, hi = YTM_LO, YTM_HI
    flo, fhi = f(lo), f(hi)
    if np.isnan(flo) or np.isnan(fhi) or flo * fhi > 0:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        fm = f(mid)
        if flo * fm <= 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2


def load_tpcp():
    if not os.path.exists(TPCP):
        return None
    c = pd.read_csv(TPCP)
    c = c[c.spot_nam.notna()]
    curves = {}
    for d, g in c.groupby("ngay"):
        g = g.sort_values("ky_han_nam")
        curves[d] = (g.ky_han_nam.values.astype(float), g.spot_nam.values.astype(float))
    return curves


def tpcp_at(curves, ngay, ttm, _cache={}):
    """Spot TPCP tai ngay (hoac ngay gan nhat truoc do), noi suy theo ttm."""
    if not curves:
        return None
    if ngay not in _cache:
        keys = sorted(curves)
        import bisect
        i = bisect.bisect_right(keys, ngay) - 1
        _cache[ngay] = keys[i] if i >= 0 else None
    k = _cache[ngay]
    if k is None:
        return None
    x, y = curves[k]
    return float(np.interp(ttm, x, y))


def danh_dau_gom_lai(rows):
    """Giao dich sau ngay chot ma gia ro rang van gom ky lai -> them ghi_chu gia_con_gom_lai. Moc so = trung vi YTM cua
    chinh ma do trong 60 ngay toi ngay chot (it nhat 3 phien). Tra ve so dong danh dau."""
    truoc = {}
    for r in rows:
        if r.get("ytm") not in ("", None) and not re.search("outlier|sau_ngay_chot|thieu_ngay_chot", r.get("ghi_chu", "")):
            truoc.setdefault(r["ma_gd"], []).append((r["ngay"], r["ytm"]))
    n = 0
    for r in rows:
        if r.get("_gom") is None or r.get("ytm") in ("", None):
            continue
        den = r["ngay_dkcc"]
        tu = (to_date(den) - timedelta(days=60)).isoformat()
        moc = [v for d, v in truoc.get(r["ma_gd"], []) if tu < d <= den]
        if len(moc) < 3:
            continue
        m = float(np.median(moc))
        bo, gom = abs(r["ytm"] - m), abs(r["_gom"] - m)
        if bo > 2 and gom < bo / 3:
            r["ghi_chu"] += ";gia_con_gom_lai"
            n += 1
    return n


def danh_dau_chua_tra(rows):
    """Ky lai da qua ma VSDC khong co thong bao tra -> them ghi_chu chua_ro_ky_lai, tru khi gia cho thay da tra: trung vi YTM
    45 ngay sau moc do (coi nhu da tra) gan trung vi 60 ngay truoc ngay chot hon la khi coi lai con cong don."""
    ma, n = {}, 0
    for r in rows:
        if r.get("ytm") not in ("", None):
            ma.setdefault(r["ma_gd"], []).append(r)
    for ds in ma.values():
        if not any(r.get("_moc") for r in ds):
            continue
        ds.sort(key=lambda r: r["ngay"])
        for moc in sorted({r["_moc"] for r in ds if r.get("_moc")}):
            if ds[0]["ngay"] >= moc.isoformat():            # chua len san truoc moc do -> lai tra truoc khi dang ky o VSDC
                continue
            g = [r for r in ds if r.get("_moc") == moc]
            tu, den, het = ((moc + timedelta(days=k)).isoformat() for k in (-75, -15, 45))
            truoc = [r["ytm"] for r in ds if tu <= r["ngay"] < den and not re.search(LOAI, r.get("ghi_chu", ""))]
            sau = [r for r in g if r["ngay"] < het and r["_cong_don"] is not None]
            if len(truoc) >= 3 and sau:
                m = float(np.median(truoc))
                if abs(np.median([r["ytm"] for r in sau]) - m) <= abs(np.median([r["_cong_don"] for r in sau]) - m):
                    continue
            for r in g:
                r["ghi_chu"] = ";".join(x for x in (r["ghi_chu"], "chua_ro_ky_lai") if x)
                n += 1
    return n


def main():
    if not os.path.exists(PRICES):
        print("chua co", PRICES)
        sys.exit(1)
    px = pd.read_csv(PRICES, dtype={"ma_gd": str})
    det = pd.read_csv(DETAIL, dtype=str).fillna("")
    det = det[det.ma_tp_giao_dich != ""]
    gd2tp = dict(zip(det.ma_tp_giao_dich.str.upper(), det.ma_tp.str.upper()))
    master = pd.read_csv(MASTER, dtype=str).fillna("")
    master["ma_tp"] = master.ma_tp.str.upper()
    mset = set(master.ma_tp)
    m_by = master.set_index("ma_tp").to_dict("index")
    tt = pd.read_csv(TTPH, dtype=str).fillna("").drop_duplicates("ma_tp")
    lls = dict(zip(tt.ma_tp.str.upper(), tt.loai_lai_suat))
    tl = pd.read_csv(TIMELINE, dtype=str).fillna("").drop_duplicates("ma_tp")
    tl_by = tl.set_index(tl.ma_tp.str.upper())[["parent_group", "nganh", "nganh_chi_tiet", "ma_ck",
                                                 "gia_tri_luu_hanh_ty", "gia_tri_ty"]].to_dict("index")
    curves = load_tpcp()
    rights = load_rights()              # thieu file -> dung lai, giu bang cu (pull_vsdc_rights.py full de tao)

    lai_that, ls_tra = load_coupon()

    rows, stats = [], {"khong_noi": 0, "bo_qua": 0}
    cf_cache, ls_cache = {}, {}
    for r in px.itertuples(index=False):
        gd = r.ma_gd.upper()
        tp = gd2tp.get(gd) or (gd if gd in mset else None)
        t = to_date(r.ngay)
        base = {"ngay": r.ngay, "ma_gd": gd, "ma_tp": tp or "", "kl": r.kl,
                "gt_ty": round(r.gt / 1e9, 3)}
        if not tp:
            stats["khong_noi"] += 1
            rows.append({**base, "nganh": "Chưa nối mã", "ghi_chu": "khong_noi_ma_tp", "do_tin_cay_ytm": ""})
            continue
        m = m_by[tp]
        info = tl_by.get(tp, {})
        par = float(m["menh_gia"].replace(",", "") or 0)
        coupon = float(m["lai_suat_phat_hanh"].replace(",", "") or 0)
        issue, mat = to_date(m["ngay_phat_hanh"]), to_date(m["ngay_dao_han"])
        months = parse_months(m["ky_han_tra_lai"])
        pttl = m["phuong_thuc_tra_lai"]
        loai_ls = lls.get(tp, "")
        base.update({"to_chuc_phat_hanh": m["to_chuc_phat_hanh"],
                     "parent_group": info.get("parent_group", ""),
                     "nganh": info.get("nganh", "Chưa phân loại"),
                     "nganh_chi_tiet": info.get("nganh_chi_tiet", ""), "ma_ck": info.get("ma_ck", ""),
                     "gia_tri_luu_hanh_ty": info.get("gia_tri_luu_hanh_ty", ""),
                     "gia_tri_ph_ty": info.get("gia_tri_ty", ""),
                     "loai_lai_suat": loai_ls, "phuong_thuc_tra_lai": pttl,
                     "ky_tra_lai_thang": months or "", "lai_suat": coupon,
                     "ngay_phat_hanh": issue.isoformat() if issue else "",
                     "ngay_dao_han": mat.isoformat() if mat else "", "menh_gia": int(par)})
        if not mat or not t or par <= 0 or m["tien_te"] not in ("", "VND", "VNĐ"):
            stats["bo_qua"] += 1
            rows.append({**base, "ghi_chu": "thieu_dao_han_hoac_ngoai_te", "do_tin_cay_ytm": ""})
            continue
        ttm = (mat - t).days / 365.0
        base["ttm_nam"] = round(ttm, 3)
        p_bq, p_cuoi = r.gia_bq / par * 100, r.gia_cuoi / par * 100
        base.update({"gia_bq_pct": round(p_bq, 3), "gia_cuoi_pct": round(p_cuoi, 3)})
        if ttm <= 0:
            rows.append({**base, "ghi_chu": "da_dao_han", "do_tin_cay_ytm": ""})
            continue
        if tp not in cf_cache:
            cf_cache[tp] = build_cf(issue, mat, 100.0, coupon, months, pttl, rights.get(gd, ()))
        ds, cf, model, tin_cay, chot, lech = cf_cache[tp]
        keep = [i for i, d in enumerate(ds) if d > t]
        notes, y_gom, moc, y_don = [], None, None, None
        noi = loai_ls in ("Thả nổi", "Kết hợp") or any(abs(x - coupon) > 0.05 for x in ls_tra.get(gd, ()))     # HNX ghi co dinh nhung VSDC tra muc khac (TDK12103)
        ls_t, note_ls = coupon, ""
        if noi and keep and model.startswith("dinh_ky"):
            if tp not in ls_cache:
                ls_cache[tp] = dat_ky(ds, lai_that.get(gd, ()), months)
            ls_k, ls_t, note_ls = lai_suat_tai(t, ls_cache[tp], ds[0], coupon)
            cf = cf.copy()
            cf[-1] -= 100.0                     # cac khoan lai deu ty le voi coupon
            cf *= ls_t / coupon
            cf[keep[0]] *= ls_k / ls_t
            cf[-1] += 100.0
        elif noi:
            note_ls = "coupon_proxy_ky_dau"
        base["lai_suat_ky"] = round(ls_t, 4)
        if keep and model.startswith("dinh_ky"):
            toi = ds[keep[0]]
            qua = ds[keep[0] - 1] if keep[0] else None
            if qua and qua >= VSDC_TU and qua not in chot and not any(0 <= (qua - a).days <= 45 for a, _, _ in rights.get(gd, ())):
                moc = qua
            ngay_chot = chot.get(toi)
            base.update({"ky_lai_toi": toi.isoformat(), "ngay_dkcc": ngay_chot.isoformat() if ngay_chot else ""})
            if ngay_chot and t > ngay_chot:
                y_gom = solve_ytm(p_bq, np.array([(ds[i] - t).days / 365.0 for i in keep]), cf[keep])
                keep = keep[1:]
                notes.append("sau_ngay_chot")
            elif (not ngay_chot and (toi - t).days <= CHOT_XA) or any(a < t < b for a, b in lech):
                notes.append("thieu_ngay_chot")
        if not keep:
            rows.append({**base, "mo_hinh_cf": model, "ghi_chu": "het_dong_tien", "do_tin_cay_ytm": ""})
            continue
        tv = np.array([(ds[i] - t).days / 365.0 for i in keep])
        cfv = cf[keep]
        y = solve_ytm(p_bq, tv, cfv)
        y2 = solve_ytm(p_cuoi, tv, cfv) if abs(p_cuoi - p_bq) > 1e-9 else y
        if moc:                                 # neu ky vua qua chua tra: don vao ky toi
            y_don = solve_ytm(p_bq, tv, np.concatenate([[cfv[0] + cf[ds.index(moc)]], cfv[1:]]))
        if tin_cay == "cao" and (noi or pttl.startswith("Định kỳ - Đầu")):
            tin_cay = "kha"
        if note_ls == "coupon_proxy_ky_dau":
            tin_cay = "thap"
        if pttl == "Khác" and tin_cay == "cao":
            tin_cay = "kha"
        if y is None:
            notes.append("khong_giai_duoc")
        else:
            if not (OUT_YTM_LO <= y * 100 <= OUT_YTM_HI) or not (OUT_P_LO <= p_bq <= OUT_P_HI):
                notes.append("outlier")
        if note_ls:
            notes.append(note_ls)
        tp_spot = tpcp_at(curves, r.ngay, ttm)
        if noi and tp_spot is not None and 0 < ls_t < tp_spot + UU_DAI:
            notes.append("lai_ky_dau_uu_dai")
        rows.append({**base, "ytm": round(y * 100, 4) if y is not None else "",
                     "ytm_gia_cuoi": round(y2 * 100, 4) if y2 is not None else "",
                     "tpcp_spot": round(tp_spot, 4) if tp_spot is not None else "",
                     "spread_bps": round((y * 100 - tp_spot) * 100, 1) if (y is not None and tp_spot is not None) else "",
                     "mo_hinh_cf": model, "do_tin_cay_ytm": tin_cay, "ghi_chu": ";".join(notes),
                     "_gom": y_gom * 100 if y_gom is not None else None,
                     "_moc": moc, "_cong_don": y_don * 100 if y_don is not None else None})
    n_gom = danh_dau_gom_lai(rows)
    print("ky lai da qua khong co thong bao tra: %d giao dich chua ro da tra hay chua -> loai" % danh_dau_chua_tra(rows))
    dem = {k: sum(k in r.get("ghi_chu", "").split(";") for r in rows) for k in ("lai_vsdc", "lai_vsdc_ky_truoc", "coupon_proxy_ky_dau")}
    print("lai suat tha noi / ket hop: %s" % dem)
    n_sau = sum("sau_ngay_chot" in r.get("ghi_chu", "") for r in rows)
    n_thieu = sum("thieu_ngay_chot" in r.get("ghi_chu", "") for r in rows)
    print("ky lai: %d giao dich sau ngay chot (bo ky lai sap tra), trong do %d gia van gom lai; %d thieu ngay chot" % (n_sau, n_gom, n_thieu))

    def _w(f):
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    if not write_file_safe(OUT, _w):
        sys.exit(2)
    ok = [r for r in rows if r.get("ytm") not in ("", None)
          and not re.search(LOAI, r.get("ghi_chu", ""))]
    tc = pd.Series([r["do_tin_cay_ytm"] for r in ok]).value_counts().to_dict()
    print("bond_yields: %d giao dich, %d co YTM dung duoc (%s), khong noi ma %d, bo qua %d -> %s" % (
        len(rows), len(ok), tc, stats["khong_noi"], stats["bo_qua"], OUT))


if __name__ == "__main__":
    main()
