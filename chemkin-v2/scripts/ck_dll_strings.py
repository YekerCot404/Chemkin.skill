# -*- coding: utf-8 -*-
"""从 Chemkin 家族的 DLL 里抽可读字符串，用来找"这个反应器认哪些关键字"。

原理：每个家族有专属 DLL（shockdll / premixdll / oppdifdll / auroradll …），
关键字名在 DLL 里是一串连续的 ASCII 字符串。找到已知关键字（如 RHO1）的地址，
把它周围的字符串打印出来，往往就是整张关键字表。

用法:
  # 1) 定位候选词的地址（先看它们是否成簇）
  python ck_dll_strings.py "<home>\\bin\\shockdll.dll" --locate CNTN,RHO1,T1

  # 2) 打印某地址区间的全部字符串（关键字表通常就在附近）
  python ck_dll_strings.py "<home>\\bin\\shockdll.dll" --range 0x6cb700 0x6cb7a0

  # 3) 查某个词是否在 DLL 里、以及包含它的完整字符串
  python ck_dll_strings.py "<home>\\bin\\shockdll.dll" --find MACH,LGDT

  # 4) 不给 DLL 时按家族名找
  python ck_dll_strings.py --family shock --range 0x6cb700 0x6cb7a0

注意: 表里会混入输出标签（如 VRS、TSTR），拿到表后仍要用
      ck_keywords.py --probe 逐词实测，别直接当成合法输入词。
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ck_env
FAMILY_DLL = {
    "shock": "shockdll.dll",
    "premix": "premixdll.dll",
    "oppdif": "oppdifdll.dll",
    "aurora": "auroradll.dll",
    "spin": "spindll.dll",
    "creslaf": "creslafdll.dll",
    "kinetics": "KINeticsdll.dll",
}


def strings(path, minlen=2):
    data = open(path, "rb").read()
    return [(m.start(), m.group().decode("ascii").strip())
            for m in re.finditer(rb"[\x20-\x7e]{%d,}" % minlen, data)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dll", nargs="?", help="DLL 路径；或用 --family")
    ap.add_argument("--family", choices=sorted(FAMILY_DLL), help="按家族名取 <home>\\bin\\<dll>")
    ap.add_argument("--home", help="Chemkin 安装根；不给则自动定位（ck_env.find_home）")
    ap.add_argument("--locate", help="逗号分隔的候选词，打印各自地址（看是否成簇）")
    ap.add_argument("--range", nargs=2, metavar=("START", "END"), help="打印该字节区间的字符串，十六进制")
    ap.add_argument("--find", help="逗号分隔的词，报告整串命中数与包含它的完整串")
    a = ap.parse_args()

    path = a.dll
    if not path and a.family:
        home = a.home or ck_env.find_home()
        if not home:
            raise SystemExit("找不到安装根：先跑 `python ck_env.py --find`，或用 --home 指定")
        path = os.path.join(home, "bin", FAMILY_DLL[a.family])
    if not path or not os.path.isfile(path):
        raise SystemExit("需要存在的 DLL 路径（或用 --family shock/premix/oppdif/aurora/...）")

    ss = strings(path)
    print("%s: %d 条可读字符串" % (os.path.basename(path), len(ss)))

    if a.locate:
        toks = [t.strip().upper() for t in a.locate.split(",") if t.strip()]
        hits = {}
        for off, s in ss:
            u = s.upper()
            if u in toks:
                hits.setdefault(u, []).append(off)
        for t in toks:
            addrs = hits.get(t, [])
            print("  %-12s %s" % (t, [hex(x) for x in addrs[:6]] or "（无整串命中）"))
        alladdr = sorted(x for v in hits.values() for x in v)
        if len(alladdr) >= 2:
            span = alladdr[-1] - alladdr[0]
            print("  簇跨度 %d 字节（越小越可能同属一张表）" % span)

    if a.range:
        lo, hi = int(a.range[0], 16), int(a.range[1], 16)
        for off, s in ss:
            if lo <= off <= hi:
                print("%9s %s" % (hex(off), s[:76]))

    if a.find:
        for t in [x.strip().upper() for x in a.find.split(",") if x.strip()]:
            exact = [o for o, s in ss if s.upper() == t]
            near = [s for _, s in ss if t in s.upper()][:3]
            print("  %-12s 整串命中 %-3d 含此串示例 %s" % (t, len(exact), near))


if __name__ == "__main__":
    main()
