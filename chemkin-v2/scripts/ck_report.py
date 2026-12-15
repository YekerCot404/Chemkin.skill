# -*- coding: utf-8 -*-
"""汇总 CSV + 曲线 CSV → Excel（原生图表）+ PNG。

用法:
  python ck_report.py --summary result/summary.csv --out deliver
  python ck_report.py --summary result/summary.csv --out deliver --curve-dir result --species C6H6 C10H8

产物:
  <out>/Chemkin结果汇总.xlsx   汇总页 + 每工况曲线页(LineChart) + 说明与口径页
  <out>/图_*.png               按初温/压力排序的物种对比图
"""
import argparse, csv, os, re

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import rcParams
    rcParams["font.family"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    rcParams["axes.unicode_minus"] = False
    HAS_MPL = True
except ImportError:
    HAS_MPL = False

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEAD = Font(bold=True)
FILL = PatternFill("solid", fgColor="DCE6F1")
NUMFMT = "0.000E+00"


def read_csv(p):
    with open(p, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def to_num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--curve-dir", help="曲线目录，默认 summary 同级")
    ap.add_argument("--species", nargs="*", help="要画对比图的物种（默认自动挑前 3 个）")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    rows = read_csv(a.summary)
    if not rows:
        raise SystemExit("summary 为空")
    cols = list(rows[0].keys())

    wb = Workbook()
    ws = wb.active
    ws.title = "汇总"
    ws.append(cols)
    for c in ws[1]:
        c.font, c.fill = HEAD, FILL
    for r in rows:
        ws.append([to_num(r[c]) for c in cols])
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if isinstance(c.value, float):
                c.number_format = NUMFMT if (abs(c.value) < 1e-3 and c.value != 0) else "0.000"
    for i, c in enumerate(cols, start=1):
        ws.column_dimensions[get_column_letter(i)].width = max(12, min(26, len(c) + 4))
    ws.freeze_panes = "B2"

    cdir = a.curve_dir or os.path.dirname(a.summary)
    curves = sorted(f for f in os.listdir(cdir) if f.endswith("_curve.csv")) if os.path.isdir(cdir) else []
    for fn in curves:
        data = read_csv(os.path.join(cdir, fn))
        if not data:
            continue
        sheet = wb.create_sheet(fn.replace("_curve.csv", "")[:28])
        ks = list(data[0].keys())
        sheet.append(ks)
        for c in sheet[1]:
            c.font = HEAD
        for r in data:
            sheet.append([to_num(r[k]) for k in ks])
        sheet.column_dimensions["A"].width = 14
        ch = LineChart()
        ch.title = fn.replace("_curve.csv", "")
        ch.x_axis.title = "t / s"
        ch.y_axis.title = "摩尔分数 / 温度"
        ncol = min(len(ks), 5)
        ch.add_data(Reference(sheet, min_col=2, max_col=ncol, min_row=1, max_row=sheet.max_row),
                    titles_from_data=True)
        ch.set_categories(Reference(sheet, min_col=1, min_row=2, max_row=sheet.max_row))
        ch.height, ch.width = 8, 16
        sheet.add_chart(ch, "H2")

    ws2 = wb.create_sheet("说明与口径")
    ws2.append(["项目", "说明"])
    for c in ws2[1]:
        c.font, c.fill = HEAD, FILL
    for k, v in [
        ("数据来源", "ANSYS Chemkin 2026 R1 实测 .out，脚本解析；无平滑、无补点、不外推"),
        ("取值时刻", "若为瞬态算例，汇总列按相邻输出点线性插值；超出实际末时刻留空"),
        ("时间标度", "TIME 关键字单位是秒（实测 TIME 2.0E-5 → 2.0e-5 s）"),
        ("步长", "高物种数机理刚性强，步长常停在 1e-11~1e-9 s；末时刻未到目标时按实际标注"),
        ("口径红线", "缸内摩尔分数不能直接对照排气筒 mg/m3 限值，需经稀释/冷却/采样折算"),
    ]:
        ws2.append([k, v])
    ws2.column_dimensions["A"].width = 14
    ws2.column_dimensions["B"].width = 96
    for row in ws2.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")

    xlsx = os.path.join(a.out, "Chemkin结果汇总.xlsx")
    wb.save(xlsx)
    print("xlsx", xlsx, os.path.getsize(xlsx), "bytes")

    if not HAS_MPL:
        print("WARN 无 matplotlib，跳过 PNG（用装了 matplotlib 的解释器，或 pip install matplotlib）")
        return

    xcol = next((c for c in cols if c.lower() in ("t0_k", "t0", "temp", "温度")), None)
    if not xcol:
        return
    sp_cols = [c for c in cols if c.endswith("@t") or c.endswith("_x") or c.endswith("_eq")]
    if not sp_cols:
        return
    picked = a.species or [c.rsplit("_", 1)[0] for c in sp_cols[:3]]
    keys = [k for k in sp_cols if k.rsplit("_", 1)[0] in picked]
    if not keys:
        return
    pts = sorted(((float(r[xcol]), r) for r in rows if r.get(xcol) not in ("", None)), key=lambda p: p[0])
    fig, ax = plt.subplots(figsize=(7.6, 4.5), dpi=160)
    for k in keys:
        xs = [p[0] for p in pts]
        ys = []
        for _, r in pts:
            v = to_num(r.get(k))
            ys.append(max(v if isinstance(v, float) and v > 0 else 1e-30, 1e-30))
        ax.plot(xs, ys, "o-", lw=1.6, ms=6, label=k.rsplit("_", 1)[0])
    ax.set_yscale("log")
    ax.set_xlabel(xcol)
    ax.set_ylabel("摩尔分数（目标时刻）")
    ax.set_title("各工况物种对比（Chemkin 实测）", fontsize=11)
    ax.legend(fontsize=9)
    ax.grid(alpha=.3, which="both")
    fig.tight_layout()
    png = os.path.join(a.out, "图_工况物种对比.png")
    fig.savefig(png)
    print("png", png)


if __name__ == "__main__":
    main()
