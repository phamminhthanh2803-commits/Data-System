# -*- coding: utf-8 -*-
r"""Trích "mention" nghiệp vụ ngoại tệ của NHNN từ thân bài (regex thuần, không LLM).

Mỗi mention = 1 câu (kèm 1 câu sau làm ngữ cảnh) nói tới 1 nghiệp vụ, với các trường đọc được:
  op_type        swap | fwd_sell | fwd_buy | spot_buy | spot_sell | sell_unspec (bán can thiệp, không rõ giao ngay/kỳ hạn)
  event_date     ngày giao dịch/công bố nhắc trong câu (không có -> để trống, events.py dùng ngày đăng bài)
  value_date     "ngày giá trị"        maturity_date  "đáo hạn"/"đến hạn"
  tenor_days     kỳ hạn (ngày; "6 tháng" -> 182, đánh dấu tenor_label)
  spot_rate / fwd_rate   tỷ giá chân giao ngay / chân kỳ hạn (VND/USD)
  size_max_usd_mn        quy mô tối đa/hạn mức (triệu USD)
  size_exec_usd_mn       khối lượng đã thực hiện/trúng thầu (triệu USD)
  vnd_bn                 lượng VND bơm/hút tương ứng (tỷ đồng)

QUY TẮC CHÍNH (đã soát trên bài thật):
- Đoạn văn có chữ "hoán đổi" -> mọi "mua giao ngay"/"bán kỳ hạn" TRONG ĐOẠN là 2 chân của swap, không phải
  nghiệp vụ riêng (bài 11/2026: "NHNN mua giao ngay ở 24.399 và bán lại kỳ hạn ở 24.704").
- Chủ thể phải là NHNN: câu hiện tại hoặc câu trước có NHNN/Ngân hàng Nhà nước/Sở Giao dịch/nhà điều hành
  (loại bài sản phẩm phái sinh của NHTM bán kỳ hạn cho khách).
- Tỷ giá: chỉ nhận số 20.000-29.999 có "USD"/"tỷ giá" trong câu, BỎ số đứng sau "trung tâm", "Vietcombank",
  "tự do/chợ đen", "liên ngân hàng", "niêm yết", "thị trường" (đó là tỷ giá tham chiếu, không phải giá NHNN giao dịch).
"""
from __future__ import annotations

import datetime as dt
import os
import re

import pandas as pd

from news import ARTICLES, TEXT_DIR, _read, ART_COLS, norm

MENTION_COLS = ["article_id", "pub_date", "source", "url", "op_type", "event_date", "value_date", "maturity_date",
                "tenor_days", "tenor_label", "spot_rate", "fwd_rate", "size_max_usd_mn", "size_exec_usd_mn",
                "size_reg_usd_mn", "vnd_bn", "schedule", "snippet"]

_NHNN = re.compile(r"nhnn|ngan hang nha nuoc|so giao dich|nha dieu hanh|co quan dieu hanh|ngan hang trung uong|\bsbv\b")
_CUR = r"(?:ngoai te|usd|do la(?: my)?|dola)"
OPS = [  # thứ tự quan trọng: swap trước
    ("swap", re.compile(r"hoan doi (?:ngoai te|usd|do la|ngoai hoi|tien te|vnd)|nghiep vu hoan doi|giao dich hoan doi|"
                        r"fx swap|cong cu hoan doi|hoan doi (?:ky han|\d)")),
    ("fwd_sell", re.compile(rf"ban (?:ra )?{_CUR}(?: \S+){{0,3}} ky han|ban ky han(?! hoan doi)|ban (?:ra )?{_CUR}"
                            rf" (?:theo )?hop dong ky han")),
    ("fwd_buy", re.compile(rf"mua (?:vao )?{_CUR}(?: \S+){{0,3}} ky han|mua ky han {_CUR}")),
    ("spot_buy", re.compile(rf"mua (?:vao )?{_CUR}(?: \S+){{0,2}} giao ngay|mua giao ngay")),
    ("spot_sell", re.compile(rf"ban (?:ra )?{_CUR}(?: \S+){{0,2}} giao ngay|ban giao ngay")),
    ("sell_unspec", re.compile(rf"ban (?:ra )?{_CUR}(?: \S+){{0,2}} (?:can thiep|cho (?:cac )?(?:tctd|to chuc tin dung|"
                               rf"ngan hang(?! nha nuoc)))|"
                               rf"ban can thiep")),
]
_RATE = re.compile(r"(?<![\d.,])(2\d)[.,](\d{3})(?![\d.,]?\d)")
_RATE_BAD = re.compile(r"trung tam|vietcombank|vcb|tu do|cho den|lien ngan hang|niem yet|thi truong|ngan hang thuong mai|"
                       r"nhtm|cuoi ngay|dong cua|ky luc|\btran\b|\bsan\b|bidv|vietinbank|techcombank|tham chieu so voi|"
                       r"ty gia giao dich|so voi|\bduoi\b|\btren\b|\bgiam\b|\btang\b|gia (?:usd|do)|vuot|cham")
