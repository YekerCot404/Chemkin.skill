# -*- coding: utf-8 -*-
"""汇总 CSV + 曲线 CSV → Excel（原生 LineChart）+ PNG。

用法：python build_report.py --summary D:/result/summary.csv --out D:/deliver

依赖：openpyxl、matplotlib（本机可 python -m pip install openpyxl matplotlib）。
"""
import argparse, csv, os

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
    print("WARN 无 matplotlib，跳过 PNG，仅生成 Excel。用 py 或装 matplotlib 的解释器运行")

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill

HEAD = Font(bold=True)
FILL = PatternFill("solid", fgColor="DCE6F1")


def read_csv(p):
    with open(p, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--curve-dir", help="曲线目录，默认取 summary 同级")
    ap.add_argument("--species", nargs="*", default=["C6H6", "C10H8", "C16H10"],
                    help="要画随温度变化曲线的物种")
    ap.add_argument("--key", default="C6H6", help="时间曲线主物种")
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
        ws.append([float(r[c]) if c not in ("case",) and r[c] not in ("", None) else r[c] for c in cols])
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if isinstance(c.value, float) and abs(c.value) < 1e-4 and c.value != 0:
                c.number_format = "0.000E+00"
            elif isinstance(c.value, float):
                c.number_format = "0.00"
    for i, c in enumerate(cols, start=1):
        ws.column_dimensions[chr(64 + i)].width = max(12, min(26, len(c) + 4))

    # 曲线 sheet + 原生图表
    cdir = a.curve_dir or os.path.dirname(a.summary)
    curves = sorted(f for f in os.listdir(cdir) if f.endswith("_curve.csv"))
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
            sheet.append([float(r[k]) for k in ks])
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

    # 说明页
    ws2 = wb.create_sheet("说明与口径")
    ws2.append(["项目", "说明"])
    for c in ws2[1]:
        c.font, c.fill = HEAD, FILL
    for k, v in [
        ("数据来源", "ANSYS Chemkin 2026 R1 闭式均相反应器实测 .out，脚本解析，无平滑无补点"),
        ("取值时刻", "汇总列为相邻输出点线性插值；超出实际末时刻记为空"),
        ("时间步", "高物种数机理刚性大，步长常停在 1e-11~1e-9 s，末时刻未到目标时按实际标注"),
        ("口径", "缸内摩尔分数不能直接对照排气筒 mg/m3 限值，需经稀释/冷却/采样折算"),
    ]:
        ws2.append([k, v])
    ws2.column_dimensions["A"].width = 14
    ws2.column_dimensions["B"].width = 96
    for row in ws2.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")

    xlsx = os.path.join(a.out, "Chemkin结果汇总.xlsx")
    wb.save(xlsx)
    print("xlsx", xlsx, os.path.getsize(xlsx))

    if not HAS_MPL:
        return

    # PNG：物种随初温（若列名含 T0/p 之类则按数值排序，否则按行序）
    tcol = next((c for c in cols if c.lower() in ("t0_k", "t0", "初温", "temp", "t_k")), None)
    xs, labels = [], []
    for r in rows:
        labels.append(r["case"])
        xs.append(float(r[tcol]) if tcol and r[tcol] else len(xs))
    order = sorted(range(len(rows)), key=lambda i: xs[i])
    fig, ax = plt.subplots(figsize=(7.6, 4.5), dpi=160)
    for s in a.species:
        key = s + "@t"
        if key not in cols:
            continue
        ys = [max(float(rows[i][key]) or 1e-30, 1e-30) if rows[i][key] else 1e-30 for i in order]
        ax.plot([xs[i] for i in order], ys, "o-", lw=1.6, ms=6, label=s)
    ax.set_yscale("log")
    ax.set_xlabel(tcol or "工况序号")
    ax.set_ylabel("摩尔分数（目标时刻）")
    ax.set_title("同一时刻各工况物种对比（Chemkin 实测）", fontsize=11)
    ax.legend(fontsize=9)
    ax.grid(alpha=.3, which="both")
    fig.tight_layout()
    png = os.path.join(a.out, "图_同一时刻物种对比.png")
    fig.savefig(png)
    print("png", png)


if __name__ == "__main__":
    main()
