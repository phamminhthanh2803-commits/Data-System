# -*- coding: utf-8 -*-
"""Keo NGAY DANG KY CUOI CUNG (record date) cua trai phieu rieng le tu VSDC (them 29/12/2026).

Dung de biet gia khop con gom ky lai sap tra hay khong (bond_yields.py): giao dich SAU ngay dang ky cuoi cung thi
ky lai do thuoc nguoi ban. HNX khong cong bo ngay nay.

Nguon: https://vsdc.vn/vi/lich-giao-dich?tab=LICH_THQ -> POST /lich-thq/search (JSON, header __VPToken lay tu <meta>)
  SearchKey = "ma|loai CK (2 = trai phieu)|thi truong (23 = trai phieu rieng le)|tu ngay|den ngay|VI" (ngay = ngay dang ky cuoi cung)
  Server co dinh 10 dong/trang (bo qua RecordOnPage); "x / N ban ghi" = tong so. Chi tiet tung thong bao: https://vsdc.vn/vi/ad/<ad_id>
  (co lai suat that cua ky, ngay thanh toan).
Output: data/processed/vsdc_rights.csv: ngay_dkcc, ma_gd, ma_isin, loai, ky_tu, ky_den, ad_id, tieu_de
  loai = lai (tra lai, ke ca goc + lai) / goc / mua_lai / huy (huy thong bao truoc) / khac; ky_tu, ky_den = ky tinh lai doc tu tieu de (trong neu tieu de khong ghi)

Usage:
  python scripts/pull_vsdc_rights.py update    # tu 60 ngay truoc tro di (ca thong bao cho ngay sap toi); thu Hai keo lai toan bo
  python scripts/pull_vsdc_rights.py full      # tu 01/07/2023 (~650 trang, ~3 phut)
Thieu dong so voi tong so nguon -> giu ban cu, exit 1.
"""
import argparse
import csv
import html
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hnx_common import UA, write_file_safe

OUT = "data/processed/vsdc_rights.csv"
FIELDS = ["ngay_dkcc", "ma_gd", "ma_isin", "loai", "ky_tu", "ky_den", "ad_id", "tieu_de"]
SITE = "https://vsdc.vn"
PAGE = SITE + "/vi/lich-giao-dich?tab=LICH_THQ&date=%s&exchange=" % date.today().strftime("%d/%m/%Y")   # thieu date= thi trang khong co token
MO_CUA = date(2023, 7, 1)
LUI, TOI = 60, 400       # ngay
NGHI = 0.12              # giay giua 2 trang

ROW_RE = re.compile(r"<tr>(.*?)</tr>", re.S)
TD_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
TONG_RE = re.compile(r"/\s*([\d.,]+)\s*b(?:ả|&#x1EA3;)n ghi", re.I)
NGAY_RE = re.compile(r"(\d{1,2})\s*/\s*(\d{1,2})\s*/\s*(\d{4})")


def iso(s):
    try:
        return datetime.strptime(s.strip(), "%d/%m/%Y").date().isoformat()
    except ValueError:
        return ""


def phan_loai(t):
    t = t.lower()
    if re.search(r"^[^:]*:\s*(thực hiện )?h(ủy|uỷ)\b", t):
        return "huy"
    if "lãi" in t and "mua lại" not in t:
        return "lai"
    if "mua lại" in t:
        return "mua_lai"
    if "gốc" in t or "đáo hạn" in t:
        return "goc"
    return "khac"


def ky_lai(t):
    """2 ngay dau trong tieu de = tu / den cua ky tinh lai; khong du 2 ngay hoac nguoc thu tu -> de trong."""
    ds = []
    for d, m, y in NGAY_RE.findall(t):
        try:
            ds.append(date(int(y), int(m), int(d)))
        except ValueError:
            pass
    if len(ds) >= 2 and 0 < (ds[1] - ds[0]).days <= 400:
        return ds[0].isoformat(), ds[1].isoformat()
    return "", ""


