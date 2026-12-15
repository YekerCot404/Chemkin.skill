# -*- coding: utf-8 -*-
"""关键字探测器：把反应器的“方言”问出来，而不是靠猜。

两个模式:
  --hints   跑一次现有输入，只抓“缺什么/哪里错”的原话（凑输入的清单）
  --probe   逐个候选关键字单独跑一次，判定 LEGAL / ILLEGAL（一个词一次，结果可靠）

原理：Chemkin 反应器解析器对不认识的词会打印 "ERROR...ILLEGAL KEYWORD"，
      对缺的必需项会打印 "xxx MUST BE SPECIFIED" / "NOT PROVIDED"，都是可机读的。

用法:
  python ck_keywords.py --hints --exe CKReactorIncidentShock --base shock.inp --asc m_gas.asc
  python ck_keywords.py --probe --exe CKReactorIncidentShock --base shock.inp --asc m_gas.asc
  python ck_keywords.py --probe --cands my_words.txt --exe CKReactorFreelyPropagatingFlame ...
"""
import argparse, os, re, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ck_env

# 常用候选词库（覆盖 AURORA / PREMIX / SHOCK / 通用求解器四套方言的高频词）
VOCAB = """PRES PRESSURE TEMP TEMPERATURE TEMPS TINLET TINF TEMPIN MASSFLOW MASS_FLOW MASSIN
VOL VOLUME REAC TAU TIME ENDTIME TFINAL GRID GRIDPT XEND CEND DTGRID CURV ENRG ADAP ASTEPS
ATOL RTOL IDIDMAX GFAC KLIM TIFP PRNT MAXIT CONVERGE TRES RADIATION ADIABATIC ISOTHERMAL
INLET AREA DIAM DIA LENGTH VEL VELOCITY MOLE MASS MOLEFRACTION MASSFRACTION SURFT QLOS QLOSS
MACH USHOCK US T1 P1 RHO1 T2 P2 RHO2 XD XN FLRT FLSPEED FLSPD SSP TOL STEPS NSTEP DTGAS
AIR FUEL OXID DILUTION EQUIV PHI NC NCV CCV TDIF TEQ PTOT VELOCITY_PROFILE FIXED_T
FIXED_P TRAN REPLACE PROFILE""".split()

BAT = """@echo off
CALL "{setup}" >nul 2>&1
set MKL_NUM_THREADS=4
set OMP_NUM_THREADS=4
set XERCES_DISABLE_DTD=1
cd /d "%~dp0"
{exe} -i case.inp -o case.out -c "{asc}"{tran}
echo EXITCODE=%ERRORLEVEL% > done.txt
"""


def home_dir(explicit=None):
    home = ck_env.find_home(explicit)
    if not home:
        raise SystemExit("找不到 Chemkin 安装根：先跑 `python ck_env.py --find`，再用 --home 指定")
    return home


def run_case(work, home, exe, lines, asc, tran=None):
    for f in ("case.out", "done.txt"):
        p = os.path.join(work, f)
        if os.path.exists(p):
            os.remove(p)
    with open(os.path.join(work, "case.inp"), "w", encoding="ascii", newline="") as f:
        f.write("\r\n".join(lines) + "\r\n")
    with open(os.path.join(work, "run.bat"), "w", encoding="ascii", newline="\r\n") as f:
        f.write(BAT.format(setup=os.path.join(home, "bin", "run_chemkin_env_setup.bat"), exe=exe,
                           asc=asc, tran=(' -t "%s"' % tran) if tran else ""))
    subprocess.run([os.path.join(work, "run.bat")], cwd=work,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = os.path.join(work, "case.out")
    return open(out, "rb").read().decode("latin-1", "ignore") if os.path.isfile(out) else ""


def load_base(path):
    with open(path, "rb") as f:
        txt = f.read().decode("latin-1")
    out = []
    for l in txt.split("\n"):
        s = l.split("!")[0].rstrip("\r").rstrip()
        if not s:
            continue
        if any(ord(ch) > 127 for ch in s):
            s = "".join(ch if ord(ch) < 128 else " " for ch in s)
        out.append(s)
    return out


def hints(txt):
    keys = ("MUST BE", "NOT PROVIDED", "NOT SPECIFIED", "ILLEGAL KEYWORD", "ERROR")
    seen = []
    for l in txt.splitlines():
        s = l.strip()
        if any(k in s.upper() for k in keys) and s not in seen:
            seen.append(s)
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--base", required=True, help="现有关键字文件（模板或半成品）")
    ap.add_argument("--asc", required=True)
    ap.add_argument("--tran", help="transport 类反应器的 _gtran.asc")
    ap.add_argument("--cands", help="自定义候选词文件（一行一个）；缺省用内置词库")
    ap.add_argument("--value", default="1.0")
    ap.add_argument("--work", default=os.path.join(os.path.expanduser("~"), "chemkin_kwprobe"))
    ap.add_argument("--hints", action="store_true")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--home")
    a = ap.parse_args()
    if not (a.hints or a.probe):
        a.hints = a.probe = True

    home, work = home_dir(a.home), os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)
    asc = os.path.abspath(a.asc)
    shutil.copy(asc, os.path.join(work, "mech_gas.asc"))
    tran = None
    if a.tran:
        shutil.copy(a.tran, os.path.join(work, "mech_gtran.asc"))
        tran = "mech_gtran.asc"
    dtd = os.path.join(home, "data", "chemkindata.dtd")
    if os.path.isfile(dtd):
        shutil.copy(dtd, work)

    base = load_base(a.base)
    if a.hints:
        t = run_case(work, home, a.exe, base, "mech_gas.asc", tran)
        print("=== 缺项清单（照这个顺序补关键字）===")
        for h in hints(t) or ["(没有报错，输入可能已经可用)"]:
            print("  ", h)

    if not a.probe:
        return
    if a.cands:
        cands = [l.strip() for l in open(a.cands, encoding="latin-1") if l.strip() and not l.startswith("!")]
    else:
        cands = VOCAB
    t0 = run_case(work, home, a.exe, base, "mech_gas.asc", tran)
    base_bad = t0.count("ILLEGAL KEYWORD")
    print("\n=== 逐词探测（baseline ILLEGAL=%d）===" % base_bad)
    ok, bad = [], []
    for c in cands:
        if base and base[-1].upper() == "END":
            lines = base[:-1] + ["%s %s" % (c, a.value), "END"]
        else:
            lines = base + ["%s %s" % (c, a.value)]
        t = run_case(work, home, a.exe, lines, "mech_gas.asc", tran)
        (bad if t.count("ILLEGAL KEYWORD") > base_bad else ok).append(c)
        print("  %-16s %s" % (c, "ILLEGAL" if c in bad else "legal"), flush=True)
    print("\nLEGAL  :", " ".join(ok))
    print("ILLEGAL:", " ".join(bad))
    print("\n下一步：把 LEGAL 里的词逐个填真实值，直到 --hints 不再报缺项。")


if __name__ == "__main__":
    main()
