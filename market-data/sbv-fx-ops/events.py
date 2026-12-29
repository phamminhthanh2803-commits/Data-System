# -*- coding: utf-8 -*-
r"""Gộp mention (nhiều bài báo) thành SỰ KIỆN nghiệp vụ + dựng chuỗi ngày.

Gộp: cùng op_type, ngày neo cách nhau <= GAP ngày, kỳ hạn trùng hoặc trống. Ngày neo = event_date đọc được,
không có thì ngày đăng bài. Mỗi trường lấy GIÁ TRỊ XUẤT HIỆN NHIỀU NHẤT giữa các bài (biểu quyết), kèm
n_bai / n_nguon; trường có >= 2 giá trị cạnh tranh (giá trị thứ 2 >= 50% phiếu giá trị đầu) -> cột can_soat.

Sửa tay: sua_tay.csv (event_id, truong, gia_tri, ghi_chu). truong = 'loai_bo' + gia_tri 1 -> bỏ sự kiện;
truong = 'them' -> thêm sự kiện mới (gia_tri = op_type, các trường khác thêm bằng dòng tiếp theo cùng event_id).

Đầu ra (thư mục gốc tool):
  sbv_fx_events.csv    1 dòng / sự kiện
  sbv_fx_mentions.csv  1 dòng / câu trích (kèm snippet + url để soát)
  sbv_fx_series.csv    long (date, series_id, series_name, unit, value, event_id) - nạp SQL/app
  sbv_fx_daily.csv     wide theo ngày làm việc: tỷ giá trung tâm + giá mua/bán tham chiếu NHNN (từ transmission)
                       + tỷ giá các nghiệp vụ trong ngày + dư swap/forward còn hiệu lực
  sbv_fx_ops.xlsx      4 sheet: Su_kien, Theo_ngay, Trich_bai, Bai_bao
"""
from __future__ import annotations

import datetime as dt
import os
from collections import Counter

import pandas as pd

from news import ARTICLES, ART_COLS, ROOT, _read, log, safe_to_csv

GAP = 4
PROGRAM_GAP = 30
OP_NAME = {"swap": "Hoan doi ngoai te (FX swap)", "fwd_sell": "NHNN ban ngoai te ky han",
           "fwd_buy": "NHNN mua ngoai te ky han", "spot_buy": "NHNN mua ngoai te giao ngay",
           "spot_sell": "NHNN ban ngoai te giao ngay", "sell_unspec": "NHNN ban ngoai te can thiep (chua ro hinh thuc)"}
FIELDS = ["value_date", "maturity_date", "tenor_days", "tenor_label", "spot_rate", "fwd_rate",
          "size_max_usd_mn", "size_exec_usd_mn", "size_reg_usd_mn", "vnd_bn", "schedule"]
EVENT_COLS = ["event_id", "op_type", "nghiep_vu", "event_date", "first_pub", "last_pub", *FIELDS,
              "implied_diff_pct", "n_bai", "n_nguon", "muc_tin_cay", "can_soat", "nguon", "url_mau", "sua_tay"]
SUA_TAY = os.path.join(ROOT, "sua_tay.csv")
TRANS = os.path.join(os.path.dirname(ROOT), "transmission-fetcher", "transmission-master.csv")


def _vote(vals) -> tuple:
    vals = [v for v in vals if pd.notna(v) and v != ""]
    if not vals:
        return None, False
    c = Counter(vals).most_common()
    conflict = len(c) > 1 and c[1][1] >= 0.5 * c[0][1]
    return c[0][0], conflict


def _same_tenor(a, tenors: set) -> bool:
    """Kỳ hạn dài: "6 tháng" (182) và "180 ngày" là cùng đợt (báo viết lẫn lộn, 3/12/2026)."""
    return any(a == t or (min(a, t) >= 90 and abs(a - t) <= 3) for t in tenors)


def _identified(ev: list) -> list:
    """Swap: các câu có đúng tỷ giá của đợt (tỷ giá mỗi đợt là duy nhất) đáng tin hơn câu nhắc chung không tỷ giá."""
    for k in ("spot_rate", "fwd_rate"):
        v, _ = _vote([x.get(k) for x in ev])
        if v is not None:
            return [x for x in ev if x.get(k) == v]
    return []