def mo_phien():
    s = requests.Session()
    s.headers["User-Agent"] = UA
    for lan in range(4):
        try:
            r = s.get(PAGE, timeout=40)
            m = re.search(r'name="__VPToken"\s+content="([^"]+)"', r.text)
            if m:
                s.headers.update({"Content-Type": "application/json;charset=utf-8", "__VPToken": m.group(1),
                                  "X-Requested-With": "XMLHttpRequest", "Referer": PAGE})
                return s
        except requests.RequestException as e:
            print("  mo trang loi: %s" % e, flush=True)
        time.sleep(3)
    raise RuntimeError("khong lay duoc __VPToken")


def doc_trang(txt):
    out = []
    for tr in ROW_RE.findall(txt):
        td = TD_RE.findall(tr)
        if len(td) < 7:
            continue
        c = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip() for x in td]
        ad = re.search(r"/ad/(\d+)", td[4])
        tu, den = ky_lai(c[4])
        out.append({"ngay_dkcc": iso(c[1]), "ma_gd": c[2].upper(), "ma_isin": c[3], "loai": phan_loai(c[4]),
                    "ky_tu": tu, "ky_den": den, "ad_id": ad.group(1) if ad else "", "tieu_de": c[4]})
    m = TONG_RE.search(html.unescape(txt))
    return out, int(re.sub(r"\D", "", m.group(1))) if m else 0


def keo(s, d0, d1):
    """Tra ve (rows, tong nguon)."""
    key = "|2|23|%s|%s|VI" % (d0.strftime("%d/%m/%Y"), d1.strftime("%d/%m/%Y"))
    out, page, tong = [], 1, None
    while True:
        for lan in range(4):
            try:
                r = s.post(SITE + "/lich-thq/search", timeout=60, data=json.dumps(
                    {"SearchKey": key, "CurrentPage": page, "RecordOnPage": 10, "OrderBy": "", "OrderType": ""}))
                r.raise_for_status()
                rows, t = doc_trang(r.text)
                if rows or (t == 0 and page == 1):
                    break
            except requests.RequestException as e:
                print("  trang %d loi: %s" % (page, e), flush=True)
            time.sleep(2 + 3 * lan)
        else:
            raise RuntimeError("trang %d khong doc duoc" % page)
        tong = t if tong is None else tong
        out += rows
        if page * 10 >= tong:
            return out, tong
        page += 1
        time.sleep(NGHI)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["update", "full"])
    a = ap.parse_args()
    cu = list(csv.DictReader(open(OUT, encoding="utf-8-sig"))) if os.path.exists(OUT) else []
    nay = date.today()
    d0 = MO_CUA if (a.cmd == "full" or not cu or nay.weekday() == 0) else nay - timedelta(days=LUI)
    d1 = nay + timedelta(days=TOI)
    s = mo_phien()
    for lan in (1, 2):
        moi, tong = keo(s, d0, d1)
        khoa = {(r["ad_id"], r["ma_gd"], r["ngay_dkcc"]) for r in moi}
        if tong and len(khoa) == tong:
            break
        print("  lan %d: %d dong (khong trung %d), nguon ghi %d" % (lan, len(moi), len(khoa), tong), flush=True)
    else:
        print("vsdc_rights: THIEU DONG (%d/%d) -> giu ban cu" % (len(khoa), tong))
        sys.exit(1)
    if any(not r["ngay_dkcc"] or not r["ma_gd"] for r in moi):
        print("vsdc_rights: co dong thieu ngay / ma -> giu ban cu")
        sys.exit(1)
    # trong cua so d0..: thay han bang ban moi (VSDC co the sua / rut thong bao)
    rows = [r for r in cu if r["ngay_dkcc"] < d0.isoformat()] + moi
    rows.sort(key=lambda r: (r["ngay_dkcc"], r["ma_gd"], r["ad_id"]))

    def _w(f):
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    if not write_file_safe(OUT, _w):
        sys.exit(2)
    print("vsdc_rights: %d thong bao (truoc %d), keo %d tu %s, ngay dang ky cuoi cung moi nhat %s" % (
        len(rows), len(cu), len(moi), d0, rows[-1]["ngay_dkcc"]))


if __name__ == "__main__":
    main()
