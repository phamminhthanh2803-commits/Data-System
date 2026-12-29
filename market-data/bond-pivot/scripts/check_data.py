# -*- coding: utf-8 -*-
"""Kiem tra du lieu sau khi pipeline chay xong — buoc cuoi cua run_pipeline.py (them 29/12/2026).

Bat cac loi ma tung buoc rieng le khong thay (exit 0 nhung so sai). Moi dong in ra: OK / LOI + so cu the.
  1. so dong feed / ttph / mua_lai / bond_master so voi "Tong so" nguon cong bo (data/run_log/tong_nguon.json)
  2. trung khoa trong feed / ttph / mua_lai / bond_prices
  3. lo VND co mua lai > phat hanh (nhan doi so mua lai se lam so nay vot len hang nghin)
  4. so lo khop duoc ma chung khoan (thieu nganh_cache.csv -> gan 0)
  5. gia giao dich va loi suat TPCP cu qua MAX_NGAY ngay

Exit 0 = dat het, 1 = co loi. Usage: python scripts/check_data.py
"""
import csv
import json
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pull_hnx import (DUNG_SAI, FEED_CSV, MASTER_CSV, MUALAI_CSV, TONG_JSON, TTPH_CSV,
                      dem_feed, feed_key, mualai_key, ttph_key)

TIMELINE = "data/processed/market_issuance_timeline.csv"
PRICES = "data/processed/bond_prices.csv"
TPCP = "data/processed/tpcp_curve.csv"
MAX_NGAY = 5          # nghi Tet dai hon: canh bao luc do la binh thuong
MAX_LO_VUOT = 20      # 29/12/2026: 3 lo (ngoai te / lam tron)
MIN_LO_CO_MA = 2000   # 29/12/2026: khoang 3.100 lo


def doc(path):
    return list(csv.reader(open(path, encoding="utf-8-sig")))[1:]


def doc_dict(path):
    return list(csv.DictReader(open(path, encoding="utf-8-sig")))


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

    if loi:
        print("check_data: %d LOI — %s" % (len(loi), "; ".join(loi)))
        sys.exit(1)
    print("check_data: dat het")


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    main()
