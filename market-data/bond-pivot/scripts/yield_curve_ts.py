# -*- coding: utf-8 -*-
"""Chuoi duong cong loi suat THEO NGANH qua thoi gian, tinh san cho bieu do dia hinh 3D tren app (Trai phieu > Gia & duong cong).

Moi lat cat la 1 duong cong tinh bang dung compute_curves() cua yield_curve.py (gia quyen theo gia tri lo, da cat diem phan tan):
  che_do = ngay : moi phien 1 lat, gom giao dich 7 ngay lich (5 phien), 12 thang gan nhat
  che_do = tuan : moi tuan 1 lat tinh lui tu phien cuoi, gom 30 ngay, toan bo lich su
Ky han nao khong du --min-bond ma thi KHONG co dong (app de ho, khong noi suy).
Do 29/12/2026, so phien du ca 5 ky han duoi 5 nam: toan thi truong 100%, BDS 84%; nganh khac qua thua de ve theo ngay.

Input : data/processed/bond_yields.csv
Output: data/processed/yield_curve_ts.csv
    che_do, ngay_moc, nganh, ky_han, ky_han_tb, n_bond, ytm,
    ve = 1 neu app ve: ky han co so o it nhat DU_LAT so lat cat, va nganh con it nhat MIN_KY ky han nhu vay

Usage: python scripts/yield_curve_ts.py [--min-bond 3]
"""
import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import yield_curve as Y

OUT = "data/processed/yield_curve_ts.csv"
CUA_SO = {"ngay": 7, "tuan": 30}          # ngay lich gom giao dich cho moi lat cat
DU_LAT = {"ngay": 0.75, "tuan": 0.5}
MIN_KY = 3
KHONG_VE = ("Chưa phân loại", "Chưa nối mã")


def cac_ngay(y):
    cuoi = y.d.max()
    dau = y.d.min() + pd.Timedelta(days=CUA_SO["tuan"])
    return {"ngay": [d for d in sorted(y.d.unique()) if d >= cuoi - pd.DateOffset(years=1)],
            "tuan": [cuoi - pd.Timedelta(days=7 * k) for k in range((cuoi - dau).days // 7, -1, -1)]}


def chuoi(y, che_do, ngay, min_bond):
    out = [Y.compute_curves(y, d.date(), CUA_SO[che_do], min_bond, None, [("0M", 0)])[0] for d in ngay]
    t = pd.concat([o for o in out if len(o)])[["ngay_moc", "nganh", "ky_han", "ky_han_tb", "n_bond", "ytm"]]
    phu = t.groupby(["nganh", "ky_han"]).ngay_moc.nunique() / len(ngay)
    du = phu[phu >= DU_LAT[che_do]].reset_index()
    so_ky = du.groupby("nganh").size()
    giu = {(a, b) for a, b in zip(du.nganh, du.ky_han) if so_ky[a] >= MIN_KY and a not in KHONG_VE}
    t["ve"] = [int(k in giu) for k in zip(t.nganh, t.ky_han)]
    t.insert(0, "che_do", che_do)
    return t


def main():
    from hnx_common import write_file_safe
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-bond", type=int, default=3)
    a = ap.parse_args()
    y = Y.prepare_yields(pd.read_csv(Y.YIELDS, low_memory=False))
    lat = cac_ngay(y)
    t = pd.concat([chuoi(y, k, v, a.min_bond) for k, v in lat.items()])
    write_file_safe(OUT, lambda f: t.to_csv(f, index=False))
    print("yield_curve_ts: %d dong | %d phien, %d tuan, moi nhat %s | ve theo ngay: %s | theo tuan: %s" % (
        len(t), len(lat["ngay"]), len(lat["tuan"]), t.ngay_moc.max(),
        ", ".join(sorted(set(t[(t.che_do == "ngay") & (t.ve == 1)].nganh))), ", ".join(sorted(set(t[(t.che_do == "tuan") & (t.ve == 1)].nganh)))))


if __name__ == "__main__":
    main()
