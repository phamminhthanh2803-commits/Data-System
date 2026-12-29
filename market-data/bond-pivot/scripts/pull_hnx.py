# -*- coding: utf-8 -*-
"""Cao du lieu HNX cbonds — gop toan bo cac lenh pull vao 1 file.

Usage:
  python scripts/pull_hnx.py master      # re-pull FULL bond master (68 trang)
  python scripts/pull_hnx.py update      # incremental feed CBTT + registry TTPH
  python scripts/pull_hnx.py feed-full   # rebuild FULL feed (chi khi can)
  python scripts/pull_hnx.py ttph-full   # rebuild FULL registry TTPH + mua lai (chi khi can)

Khong cache HTML tho — parse thang vao CSV o data/processed/.

29/12/2026: khoa chong trung chi dung PHAN NGAY cua ngay dang tin (tu ~20/10/2026 HNX doi "16/10/2026"
thanh "16/10/2026 10:47" -> toan bo tin cu bi nap lai, so mua lai nhan doi). Sau moi lan keo, so so dong
voi "Tong so" nguon cong bo (luu data/run_log/tong_nguon.json); lech -> keo lai toan bo, van lech -> exit 3
(run_pipeline ghi canh bao nhung chay tiep). Thu Hai keo lai toan bo TTPH + mua lai de cap nhat tin bi huy.
"""
import csv
import datetime as dt
import html as H
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hnx_common import BASE, make_session, polite_sleep, write_file_safe

MASTER_CSV = "data/processed/bond_master.csv"
FEED_CSV = "data/processed/feed.csv"
TTPH_CSV = "data/processed/ttph.csv"
PAGE_SIZE = 100
TONG_JSON = "data/run_log/tong_nguon.json"
STOP_AFTER = 2    # incremental: dung sau N trang lien tiep khong co tin moi
MAX_PAGES = 200
DUNG_SAI = 5      # so dong duoc lech so voi "Tong so" nguon (tin dang dung luc dang keo)
RC_CANH_BAO = 3   # da ghi file nhung so dong khong khop nguon

MASTER_COLS = ["stt", "ma_tp", "tien_te", "to_chuc_phat_hanh", "menh_gia",
               "ky_han", "ky_han_con_lai_ngay", "ngay_phat_hanh", "ngay_dao_han",
               "phuong_thuc_tra_lai", "ky_han_tra_lai", "kl_phat_hanh",
               "kl_con_luu_hanh", "to_chuc_luu_ky", "lai_suat_phat_hanh",
               "doi_tuong_chao_ban", "don_vi_xhtn", "ket_qua_xhtn",
               "ngay_hieu_luc", "tai_lieu", "tieu_chuan_ben_vung",
               "don_vi_danh_gia", "tinh_trang"]

FEED_COLS = ["tab", "stt", "ngay_dang", "ten_doanh_nghiep", "ma_tp_lien_quan",
             "tieu_de", "ghi_chu", "tinh_trang", "article_id", "n_files"]
FEED_TABS = {1: "dinh_ky", 2: "bat_thuong", 3: "khac", 4: "tu_so"}

TTPH_COLS = ["stt", "ngay_dang_tin", "ten_dn", "ma_tp", "tien_te", "ky_han",
             "ngay_phat_hanh", "ngay_dao_han", "ky_han_con_lai", "khoi_luong",
             "menh_gia", "loai_hinh_tra_lai", "loai_lai_suat", "pt_thanh_toan_lai",
             "mua_lai_hoan_doi", "thi_truong", "lai_suat", "tinh_trang", "file"]

MUALAI_CSV = "data/processed/mua_lai.csv"
MUALAI_COLS = ["stt", "ngay_dang_tin", "ten_dn", "ma_tp", "menh_gia", "ky_han",
               "ngay_phat_hanh", "ngay_dao_han", "gt_phat_hanh",
               "gt_dang_luu_hanh", "gt_mua_lai", "sl_mua_lai", "gt_con_lai",
               "sl_con_lai", "ngay_mua_lai", "tinh_trang", "ghi_chu", "file"]


def clean(c):
    return H.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c))).strip()


def total_of(frag):
    m = re.search(r"Tổng số\s*<b>([\d,\.]+)</b>", frag)
    return int(re.sub(r"[^\d]", "", m.group(1))) if m else 0


