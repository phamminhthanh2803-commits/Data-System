# -*- coding: utf-8 -*-
r"""SBV FX Ops - thu thập nghiệp vụ ngoại tệ của NHNN: hoán đổi (swap), bán/mua kỳ hạn (forward), mua/bán giao ngay.

    python run.py                       # hằng ngày: tin 14 ngày gần nhất (Google News + Bing) -> trích -> sự kiện -> xuất
    python run.py --days 45             # cửa sổ dài hơn (nghỉ lễ / máy tắt lâu)
    python run.py --backfill 2022-01    # bồi lịch sử theo từng tháng từ 2022-01 (chạy 1 lần, ~20-40 phút)
    python run.py --build               # không lên mạng: chỉ trích lại từ kho bài + sửa tay -> xuất lại

Đầu ra: sbv_fx_events.csv, sbv_fx_series.csv, sbv_fx_daily.csv, sbv_fx_mentions.csv, sbv_fx_ops.xlsx (xem events.py).
Sửa / loại sự kiện sai: sua_tay.csv rồi `python run.py --build`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys

import news
import extract
import events
from news import log


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--backfill", metavar="YYYY-MM", help="bồi lịch sử theo tháng từ tháng này")
    ap.add_argument("--den", metavar="YYYY-MM", help="backfill tới hết tháng này (mặc định: hôm nay)")
    ap.add_argument("--build", action="store_true", help="không kéo tin, chỉ dựng lại đầu ra")
    ap.add_argument("--no-bing", action="store_true")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:                                                   # noqa: BLE001
        pass

    if not a.build:
        if a.backfill:
            end = None
            if a.den:
                y, mo = map(int, a.den.split("-"))
                end = (dt.date(y + mo // 12, mo % 12 + 1, 1) - dt.timedelta(days=1)).isoformat()
            wins = news.month_windows(a.backfill + "-01", end)
            log(f"Che do BACKFILL {wins[0][0]} -> {wins[-1][1]} ({len(wins)} thang)")
            news.collect(wins, use_bing=not a.no_bing, max_new=5000)
        else:
            today = dt.date.today()
            wins = [((today - dt.timedelta(days=a.days)).isoformat(), (today + dt.timedelta(days=1)).isoformat())]
            log(f"Che do HANG NGAY: tin tu {wins[0][0]}")
            news.collect(wins, use_bing=not a.no_bing)
    else:
        log("Che do BUILD (khong keo mang)")

    ment = extract.build_mentions()
    ev = events.apply_overrides(events.cluster(ment))
    ev = events._derive(ev)
    events.write_outputs(ment, ev)
    for r in ev.head(8).to_dict("records"):
        log("  {event_date} {op_type:<11} {tl:<5} spot={s} fwd={f} max={mx} exec={ex} [{n} bai]".format(
            tl=str(r.get("tenor_label") or ""), s=r.get("spot_rate"), f=r.get("fwd_rate"), mx=r.get("size_max_usd_mn"),
            ex=r.get("size_exec_usd_mn"), n=r.get("n_bai"), **r))
    if news.GNEWS["hoi"] and news.GNEWS["loi"] == news.GNEWS["hoi"]:       # Google chặn IP cloud: không để báo OK giả
        log(f"! LOI: ca {news.GNEWS['hoi']} truy van Google News deu hong -> khong co tin moi")
        return 1
    log("XONG")
    return 0


if __name__ == "__main__":
    sys.exit(main())
