# -*- coding: utf-8 -*-
"""解析 Chemkin .out：自动识别反应器类型，导出曲线 CSV + 汇总 CSV。

支持（均为 2026 R1 实测格式）:
  * 闭式均相 / 瞬态类 : "DDASPK Transient Solution at Time = ..." 分块 → 时间序列
  * 化学平衡          : "Mol Fractions" 两列表（初始 / 平衡）
  * PSR / PFR 等稳态   : 最后一个表头含 "mole_frac" 的物种表 → 出口摩尔分数
  * 其它              : 退化为“抓最后一张数值表”，并明确标注不确定

用法:
  python ck_parse.py --out runs/c1/case.out                 # 单算例
  python ck_parse.py --runs runs --t 1e-7 --stride 20       # 批量出 summary.csv
  python ck_parse.py --out case.out --id-rise 400           # 顺带算点火延迟
"""
import argparse, csv, glob, os, re

BLOCK = "DDASPK Transient Solution at Time ="
NUM = r"([-+]?[0-9]*\.?[0-9]+(?:[EeDd][+-]?[0-9]+)?)"


def load(path):
    with open(path, "rb") as f:
        return f.read().decode("latin-1")


def classify(txt):
    if "EQUIL Application" in txt:
        return "equilibrium"
    if "SHOCK TUBE MODEL" in txt or "SHOCK Application" in txt:
        return "shock"
    if BLOCK in txt:
        return "closed"
    if "PREMIX" in txt:
        return "flame"
    if "AURORA Application" in txt:
        return "steady"
    return "unknown"


SHOCK_HEAD = re.compile(r"^\s*T\(sec\)\s+TEMP\(K\)", re.M)