# Câu nhắc LỊCH SỬ / GIẢ ĐỊNH / PHỦ ĐỊNH -> không phải nghiệp vụ đang diễn ra (bài 08/2025: "thay vì bán giao ngay như
# năm 2024", "chưa can thiệp trực tiếp qua bán giao ngay", "đề xuất NHNN xem xét hoán đổi", "những lần can thiệp trước").
_NOT_NOW = re.compile(r"\bchua\b|thay vi|de xuat|de nghi|xem xet|nghien cuu|khong loai tru|co the se|\bneu\b|gia dinh|"
                      r"lan (?:can thiep )?truoc|nhung lan|truoc do|truoc day|\bhoi (?:dau|cuoi|giua|thang|nam)|"
                      r"tung (?:ban|mua|thuc hien|hoan doi|su dung|ap dung|trien khai)|khong (?:ban|mua|thuc hien|can thiep)|"
                      r"(?:dot|phien|lan) truoc|cac (?:dot|phien|lan) (?:hoan doi|truoc|gan day)|tu dau nam|"
                      r"thoi gian qua|ke tu dau|pho bien tu|dao dong tu \d")
# Chiều ngược: "TCTD mua kỳ hạn TỪ NHNN" = NHNN bán; "TCTD bán ngoại tệ CHO NHNN" = NHNN mua
_FROM_SBV = re.compile(r"tu (?:nhnn|ngan hang nha nuoc|so giao dich)")
_TO_SBV = re.compile(r"\bban\b.{0,40}\bcho (?:nhnn|ngan hang nha nuoc|so giao dich)")
_FLIP = {"fwd_buy": "fwd_sell", "spot_buy": "spot_sell", "fwd_sell": "fwd_buy", "spot_sell": "spot_buy",
         "sell_unspec": "spot_buy"}
_SWAP_LEGS = re.compile(r"(?:ban|mua) lai\b.{0,50}(?:ky han|dao han)|cam ket (?:mua|ban) lai|"
                        r"(?:giao ngay|ky han).{0,60}chenh lech.{0,30}(?:dong|diem)")
_SPOT_ALONE = re.compile(rf"(?:mua|ban) (?:vao |ra )?(?:{_CUR}(?: \S+){{0,2}} )?giao ngay")
_SWAP_WORD = re.compile(r"ky han|dao han|hoan doi|\blai\b|swap")
MAX_USD_MN = 20000          # > 20 tỷ USD cho 1 nghiệp vụ = số khác (dự trữ, XNK...) bị nhận nhầm
_TENOR_D = re.compile(r"(?:ky han|thoi han)\s*(\d{1,3})\s*ngay|(\d{1,3})\s*ngay\s*(?:co quyen huy ngang|ky han)")
_TENOR_M = re.compile(r"(?:ky han|thoi han)\s*(\d{1,2}|mot|hai|ba|sau|chin|muoi hai)\s*thang")
_MONTH_WORD = {"mot": 1, "hai": 2, "ba": 3, "sau": 6, "chin": 9, "muoi hai": 12}
_USD = re.compile(r"(\d+(?:[.,]\d+)?)\s*(ty|trieu)\s*(?:usd|do la)")
_VND = re.compile(r"(\d+(?:[.,]\d+)*)\s*(nghin ty|ngan ty|ty)\s*(?:dong|vnd)")
_DATE = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}))?(?![\d/])")
_EXEC = re.compile(r"trung thau|cam ket|den nay|thuc hien (?:duoc|thanh cong)?|da (?:ban|mua|hoan doi|giao dich|bom|cung ung)|"
                   r"giao dich thanh cong|khoi luong (?:giao dich|thuc te)|ket qua|ban duoc|mua duoc|"
                   r"tong cong|luy ke|dang luu hanh|du no")
