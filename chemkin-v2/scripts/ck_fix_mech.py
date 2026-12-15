# -*- coding: utf-8 -*-
"""机理修复工具（CRECK 类 CHEMKIN 机理的通病），改前自动留 .bak。

三个真实通病:
  1. 小数系数缺空格: "0.5C3H7CHO" 被当成一个物种名 → 元素/质量不守恒
     修: "0.5 C3H7CHO"（--decimal-space）
  2. 单反应单侧物种条目 > 6: 报 "product array full / reactant array full"
     修: 在 REACTIONS 行写 MAXSP=<单侧最大条目+2>（--maxsp，不给数字则自动算）
     注意: MAXSP 写在 REACTIONS 行才有效；写成每反应 "REACTION MAXSP=6 <eq>" 无效
  3. 输运库含非 ASCII → 读取失败: 非 ASCII 换空格另存（--clean-encoding）

用法:
  python ck_fix_mech.py --in chem.inp --out chem_fix.inp --report
  python ck_fix_mech.py --in chem.inp --out chem_fix.inp --decimal-space --maxsp
  python ck_fix_mech.py --clean-encoding --in TOT2003.TRAN --out TOT2003_ascii.TRAN
  python ck_fix_mech.py --in chem.inp --therm therm.dat --check-thermo
"""
import argparse, os, re, sys

ARROW = re.compile(r"(<=>|=>|=)")
# 行尾 A b Ea 三个参数（至少两个空格引导），用于把方程式与参数分开
NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[EeDd][-+]?\d+)?"
PARAMS = re.compile(r"\s{2,}%s\s+%s\s+%s\s*$|\s+%s\s+%s\s+%s\s*$" % ((NUM,) * 6))


def read_latin(path):
    with open(path, "rb") as f:
        return f.read().decode("latin-1")


def sections(txt):
    """定位 REACTIONS ... END / SPECIES ... END 的行号区间。"""
    lines = txt.splitlines()
    out = {}
    for i, l in enumerate(lines):
        u = l.strip().upper()
        if u.startswith("REACTIONS") and "reactions" not in out:
            out["reactions"] = i
        elif u.startswith("SPECIES") and "species" not in out:
            out["species"] = i
        elif u == "END" and out:
            for k in ("reactions", "species"):
                if k in out and k + "_end" not in out and i > out[k]:
                    out[k + "_end"] = i
    return lines, out


def count_entries(side):
    """数一侧的物种条目数（含系数前缀，系数不算独立条目）。"""
    side = side.strip()
    if not side:
        return 0
    parts = [p for p in re.split(r"\+", side) if p.strip()]
    return len(parts)


def stat_reactions(txt):
    lines, sec = sections(txt)
    if "reactions" not in sec:
        return None
    i, j = sec["reactions"], sec.get("reactions_end", len(lines))
    rows, mx = 0, 0
    worst = []
    for l in lines[i + 1:j]:
        s = l.strip()
        if not s or s.startswith("!") or ARROW.search(s) is None:
            continue
        rows += 1
        m = ARROW.search(s)
        lhs, rhs = s[:m.start()], s[m.end():]
        # 去掉速率常数：RHS 里第一个连续数字之前才是物种部分
        rhs_sp = re.split(r"\s{2,}|\s(?=[-+]?\d*\.?\d+[EeDd])", rhs)[0]
        n = count_entries(rhs_sp)
        worst.append((n, s[:90]))
        mx = max(mx, n)
    worst.sort(reverse=True)
    return rows, mx, worst[:5]


def _dec_repl(m):
    """0.5CH2O → 0.5 CH2O；但 1.0000E-30 这类指数写法原样返回。"""
    num, let = m.group(1), m.group(2)
    rest = m.string[m.end():]
    if let in "eE" and re.match(r"[+-]?\d", rest):
        return m.group(0)
    return num + " " + let


def fix_decimal_space(lines, sec):
    """只在 REACTIONS 段内给小数系数补空格。

    只对含箭头的方程式行动手；LOW / TROE / PLOG / REV / DUPLICATE 等
    参数续行一律跳过（否则会把 2.49E+24 拆成 2.49 E+24，预处理报
    problem finding LOW/TROE parameters）。
    """
    if "reactions" not in sec:
        return lines, 0
    i, j = sec["reactions"], sec.get("reactions_end", len(lines))
    n = 0
    for k in range(i + 1, j):
        l = lines[k]
        s = l.strip()
        if not s or s.startswith("!"):
            continue
        if ARROW.search(s) is None or s.upper().startswith(("LOW", "HIGH", "TROE", "PLOG",
                                                          "REV", "DUPLICATE", "SRI", "CHEB")):
            continue
        # 只处理方程式部分，绝不碰右侧 A/b/Ea（"1.0E10" 不能被切成 "1.0 E10"）
        m = PARAMS.search(l)
        eq, tail = (l[:m.start()], l[m.start():]) if m else (l, "")
        new, c = re.subn(r"(?<![\w.])(\d*\.\d+)([A-Za-z])", _dec_repl, eq)
        if c:
            lines[k] = new + tail
            n += c
    return lines, n