def _absorb_swap_legs(df: pd.DataFrame, window: int = 10) -> pd.DataFrame:
    """Sự kiện mua giao ngay / bán kỳ hạn... thực ra là 1 CHÂN của swap gần đó (bài chỉ viết 'NHNN mua giao ngay ở
    24.399' mà không nhắc hoán đổi): trùng tỷ giá với chân swap, hoặc cùng kỳ hạn ngắn, trong +-window ngày -> bỏ.
    Chỉ bỏ khi swap đó có số bài >= sự kiện bị bỏ (29/12/2026)."""
    if df.empty or "swap" not in set(df["op_type"]):
        return df
    sw = df[df["op_type"] == "swap"]
    sw_d = pd.to_datetime(sw["event_date"])
    drop = []
    for i, r in df[df["op_type"] != "swap"].iterrows():
        d = pd.to_datetime(r["event_date"])
        near = sw[(sw_d - d).abs().dt.days <= window]
        near = near[near["n_bai"] >= r["n_bai"]]     # swap ít bài hơn (thường do trích nhầm) không được nuốt sự kiện nhiều bài
        if near.empty:
            continue
        legs = set(near["spot_rate"].dropna()) | set(near["fwd_rate"].dropna())
        rates = {r[k] for k in ("spot_rate", "fwd_rate") if pd.notna(r.get(k))}
        same_tenor = pd.notna(r.get("tenor_days")) and r["tenor_days"] in set(near["tenor_days"].dropna())
        if (rates and rates <= legs) or (same_tenor and not rates):
            drop.append(i)
    return df.drop(index=drop).reset_index(drop=True)