_MAX = re.compile(r"toi da|quy mo|han muc|khong qua|len den|len toi|du kien|tong han muc|moi phien")
_REG = re.compile(r"dang ky")
_DONE = re.compile(r"\bda (?:cam ket|ban|mua|hoan doi|thuc hien|bom|cung ung)|trung thau|thuc te|ket qua")
# Giá chào giao ngay NIÊM YẾT hằng ngày (không phải giao dịch): "NHNN niêm yết tỷ giá mua giao ngay ở mức 23.954 ...;
# tỷ giá bán giao ngay ... 26.370" -> op_type quote, dùng bồi lịch sử giá mua/bán USD của NHNN.
_QUOTE = re.compile(r"niem yet|tham chieu|so giao dich")
_QUOTE_BUY = re.compile(r"(?:ty gia|gia) mua (?:giao ngay|usd|vao)\D{0,40}?(2\d[.,]\d{3})(?!\d)")
_QUOTE_SELL = re.compile(r"(?:ty gia|gia) ban (?:giao ngay|usd|ra)\D{0,40}?(2\d[.,]\d{3})(?!\d)")


def _num(s: str) -> float:
    s = s.replace(".", "").replace(",", ".") if re.search(r"\.\d{3}(?!\d)", s) else s.replace(",", ".")
    return float(s)


def _sentences(text: str) -> list[list[str]]:
    """-> danh sách đoạn, mỗi đoạn là danh sách câu (giữ nguyên bản có dấu)."""
    out = []
    for para in text.split("\n"):
        para = para.strip()
        if not para:
            continue
        sents = re.split(r"(?<=[.!?;])\s+(?=[A-ZĐÀ-Ỹ\"“(\-–])", para)
        out.append([s.strip() for s in sents if s.strip()])
    return out


def _date(d: int, m: int, y: int | None, pub: dt.date) -> str | None:
    if y is None:
        y = pub.year
        if m > pub.month + 2:          # bài tháng 1 nhắc 28/12 -> năm trước
            y -= 1
        elif m < pub.month - 9:        # bài tháng 12 nhắc 05/01 -> năm sau
            y += 1
    try:
        return dt.date(y, m, d).isoformat()
    except ValueError:
        return None


def _past_year(ns: str, pub: dt.date) -> bool:
    """Câu nhắc 'năm 2024' / 'tháng 3/2024' với năm < năm đăng bài -> kể lại lịch sử."""
    ys = [int(y) for y in re.findall(r"(?:nam|thang \d{1,2}/|quy \w+/)\s*(20\d\d)", ns)]
    return bool(ys) and max(ys) < pub.year


