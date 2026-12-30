# -*- coding: utf-8 -*-
"""Kiem tra du lieu sau khi pipeline chay xong — buoc cuoi cua run_pipeline.py (them 29/12/2026).

Bat cac loi ma tung buoc rieng le khong thay (exit 0 nhung so sai). Moi dong in ra: OK / LOI + so cu the.
  1. so dong feed / ttph / mua_lai / bond_master so voi "Tong so" nguon cong bo (data/run_log/tong_nguon.json)
  2. trung khoa trong feed / ttph / mua_lai / bond_prices
  3. lo VND co mua lai > phat hanh (nhan doi so mua lai se lam so nay vot len hang nghin)
  4. so lo khop duoc ma chung khoan (thieu nganh_cache.csv -> gan 0)
  5. gia giao dich va loi suat TPCP cu qua MAX_NGAY ngay
  6. ngay dang ky cuoi cung VSDC: trung, cu; YTM co vot len sat ngay tra lai khong (loi da sua 29/12/2026)
  7. chuoi duong cong yield_curve_ts: trung, tut lai so voi yield_curve
  8. lai suat tung ky VSDC: trung, ty le doc duoc; trai phieu lai co dinh phai khop lai suat phat hanh cua HNX

Exit 0 = dat het, 1 = co loi. Usage: python scripts/check_data.py
"""
import csv
import json
import os
import sys
from datetime import date, timedelta
from statistics import median

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pull_hnx import (DUNG_SAI, FEED_CSV, MASTER_CSV, MUALAI_CSV, TONG_JSON, TTPH_CSV,
                      dem_feed, feed_key, mualai_key, ttph_key)

TIMELINE = "data/processed/market_issuance_timeline.csv"
PRICES = "data/processed/bond_prices.csv"
TPCP = "data/processed/tpcp_curve.csv"
RIGHTS = "data/processed/vsdc_rights.csv"
COUPON = "data/processed/vsdc_coupon.csv"
YIELDS = "data/processed/bond_yields.csv"
CURVE = "data/processed/yield_curve.csv"
CURVE_TS = "data/processed/yield_curve_ts.csv"
MAX_VOT = 3.0         # diem %: trung vi (YTM - lai suat) 10 ngay cuoi truoc ky lai so voi luc con 30-90 ngay (truoc khi sua: +5,8; sau: -0,6)
MIN_DOC_LS = 0.95     # ty le thong bao tra lai doc duoc lai suat
MIN_KHOP_LS = 0.93    # ty le thong bao cua trai phieu lai co dinh trung lai suat phat hanh
MAX_NGAY = 5          # nghi Tet dai hon: canh bao luc do la binh thuong
MAX_LO_VUOT = 20      # 29/12/2026: 3 lo (ngoai te / lam tron)
MIN_LO_CO_MA = 2000   # 29/12/2026: khoang 3.100 lo


def doc(path):
    return list(csv.reader(open(path, encoding="utf-8-sig")))[1:]


def doc_dict(path):
    return list(csv.DictReader(open(path, encoding="utf-8-sig")))


def vot_ytm():
    """(chenh lech diem %, so GD sat ky, so GD xa ky) cua trai phieu lai co dinh con 0,1-1 nam, 1 nam gan nhat."""
    tu = (date.today() - timedelta(days=365)).isoformat()
    gan, xa = [], []
    for r in csv.DictReader(open(YIELDS, encoding="utf-8-sig")):
        if r["ngay"] < tu or r["loai_lai_suat"] != "Cố định" or not r["ytm"] or not r["ky_lai_toi"] \
                or not 0.1 <= float(r["ttm_nam"]) <= 1 or any(k in r["ghi_chu"] for k in ("outlier", "thieu_ngay_chot", "gia_con_gom_lai", "chua_ro_ky_lai", "lai_ky_dau_uu_dai")):
            continue
        k = (date.fromisoformat(r["ky_lai_toi"]) - date.fromisoformat(r["ngay"])).days
        (gan if k <= 10 else xa if 30 <= k <= 90 else []).append(float(r["ytm"]) - float(r["lai_suat"]))
    return (median(gan) - median(xa) if gan and xa else 0.0), len(gan), len(xa)


