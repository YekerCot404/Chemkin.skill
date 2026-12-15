# -*- coding: utf-8 -*-
"""解析 Chemkin 闭式反应器 case.out，导出全量曲线与指定时刻汇总。

用法：
  python extract_profiles.py --runs D:/runs --out D:/result --t 1e-7
  python extract_profiles.py --runs D:/runs --out D:/result --t 1e-7 --stride 50

输出：
  <out>/<CASE>_curve.csv   全量（或按 --stride 抽样）曲线，列名见 DEFAULT_SPECIES
  <out>/summary.csv        每工况一行：点数、末时刻、末温、目标时刻各量
"""
import argparse, csv, os, re

DEFAULT_SPECIES = ["C6H6", "C10H8", "C16H10", "C12H8", "C14H10", "C2H2", "C3H3", "C5H5", "C6H5",
                   "O2", "CO", "CO2", "H2O", "CH4", "C2H4"]

BLOCK = "DDASPK Transient Solution at Time ="
NUM = r"([0-9]\.?[0-9]*E[+-][0-9]+)"


def parse(path, species):
    raw = open(path, "rb").read().decode("latin-1")
    rows = []
    for b in raw.split(BLOCK)[1:]:
        m = re.match(r"\s*([0-9.E+\-]+)\s*seconds", b)
        if not m:
            continue
        t = float(m.group(1))
        mT = re.search(r"TEMPERATURE\s+([0-9.E+\-]+)\s*K", b)
        T = float(mT.group(1)) if mT else float("nan")
        vals = {}
        for k, v in re.findall(r"([A-Za-z0-9()*.,+#\-]+)\s*=\s*" + NUM, b):
            vals.setdefault(k, float(v))
        rows.append([t, T] + [vals.get(s, float("nan")) for s in species])
    return rows


def interp(rows, t, i):
    for a, b in zip(rows, rows[1:]):
        if a[0] <= t <= b[0] and b[0] > a[0]:
            w = (t - a[0]) / (b[0] - a[0])
            return a[i] + w * (b[i] - a[i])
    return float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True, help="算例根目录，子目录名即工况名")
    ap.add_argument("--out", required=True)
    ap.add_argument("--t", type=float, default=1e-7, help="汇总取值时刻 /s")
    ap.add_argument("--stride", type=int, default=1, help="曲线抽样间隔，1=全量")
    ap.add_argument("--cases", nargs="*", help="只处理指定工况名")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    names = a.cases or sorted(d for d in os.listdir(a.runs)
                              if os.path.isdir(os.path.join(a.runs, d)))
    summ = []
    for name in names:
        src = os.path.join(a.runs, name, "case.out")
        if not os.path.exists(src) or os.path.getsize(src) < 1000:
            print("skip(无数据)", name)
            continue
        rows = parse(src, DEFAULT_SPECIES)
        if not rows:
            print("skip(未解析到时间点)", name)
            continue
        fn = os.path.join(a.out, name + "_curve.csv")
        with open(fn, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["t_s", "T_K"] + DEFAULT_SPECIES)
            for r in rows[::max(1, a.stride)]:
                w.writerow(r)
        rec = {"case": name, "points": len(rows), "t_end": rows[-1][0], "T_end": rows[-1][1],
               "T_at_t": interp(rows, a.t, 1)}
        # 从 case.inp 读初始条件，便于按初温/压力排序
        inp = os.path.join(a.runs, name, "case.inp")
        if os.path.exists(inp):
            txt = open(inp, "rb").read().decode("ascii", "ignore")
            mT = re.search(r"(?mi)^\s*TEMP\s+([0-9.E+\-]+)", txt)
            mP = re.search(r"(?mi)^\s*PRES\s+([0-9.E+\-]+)", txt)
            rec["T0_K"] = float(mT.group(1)) if mT else ""
            rec["p_atm"] = float(mP.group(1)) if mP else ""
        for i, s in enumerate(DEFAULT_SPECIES):
            rec[s + "@t"] = interp(rows, a.t, 2 + i)
        summ.append(rec)
        print(name, "points", len(rows), "t_end %.3e" % rows[-1][0],
              "T@t %.1f" % rec["T_at_t"])

    if summ:
        keys = ["case", "T0_K", "p_atm", "points", "t_end", "T_end", "T_at_t"] + [s + "@t" for s in DEFAULT_SPECIES]
        dst = os.path.join(a.out, "summary.csv")
        with open(dst, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            for r in summ:
                w.writerow(r)
        print("saved", dst, len(summ))


if __name__ == "__main__":
    main()