def _parse_fields(ctx: str, op: str, pub: dt.date) -> dict:
    f: dict = {}
    # ---- kỳ hạn
    m = _TENOR_D.search(ctx)
    if m:
        f["tenor_days"] = int(m.group(1) or m.group(2))
        f["tenor_label"] = f"{f['tenor_days']}D"
    else:
        m = _TENOR_M.search(ctx)
        if m:
            k = m.group(1)
            mo = int(k) if k.isdigit() else _MONTH_WORD.get(k, 0)
            if mo:
                f["tenor_days"] = {1: 30, 3: 91, 6: 182, 9: 273, 12: 365}.get(mo, mo * 30)
                f["tenor_label"] = f"{f['tenor_days']}D"     # 6 tháng = 182D, cùng nhãn với bài ghi "182 ngày"
    # ---- tỷ giá: gán chân theo từ khoá gần nhất phía trước
    if re.search(r"usd|ty gia|do la", ctx):
        for m in _RATE.finditer(ctx):
            val = int(m.group(1) + m.group(2))
            if not 20000 <= val <= 29999:
                continue
            before = ctx[max(0, m.start() - 70): m.start()]
            # bỏ số tham chiếu thị trường; cửa sổ 35 ký tự gần số
            if _RATE_BAD.search(before[-38:]):
                continue
            kw = [(before.rfind(k), k) for k in ("giao ngay", "ky han", "mua", "ban")]
            kw = [x for x in kw if x[0] >= 0]
            near = max(kw)[1] if kw else ""
            if op == "swap":
                leg = "spot_rate" if near in ("giao ngay", "mua") else ("fwd_rate" if near in ("ky han", "ban") else None)
                # "mua ... giao ngay" và "ban lai ... ky han": chữ 'giao ngay'/'ky han' sau mua/ban thắng
                if "giao ngay" in before[-45:] and (near != "ky han"):
                    leg = "spot_rate"
                if leg and leg not in f:
                    f[leg] = val
            elif op.startswith("fwd"):
                f.setdefault("fwd_rate", val)
            else:
                f.setdefault("spot_rate", val)
        # swap: 2 chân phải sát nhau (điểm kỳ hạn < 3%); lệch hơn = bắt nhầm số khác (bài 02/2026: 23.864 vs 24.882)
        if "spot_rate" in f and "fwd_rate" in f and abs(f["fwd_rate"] / f["spot_rate"] - 1) > 0.03:
            f.pop("fwd_rate")
    # ---- quy mô USD
    for m in _USD.finditer(ctx):
        v = _num(m.group(1)) * (1000 if m.group(2) == "ty" else 1)
        before = ctx[max(0, m.start() - 60): m.start()]
        if re.search(r"du tru|xuat khau|nhap khau|fdi|kieu hoi|thang du|tham hut|von ngoai|trai phieu|no nuoc ngoai|"
                     r"giai ngan|thu hut", before) or v > MAX_USD_MN:
            continue                                   # dự trữ ngoại hối, XNK, FDI... không phải quy mô nghiệp vụ
        if _REG.search(before[-30:]):
            f.setdefault("size_reg_usd_mn", v)
        elif (_EXEC.search(before) and not _MAX.search(before[-25:])) or _DONE.search(before):
            f.setdefault("size_exec_usd_mn", v)
        elif _MAX.search(before) or "size_max_usd_mn" not in f:
            f.setdefault("size_max_usd_mn", v)
    # ---- VND tương ứng (tỷ đồng)
    for m in _VND.finditer(ctx):
        before = ctx[max(0, m.start() - 50): m.start()]
        if re.search(r"bom|cung ung|cung cap|hut|tuong duong|tuong ung|khoang|gan|xap xi", before):
            v = _num(m.group(1)) * (1000 if m.group(2) in ("nghin ty", "ngan ty") else 1)
            if v >= 100:
                f.setdefault("vnd_bn", v)
                break
    # ---- ngày
    for m in _DATE.finditer(ctx):
        d = _date(int(m.group(1)), int(m.group(2)), int(m.group(3)) if m.group(3) else None, pub)
        if not d:
            continue
        before = ctx[max(0, m.start() - 30): m.start()]
        if "gia tri" in before:
            f.setdefault("value_date", d)
        elif re.search(r"dao han|den han|tat toan", before):
            f.setdefault("maturity_date", d)
        elif re.search(r"tu ngay|ngay|phien|hom nay|sang|chieu|trong ngay|\btu\b|bat dau|ke tu", before[-14:]) and \
                abs((dt.date.fromisoformat(d) - pub).days) <= 20:
            f.setdefault("event_date", d)
    if re.search(r"thu hai va thu tu|thu 2 va thu 4|hai phien moi tuan|2 phien moi tuan", ctx):
        f["schedule"] = "T2+T4 hang tuan"
    if op.startswith("spot") or op == "sell_unspec":      # giao ngay: không có kỳ hạn / đáo hạn (bắt nhầm từ câu sau)
        for k in ("tenor_days", "tenor_label", "maturity_date"):
            f.pop(k, None)
    return f


