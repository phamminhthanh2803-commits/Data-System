# -*- coding: utf-8 -*-
"""Pipeline runner: buoc `bonds` cua Market AM tren GitHub Actions, hang ngay 10:30 (tu 13/10/2026; truoc do laptop thu Hai).

Phan CHUNG (1 lan):
 1. bond master  — re-pull toan bo (truong luu ky/tinh trang thay doi)
 2. feed + ttph  — incremental (moi->cu, dung khi het tin moi)
Phan RIENG (lap qua cac firm enabled trong config/firms.json):
 3. analyze_firm — flag + map SPV + aggregate + report
 4. level2       — doc PDF backlog (cap trong level2_update.py)
 5. snapshot     — output/<firm>/history/ + logs/summary.csv
Them 10/2026 (sau timeline): bond_prices (gia GD hang ngay san TPDNRL) ->
 tpcp_curve (spot TPCP hnx.vn) -> vsdc_rights (ngay dang ky cuoi cung tung ky lai, VSDC, 29/12/2026)
 -> vsdc_coupon (lai suat that tung ky, trang chi tiet VSDC, 30/12/2026) -> bond_yields (YTM + spread) -> yield_curve
 (duong cong theo nganh, 5 moc 0/1/3/6/12M + PNG) -> yield_curve_ts (moi phien / moi tuan 1 duong cong, bieu do 3D tren app).

29/12/2026: buoc nao loi (ke ca buoc phu) thi chay het roi EXIT 1 -> status-AM bao FAIL (truoc day van OK);
 buoc loi duoc thu lai 1 lan; buoc cuoi check_data.py soat so lieu; log chep vao data/run_log/ (len Drive, giu 30 ban).

Log: logs/pipeline_YYYY-MM-DD.log (may chay) + data/run_log/pipeline_YYYY-MM-DD.txt (Drive)
"""
import csv
import glob
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.join(ROOT, "scripts"))


RUN_LOG = "data/run_log"      # trong data/ de sync_data day len Drive (logs/ va *.log bi loai)
THU_LAI_SAU = 30              # giay


def luu_log(path, today):
    """Chep log lan chay len data/run_log/ (giu 30 ban)."""
    os.makedirs(RUN_LOG, exist_ok=True)
    shutil.copy(path, os.path.join(RUN_LOG, "pipeline_%s.txt" % today))
    for p in sorted(glob.glob(os.path.join(RUN_LOG, "pipeline_*.txt")))[:-30]:
        os.remove(p)


