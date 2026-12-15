# -*- coding: utf-8 -*-
"""机理预处理（CKI → .asc 链接文件），已封装 2026 R1 的坑。

关键实测事实：
  * 输入清单 prep.inp 必须「每行一条 KEY=VALUE、不能有空行、行尾只允许一个 CRLF」。
    写成 \r\r\n（CRLF 被翻译两次）→ 表现为空行，报
    "Failure on C Open Gas-phase Kinetics input <path>"，exit 11；
    真有唯一空行 → 报 "Failure on Fortran Open Gas-phase Kinetics output NULL"，exit 15。
    这两种报错都**不是**路径问题：绝对路径本身完全可用（已回测）。
  * exit=0 不等于成功，必须读 <name>_gas.out 里的 "NO ERRORS FOUND ON INPUT"。
  * 火焰/输运类反应器还需要 _gtran.asc，要 --transport-fit 且提供 trans 库。

用法:
  python ck_prep.py --chem chem.inp --therm therm.dat --name h2 --work prep_h2
  python ck_prep.py --chem chem.inp --therm therm.dat --trans trans.dat --transport-fit --name mech --work prep1
"""
import argparse, os, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ck_env


def home_dir(explicit=None):
    home = ck_env.find_home(explicit)
    if not home:
        raise SystemExit("找不到 Chemkin 安装根：先跑 `python ck_env.py --find`，再用 --home 指定")
    return home


def ascii_clean(src, dst):
    """Fortran/C 混编读库对非 ASCII 很敏感：非 ASCII 一律换空格并留 .bak。"""
    raw = open(src, "rb").read()
    if all(b < 128 for b in raw):
        shutil.copy(src, dst)
        return 0
    n = sum(1 for b in raw if b > 127)
    if not os.path.exists(dst + ".bak_orig"):
        shutil.copy(src, dst + ".bak_orig")
    with open(dst, "wb") as f:
        f.write(bytes((b if b < 128 else 32) for b in raw))
    return n


PREP_KEYS = [
    "IN_CHEM_INPUT", "IN_SURF_INPUT", "IN_THERM_DB", "IN_TRANS_DB", "IN_LIQUID_DB",
    "FIT_TRANSPORT_PROPERTIES",
    "OUT_CHEM_OUTPUT", "OUT_CHEM_ASC", "OUT_CHEM_SPECIES",
    "OUT_SURF_OUTPUT", "OUT_SURF_ASC", "OUT_SURF_SPECIES",
    "OUT_TRAN_OUTPUT", "OUT_TRAN_ASC",
    "OUT_XML_PARAMETERS", "OUT_COMPOSITION", "OUT_REACTIONS",
]

