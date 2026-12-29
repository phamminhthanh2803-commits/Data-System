# -*- coding: utf-8 -*-
r"""Kéo tin về nghiệp vụ ngoại tệ của NHNN (swap / forward / giao ngay) từ Google News + Bing News.

Vì sao lấy từ TIN BÁO: sbv.gov.vn KHÔNG đăng thông báo/kết quả hoán đổi, bán kỳ hạn, mua/bán giao ngay
(chỉ có OMO, tín phiếu, tỷ giá trung tâm + giá mua/bán tham chiếu). NHNN gửi thông báo thẳng cho TCTD,
báo chí (Thời báo Ngân hàng, TTTC-TT, Vietstock, CafeF...) đưa lại kèm tỷ giá/kỳ hạn/quy mô -> trích từ bài.

Nguồn:
- Google News RSS `search?q=... after:YYYY-MM-DD before:YYYY-MM-DD` -> lọc được THEO KHOẢNG NGÀY nên backfill
  lịch sử được (Bing News RSS chỉ trả ~10 bài gần nhất). Link Google là mã hoá -> decode_gnews() gọi
  batchexecute (2 request/bài) -> chỉ giải mã bài có TIÊU ĐỀ khớp từ khoá nghiệp vụ.
- Bing News RSS: link gốc nằm sẵn trong tham số url=, bổ sung cho mấy ngày gần nhất.

Cache: data/articles.csv (meta 1 dòng/bài, khoá id = sha1(url)) + data/text/<id>.txt (thân bài).
Bài đã có text thì không tải lại. Link Google đã giải mã lưu ở data/gnews_map.csv.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html as ihtml
import json
import os
import re
import sys
import time
from urllib.parse import parse_qs, quote, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ROOT))                     # D:\market-data -> mdlib
from mdlib import log, safe_to_csv                            # noqa: E402

DATA = os.path.join(ROOT, "data")
TEXT_DIR = os.path.join(DATA, "text")
ARTICLES = os.path.join(DATA, "articles.csv")
GMAP = os.path.join(DATA, "gnews_map.csv")
ART_COLS = ["id", "pub_date", "title", "source", "url", "query", "via", "n_chars", "fetched_at", "status"]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")
H = {"User-Agent": UA, "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.6"}

# Truy vấn: mỗi nghiệp vụ 1-2 câu. Dấu ngoặc kép = cụm chính xác.
QUERIES = [
    '"hoán đổi ngoại tệ" NHNN',
    '"hoán đổi" USD "Ngân hàng Nhà nước" kỳ hạn',
    '"bán ngoại tệ kỳ hạn" NHNN',
    '"bán USD kỳ hạn" NHNN',
    '"mua ngoại tệ kỳ hạn" NHNN',
    '"mua ngoại tệ giao ngay" NHNN',
    '"mua USD giao ngay" NHNN',
    '"bán ngoại tệ giao ngay" NHNN',
    '"bán USD giao ngay" NHNN',
    'NHNN "bán ngoại tệ can thiệp"',
    'NHNN hoán đổi ngoại tệ kỳ hạn ngày',          # 29/12/2026: không ngoặc kép, bắt bài không viết đúng cụm (đợt 14 ngày 22/12)
]
# (15/11/2026) ĐÃ THỬ truy vấn bản tin tỷ giá hằng ngày ("Sở Giao dịch NHNN" tỷ giá...) để bồi lịch sử giá chào mua/bán
# giao ngay của NHNN: Google News chỉ index 0-3 bài/tháng cho giai đoạn cũ -> bỏ. Giá chào vẫn được nhặt khi bài nghiệp vụ
# có nhắc (op_type quote); chuỗi đầy đủ từ 09/2026 lấy ở transmission-fetcher (trang tỷ giá SBV).

# Tiêu đề phải dính tới nghiệp vụ ngoại tệ của NHNN mới tải bài (đỡ tải bài tỷ giá chung chung).
_TITLE_RX = re.compile(
    r"hoan doi|swap|ky han|giao ngay|ban (ngoai te|usd|do la)|mua (ngoai te|usd|do la)|can thiep|"
    r"bom .*(ngoai te|usd|\bty\b)|ban ra .*usd|dien bien thi truong tien te|thi truong tien te|ty gia", re.I)

# Báo/nguồn bỏ qua (video, mạng xã hội, trang tổng hợp chép lại không có thân bài).
_SKIP_HOST = ("youtube.com", "facebook.com", "tiktok.com", "x.com", "twitter.com", "msn.com", "investing.com")


# ----------------------------------------------------------------------------- tiện ích
_ACC = str.maketrans(
    "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ",
    "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd"
    "AAAAAAAAAAAAAAAAAEEEEEEEEEEEIIIIIOOOOOOOOOOOOOOOOOUUUUUUUUUUUYYYYYD")


def norm(s: str) -> str:
    """Bỏ dấu + chữ thường + gộp khoảng trắng (giữ nguyên số và dấu câu, cùng độ dài để map vị trí)."""
    return re.sub(r"\s+", " ", (s or "").translate(_ACC).lower())


def make_id(url: str) -> str:
    u = re.sub(r"[?#].*$", "", url.strip()).rstrip("/").lower().replace("http://", "https://").replace("://www.", "://")
    return hashlib.sha1(u.encode("utf-8")).hexdigest()[:16]


def _host(url: str) -> str:
    return urlparse(url).netloc.lower().replace("www.", "")


def _pubdate(s: str) -> str | None:
    try:
        return dt.datetime.strptime(s.strip()[5:25], "%d %b %Y %H:%M:%S").strftime("%Y-%m-%d")
    except Exception:                                                   # noqa: BLE001
        return None


def _read(path: str, cols: list) -> pd.DataFrame:
    for p in (path, path + ".pending.csv"):
        if os.path.exists(p):
            df = pd.read_csv(p, dtype=str, encoding="utf-8-sig").fillna("")
            for c in cols:
                if c not in df.columns:
                    df[c] = ""
            return df[cols]
    return pd.DataFrame(columns=cols)


# ----------------------------------------------------------------------------- RSS
def _parse_rss(xml: str, via: str, query: str) -> list[dict]:
    out = []
    for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
        g = lambda tag: (re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", it, re.S) or [None, ""])[1]  # noqa: E731
        title = ihtml.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", g("title"))).strip()
        link = ihtml.unescape(g("link")).strip()
        src = ihtml.unescape(g("source")).strip()
        if via == "gnews" and src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        if via == "bing":
            link = parse_qs(urlparse(link).query).get("url", [link])[0]
        out.append({"pub_date": _pubdate(g("pubDate")), "title": title, "source": src or _host(link),
                    "link": link, "via": via, "query": query})
    return out


GNEWS = {"hoi": 0, "loi": 0}          # số truy vấn Google đã hỏi / hỏng hẳn (429, mất mạng) -> run.py báo lỗi nếu hỏng hết


def search_gnews(query: str, after: str | None = None, before: str | None = None) -> list[dict]:
    q = query + (f" after:{after}" if after else "") + (f" before:{before}" if before else "")
    url = "https://news.google.com/rss/search?q=%s&hl=vi&gl=VN&ceid=VN:vi" % quote(q)
    GNEWS["hoi"] += 1
    for i in range(3):
        try:
            r = requests.get(url, headers=H, timeout=40)
            if r.status_code == 200:
                return _parse_rss(r.text, "gnews", q)
            log(f"  ! gnews HTTP {r.status_code} ({q[:60]})")
        except Exception as e:                                          # noqa: BLE001
            log(f"  ! gnews {type(e).__name__} ({q[:60]})")
        time.sleep(10 * (i + 1))
    GNEWS["loi"] += 1
    return []


def search_bing(query: str) -> list[dict]:
    url = "https://www.bing.com/news/search?q=%s&format=rss&setlang=vi&cc=VN&count=50" % quote(query)
    try:
        r = requests.get(url, headers=H, timeout=40)
        return _parse_rss(r.text, "bing", query) if r.status_code == 200 else []
    except Exception:                                                   # noqa: BLE001
        return []


# ----------------------------------------------------------------------------- giải mã link Google News
_gmap: dict | None = None


def _gmap_load() -> dict:
    global _gmap
    if _gmap is None:
        df = _read(GMAP, ["gid", "url"])
        _gmap = dict(zip(df["gid"], df["url"]))
    return _gmap


def _gmap_save() -> None:
    if _gmap is not None:
        safe_to_csv(pd.DataFrame(sorted(_gmap.items()), columns=["gid", "url"]), GMAP)


def decode_gnews(link: str) -> str | None:
    """news.google.com/rss/articles/<gid> -> URL gốc (trang bài lấy chữ ký sg/ts rồi gọi batchexecute Fbv4je)."""
    m = re.search(r"/articles/([^?/]+)", link)
    if not m:
        return link
    gid = m.group(1)
    cache = _gmap_load()
    if gid in cache:
        return cache[gid] or None
    try:
        pg = requests.get("https://news.google.com/rss/articles/" + gid, headers=H, timeout=30).text
        sg = re.search(r'data-n-a-sg="([^"]+)"', pg).group(1)
        ts = re.search(r'data-n-a-ts="([^"]+)"', pg).group(1)
        inner = ["garturlreq", [["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1, None, None, None, None, None,
                                 0, 1], "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0], gid, int(ts), sg]
        freq = [[["Fbv4je", json.dumps(inner), None, "generic"]]]
        r = requests.post("https://news.google.com/_/DotsSplashUi/data/batchexecute",
                          data={"f.req": json.dumps(freq)}, timeout=30,
                          headers={**H, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
        url = json.loads(json.loads(r.text.split("\n\n", 1)[1])[0][2])[1]
    except Exception as e:                                              # noqa: BLE001
        log(f"  ! khong giai ma duoc link Google ({type(e).__name__})")
        return None                                                     # KHÔNG ghi cache lỗi -> lần sau thử lại
    cache[gid] = url
    return url


# ----------------------------------------------------------------------------- thân bài
def extract_text(html: str) -> str:
    """Lấy thân bài: khối chứa nhiều chữ trong <p> nhất (đủ dùng cho CafeF, Vietstock, TBNH, TTTC-TT, VnEconomy...)."""
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript", "header", "footer", "nav", "aside", "form", "iframe"]):
        t.decompose()
    best, best_len = None, 0
    for el in soup.find_all(["article", "div", "section", "main"]):
        ps = el.find_all("p", recursive=True)
        n = sum(len(p.get_text(" ", strip=True)) for p in ps)
        # ưu tiên khối nhỏ nhất vẫn giữ >= 85% chữ của khối lớn nhất (tránh ăn cả sidebar "tin khác")
        if n > best_len * 1.15 or (best is not None and n >= best_len * 0.85 and el in best.descendants):
            best, best_len = el, n
    paras = []
    src = best.find_all(["p", "li", "td", "h2", "h3"]) if best is not None else soup.find_all("p")
    for p in src:
        t = re.sub(r"\s+", " ", p.get_text(" ", strip=True))
        if len(t) >= 25 and t not in paras:
            paras.append(t)
    return "\n".join(paras)


def fetch_article(url: str) -> tuple[str, str]:
    """-> (status, text). status: ok | http_xxx | err | short"""
    try:
        r = requests.get(url, headers=H, timeout=40, allow_redirects=True)
        if r.status_code != 200:
            return f"http_{r.status_code}", ""
        r.encoding = r.apparent_encoding if (r.encoding or "").lower() in ("iso-8859-1", "") else r.encoding
        txt = extract_text(r.text)
        return ("ok" if len(txt) >= 300 else "short"), txt
    except Exception as e:                                              # noqa: BLE001
        return "err", f"{type(e).__name__}"


# ----------------------------------------------------------------------------- vòng chính
def collect(windows: list[tuple[str | None, str | None]], *, use_bing: bool = True, pause: float = 1.5,
            max_new: int = 400) -> pd.DataFrame:
    """Chạy QUERIES trên từng cửa sổ ngày (after, before), tải bài mới -> cập nhật articles.csv. Trả bảng articles.
    Xử lý + LƯU sau từng cửa sổ: bị ngắt giữa chừng (runner hết giờ, mất mạng) không mất phần đã tải."""
    os.makedirs(TEXT_DIR, exist_ok=True)
    arts = _read(ARTICLES, ART_COLS)
    have = set(arts["id"])
    seen_title: set = set(norm(t) for t in arts["title"])
    state = {"n_new": 0, "n_ok": 0, "n_hits": 0}

    def process(hits: list[dict]) -> list[dict]:
        rows = []
        state["n_hits"] += len(hits)
        for h in hits:
            t_norm = norm(h["title"])
            if not _TITLE_RX.search(t_norm) or t_norm in seen_title:
                continue
            seen_title.add(t_norm)
            if state["n_new"] >= max_new:
                break
            url = decode_gnews(h["link"]) if h["via"] == "gnews" else h["link"]
            if not url or any(x in _host(url) for x in _SKIP_HOST):
                continue
            aid = make_id(url)
            if aid in have:
                continue
            have.add(aid)
            status, text = fetch_article(url)
            state["n_new"] += 1
            if status == "ok":
                state["n_ok"] += 1
                with open(os.path.join(TEXT_DIR, aid + ".txt"), "w", encoding="utf-8") as f:
                    f.write(h["title"] + "\n" + text)
            rows.append({"id": aid, "pub_date": h["pub_date"] or "", "title": h["title"], "source": h["source"],
                         "url": url, "query": h["query"], "via": h["via"], "n_chars": len(text) if status == "ok" else 0,
                         "fetched_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "status": status})
            time.sleep(pause)
        return rows

    def save(rows: list[dict]) -> None:
        nonlocal arts
        _gmap_save()
        if rows:
            arts = pd.concat([arts, pd.DataFrame(rows, columns=ART_COLS)], ignore_index=True)
            arts = arts.drop_duplicates("id", keep="last").sort_values(["pub_date", "id"]).reset_index(drop=True)
            safe_to_csv(arts, ARTICLES)

    for k, (after, before) in enumerate(windows, 1):
        hits: list[dict] = []
        for q in QUERIES:
            hits += search_gnews(q, after, before)
            time.sleep(pause)
        rows = process(hits)
        save(rows)
        if len(windows) > 1:
            log(f"  [{k}/{len(windows)}] {after}: {len(hits)} ket qua RSS, {len(rows)} bai moi")
    if use_bing:
        hits = []
        for q in QUERIES:
            hits += search_bing(q)
            time.sleep(pause)
        save(process(hits))
    log(f"  Bai moi: {state['n_new']} (doc duoc {state['n_ok']}) tu {state['n_hits']} ket qua RSS; tong kho {len(arts)} bai")
    return arts


def month_windows(start: str, end: str | None = None) -> list[tuple[str, str]]:
    """Cửa sổ theo tháng [ngày 1, ngày 1 tháng sau) - Google News trả tối đa ~100 bài/truy vấn nên chia nhỏ."""
    d = dt.date.fromisoformat(start[:7] + "-01")
    stop = dt.date.fromisoformat(end) if end else dt.date.today()
    out = []
    while d <= stop:
        nxt = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
        out.append((d.isoformat(), min(nxt, stop + dt.timedelta(days=1)).isoformat()))
        d = nxt
    return out