def main():
    os.chdir(ROOT)
    import hnx_common as firms_cfg
    today = datetime.now().strftime("%Y-%m-%d")
    os.makedirs("logs", exist_ok=True)
    log_path = os.path.join("logs", "pipeline_%s.log" % today)
    log = open(log_path, "a", encoding="utf-8")

    def say(msg):
        line = "[%s] %s" % (datetime.now().strftime("%H:%M:%S"), msg)
        print(line, flush=True)
        log.write(line + "\n")
        log.flush()

    def run_step(name, cmd, critical, thu_lai=True):
        say("step %s ..." % name)
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        for lan in (1, 2):
            r = subprocess.run([PY] + cmd, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", env=env)
            log.write(r.stdout or "")
            if r.returncode in (0, 2, 3) or lan == 2 or not thu_lai:
                break
            log.write(r.stderr or "")
            say("step %s rc=%d -> thu lai sau %ds" % (name, r.returncode, THU_LAI_SAU))
            time.sleep(THU_LAI_SAU)
        tail = (r.stdout or "").strip().splitlines()
        if r.returncode == 2:
            say("step %s WARNING: file dich bi khoa (Excel?), giu ban cu" % name)
            return name + ":locked"
        if r.returncode == 3:             # pull_hnx: da ghi file nhung so dong lech nguon -> chay tiep, cuoi cung van bao loi
            say("step %s CANH BAO (%s)" % (name, tail[-1][:200] if tail else ""))
            return name + ":lech"
        if r.returncode != 0:
            log.write(r.stderr or "")
            say("step %s FAILED (rc=%d) %s" % (name, r.returncode, (tail or (r.stderr or "").strip().splitlines() or [""])[-1][:300]))
            if critical:
                say("critical step failed — aborting")
                log.close()
                luu_log(log_path, today)
                sys.exit(1)
            return name
        say("step %s ok (%s)" % (name, tail[-1][:100] if tail else ""))
        return None

    say("=== pipeline start ===")
    failed = []
    # ---- shared pulls ----
    for name, cmd, critical in [
            ("bond_master", ["scripts/pull_hnx.py", "master"], True),
            ("update_feeds", ["scripts/pull_hnx.py", "update"], True)]:
        f = run_step(name, cmd, critical)
        if f:
            failed.append(f)

    # ---- arranger evidence (toan thi truong, chip away backlog) ----
    f = run_step("arranger_evidence",
                 ["scripts/extract_arrangers.py", "--limit", "50"], False)
    if f:
        failed.append(f)

    # ---- enrich chi tiet bond moi (ISIN, dam bao, DKGD, dai dien NSHTP) ----
    f = run_step("bond_detail",
                 ["scripts/enrich_bond_detail.py", "--limit", "300"], False)
    if f:
        failed.append(f)

    # ---- fact table timeline toan thi truong (pivot theo quy) ----
    f = run_step("timeline", ["scripts/build_timeline.py"], False)
    if f:
        failed.append(f)

    # ---- gia giao dich + duong cong loi suat (them 10/2026) ----
    # prices/tpcp: incremental 20-30 ngay (lich su server day du nen chay tuan van kin)
    for name, cmd in [("bond_prices", ["scripts/pull_prices.py", "update"]),
                      ("tpcp_curve", ["scripts/pull_tpcp_curve.py", "update"]),
                      ("vsdc_rights", ["scripts/pull_vsdc_rights.py", "update"]),
                      ("vsdc_coupon", ["scripts/pull_vsdc_coupon.py"]),
                      ("bond_yields", ["scripts/bond_yields.py"]),
                      ("yield_curve", ["scripts/yield_curve.py"]),
                      ("yield_curve_ts", ["scripts/yield_curve_ts.py"])]:
        f = run_step(name, cmd, False)
        if f:
            failed.append(f)

    # ---- per-firm ----
    summary_rows = []
    for key in firms_cfg.firms_enabled():
        f = run_step("analyze:%s" % key, ["scripts/analyze_firm.py", key], True)
        if f:
            failed.append(f)
        # snapshot + so lieu tong
        out = firms_cfg.firm_out_dir(key)
        hist = os.path.join(out, "history")
        os.makedirs(hist, exist_ok=True)
        freq_path = os.path.join(out, "issuer_frequency.csv")
        if os.path.exists(freq_path):
            shutil.copy(freq_path, os.path.join(hist, "issuer_frequency_%s.csv" % today))
        internal = set(firms_cfg.firm_get(key).get("internal_groups", []))
        bonds = list(csv.DictReader(open(os.path.join(out, "bonds_raw.csv"), encoding="utf-8-sig")))
        ext = [b for b in bonds if b.get("parent_group") not in internal]
        tot = sum(float(b.get("gia_tri_phat_hanh_ty") or 0) for b in ext)
        summary_rows.append([today, key, len(ext), round(tot, 1),
                             ";".join(x for x in failed if x.endswith(key) or ":" not in x)])
        say("%s: %d bond khach hang ngoai, %.0f ty" % (key, len(ext), tot))

    summary = "logs/summary.csv"
    new_file = not os.path.exists(summary)
    with open(summary, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["date", "firm", "bonds_flagged_ext", "value_ty_ext", "failed_steps"])
        w.writerows(summary_rows)

    # ---- soat so lieu (trung, lech nguon, do tuoi, khop niem yet) ----
    f = run_step("check_data", ["scripts/check_data.py"], False, thu_lai=False)
    if f:
        failed.append(f)
    say("=== pipeline done === %s" % ("LOI: " + ", ".join(failed) if failed else "OK"))
    log.close()
    luu_log(log_path, today)
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