def fix_maxsp(lines, sec, maxsp=None, both_sides=True):
    """在 REACTIONS 行上写 MAXSP=<条目数>（实测唯一有效的写法）。

    2026 R1 实测结论:
      REACTIONS  MAXSP=30        ← 对全机理生效，OK
      REACTION  MAXSP=6  <eq>    ← 每反应前缀，报 did not find delimiter，无效
    默认 maxsp=None 时自动取"单侧最大条目数 + 2"。
    返回 (lines, 实际写入值, 超过 6 条的反应数)。
    """
    if "reactions" not in sec:
        return lines, 0, 0
    i, j = sec["reactions"], sec.get("reactions_end", len(lines))
    over, mx = 0, 0
    for l in lines[i + 1:j]:
        s = l.strip()
        if not s or s.startswith("!") or ARROW.search(s) is None \
                or s.upper().startswith("REACTION") or s.upper().startswith("DUPLICATE"):
            continue
        m = ARROW.search(s)
        sides = [s[:m.start()], s[m.end():]]
        for t, side in enumerate(sides):
            sp = re.split(r"\s{2,}|\s(?=[-+]?\d*\.?\d+[EeDd])", side)[0]
            n = count_entries(sp)
            if both_sides or t == 1:
                mx = max(mx, n)
                if n > 6:
                    over += 1
    val = maxsp if maxsp else mx + 2

    head = lines[i]
    if "MAXSP" in head.upper():
        head = re.sub(r"(?i)MAXSP\s*=\s*\d+", "MAXSP=%d" % val, head)
    else:
        # 保留 REACTIONS 后的单位串（如 CAL/MOLE MOLES），把 MAXSP 插在其前
        rest = re.sub(r"(?i)^\s*REACTIONS", "", head).strip()
        head = ("REACTIONS  MAXSP=%d" % val) + (("   " + rest) if rest else "")
    lines[i] = head
    return lines, val, over


def thermo_species(path):
    names = set()
    for line in read_latin(path).splitlines():
        if len(line) >= 24 and line[18:24].strip() in ("1", "1.", "&1"):
            nm = line[:18].strip().split()[0] if line[:18].strip() else ""
            if nm and nm.upper() not in ("THERMO", "THERMOALL", "ALL"):
                names.add(nm.upper())
        elif len(line) >= 24 and line[18] == "1":
            nm = line[:18].strip().split()[0] if line[:18].strip() else ""
            if nm:
                names.add(nm.upper())
    return names


def mech_species(lines, sec):
    if "species" not in sec:
        return set()
    i, j = sec["species"], sec.get("species_end", len(lines))
    out = set()
    for l in lines[i + 1:j]:
        s = l.split("!")[0]
        out |= {t.upper() for t in s.split() if t and t.upper() != "END"}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out")
    ap.add_argument("--decimal-space", action="store_true")
    ap.add_argument("--maxsp", nargs="?", type=int, const=0, default=None, help="在 REACTIONS 行写 MAXSP=<n>；不给 n 则自动取单侧最大条目+2")
    ap.add_argument("--clean-encoding", action="store_true")
    ap.add_argument("--therm", help="配合 --check-thermo 的热力学库")
    ap.add_argument("--check-thermo", action="store_true")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()

    raw = open(a.src, "rb").read()

    if a.clean_encoding:
        bad = sum(1 for b in raw if b > 127)
        if not a.out:
            raise SystemExit("--clean-encoding 需要 --out")
        if not os.path.exists(a.out + ".bak_orig"):
            open(a.out + ".bak_orig", "wb").write(raw)
        with open(a.out, "wb") as f:
            f.write(bytes((b if b < 128 else 32) for b in raw))
        print("%s: 非 ASCII 字节 %d 个 → 已换空格；原件 %s.bak_orig" % (a.src, bad, a.out))
        if not (a.decimal_space or a.maxsp is not None or a.report or a.check_thermo):
            return

    txt = raw.decode("latin-1")
    lines, sec = sections(txt)

    if a.check_thermo:
        if not a.therm:
            raise SystemExit("--check-thermo 需要 --therm")
        ms, ts = mech_species(lines, sec), thermo_species(a.therm)
        miss = sorted(ms - ts)
        print("机理物种 %d，热力学库覆盖 %d，缺热力学数据 %d 个" % (len(ms), len(ts), len(miss)))
        if miss:
            print("  缺失（前 40）：", " ".join(miss[:40]))
            print("  → 补热力学段或换库，否则预处理会报 species 找不到热力学数据")
        if not (a.decimal_space or a.maxsp is not None or a.report):
            return

    if a.report:
        st = stat_reactions(txt)
        if st:
            rows, mx, worst = st
            print("反应条数 %d，单反应最大产物条目 %d" % (rows, mx))
            print("条目最多的几条：")
            for n, s in worst:
                print("   %2d 条  %s" % (n, s))
        else:
            print("没找到 REACTIONS 段")

    if a.decimal_space or a.maxsp is not None:
        if not a.out:
            raise SystemExit("改写需要 --out")
        n_dec = 0
        if a.decimal_space:
            lines, n_dec = fix_decimal_space(lines, sec)
        mval, over = (fix_maxsp(lines, sec, a.maxsp or None)[1:] if a.maxsp is not None else (0, 0))
        if not os.path.exists(a.out + ".bak"):
            open(a.out + ".bak", "wb").write(raw)
        with open(a.out, "w", encoding="ascii", newline="\r\n") as f:
            f.write("\n".join(lines) + "\n")
        if a.maxsp is not None:
            print("已写 %s：小数系数补空格 %d 处；REACTIONS 行写入 MAXSP=%d"
                  "（原本超过 6 条的反应 %d 处）（原件 %s.bak）"
                  % (a.out, n_dec, mval, over, a.out))
        else:
            print("已写 %s：小数系数补空格 %d 处（原件 %s.bak）" % (a.out, n_dec, a.out))
        print("下一步: python scripts/ck_prep.py --chem %s --therm <therm> --name m --work prep1" % a.out)


if __name__ == "__main__":
    main()