def cluster(ment: pd.DataFrame) -> pd.DataFrame:
    if ment.empty:
        return pd.DataFrame(columns=EVENT_COLS)
    m = ment[ment["op_type"] != "quote"].copy()
    m["anchor"] = pd.to_datetime(m["event_date"].fillna(m["pub_date"]), errors="coerce")
    m = m.dropna(subset=["anchor"]).sort_values(["op_type", "anchor"])
    events = []
    rk = ("spot_rate", "fwd_rate")
    for op, g in m.groupby("op_type", sort=False):
        clusters: list[list] = []
        for r in g.to_dict("records"):
            r_rates = {r[k] for k in rk if pd.notna(r.get(k))}
            # câu CÓ ngày cụ thể (VD "ngày 22/10 ... lần thứ ba") chỉ gộp trong GAP; câu nhắc lại không ngày được gộp
            # vào CHƯƠNG TRÌNH cùng tỷ giá trong PROGRAM_GAP (bán kỳ hạn 26.550 nhiều tuần, mua giao ngay 25.500 T2+T4)
            recap = not (isinstance(r.get("event_date"), str) and r["event_date"])
            best, best_score = None, None
            for c in clusters:
                dist = min(abs((r["anchor"] - x["anchor"]).days) for x in c)
                c_rates = {x[k] for x in c for k in rk if pd.notna(x.get(k))}
                c_ten = {x["tenor_days"] for x in c if pd.notna(x["tenor_days"])}
                tenor_ok = pd.isna(r["tenor_days"]) or not c_ten or _same_tenor(r["tenor_days"], c_ten)
                if r_rates & c_rates and (dist <= GAP or (recap and dist <= PROGRAM_GAP)):
                    score = dist / 1000                    # khớp tỷ giá = cùng đợt (tỷ giá mỗi đợt gần như duy nhất)
                elif not (r_rates and c_rates) and tenor_ok and dist <= GAP:
                    score = 1 + dist / 1000
                else:
                    continue
                if best_score is None or score < best_score:
                    best, best_score = c, score
            if best is None:
                clusters.append([r])
            else:
                best.append(r)
        events += clusters

    rows = []
    for ev in events:
        op = ev[0]["op_type"]
        rec = {"op_type": op, "nghiep_vu": OP_NAME.get(op, op)}
        conflicts = []
        sure = _identified(ev) if op == "swap" else []
        for fld in FIELDS:
            v, c = _vote([x.get(fld) for x in sure])
            if v is None:
                v, c = _vote([x.get(fld) for x in ev])
            # thực hiện > quy mô tối đa = số LŨY KẾ nhiều đợt ("4 đợt với quy mô 6 tỷ USD") -> bỏ các giá trị vượt
            if fld == "size_exec_usd_mn" and v is not None and rec.get("size_max_usd_mn") and v > rec["size_max_usd_mn"]:
                v, c = _vote([x.get(fld) for x in ev if pd.notna(x.get(fld)) and x[fld] <= rec["size_max_usd_mn"]])
            rec[fld] = v
            if c:
                conflicts.append(fld)
        eds = sorted(x["event_date"] for x in ev if isinstance(x.get("event_date"), str) and x["event_date"])
        pubs = sorted(x["pub_date"] for x in ev)
        rec["event_date"] = eds[0] if eds else pubs[0]          # ngày bắt đầu (chương trình nhiều phiên lấy phiên đầu)
        if op == "swap" and eds:                                # swap 1 phiên: ngày nhiều câu nhắc nhất, không phải sớm nhất
            sd, _ = _vote([x.get("event_date") for x in sure])
            rec["event_date"] = sd or _vote(eds)[0]
        rec["first_pub"], rec["last_pub"] = pubs[0], pubs[-1]
        arts = {x["article_id"] for x in ev}
        srcs = sorted({x["source"] for x in ev})
        rec["n_bai"], rec["n_nguon"] = len(arts), len(srcs)
        rec["nguon"] = "; ".join(srcs[:6])
        rec["url_mau"] = ev[0]["url"]
        rec["can_soat"] = ",".join(conflicts) + ("" if rec["n_bai"] > 1 else (",1 bai" if conflicts else "1 bai"))
        rows.append(rec)
    df = _absorb_swap_legs(pd.DataFrame(rows))
    has_num = df[["spot_rate", "fwd_rate", "size_max_usd_mn", "size_exec_usd_mn", "tenor_days"]].notna().any(axis=1)
    df["muc_tin_cay"] = "thap"
    df.loc[(df["n_bai"] >= 2) | has_num, "muc_tin_cay"] = "trung_binh"
    df.loc[(df["n_bai"] >= 3) & has_num, "muc_tin_cay"] = "cao"
    df["event_id"] = (df["op_type"] + "-" + df["event_date"].str.replace("-", "") + "-"
                      + df["tenor_label"].fillna("").astype(str)).str.rstrip("-")
    # trùng id (2 cụm cùng ngày cùng kỳ hạn) -> thêm hậu tố
    dup = df.groupby("event_id").cumcount()
    df.loc[dup > 0, "event_id"] = df["event_id"] + "-" + dup.astype(str)
    return df


def apply_overrides(ev: pd.DataFrame) -> pd.DataFrame:
    if not os.path.exists(SUA_TAY):
        safe_to_csv(pd.DataFrame(columns=["event_id", "truong", "gia_tri", "ghi_chu"]), SUA_TAY)
        return ev.assign(sua_tay="")
    st = pd.read_csv(SUA_TAY, dtype=str, encoding="utf-8-sig").fillna("")
    ev = ev.copy()
    ev["sua_tay"] = ""
    for r in st.to_dict("records"):
        eid, fld, val = r["event_id"].strip(), r["truong"].strip(), r["gia_tri"].strip()
        if not eid or not fld:
            continue
        if fld == "them" and eid not in set(ev["event_id"]):
            ev = pd.concat([ev, pd.DataFrame([{"event_id": eid, "op_type": val, "nghiep_vu": OP_NAME.get(val, val),
                                               "n_bai": 0, "n_nguon": 0, "sua_tay": "them"}])], ignore_index=True)
            continue
        mask = ev["event_id"] == eid
        if not mask.any():
            log(f"  ! sua_tay: khong thay su kien {eid}")
            continue
        if fld == "loai_bo":
            if val in ("1", "x", "true", "co"):
                ev = ev[~mask]
            continue
        if fld not in ev.columns:
            log(f"  ! sua_tay: truong la {fld}")
            continue
        try:
            ev.loc[mask, fld] = float(val) if fld in ("tenor_days", "spot_rate", "fwd_rate", "size_max_usd_mn",
                                                       "size_exec_usd_mn", "size_reg_usd_mn", "vnd_bn") else val
        except ValueError:
            ev.loc[mask, fld] = val
        ev.loc[mask, "sua_tay"] = (ev.loc[mask, "sua_tay"] + "," + fld).str.strip(",")
    return ev


