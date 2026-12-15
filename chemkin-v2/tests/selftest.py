# -*- coding: utf-8 -*-
"""冒烟测试：在任何装了 Chemkin 的机器上验证「定位 → 预处理 → 运行 → 解析」全链路。

用 tests/h2 里的 9 物种 H2 机理（版权干净、文件小），不依赖用户自己的大机理。

用法:
  python tests/selftest.py                # 自动定位 Chemkin
  python tests/selftest.py --home "<...>"  # 指定安装根
  python tests/selftest.py --keep          # 保留 tests/_build 便于看现场

判定：预处理 exit=0 且 `.out` 含 "NO ERRORS FOUND"，运行 EXITCODE=0，
      且闭式反应器温度上升（1200 K 起爆，峰值应 > 1800 K）。
"""
import argparse, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)

import ck_env
import ck_parse


def run(cmd, cwd=None, timeout=900):
    p = subprocess.run([sys.executable] + cmd, cwd=cwd, capture_output=True,
                       text=True, encoding="latin-1", errors="replace", timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home")
    ap.add_argument("--keep", action="store_true", help="保留 _build 目录")
    a = ap.parse_args()

    print("[1/4] 定位 Chemkin 安装 ...")
    home = ck_env.find_home(a.home)
    if not home:
        print("  FAIL 没找到安装。先跑 `python scripts/ck_env.py --find`，或 --home 指定")
        return 1
    info = ck_env.describe(home)
    print("  OK  %s（%s）" % (home, info["version"]))
    if not info["dtd_ok"]:
        print("  WARN 缺 data\\chemkindata.dtd，运行期可能报 Cannot locate chemkindata.dtd")

    build = os.path.join(HERE, "_build")
    if os.path.isdir(build) and not a.keep:
        shutil.rmtree(build, ignore_errors=True)
    prep_dir = os.path.join(build, "prep")
    run_dir = os.path.join(build, "closed")
    os.makedirs(prep_dir, exist_ok=True)
    os.makedirs(run_dir, exist_ok=True)

    print("[2/4] 预处理 9 物种 H2 机理 ...")
    rc, log = run([os.path.join(SCRIPTS, "ck_prep.py"),
                   "--chem", os.path.join(HERE, "h2", "chem.inp"),
                   "--therm", os.path.join(HERE, "h2", "thermo.dat"),
                   "--name", "h2", "--work", prep_dir, "--home", home])
    gas_out = os.path.join(prep_dir, "h2_gas.out")
    gas_asc = os.path.join(prep_dir, "h2_gas.asc")
    ok_prep = os.path.isfile(gas_asc) and os.path.getsize(gas_asc) > 0
    if ok_prep and os.path.isfile(gas_out):
        ok_prep = "NO ERRORS FOUND" in ck_parse.load(gas_out)
    if not ok_prep:
        print("  FAIL 预处理失败（rc=%s）" % rc)
        print(log[-1500:])
        return 1
    print("  OK  %s（%d 字节）" % (os.path.basename(gas_asc), os.path.getsize(gas_asc)))

    print("[3/4] 跑闭式均相反应器（H2:O2:N2 = 0.3:0.15:0.55，1200 K，1 atm）...")
    rc, log = run([os.path.join(SCRIPTS, "ck_run.py"),
                   "--reactor", "closed",
                   "--template", os.path.join(ROOT, "assets", "templates", "closed_homogeneous.inp"),
                   "--asc", gas_asc, "--work", run_dir,
                   "--reac", "H2=0.3,O2=0.15,N2=0.55",
                   "--set", "TEMP=1200", "--set", "PRES=1.0", "--set", "TIME=1.0E-4",
                   "--set", "IDIDMAX=100000",
                   "--wait", "--timeout", "600", "--home", home])
    done = os.path.join(run_dir, "done.txt")
    out = os.path.join(run_dir, "case.out")
    exitcode = None
    if os.path.isfile(done):
        txt = ck_parse.load(done)
        if "EXITCODE=" in txt:
            exitcode = txt.split("EXITCODE=")[1].strip().split()[0]
    if exitcode != "0" or not os.path.isfile(out):
        print("  FAIL 运行失败（EXITCODE=%s）" % exitcode)
        print(log[-2500:])
        return 1

    print("[4/4] 解析 .out ...")
    txt = ck_parse.load(out)
    kind = ck_parse.classify(txt)
    rows = ck_parse.parse_closed(txt) if kind == "closed" else []
    if not rows:
        print("  FAIL 解析不到时间序列（识别为 %s）" % kind)
        return 1
    t_end, T_end, _ = rows[-1]
    T_max = max(T for _, T, _ in rows if T == T)
    print("  识别类型 : %s，%d 个时间点，末点 t=%.3e s，T=%.1f K，峰值 %.1f K"
          % (kind, len(rows), t_end, T_end, T_max))

    if T_max < 1800:
        print("  FAIL 温度没有明显上升（峰值 %.0f K），检查机理/初值" % T_max)
        return 1

    print("\nPASS  链路可用：定位 → 预处理 → 运行 → 解析 全部通过")
    if not a.keep:
        print("（中间文件在 %s，加 --keep 可保留）" % build)
    return 0


if __name__ == "__main__":
    sys.exit(main())
