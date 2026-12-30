# -*- coding: utf-8 -*-
"""Lai suat THAT tung ky cua trai phieu rieng le, doc tu trang chi tiet thong bao tra lai cua VSDC (them 30/12/2026).

HNX chi cong bo lai suat luc PHAT HANH; trai phieu tha noi / ket hop doi lai suat moi ky nen bond_yields.py can so nay.
Nguon: https://vsdc.vn/vi/ad/<ad_id> cua moi thong bao loai = lai trong vsdc_rights.csv (pull_vsdc_rights.py chay truoc).
  Trang ghi: menh gia, so tien 1 trai phieu nhan, cong thuc menh gia x lai suat x so ngay / 365, ngay thanh toan.
Output: data/processed/vsdc_coupon.csv, 1 dong = 1 thong bao
  lai_suat   = %/nam trang ghi (nhieu so thi lay so khop voi so tien; ky gop co lai suat khac nhau -> lai suat quy ra tu so tien)
  tien_lai   = so tien lai / menh gia x 100
  so_ngay    = so ngay tinh lai
  chi_tiet   = lai suat x so ngay tung doan khi lai suat doi giua ky (5.88x184|6.4x181), lai_suat khi do = binh quan
  kiem       = khop (menh gia x lai suat x so ngay / 365 = so tien, lech <= 0,5%) / tinh (lai suat quy ra tu so tien)
               / tra_mot_phan (chi tra mot phan so lai theo thoa thuan; lai_suat = danh nghia) / chi_ls (chi co lai suat) / doi_ngay (thong bao doi ngay tra, cham tra: khong co lai suat)
               / khong_doc (khong doc duoc: bond_yields khong dung)

Usage: python scripts/pull_vsdc_coupon.py [--all]     # mac dinh chi doc thong bao chua co trong file
"""
import argparse
import csv
import html
import os
import re
import sys
import time
import unicodedata
from datetime import date

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hnx_common import UA, write_file_safe

RIGHTS = "data/processed/vsdc_rights.csv"
OUT = "data/processed/vsdc_coupon.csv"
FIELDS = ["ad_id", "ma_gd", "ngay_dkcc", "ky_tu", "ky_den", "ngay_tt", "menh_gia", "lai_suat", "tien_lai", "so_ngay", "chi_tiet", "kiem"]
NGHI = 0.35                                     # giay giua 2 trang

SO = r"(\d[\d.,]*\d|\d)"
MENH_GIA = re.compile(r"Mệnh giá\s*:?\s*" + SO + r"\s*(?:đồng|VN)", re.I)
NHAN = re.compile(r"nhận\s*(?:được)?\s*(?:là|số tiền(?: lãi)?(?: là)?)?\s*:?\s*" + SO + r"\s*(?:\([^)]*\)\s*)?(?:đồng|đ\b|VN)(?!\s*(?:\([^)]*\)\s*)?[x*])", re.I)
TIEN = re.compile(SO + r"\s*(?:\([^)]*\)\s*)?(?:đồng|đ\b|VN|\.\s*Trong đó)", re.I)
LAI_SUAT = re.compile(r"(\d{1,2}(?:[.,]\d+)?)\s*(?:%|/\s*năm)")
NGAY_CHIA = re.compile(r"(\d{1,3}|\d\.\d{3})\s*(?:\(\s*ngày\s*\)|ngày)?\s*[/:]\s*\(?\s*36[056]", re.I)
DOAN = re.compile(r"(\d{1,2}(?:[.,]\d+)?)\s*%\s*(?:/\s*năm)?\s*[x*]\s*(\d{1,3})\b", re.I)          # 5,88% x 184
NGAY_TT = re.compile(r"(?:Ngày|Thời gian)\s+(?:thanh toán|thực hiện)[^:]{0,60}:\s*(?:ngày\s*)?(\d{1,2})\s*/\s*(\d{1,2})\s*/\s*(\d{4})", re.I)
DOI_NGAY = re.compile(r":\s*(?:Thông báo (?:về )?(?:việc )?|Về việc )?(?:thay đổi|chậm|hoãn|(?:chưa )?chuyển tiền|điều chỉnh|gia hạn)", re.I)
MOT_PHAN = re.compile(r"[x*]\s*(\d{1,2}(?:[.,]\d+)?)\s*%(?!\s*/\s*năm)", re.I)
LS_NAM = re.compile(r"\d\s*%?\s*/\s*(?:1\s*)?năm", re.I)
LECH = 0.005                                    # so tien khop cong thuc