def parse_shock(txt):
    """激波管：返回 (rows, scal)。

    输出结构（实测）：每次输出分页，以
        T(sec) TEMP(K) PRES(atm) RHO(g/cc) MEAN WT AREA(cm^2) VEL(cm/s) LAB TIME(sec)
        MOLE FRACTIONS:
        <物种名，每行 8 个>
    开头；随后每个时间点一行顶格 8 个数字（行首无空格），紧跟若干缩进的摩尔分数行。
    rows = [(t, T, P_atm, rho, vel, {sp: x}), ...]
    """
    lines = txt.splitlines()
    species = []
    for i, l in enumerate(lines):
        if "MOLE FRACTIONS:" in l:
            for l2 in lines[i + 1:]:
                if not l2.strip():
                    break
                species.extend(l2.split())
            break
    nsp = len(species)

    def isnum(s):
        try:
            float(s.replace("D", "E"))
            return True
        except ValueError:
            return False

    rows = []
    i = 0
    nfr = max(1, -(-nsp // 8)) if nsp else 0
    while i < len(lines):
        p = lines[i].split()
        # 数据行判据：8 个数字，且第 2 列是温度（>50 K）；摩尔分数行列首两个值都 <1，
        # 不会被误判。行首缩进不可靠（数据行有 2 个空格）。
        if len(p) == 8 and all(isnum(x) for x in p):
            v = [float(x.replace("D", "E")) for x in p]
            if v[1] > 50.0:
                fr = []
                j = i + 1
                taken = 0
                while j < len(lines) and taken < nfr:
                    q = lines[j].split()
                    if not q:
                        break
                    if not all(isnum(x) for x in q):
                        break
                    fr.extend(float(x.replace("D", "E")) for x in q)
                    taken += 1
                    j += 1
                vals = dict(zip(species, fr)) if nsp and len(fr) == nsp else {}
                rows.append((v[0], v[1], v[2], v[3], v[6], vals))
                i = j
                continue
        i += 1

    scal = {}
    def grab(label, keys):
        m = re.search(r"(?m)^\s*" + label + r"\s+" + NUM + r"(?:\s+" + NUM + r")?(?:\s+" + NUM + r")?", txt)
        if m:
            vals = [float(g) for g in m.groups() if g is not None]
            for k, v in zip(keys, vals):
                scal[k] = v
    grab(r"PRESSURE\s+\(atm\)", ["p1_atm", "p2_atm", "p3_atm"])
    grab(r"TEMPERATURE\s+\(K\)", ["T1_K", "T2_K", "T3_K"])
    grab(r"DENSITY\s+\(g/cc\)", ["rho1", "rho2", "rho3"])
    grab(r"VELOCITY\s+\(cm/s\)", ["u1_cm_s", "u2_cm_s", "u3_cm_s"])
    m = re.search(r"REFLECTED SHOCK VELOCITY \(cm/s\):\s*" + NUM, txt)
    if m:
        scal["u_reflected_cm_s"] = float(m.group(1))
    m = re.search(r"Given shock (?:wave )?(speed|Ma)\s*(?:\(cm/s\))?\s*=\s*" + NUM, txt)
    if m:
        scal["shock_speed_cm_s" if m.group(1) == "speed" else "shock_Mach"] = float(m.group(2))
    return rows, scal


def parse_closed(txt):
    """返回 [(t, T, {sp: x}), ...]，只在分块内取首个同名值。"""
    rows = []
    for b in txt.split(BLOCK)[1:]:
        m = re.match(r"\s*" + NUM + r"\s*seconds", b)
        if not m:
            continue
        t = float(m.group(1))
        mT = re.search(r"TEMPERATURE\s+" + NUM + r"\s*K", b)
        T = float(mT.group(1)) if mT else float("nan")
        vals = {}
        for k, v in re.findall(r"([A-Za-z0-9()*+\-,.]+)\s*=\s*" + NUM, b):
            vals.setdefault(k, float(v))
        rows.append((t, T, vals))
    return rows


def parse_equilibrium(txt):
    """返回 [(sp, x_initial, x_equil), ...]"""
    out = []
    lines = txt.splitlines()
    for i, l in enumerate(lines):
        if "Mol Fractions" in l:
            for l2 in lines[i + 1:]:
                p = l2.split()
                if len(p) < 3:
                    if out:
                        break
                    continue
                try:
                    out.append((p[0], float(p[1]), float(p[2])))
                except ValueError:
                    if out:
                        break
            break
    return out


def parse_steady(txt):
    """最后一个表头含 mole_frac 的物种表 → {sp: mole_frac}，并抓关键标量。"""
    lines = txt.splitlines()
    heads = [i for i, l in enumerate(lines) if "mole_frac" in l.lower()]
    table = []
    if heads:
        i = heads[-1]
        for l2 in lines[i + 1:]:
            p = l2.split()
            if len(p) < 2:
                if table:
                    break
                continue
            try:
                x = float(p[1])
            except ValueError:
                if table:
                    break
                continue
            table.append((p[0], x))
    scal = {}
    pats = {
        "T_peak_K": r"Peak gas temperature\s*=\s*" + NUM,
        "P_peak_bar": r"Peak gas pressure\s*=\s*" + NUM,
        "T_out_K": r"Outlet and reactor temperature\s*=\s*" + NUM,
        "P_out_bar": r"Outlet and reactor pressure\s*=\s*" + NUM,
        "T_inlet_K_out": r"Inlet temperature\s*=\s*" + NUM,
        "massflow_g_s": r"inlet mass flow rate\)?\s*=\s*" + NUM,
    }
    for k, p in pats.items():
        m = re.search(p, txt)
        if m:
            scal[k] = float(m.group(1))
    # 反应器温度：取 "TEMPERATURE  2680.05  K" 这一类行的最后一个
    mt = re.findall(r"(?m)^\s*TEMPERATURE\s+(?!\()" + NUM + r"\s*K", txt)
    if mt:
        scal["T_reactor_K"] = float(mt[-1])
    return table, scal


def ignition_delay(rows, dT=400.0):
    """以 温升达到 dT 的时刻 作点火延迟（也给出 dT/dt 峰值时刻作对照）。"""
    if len(rows) < 3:
        return None, None
    T0 = rows[0][1]
    t_rise = None
    for t, T, _ in rows:
        if T - T0 >= dT:
            t_rise = t
            break
    best, t_max = -1.0, None
    for (t0, T0_, _), (t1, T1, _) in zip(rows, rows[1:]):
        if t1 > t0:
            r = (T1 - T0_) / (t1 - t0)
            if r > best:
                best, t_max = r, t1
    return t_rise, t_max


def write_curve(path, rows, species):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "T_K"] + species)
        for t, T, vals in rows:
            w.writerow([t, T] + [vals.get(s, "") for s in species])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", help="单个 case.out")
    ap.add_argument("--runs", help="算例根目录（子目录名=工况名）")
    ap.add_argument("--t", type=float, default=1e-7, help="汇总取值时刻 /s（线性插值）")
    ap.add_argument("--stride", type=int, default=1)
    ap.add_argument("--species", nargs="*", help="只导出这些物种（默认取 .out 里出现的全部）")
    ap.add_argument("--id-rise", type=float, default=400.0, help="点火判据温升 K")
    ap.add_argument("--csv-dir", help="曲线 CSV 输出目录，默认 summary 同级")
    a = ap.parse_args()

    targets = []
    if a.out:
        targets.append((os.path.splitext(os.path.basename(a.out))[0], a.out))
    if a.runs:
        for d in sorted(os.listdir(a.runs)):
            p = os.path.join(a.runs, d, "case.out")
            if os.path.isfile(p) and os.path.getsize(p) > 1000:
                targets.append((d, p))
    if not targets:
        raise SystemExit("给 --out 或 --runs")

    outdir = a.csv_dir or (a.runs if a.runs else os.path.dirname(os.path.abspath(a.out)))
    os.makedirs(outdir, exist_ok=True)
    summary = []

    for name, path in targets:
        txt = load(path)
        kind = classify(txt)
        rec = {"case": name, "kind": kind, "out_MB": round(os.path.getsize(path) / 1048576.0, 2)}
        # 从 case.inp 补初值，便于按初温/压力排序比较
        inp = os.path.join(os.path.dirname(path), "case.inp")
        if os.path.isfile(inp):
            itxt = open(inp, "rb").read().decode("ascii", "ignore")
            for key, col in (("TEMP", "T0_K"), ("TINLET", "T_inlet_K"), ("PRES", "p_atm")):
                m = re.search(r"(?mi)^\s*" + key + r"\s+" + NUM, itxt)
                if m:
                    rec[col] = float(m.group(1))
        if kind == "closed":
            rows = parse_closed(txt)
            if not rows:
                print("skip %s: 没解析到时间点（可能提前崩溃，看 .out 尾部）" % name)
                continue
            sp = a.species or [k for k in rows[-1][2] if k not in ("TEMPERATURE",)]
            write_curve(os.path.join(outdir, name + "_curve.csv"), rows[::max(1, a.stride)], sp)
            t_id, t_max = ignition_delay(rows, a.id_rise)
            rec.update({"points": len(rows), "t_end_s": rows[-1][0], "T_end_K": round(rows[-1][1], 1),
                        "ignition_delay_s(ΔT=%g)" % a.id_rise: t_id,
                        "t_maxdTdt_s": t_max})
            print("%-14s closed  points=%-5d t_end=%.3e T_end=%.0f  τ_ign=%s" %
                  (name, len(rows), rows[-1][0], rows[-1][1],
                   ("%.3e" % t_id) if t_id else "未点火"))
        elif kind == "equilibrium":
            tab = parse_equilibrium(txt)
            for sp, xi, xe in tab:
                rec[sp + "_eq"] = xe
            top = sorted(tab, key=lambda r: -r[2])[:3]
            print("%-14s equil   主产物: %s" % (name, ", ".join("%s=%.3e" % (s, x) for s, _, x in top)))
        elif kind == "shock":
            rows, scal = parse_shock(txt)
            rec.update(scal)
            if rows:
                sp = a.species or list(rows[-1][5].keys())
                with open(os.path.join(outdir, name + "_curve.csv"), "w",
                          newline="", encoding="utf-8-sig") as f:
                    w = csv.writer(f)
                    w.writerow(["t_s", "T_K", "P_atm", "rho_g_cc", "vel_cm_s"] + sp)
                    for r in rows[::max(1, a.stride)]:
                        w.writerow([r[0], r[1], r[2], r[3], r[4]] + [r[5].get(s, "") for s in sp])
                # 点火延迟以"波后状态"为基准（不是激波前）
                t_id, t_max = ignition_delay([(r[0], r[1], {}) for r in rows], a.id_rise)
                rec.update({"points": len(rows), "t_end_s": rows[-1][0],
                            "T_end_K": round(rows[-1][1], 1),
                            "ignition_delay_s(ΔT=%g)" % a.id_rise: t_id,
                            "t_maxdTdt_s": t_max})
                print("%-14s shock   p1=%.3g atm 波后 T=%.0f K → T_end=%.0f K  points=%d  τ_ign=%s" %
                      (name, scal.get("p1_atm", float("nan")), rows[0][1],
                       rows[-1][1], len(rows), ("%.3e" % t_id) if t_id else "未点火"))
            else:
                print("%-14s shock   没解析到时间表（看 .out 尾部）" % name)
        elif kind in ("steady", "flame"):
            tab, scal = parse_steady(txt)
            rec.update(scal)
            for sp, x in tab:
                rec[sp + "_x"] = x
            top = sorted(tab, key=lambda r: -r[1])[:3]
            Tout = scal.get("T_out_K") or scal.get("T_reactor_K") or scal.get("T_peak_K", "?")
            print("%-14s %-7s T_out=%s 主组分: %s" %
                  (name, kind, Tout, ", ".join("%s=%.3e" % (s, x) for s, x in top)))
        else:
            print("%-14s 未知格式，先看 .out 尾部再手写解析" % name)
        summary.append(rec)

    if summary:
        keys = []
        for r in summary:
            for k in r:
                if k not in keys:
                    keys.append(k)
        dst = os.path.join(outdir, "summary.csv")
        with open(dst, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            for r in summary:
                w.writerow(r)
        print("saved", dst, len(summary), "cases")


if __name__ == "__main__":
    main()
