# -*- coding: utf-8 -*-
"""按 JSON 规格批量生成 Chemkin 闭式均相反应器算例（case.inp + run_case.bat）。

spec.json 示例：
{
  "root": "D:/runs",
  "asc": "D:/mech/ME582_gas.asc",
  "dtd": "D:/runs/REF/chemkindata.dtd",
  "chemkin_bin": "D:/Program Files/ANSYS Inc/v261/reaction/chemkin.win64/bin/run_chemkin_env_setup.bat",
  "time": 2.0e-5,
  "time_note": "TIME 单位 0.01 s，2.0E-5 即积分到 2e-7 s",
  "atol": 1.0e-14, "rtol": 1.0e-7,
  "ididmax": 100000, "asTEPS": 20, "threads": 3,
  "fuel": {"MD": 0.0238, "N2": 0.7711, "O2": 0.2051},
  "cases": [{"name": "P30_T1500", "p": 30, "t": 1500}]
}
"""
import argparse, json, os, shutil


def build_lines(spec, case):
    lines = ["ENRG", "TRAN", "PRES %s" % case["p"], "QLOS 0.0", "TEMP %s" % case["t"]]
    for sp, x in spec["fuel"].items():
        lines.append("REAC %s %s" % (sp, x))
    lines.append("IDIDMAX %d" % spec.get("ididmax", 100000))
    lines.append("ADAP")
    lines.append("ASTEPS %d" % spec.get("asTEPS", 20))
    lines.append("ATOL %s" % spec.get("atol", 1.0e-14))
    lines.append("RTOL %s" % spec.get("rtol", 1.0e-7))
    lines.append("TIME %s" % spec.get("time", 2.0e-5))
    lines.append("GFAC 1.0")
    lines.append("IEEE_CHECK_USUAL 0")
    lines.append("END")
    return lines


BAT = """@echo off
CALL "{bin}"
set PATH=C:\\Windows\\System32;%PATH%
set MKL_NUM_THREADS={n}
set OMP_NUM_THREADS={n}
set XERCES_DISABLE_DTD=1
cd /d "{dir}"
CKReactorGenericClosed -i "case.inp" -o "case.out" -x "case_XML.zip" -m "case.out.mon" -c "{asc}"
echo EXITCODE=%ERRORLEVEL% > done.txt
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8"))
    root = spec["root"]
    n = spec.get("threads", 3)
    for case in spec["cases"]:
        d = os.path.join(root, case["name"])
        os.makedirs(d, exist_ok=True)
        txt = "\r\n".join(build_lines(spec, case)) + "\r\n"
        open(os.path.join(d, "case.inp"), "wb").write(txt.encode("ascii"))
        bat = BAT.format(bin=spec["chemkin_bin"], n=n, dir=d, asc=spec["asc"])
        open(os.path.join(d, "run_case.bat"), "w", encoding="ascii", newline="\r\n").write(bat)
        if spec.get("dtd") and os.path.exists(spec["dtd"]):
            shutil.copy(spec["dtd"], os.path.join(d, "chemkindata.dtd"))
        else:
            print("WARN 缺 chemkindata.dtd，运行会报 Cannot locate chemkindata.dtd:", case["name"])
        print("ok", d)


if __name__ == "__main__":
    main()