def so_vn(s):
    """'2.262.191,781' -> 2262191.781; '13,780' -> 13.78."""
    s = s.strip(".,")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s) or re.fullmatch(r"\d{1,3}(,\d{3}){2,}", s):
        s = re.sub(r"[.,]", "", s)
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def chu(t, ma):
    """HTML -> chu cua thong bao; '' neu khong co ma trai phieu trong do: khi qua tai VSDC van tra 200 nhung la trang rong,
    trang [OOPS!] "bai viet khong co" hoac trang danh sach tin chung."""
    x = re.sub(r"(?s)<(script|style).*?</\1>", " ", t)
    x = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|td|h\d)>", "\n", x)
    x = unicodedata.normalize("NFC", html.unescape(re.sub(r"<[^>]+>", " ", x)))
    x = re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t\r\xa0]+", " ", x))
    a = x.find("Đến ngày")
    if a < 0:
        return ""
    b = min(k for k in (x.find("Đề nghị TVLK", a), x.find("Tin cùng tổ chức", a), a + 6000) if k > 0)
    return x[a:b] if ma in x[a:b].upper() else ""


def doc(x, ky_tu, ky_den, tieu_de=""):
    """Noi dung thong bao -> dict cac cot so."""
    out = {k: "" for k in ("ngay_tt", "menh_gia", "lai_suat", "tien_lai", "so_ngay", "chi_tiet", "kiem")}
    if DOI_NGAY.search(tieu_de):
        return {**out, "kiem": "doi_ngay"}
    m = MENH_GIA.search(x)
    par = so_vn(m.group(1)) if m else None
    k = re.search(r"Lý do|Mục đích", x)
    than = x[k.start():] if k else x
    if "ý kiến" in than:                         # tin gop "Lay y kien...; Thanh toan lai...": chi lay muc co cong thuc tinh lai
        than = next((p for p in than.split("Tỷ lệ thực hiện")[1:] if NGAY_CHIA.search(p)), than)
    dia = than.find("Địa điểm")
    tren = than[:dia] if dia > 0 else than
    m = NGAY_TT.search(than)
    if m:
        try:
            out["ngay_tt"] = date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
        except ValueError:
            pass
    ls = [float(a.replace(",", ".")) for a in LAI_SUAT.findall(tren)]
    ls = [a for a in dict.fromkeys(ls) if 0 < a <= 40]
    ky = (date.fromisoformat(ky_den) - date.fromisoformat(ky_tu)).days if ky_tu and ky_den else None
    ngay = list(dict.fromkeys([int(a.replace(".", "")) for a in NGAY_CHIA.findall(tren)] + ([ky] if ky else [])))
    if par:
        out["menh_gia"] = int(par)
        # goc + lai -> tru goc
        nhan = [t - par if t >= par else t for t in (so_vn(a) for a in NHAN.findall(tren)) if t and t != par]
        khac = [t - par if t > par else t for t in (so_vn(a) for a in TIEN.findall(tren)) if t and t != par and t < 3 * par]
        doan = [(float(a.replace(",", ".")), int(n)) for a, n in DOAN.findall(tren)]
        if len(doan) >= 2 and len({a for a, _ in doan}) > 1:                    # lai suat doi giua ky: 5,88% x 184 + 6,4% x 181
            tong = sum(a * n for a, n in doan) / 365
            for t in nhan + khac:
                if abs(par * tong / 100 / t - 1) <= LECH / 5:
                    n = sum(n for _, n in doan)
                    out.update(lai_suat=round(tong * 365 / n, 4), tien_lai=round(t / par * 100, 5), so_ngay=n,
                               chi_tiet="|".join("%gx%d" % d for d in doan), kiem="khop")
                    return out
        for t in nhan + khac:                           # bo so khop du ca ba: menh gia x lai suat x so ngay / 365
            for n in ngay:
                for a in ls:
                    if abs(par * a / 100 * n / 365 / t - 1) <= LECH:
                        out.update(lai_suat=a, tien_lai=round(t / par * 100, 5), so_ngay=n, kiem="khop")
                        return out
        for t in khac:                                  # lich 30/360 (PVI42301)
            for a in ls:
                if any(n % 30 == 0 and abs(par * a / 100 * n / 360 / t - 1) <= LECH / 5 for n in ngay):
                    out.update(lai_suat=a, tien_lai=round(t / par * 100, 5), so_ngay=ky or "", kiem="khop")
                    return out
        phan = [float(a.replace(",", ".")) for a in MOT_PHAN.findall(tren)]
        for t in nhan + khac:                           # NVL12101: chi tra 20% so lai theo thoa thuan -> giu lai suat danh nghia
            for n in ngay:
                for a in ls:
                    for p in phan:
                        if a != p and abs(par * a / 100 * n / 365 * p / 100 / t - 1) <= LECH:
                            out.update(lai_suat=a, tien_lai=round(t / par * 100, 5), so_ngay=n, kiem="tra_mot_phan")
                            return out
        for t in nhan:                                  # trang khong ghi cong thuc (bang ke dinh kem): quy lai suat tu so tien
            if ky and 0.1 <= t / par * 100 * 365 / ky <= 40:
                out.update(lai_suat=round(t / par * 100 * 365 / ky, 4), tien_lai=round(t / par * 100, 5), so_ngay=ky, kiem="tinh")
                return out
    if len(ls) == 1 and (LS_NAM.search(tren) or NGAY_CHIA.search(tren) or 360 <= (ky or 0) <= 370):    # "3,8%" khong kem /nam: lai cua nua nam (VIB12107)
        out.update(lai_suat=ls[0], so_ngay=ky or "", kiem="chi_ls")
    else:
        out["kiem"] = "khong_doc"
    return out