def ngay10(s):
    """'16/10/2026 10:47' -> '16/10/2026'."""
    return s.strip()[:10]


def khu_trung(rows, key):
    """Giu dong dau tien cua moi khoa (file xep moi -> cu nen la ban moi nhat)."""
    seen, out = set(), []
    for r in rows:
        k = key(r)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def ghi_tong(**kv):
    """Luu tong so dong nguon cong bo -> check_data.py so voi file."""
    d = {}
    if os.path.exists(TONG_JSON):
        try:
            d = json.load(open(TONG_JSON, encoding="utf-8"))
        except ValueError:
            d = {}
    d.update(kv)
    d["luc"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    os.makedirs(os.path.dirname(TONG_JSON), exist_ok=True)
    with open(TONG_JSON, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def check_api(text, what):
    if text.lstrip().startswith("{"):
        raise RuntimeError("API error (%s): %s" % (what, text[:200]))
    return text


# ---------------- bond master ----------------
def fetch_master_page(sess, token, page):
    payload = {"SearchKeys": ["", "", "", "", "", "", "", ""],
               "CurrentPage": page, "NumberRecordOnPage": PAGE_SIZE}
    r = sess.post(BASE + "/to-chuc-phat-hanh/danh-sach-trai-phieu",
                  data=json.dumps(payload),
                  headers={"Content-Type": "application/json;charset=utf-8",
                           "CP-TOKEN": token}, timeout=60)
    r.raise_for_status()
    return check_api(r.text, "master p%d" % page)


def parse_master(frag):
    rows = []
    body = re.search(r"<tbody[^>]*>(.*?)</tbody>", frag, re.S)
    if body:
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", body.group(1), re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if len(cells) >= len(MASTER_COLS):
                rows.append([clean(c) for c in cells[:len(MASTER_COLS)]])
    return rows, total_of(frag)


def keo_master():
    """-> (rows khong trung ma_tp, tong nguon). Trang rong giua chung thi thu lai 3 lan."""
    sess, token = make_session("/to-chuc-phat-hanh/danh-sach-trai-phieu")
    all_rows, page, total = [], 1, None
    while page <= MAX_PAGES:
        for _ in range(3):
            rows, tot = parse_master(fetch_master_page(sess, token, page))
            polite_sleep()
            if rows:
                break
        if total is None and tot:
            total = tot
            print("bond master total:", total, flush=True)
        all_rows.extend(rows)
        if not rows or (total and len(all_rows) >= total):
            break
        page += 1
    return khu_trung(all_rows, lambda v: v[1]), total or 0


def cmd_master():
    all_rows, total = keo_master()
    if not total or abs(len(all_rows) - total) > DUNG_SAI:
        print("! master %d dong, nguon ghi %d -> keo lai" % (len(all_rows), total), flush=True)
        all_rows, total = keo_master()
        if not total or abs(len(all_rows) - total) > DUNG_SAI:
            print("! master van lech (%d / nguon %d) -> GIU BAN CU" % (len(all_rows), total))
            sys.exit(1)
    ghi_tong(master=total)
    def _w(f):
        w = csv.writer(f)
        w.writerow(MASTER_COLS)
        w.writerows(all_rows)
    if not write_file_safe(MASTER_CSV, _w):
        sys.exit(2)
    print("saved %d rows -> %s" % (len(all_rows), MASTER_CSV))


# ---------------- feed CBTT ----------------
def fetch_feed_page(sess, token, page):
    data = [("keysSearch[]", v) for v in [""] * 7]
    data += [("currentPages[]", str(page))] * 4
    data += [("numberRecord[]", str(PAGE_SIZE))] * 4
    r = sess.post(BASE + "/to-chuc-phat-hanh/tin-cong-bo-x", data=data,
                  headers={"CP-TOKEN": token}, timeout=60)
    r.raise_for_status()
    return check_api(r.text, "feed p%d" % page)


def parse_feed(frag):
    out, totals = [], {}
    tables = re.findall(r"<table.*?</table>", frag, re.S)
    tails = re.split(r"</table>", frag)[1:]
    for i, tbl in enumerate(tables):
        tail = tails[i] if i < len(tails) else ""
        mtab = re.search(r"changePage(\d)\(", tail)
        tab = int(mtab.group(1)) if mtab else i + 1
        mtot = re.search(r"Tổng số\s*<b>([\d,\.]+)</b>", tail)
        if mtot:
            totals[tab] = int(re.sub(r"[^\d]", "", mtot.group(1)))
        ths = [clean(t) for t in re.findall(r"<th[^>]*>(.*?)</th>", tbl, re.S)]
        has_note, has_bond = "Ghi chú" in ths, "Mã TP liên quan" in ths
        body = re.search(r"<tbody[^>]*>(.*?)</tbody>", tbl, re.S)
        if not body:
            continue
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", body.group(1), re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if len(cells) < 5:
                continue
            vals = [clean(c) for c in cells]
            art = re.search(r"showArticle\('(\d+)'\)", tr)
            files = re.findall(r"view-file", tr)
            k = 0
            row = {"tab": FEED_TABS.get(tab, str(tab)), "stt": vals[k],
                   "ngay_dang": vals[k + 1], "ten_doanh_nghiep": vals[k + 2]}
            k += 3
            row["ma_tp_lien_quan"] = vals[k] if has_bond else ""
            k += 1 if has_bond else 0
            row["tieu_de"] = vals[k]; k += 1
            row["ghi_chu"] = vals[k] if has_note else ""
            k += 1 if has_note else 0
            row["tinh_trang"] = vals[k] if k < len(vals) else ""
            row["article_id"] = art.group(1) if art else ""
            row["n_files"] = len(files)
            out.append(row)
    return out, totals


def feed_key(r):
    return (r["tab"], r["article_id"], ngay10(r["ngay_dang"]), r["tieu_de"][:80])


def cmd_feed_full():
    sess, token = make_session("/to-chuc-phat-hanh/tin-cong-bo")
    rows, seen, page, max_pages = [], set(), 1, None
    while True:
        prows, totals = parse_feed(fetch_feed_page(sess, token, page))
        polite_sleep()
        if max_pages is None and totals:
            max_pages = max(math.ceil(t / PAGE_SIZE) for t in totals.values())
            print("feed totals:", totals, "->", max_pages, "pages", flush=True)
        fresh = 0
        for r in prows:
            if feed_key(r) in seen:
                continue
            seen.add(feed_key(r)); rows.append(r); fresh += 1
        print("feed page %d -> %d fresh" % (page, fresh), flush=True)
        if (max_pages and page >= max_pages) or (fresh == 0 and page > 1):
            break
        page += 1
    _save_feed(rows)


def _save_feed(rows):
    def _w(f):
        w = csv.DictWriter(f, fieldnames=FEED_COLS)
        w.writeheader(); w.writerows(rows)
    write_file_safe(FEED_CSV, _w)
    print("feed saved: %d rows" % len(rows))


# ---------------- registry TTPH ----------------
def fetch_ttph_page(sess, token, page):
    data = [("searchKeys[]", v) for v in [""] * 4]
    data += [("arrCurrentPage[]", str(page))] * 12
    data += [("arrNumberRecord[]", str(PAGE_SIZE))] * 12
    r = sess.post(BASE + "/to-chuc-phat-hanh/thong-tin-phat-hanh/tim-kiem",
                  data=data, headers={"CP-TOKEN": token}, timeout=90)
    r.raise_for_status()
    return check_api(r.text, "ttph p%d" % page)


def parse_ttph(frag):
    t0 = re.findall(r"<table.*?</table>", frag, re.S)[0]
    body = re.search(r"<tbody[^>]*>(.*?)</tbody>", t0, re.S)
    rows = []
    if body:
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", body.group(1), re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if len(cells) < 18:
                continue
            vals = [clean(c) for c in cells[:18]]
            m = re.search(r"ViewFileTTPH\(([\d.]+)\s*,\s*(\d+)\)", tr)
            vals.append(("%s|%s" % (m.group(1).split(".")[0], m.group(2))) if m else "")
            rows.append(vals)
    return rows, total_of(frag)


def ttph_key(v):
    return (v[3], ngay10(v[1]), v[6], v[18])


def parse_mualai(frag):
    """Bang 1 cua response TTPH = cac dot MUA LAI trai phieu."""
    tables = re.findall(r"<table.*?</table>", frag, re.S)
    if len(tables) < 2:
        return [], 0
    t1 = tables[1]
    body = re.search(r"<tbody[^>]*>(.*?)</tbody>", t1, re.S)
    rows = []
    if body:
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", body.group(1), re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if len(cells) < 17:
                continue
            vals = [clean(c) for c in cells[:17]]
            m = re.search(r"ViewFileTTPH\(([\d.]+)\s*,\s*(\d+)\)", tr)
            vals.append(("%s|%s" % (m.group(1).split(".")[0], m.group(2))) if m else "")
            rows.append(vals)
    # pager cua bang 1 nam SAU the </table> thu 2 (tails[1] la pager bang 0)
    tails = re.split(r"</table>", frag)
    total = total_of(tails[2]) if len(tails) > 2 else 0
    return rows, total


def mualai_key(v):
    # ma_tp, ngay_mua_lai, gt_mua_lai, ngay_dang, file (tin huy va tin dang lai khac nhau o file)
    return (v[3], v[14], v[10], ngay10(v[1]), v[17])


def _save_mualai(rows):
    def _w(f):
        w = csv.writer(f)
        w.writerow(MUALAI_COLS)
        w.writerows(rows)
    write_file_safe(MUALAI_CSV, _w)
    print("mua_lai saved: %d rows" % len(rows))


def keo_registry():
    """Keo TOAN BO bang TTPH + mua lai (cung 1 response) -> (ttph, mua_lai, tong_ttph, tong_mua_lai)."""
    sess, token = make_session("/to-chuc-phat-hanh/thong-tin-phat-hanh")
    tt, ml, tot_tt, tot_ml, page = {}, {}, 0, 0, 1
    while page <= MAX_PAGES:
        frag = fetch_ttph_page(sess, token, page)
        polite_sleep()
        p_tt, t1 = parse_ttph(frag)
        p_ml, t2 = parse_mualai(frag)
        tot_tt, tot_ml = tot_tt or t1, tot_ml or t2
        n0 = len(tt) + len(ml)
        for v in p_tt:
            tt.setdefault(ttph_key(v), v)
        for v in p_ml:
            ml.setdefault(mualai_key(v), v)
        if len(tt) + len(ml) == n0 or page * PAGE_SIZE >= max(tot_tt, tot_ml):
            break
        page += 1
    print("registry full: %d trang | ttph %d/%d | mua_lai %d/%d" % (
        page, len(tt), tot_tt, len(ml), tot_ml), flush=True)
    return list(tt.values()), list(ml.values()), tot_tt, tot_ml


def dem_feed(rows):
    return sum(r["tab"] != "tu_so" for r in rows)


def lech(n, total):
    return not total or abs(n - total) > DUNG_SAI


def cmd_registry_full():
    tt, ml, tot_tt, tot_ml = keo_registry()
    if lech(len(tt), tot_tt) or lech(len(ml), tot_ml):
        print("! registry thieu dong so voi nguon -> GIU BAN CU")
        sys.exit(1)
    ghi_tong(ttph=tot_tt, mua_lai=tot_ml)
    _save_ttph(tt)
    _save_mualai(ml)


def _save_ttph(rows):
    def _w(f):
        w = csv.writer(f)
        w.writerow(TTPH_COLS)
        w.writerows(rows)
    write_file_safe(TTPH_CSV, _w)
    print("ttph saved: %d rows" % len(rows))


# ---------------- incremental update (hang ngay) ----------------
def gop(existing, prows, key):
    """Gop 1 trang vao dict existing (khoa -> dong): dong cu duoc thay bang ban moi (tinh trang co the doi). -> so moi."""
    fresh = 0
    for r in prows:
        k = key(r)
        fresh += k not in existing
        existing[k] = r
    return fresh


def _dau_truoc(old_keys, d):
    """Dong moi len dau file, dong cu giu thu tu."""
    return [v for k, v in d.items() if k not in old_keys] + [v for k, v in d.items() if k in old_keys]


def cmd_update():
    canh_bao = []
    # feed
    raw = list(csv.DictReader(open(FEED_CSV, encoding="utf-8-sig")))
    feed = {feed_key(r): r for r in reversed(raw)}
    feed = dict(reversed(list(feed.items())))          # trung khoa: giu dong DAU file (moi nhat)
    old = set(feed)
    if len(old) < len(raw):
        print("feed: bo %d dong trung" % (len(raw) - len(old)), flush=True)
    sess, token = make_session("/to-chuc-phat-hanh/tin-cong-bo")
    page, quiet, totals = 1, 0, {}
    while page <= MAX_PAGES and quiet < STOP_AFTER:
        prows, tot = parse_feed(fetch_feed_page(sess, token, page))
        polite_sleep()
        totals = totals or tot
        fresh = gop(feed, prows, feed_key)
        quiet = quiet + 1 if fresh == 0 else 0
        print("feed page %d -> %d new" % (page, fresh), flush=True)
        page += 1
    _save_feed(_dau_truoc(old, feed))
    # tab tu_so khong co article_id va nguon dang lap (110 dong, 97 khoa) -> khong dem khi so tong
    n_nguon = sum(v for k, v in totals.items() if FEED_TABS.get(k) != "tu_so")
    n_file = dem_feed(feed.values())
    ghi_tong(feed=n_nguon)
    print("feed: +%d rows (total %d; khong ke tu_so: %d, nguon %d)" % (len(feed) - len(old), len(feed), n_file, n_nguon))
    if lech(n_file, n_nguon):
        canh_bao.append("feed %d dong, nguon %d" % (n_file, n_nguon))

    # ttph + mua_lai (cung 1 response, 2 bang)
    def doc(path, key):
        if not os.path.exists(path):
            return {}, 0
        rows = list(csv.reader(open(path, encoding="utf-8-sig")))[1:]
        uniq = khu_trung(rows, key)
        return {key(v): v for v in uniq}, len(rows) - len(uniq)

    tt, bo_tt = doc(TTPH_CSV, ttph_key)
    ml, bo_ml = doc(MUALAI_CSV, mualai_key)
    if bo_tt or bo_ml:
        print("bo dong trung: ttph %d | mua_lai %d" % (bo_tt, bo_ml), flush=True)
    old_tt, old_ml = set(tt), set(ml)
    sess, token = make_session("/to-chuc-phat-hanh/thong-tin-phat-hanh")
    page, quiet, tot_tt, tot_ml = 1, 0, 0, 0
    while page <= MAX_PAGES and quiet < STOP_AFTER:
        frag = fetch_ttph_page(sess, token, page)
        polite_sleep()
        prows, t1 = parse_ttph(frag)
        ml_rows, t2 = parse_mualai(frag)
        tot_tt, tot_ml = tot_tt or t1, tot_ml or t2
        fresh = gop(tt, prows, ttph_key) + gop(ml, ml_rows, mualai_key)
        quiet = quiet + 1 if fresh == 0 else 0
        print("ttph page %d -> %d new (ca 2 bang)" % (page, fresh), flush=True)
        page += 1
    l_tt, l_ml = _dau_truoc(old_tt, tt), _dau_truoc(old_ml, ml)
    thieu = lech(len(l_tt), tot_tt) or lech(len(l_ml), tot_ml)
    if thieu or dt.date.today().weekday() == 0:        # thu Hai: lam moi tinh trang (tin bi huy) cua ca bang
        print("keo lai toan bo registry (%s)" % ("lech so dong voi nguon" if thieu else "dinh ky thu Hai"), flush=True)
        f_tt, f_ml, t1, t2 = keo_registry()
        if not (lech(len(f_tt), t1) or lech(len(f_ml), t2)):
            l_tt, l_ml, tot_tt, tot_ml = f_tt, f_ml, t1, t2
    _save_ttph(l_tt)
    _save_mualai(l_ml)
    ghi_tong(ttph=tot_tt, mua_lai=tot_ml)
    print("ttph: +%d (total %d, nguon %d) | mua_lai: +%d (total %d, nguon %d)" % (
        len(set(map(ttph_key, l_tt)) - old_tt), len(l_tt), tot_tt,
        len(set(map(mualai_key, l_ml)) - old_ml), len(l_ml), tot_ml))
    if lech(len(l_tt), tot_tt):
        canh_bao.append("ttph %d dong, nguon %d" % (len(l_tt), tot_tt))
    if lech(len(l_ml), tot_ml):
        canh_bao.append("mua_lai %d dong, nguon %d" % (len(l_ml), tot_ml))
    if canh_bao:
        print("! LECH SO DONG VOI NGUON: " + "; ".join(canh_bao))
        sys.exit(RC_CANH_BAO)


if __name__ == "__main__":
    cmds = {"master": cmd_master, "update": cmd_update,
            "feed-full": cmd_feed_full, "ttph-full": cmd_registry_full,
            "mualai-full": cmd_registry_full}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        print(__doc__)
        sys.exit(1)
    cmds[sys.argv[1]]()