def mentions_for_article(row: dict, text: str) -> list[dict]:
    try:
        pub = dt.date.fromisoformat(row["pub_date"])
    except Exception:                                                   # noqa: BLE001
        return []
    out = []
    paras = _sentences(text)
    for para in paras:
        npara = norm(" ".join(para))
        is_swap_para = bool(OPS[0][1].search(npara))
        for i, s in enumerate(para):
            ns = norm(s)
            # ---- giá chào giao ngay niêm yết hằng ngày (bản tin tỷ giá) -> quote, không phải nghiệp vụ
            if _QUOTE.search(ns) and _NHNN.search(ns) and not is_swap_para:
                qb, qs = _QUOTE_BUY.search(ns), _QUOTE_SELL.search(ns)
                if qb or qs:
                    out.append({"article_id": row["id"], "pub_date": row["pub_date"], "source": row["source"],
                                "url": row["url"], "op_type": "quote", "event_date": row["pub_date"],
                                "spot_rate": int(qb.group(1).replace(".", "").replace(",", "")) if qb else None,
                                "fwd_rate": int(qs.group(1).replace(".", "").replace(",", "")) if qs else None,
                                "snippet": s[:400]})
                    continue
            ops = [name for name, rx in OPS if rx.search(ns)]
            if not ops and _TO_SBV.search(ns):        # "TCTD bán USD cho NHNN" -> động từ 'bán', lật chiều ở dưới
                ops = ["sell_unspec"]
            if not ops:
                continue
            nxt = norm(para[i + 1]) if i + 1 < len(para) else ""
            ctx_of: dict = {}
            spot_ops = [o for o in ops if o in ("spot_buy", "spot_sell")]
            # câu nhắc CẢ swap lẫn nghiệp vụ giao ngay riêng ("Sau hoán đổi 182 ngày ..., NHNN tiếp tục mua giao ngay
            # 25.500 từ 11/11"): cắt câu tại cụm giao ngay -> phần trước cho swap, phần sau (+ câu sau) cho giao ngay
            if "swap" in ops and spot_ops and not _SWAP_LEGS.search(ns):
                rx = dict(OPS)[spot_ops[0]]
                pos = rx.search(ns).start()
                ops = ["swap", spot_ops[0]]
                ctx_of = {"swap": ns[:pos], spot_ops[0]: ns[pos:] + " " + nxt}
            # đoạn nói về swap: câu có từ vựng chân kỳ hạn -> là chân swap; câu chỉ nói "mua giao ngay" (VD chương trình
            # mua 25.500 T2+T4 viết chung đoạn với swap 11/2026) giữ nghiệp vụ riêng
            elif is_swap_para and (re.search(r"ky han|dao han|hoan doi|\blai\b|swap", ns) or
                                   any(o.startswith("fwd") for o in ops)):
                ops = ["swap"]
            elif "sell_unspec" in ops and len(ops) > 1:
                ops.remove("sell_unspec")
            # "NHNN mua USD giao ngay ở 24.399 và bán lại USD kỳ hạn ở 24.704" = swap dù đoạn không có chữ "hoán đổi"
            if not ctx_of and ({"spot_buy", "fwd_sell"} <= set(ops) or {"spot_sell", "fwd_buy"} <= set(ops)
                               or _SWAP_LEGS.search(ns)):
                ops = ["swap"]
            if ops == ["sell_unspec"]:                # "bán ngoại tệ thông qua hợp đồng kỳ hạn" / "... giao ngay"
                if "ky han" in ns:
                    ops = ["fwd_sell"]
                elif "giao ngay" in ns:
                    ops = ["spot_sell"]
            prev = norm(para[i - 1]) if i else ""
            if not (_NHNN.search(ns) or _NHNN.search(prev) or (is_swap_para and _NHNN.search(npara))):
                continue
            if _NOT_NOW.search(ns) or _past_year(ns, pub):
                continue
            if _FROM_SBV.search(ns) or _TO_SBV.search(ns):
                ops = [_FLIP.get(o, o) if not _NHNN.search(ns.split(" mua ")[0].split(" ban ")[0][-40:]) else o
                       for o in ops]
            ctx = ns + " " + nxt
            # câu sau là nghiệp vụ GIAO NGAY riêng ("Ngày 9/11 hoán đổi 182 ngày. Từ 11/11 mua USD giao ngay ở 25.500"):
            # không lấy tỷ giá/ngày của nó gán cho swap (29/12/2026: 2 bài VIB 19/11 tạo swap sai, nuốt mất sự kiện 25.500)
            if "swap" in ops and "swap" not in ctx_of and _SPOT_ALONE.search(nxt) and not _SWAP_WORD.search(nxt):
                ctx_of["swap"] = ns
            for op in dict.fromkeys(ops):
                f = _parse_fields(ctx_of.get(op, ctx), op, pub)
                out.append({"article_id": row["id"], "pub_date": row["pub_date"], "source": row["source"],
                            "url": row["url"], "op_type": op, **f,
                            "snippet": (s + (" " + para[i + 1] if i + 1 < len(para) else ""))[:600]})
    return out


def build_mentions() -> pd.DataFrame:
    arts = _read(ARTICLES, ART_COLS)
    rows = []
    for r in arts[arts["status"] == "ok"].to_dict("records"):
        p = os.path.join(TEXT_DIR, r["id"] + ".txt")
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as fh:
            rows += mentions_for_article(r, fh.read())
    df = pd.DataFrame(rows)
    for c in MENTION_COLS:
        if c not in df.columns:
            df[c] = pd.NA
    if df.empty:
        return df[MENTION_COLS]
    # Khung "tin mới/tin liên quan" lẫn vào thân bài CŨ (nhadautu.vn bài 2023 chứa câu về swap 11/2026): câu y hệt xuất
    # hiện ở nhiều bài -> chỉ giữ ở các bài đăng trong vòng 10 ngày của bài mới nhất có câu đó.
    key = df["snippet"].fillna("").str[:160]
    newest = pd.to_datetime(df["pub_date"]).groupby(key).transform("max")
    stale = (newest - pd.to_datetime(df["pub_date"])).dt.days > 10
    return df.loc[~stale, MENTION_COLS].reset_index(drop=True)