def keo(ds, han=900):
    """{ad_id: ma} -> {ad_id: noi dung}. 1 luong, co nghi: VSDC chiu khong noi 4 luong (xem chu()).
    Trang nao 3 lan van khong ra noi dung thi bo, lan chay sau doc lai; qua `han` giay thi dung, giu phan da doc."""
    kho, bo, nghi, t0 = {}, 0, NGHI, time.time()
    s = requests.Session()
    s.headers["User-Agent"] = UA
    for i in ds:
        if time.time() - t0 > han:
            print("  het %d giay, con %d trang de lan sau" % (han, len(ds) - len(kho) - bo), flush=True)
            break
        for lan in range(3):
            try:
                r = s.get("https://vsdc.vn/vi/ad/" + i, timeout=40)
                x = chu(r.text, ds[i]) if r.status_code == 200 else ""
            except requests.RequestException:
                x = ""
            if x:
                kho[i] = x
                break
            nghi = min(nghi * 1.25, 2)
            time.sleep(5 + 15 * lan)
        else:
            bo += 1
        time.sleep(nghi)
    return kho


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    tb = [r for r in csv.DictReader(open(RIGHTS, encoding="utf-8-sig")) if r["loai"] == "lai" and r["ad_id"]]
    cu = {(r["ad_id"], r["ma_gd"]): r for r in csv.DictReader(open(OUT, encoding="utf-8-sig"))} \
        if os.path.exists(OUT) and not a.all else {}
    moi = [r for r in tb if (r["ad_id"], r["ma_gd"]) not in cu]
    kho = keo({r["ad_id"]: r["ma_gd"] for r in moi})
    for r in moi:
        if r["ad_id"] in kho:
            cu[(r["ad_id"], r["ma_gd"])] = {**{k: r[k] for k in ("ad_id", "ma_gd", "ngay_dkcc", "ky_tu", "ky_den")},
                                           **doc(kho[r["ad_id"]], r["ky_tu"], r["ky_den"], r["tieu_de"])}
    con = {(r["ad_id"], r["ma_gd"]) for r in tb}                  # thong bao VSDC da rut -> bo
    rows = sorted((r for k, r in cu.items() if k in con), key=lambda r: (r["ngay_dkcc"], r["ma_gd"], r["ad_id"]))
    thieu = len(tb) - len(rows)
    def _w(f):
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    if not write_file_safe(OUT, _w):
        sys.exit(2)
    dem = {}
    for r in rows:
        dem[r["kiem"]] = dem.get(r["kiem"], 0) + 1
    print("vsdc_coupon: %d thong bao (doc moi %d, chua mo duoc %d) | %s" % (len(rows), len(moi) - thieu, thieu, dem))
    if thieu > max(20, 0.02 * len(tb)):                         # phan da doc van ghi, lan sau doc tiep
        sys.exit(1)


if __name__ == "__main__":
    main()