def _derive(ev: pd.DataFrame) -> pd.DataFrame:
    ev = ev.copy()
    for c in ("tenor_days", "spot_rate", "fwd_rate"):
        ev[c] = pd.to_numeric(ev[c], errors="coerce")
    ok = ev["spot_rate"].notna() & ev["fwd_rate"].notna() & ev["tenor_days"].gt(0)
    # chênh lệch lãi suất ngầm định VND - USD (%/năm) từ điểm kỳ hạn: (F/S - 1) * 365 / kỳ hạn
    ev.loc[ok, "implied_diff_pct"] = ((ev["fwd_rate"] / ev["spot_rate"] - 1) * 365 / ev["tenor_days"] * 100).round(3)
    # đáo hạn suy ra nếu bài không ghi: ngày giá trị (hoặc ngày sự kiện) + kỳ hạn
    base = pd.to_datetime(ev["value_date"].fillna(ev["event_date"]), errors="coerce")
    # đáo hạn đọc được mà lệch hẳn ngày giá trị + kỳ hạn = của đợt khác (04/01/2027 của swap 7 ngày) -> bỏ, suy ra lại
    mat = pd.to_datetime(ev["maturity_date"].astype("string").str.rstrip("~"), errors="coerce")
    lech = (mat - base).dt.days - ev["tenor_days"]
    ev.loc[lech.abs() > 7, "maturity_date"] = None
    need = ev["maturity_date"].isna() & base.notna() & ev["tenor_days"].notna()
    ev.loc[need, "maturity_date"] = (base[need] + pd.to_timedelta(ev.loc[need, "tenor_days"], unit="D")).dt.strftime("%Y-%m-%d") + "~"
    return ev.sort_values(["event_date", "op_type"], ascending=[False, True]).reset_index(drop=True)


SERIES = [  # (op, field, series_id, series_name, unit)
    ("swap", "spot_rate", "sbv_swap_spot_rate", "Swap NHNN - ty gia chan giao ngay", "VND/USD"),
    ("swap", "fwd_rate", "sbv_swap_fwd_rate", "Swap NHNN - ty gia chan ky han", "VND/USD"),
    ("swap", "tenor_days", "sbv_swap_tenor", "Swap NHNN - ky han", "ngay"),
    ("swap", "size_max_usd_mn", "sbv_swap_size_max", "Swap NHNN - quy mo toi da", "trieu USD"),
    ("swap", "size_exec_usd_mn", "sbv_swap_size_exec", "Swap NHNN - khoi luong thuc hien", "trieu USD"),
    ("swap", "implied_diff_pct", "sbv_swap_implied_diff", "Swap NHNN - chenh LS ngam dinh VND-USD", "%/nam"),
    ("fwd_sell", "fwd_rate", "sbv_fwd_sell_rate", "NHNN ban ky han - ty gia", "VND/USD"),
    ("fwd_sell", "tenor_days", "sbv_fwd_sell_tenor", "NHNN ban ky han - ky han", "ngay"),
    ("fwd_sell", "size_exec_usd_mn", "sbv_fwd_sell_exec", "NHNN ban ky han - khoi luong", "trieu USD"),
    ("fwd_buy", "fwd_rate", "sbv_fwd_buy_rate", "NHNN mua ky han - ty gia", "VND/USD"),
    ("spot_buy", "spot_rate", "sbv_spot_buy_rate", "NHNN mua giao ngay - ty gia", "VND/USD"),
    ("spot_buy", "size_exec_usd_mn", "sbv_spot_buy_exec", "NHNN mua giao ngay - khoi luong", "trieu USD"),
    ("spot_sell", "spot_rate", "sbv_spot_sell_rate", "NHNN ban giao ngay - ty gia", "VND/USD"),
    ("spot_sell", "size_exec_usd_mn", "sbv_spot_sell_exec", "NHNN ban giao ngay - khoi luong", "trieu USD"),
    ("sell_unspec", "size_exec_usd_mn", "sbv_sell_unspec_exec", "NHNN ban can thiep (chua ro) - khoi luong", "trieu USD"),
]