def main():
    loi = []

    def kq(dat, msg):
        print("%s %s" % ("OK " if dat else "LOI", msg), flush=True)
        if not dat:
            loi.append(msg)

    tong = json.load(open(TONG_JSON, encoding="utf-8")) if os.path.exists(TONG_JSON) else {}
    master, feed, tt, ml = doc(MASTER_CSV), doc_dict(FEED_CSV), doc(TTPH_CSV), doc(MUALAI_CSV)
    for ten, rows, key in [("bond_master", master, lambda v: v[1]), ("feed", feed, feed_key),
                           ("ttph", tt, ttph_key), ("mua_lai", ml, mualai_key)]:
        n, u = len(rows), len({key(r) for r in rows})
        t = tong.get({"bond_master": "master"}.get(ten, ten), 0)
        kq(n == u, "%s: %d dong, trung %d" % (ten, n, n - u))
        m = dem_feed(rows) if ten == "feed" else n
        kq(bool(t) and abs(m - t) <= DUNG_SAI, "%s: %d dong, nguon ghi %d" % (ten, m, t))

    lo = doc_dict(TIMELINE)
    kq(len(lo) == len(master), "timeline %d lo, bond_master %d lo" % (len(lo), len(master)))
    vuot = [r for r in lo if float(r["gt_mua_lai_luy_ke_ty"] or 0) > float(r["gia_tri_ty"] or 0) * 1.01]
    kq(len(vuot) <= MAX_LO_VUOT, "%d lo co mua lai > phat hanh (nguong %d)" % (len(vuot), MAX_LO_VUOT))
    co_ma = sum(bool(r["ma_ck"]) for r in lo)
    kq(co_ma >= MIN_LO_CO_MA, "%d lo khop duoc ma chung khoan (toi thieu %d)" % (co_ma, MIN_LO_CO_MA))

    gia = doc(PRICES)
    kq(len(gia) == len({(v[0], v[1]) for v in gia}), "bond_prices: %d dong, khong trung" % len(gia))
    for ten, rows in [("bond_prices", gia), ("tpcp_curve", doc(TPCP))]:
        moi = max(v[0] for v in rows)
        cu = (date.today() - date.fromisoformat(moi)).days
        kq(cu <= MAX_NGAY, "%s: ngay moi nhat %s (cu %d ngay, nguong %d)" % (ten, moi, cu, MAX_NGAY))

    q = doc_dict(RIGHTS)
    kq(len(q) == len({(r["ad_id"], r["ma_gd"], r["ngay_dkcc"]) for r in q}), "vsdc_rights: %d thong bao, khong trung" % len(q))
    moi = max(r["ngay_dkcc"] for r in q)          # VSDC bao truoc ~2 tuan nen luc nao cung co ngay sap toi
    kq((date.today() - date.fromisoformat(moi)).days <= MAX_NGAY, "vsdc_rights: ngay dang ky cuoi cung moi nhat %s" % moi)
    ls = [r for r in doc_dict(COUPON) if r["kiem"] != "doi_ngay"]
    kq(len(ls) == len({(r["ad_id"], r["ma_gd"]) for r in ls}), "vsdc_coupon: %d thong bao, khong trung" % len(ls))
    co = [r for r in ls if r["lai_suat"]]
    n = sum(r["loai"] == "lai" for r in q)
    kq(len(co) >= MIN_DOC_LS * len(ls) and len(ls) >= MIN_DOC_LS * n * 0.95, "vsdc_coupon: doc duoc lai suat %d/%d thong bao (vsdc_rights co %d)" % (len(co), len(ls), n))
    cd = {r["ma_gd"]: float(r["lai_suat"]) for r in doc_dict(YIELDS) if r["loai_lai_suat"] == "Cố định" and r["lai_suat"]}
    so = [abs(float(r["lai_suat"]) - cd[r["ma_gd"]]) <= 0.05 for r in co if r["ma_gd"] in cd]
    kq(bool(so) and sum(so) >= MIN_KHOP_LS * len(so), "vsdc_coupon: %d/%d thong bao cua trai phieu lai co dinh trung lai suat phat hanh" % (sum(so), len(so)))
    v, n1, n2 = vot_ytm()
    kq(v <= MAX_VOT, "YTM sat ky lai cao hon luc xa ky %.1f diem %% (nguong %.0f; %d va %d giao dich)" % (v, MAX_VOT, n1, n2))

    ts = doc_dict(CURVE_TS)
    kq(len(ts) == len({(r["che_do"], r["ngay_moc"], r["nganh"], r["ky_han"]) for r in ts}), "yield_curve_ts: %d dong, khong trung" % len(ts))
    a, b = max(r["ngay_moc"] for r in ts), max(r["ngay_moc"] for r in doc_dict(CURVE))
    kq(a == b, "yield_curve_ts toi %s, yield_curve toi %s" % (a, b))

    if loi:
        print("check_data: %d LOI — %s" % (len(loi), "; ".join(loi)))
        sys.exit(1)
    print("check_data: dat het")


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    main()