BAT = """@echo off
CALL "{setup}" >nul 2>&1
SET "PATH=%PATH%;C:\\Windows\\System32;C:\\Windows;C:\\Windows\\System32\\Wbem"
set MKL_NUM_THREADS=1
set OMP_NUM_THREADS=1
set XERCES_DISABLE_DTD=1
cd /d "%~dp0"
CKPreProcess.EXE -i prep.inp
echo EXITCODE=%ERRORLEVEL% > prep_done.txt
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chem", required=True, help="动力学机理 CKI/inp")
    ap.add_argument("--therm", required=True, help="热力学库")
    ap.add_argument("--trans", help="输运库（火焰/输运类必需）")
    ap.add_argument("--surf", help="表面机理（多相/催化）")
    ap.add_argument("--liquid", help="液相热力学（多相）")
    ap.add_argument("--transport-fit", action="store_true", help="拟合输运，产出 _gtran.asc")
    ap.add_argument("--name", default="mech", help="输出前缀，产出 <name>_gas.asc")
    ap.add_argument("--work", required=True, help="工作目录（会被当作 cwd）")
    ap.add_argument("--home")
    a = ap.parse_args()

    home = home_dir(a.home)
    work = os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)

    n = ascii_clean(a.chem, os.path.join(work, "chem.inp"))
    if n:
        print("WARN chem.inp 有 %d 个非 ASCII 字节，已换空格（原件 .bak_orig）" % n)
    ascii_clean(a.therm, os.path.join(work, "therm.dat"))
    if a.trans:
        ascii_clean(a.trans, os.path.join(work, "trans.dat"))
    if a.surf:
        ascii_clean(a.surf, os.path.join(work, "surf.inp"))
    if a.liquid:
        ascii_clean(a.liquid, os.path.join(work, "liquid.dat"))

    name = a.name
    vals = {
        "IN_CHEM_INPUT": "chem.inp",
        "IN_SURF_INPUT": "surf.inp" if a.surf else "",
        "IN_THERM_DB": "therm.dat",
        "IN_TRANS_DB": "trans.dat" if a.trans else "",
        "IN_LIQUID_DB": "liquid.dat" if a.liquid else "",
        "FIT_TRANSPORT_PROPERTIES": "1" if (a.trans and a.transport_fit) else "0",
        "OUT_CHEM_OUTPUT": name + "_gas.out",
        "OUT_CHEM_ASC": name + "_gas.asc",
        "OUT_CHEM_SPECIES": name + "_gas.asu",
        "OUT_SURF_OUTPUT": name + "_surf.out" if a.surf else "",
        "OUT_SURF_ASC": name + "_surf.asc" if a.surf else "",
        "OUT_SURF_SPECIES": name + "_surf.asu" if a.surf else "",
        "OUT_TRAN_OUTPUT": name + "_gtran.out",
        "OUT_TRAN_ASC": name + "_gtran.asc",
        "OUT_XML_PARAMETERS": name + ".xml",
        "OUT_COMPOSITION": name + ".cklmnt",
        "OUT_REACTIONS": name + ".cktab",
    }
    with open(os.path.join(work, "prep.inp"), "w", encoding="ascii", newline="") as f:
        for k in PREP_KEYS:
            f.write("%s=%s\r\n" % (k, vals[k]))
    with open(os.path.join(work, "prep.bat"), "w", encoding="ascii", newline="\r\n") as f:
        f.write(BAT.format(setup=os.path.join(home, "bin", "run_chemkin_env_setup.bat")))

    print("work :", work)
    print("run  : prep.bat（每行一 KEY=VALUE，禁止空行/双 CR；绝对路径可用）")
    subprocess.run([os.path.join(work, "prep.bat")], cwd=work,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    log = os.path.join(work, name + "_gas.out")
    ok, errs, tail = False, [], []
    if os.path.isfile(log):
        txt = open(log, "rb").read().decode("latin-1", "ignore")
        ok = "NO ERRORS FOUND ON INPUT" in txt
        errs = [l.strip() for l in txt.splitlines() if "ERROR" in l.upper()]
        tail = [l for l in txt.splitlines() if l.strip()][-5:]
    asc = os.path.join(work, name + "_gas.asc")
    size = os.path.getsize(asc) if os.path.isfile(asc) else 0

    print("gas.asc  :", size, "bytes")
    if a.transport_fit:
        g = os.path.join(work, name + "_gtran.asc")
        print("gtran.asc:", os.path.getsize(g) if os.path.isfile(g) else "未产出（检查 IN_TRANS_DB / FIT_TRANSPORT_PROPERTIES）")
    print("判据     :", "PASS  NO ERRORS FOUND" if ok and size > 1000 else "FAIL")
    if not ok:
        print("\n--- 报错行（先看前 15 行）---")
        for l in errs[:15]:
            print("  ", l)
        print("\n--- 日志尾部 ---")
        for l in tail:
            print("  ", l)
        print("\n常见原因：小数系数缺空格 / 单反应产物条目超 6（product array full）/"
              "热力学库缺物种 / 输运库非 ASCII。见 references/mechanism-prep.md")
        sys.exit(1)


if __name__ == "__main__":
    main()