def to_series(ev: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for op, fld, sid, name, unit in SERIES:
        sub = ev[(ev["op_type"] == op) & pd.to_numeric(ev[fld], errors="coerce").notna()]
        for r in sub.to_dict("records"):
            rows.append({"date": r["event_date"], "series_id": sid, "series_name": name, "unit": unit,
                         "value": float(r[fld]), "event_id": r["event_id"]})
    return pd.DataFrame(rows, columns=["date", "series_id", "series_name", "unit", "value", "event_id"])


def _ref_rates() -> pd.DataFrame:
    """Tỷ giá trung tâm + giá mua/bán tham chiếu Sở GD NHNN (= giá NHNN mua/bán giao ngay với TCTD) từ transmission."""
    cand = [TRANS, r"D:\pipeline-data\market-data\transmission-fetcher\transmission-master.csv"]
    cand = sorted([p for p in cand if os.path.exists(p)], key=os.path.getmtime, reverse=True)   # bản mới nhất (laptop: cloud)
    for p in cand:
        if os.path.exists(p):
            try:
                t = pd.read_csv(p, dtype={"date": str}, usecols=["date", "series_id", "value"], encoding="utf-8-sig")
            except Exception:                                           # noqa: BLE001
                continue
            t = t[t["series_id"].isin(["fx_central", "fx_sbv_buy_ref", "fx_sbv_sell_ref", "fx_vcb_sell"])]
            w = t.pivot_table(index="date", columns="series_id", values="value", aggfunc="last")
            return w.rename(columns={"fx_central": "ty_gia_trung_tam", "fx_sbv_buy_ref": "nhnn_gia_mua_tham_chieu",
                                     "fx_sbv_sell_ref": "nhnn_gia_ban_tham_chieu", "fx_vcb_sell": "vcb_ban"})
    return pd.DataFrame()


def to_daily(ev: pd.DataFrame, ment: pd.DataFrame, start: str = "2022-01-01") -> pd.DataFrame:
    end = dt.date.today().isoformat()
    idx = pd.bdate_range(start, end).strftime("%Y-%m-%d")
    d = pd.DataFrame(index=idx)
    ref = _ref_rates()
    if not ref.empty:
        d = d.join(ref, how="left")
    # dư swap / forward còn hiệu lực (chỉ tính sự kiện có khối lượng THỰC HIỆN; thiếu thì dùng quy mô tối đa riêng cột)
    for op, col in (("swap", "du_swap"), ("fwd_sell", "du_ban_ky_han")):
        sub = ev[ev["op_type"] == op]
        for kind, fld in (("thuc_hien", "size_exec_usd_mn"), ("toi_da", "size_max_usd_mn")):
            s = pd.Series(0.0, index=idx)
            for r in sub.to_dict("records"):
                v = pd.to_numeric(r.get(fld), errors="coerce")
                if pd.isna(v):
                    continue
                a = str(r.get("value_date") or r["event_date"])[:10]
                b = str(r.get("maturity_date") or "").rstrip("~")[:10]
                if not b:
                    continue
                s[(s.index >= a) & (s.index < b)] += float(v)
            d[f"{col}_{kind}_trieu_usd"] = s.where(s > 0)
    # nghiệp vụ trong ngày
    by_day = ev.groupby("event_date").apply(
        lambda g: "; ".join(f"{r.nghiep_vu}" + (f" {r.tenor_label}" if isinstance(r.tenor_label, str) else "")
                            for r in g.itertuples()), include_groups=False)
    d["nghiep_vu_trong_ngay"] = by_day.reindex(d.index)
    for op, fld, col in (("swap", "spot_rate", "swap_giao_ngay"), ("swap", "fwd_rate", "swap_ky_han"),
                         ("fwd_sell", "fwd_rate", "ban_ky_han"), ("spot_buy", "spot_rate", "mua_giao_ngay"),
                         ("spot_sell", "spot_rate", "ban_giao_ngay")):
        sub = ev[(ev["op_type"] == op)].dropna(subset=[fld]).drop_duplicates("event_date", keep="first")
        d[col] = pd.to_numeric(sub.set_index("event_date")[fld], errors="coerce").reindex(d.index)
    # giá chào mua/bán giao ngay NIÊM YẾT của NHNN: ưu tiên số trang SBV (transmission), thiếu thì lấy từ bản tin tỷ giá
    q = quote_daily(ment)
    for col, qc in (("nhnn_gia_mua_tham_chieu", "quote_mua"), ("nhnn_gia_ban_tham_chieu", "quote_ban")):
        if col not in d.columns:
            d[col] = pd.NA
        src = q[qc].reindex(d.index) if qc in q else pd.Series(pd.NA, index=d.index)
        d[col + "_nguon"] = d[col].notna().map({True: "SBV", False: None})
        fill = d[col].isna() & src.notna()
        d.loc[fill, col] = src[fill]
        d.loc[fill, col + "_nguon"] = "tin bao"
    d.index.name = "date"
    d = d.dropna(how="all", subset=[c for c in d.columns if not c.endswith("_nguon")])
    return d.reset_index()


def quote_daily(ment: pd.DataFrame) -> pd.DataFrame:
    """Giá NHNN chào mua (spot_rate) / bán (fwd_rate) giao ngay theo ngày đăng bản tin; nhiều bài -> trung vị."""
    q = ment[ment["op_type"] == "quote"]
    if q.empty:
        return pd.DataFrame()
    med = lambda s: pd.to_numeric(s, errors="coerce").dropna().median()  # noqa: E731  (dropna: tránh cảnh báo rỗng)
    out = q.groupby("pub_date").agg(quote_mua=("spot_rate", med), quote_ban=("fwd_rate", med))
    return out.round(0)


def write_outputs(ment: pd.DataFrame, ev: pd.DataFrame) -> None:
    ser = to_series(ev)
    q = quote_daily(ment)
    for qc, sid, name in (("quote_mua", "sbv_spot_buy_quote", "Gia NHNN chao mua USD giao ngay (tin bao)"),
                          ("quote_ban", "sbv_spot_sell_quote", "Gia NHNN chao ban USD giao ngay (tin bao)")):
        if qc in q:
            s = q[qc].dropna()
            ser = pd.concat([ser, pd.DataFrame({"date": s.index, "series_id": sid, "series_name": name,
                                                "unit": "VND/USD", "value": s.values, "event_id": ""})], ignore_index=True)
    daily = to_daily(ev, ment)
    out = lambda n: os.path.join(ROOT, n)  # noqa: E731
    safe_to_csv(ev[EVENT_COLS], out("sbv_fx_events.csv"))
    safe_to_csv(ment, out("sbv_fx_mentions.csv"))
    safe_to_csv(ser, out("sbv_fx_series.csv"))
    safe_to_csv(daily, out("sbv_fx_daily.csv"))
    arts = _read(ARTICLES, ART_COLS)
    try:
        with pd.ExcelWriter(out("sbv_fx_ops.xlsx"), engine="openpyxl") as xw:
            ev[EVENT_COLS].to_excel(xw, sheet_name="Su_kien", index=False)
            daily.iloc[::-1].to_excel(xw, sheet_name="Theo_ngay", index=False)
            ment.sort_values("pub_date", ascending=False).to_excel(xw, sheet_name="Trich_bai", index=False)
            arts.sort_values("pub_date", ascending=False).to_excel(xw, sheet_name="Bai_bao", index=False)
            for ws in xw.book.worksheets:
                ws.freeze_panes = "B2"
                ws.auto_filter.ref = ws.dimensions
                for col in ws.columns:
                    w = max(len(str(c.value or "")) for c in list(col)[:200])
                    ws.column_dimensions[col[0].column_letter].width = min(max(9, w + 1), 60)
    except PermissionError:
        log("  ! sbv_fx_ops.xlsx dang mo trong Excel -> bo qua lan ghi Excel (CSV van cap nhat)")
    log(f"  -> {len(ev)} su kien, {len(ment)} cau trich, {len(ser)} diem chuoi, {len(daily)} ngay")
