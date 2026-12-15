# -*- coding: utf-8 -*-
"""批量工况扫描：多压力 × 多初温 → 一堆算例目录 → 顺序跑 → 汇总。

spec.json 示例:
{
  "reactor": "closed",
  "template": "../assets/templates/closed_homogeneous.inp",
  "asc": "D:/CRECK_mech/ME582_PAH/ME582_PAH_FIX_gas.asc",
  "root": "D:/CRECK_mech/chemkin_runs/SWEEP1",
  "threads": 3,
  "reac": {"MD": 0.0238, "N2": 0.7711, "O2": 0.2051},
  "sweep": {"PRES": [20, 30, 40], "TEMP": [1450, 1500, 1550]},
  "name": "P{PRES}_T{TEMP}",
  "set": {"TIME": 2.0e-5}
}

用法:
  python ck_batch.py --spec sweep1.json            # 只生成目录与 bat
  python ck_batch.py --spec sweep1.json --launch   # 生成并后台顺序开跑
  python ck_batch.py --status <root>               # 看进度
"""
import argparse, itertools, json, os, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ck_run as R


def iter_cases(sweep):
    keys = list(sweep)
    for combo in itertools.product(*[sweep[k] for k in keys]):
        yield dict(zip(keys, combo))


def fmt(name_t, vals):
    return name_t.format(**{k: str(v).replace(".", "p") for k, v in vals.items()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec")
    ap.add_argument("--launch", action="store_true")
    ap.add_argument("--status")
    ap.add_argument("--home")
    a = ap.parse_args()

    if a.status:
        root = os.path.abspath(a.status)
        dirs = sorted(d for d in os.listdir(root)
                      if os.path.isdir(os.path.join(root, d))
                      and os.path.isfile(os.path.join(root, d, "case.inp")))
        ok = run = fail = 0
        for d in dirs:
            p = os.path.join(root, d, "done.txt")
            if not os.path.exists(p):
                run += 1
                continue
            txt = open(p, encoding="latin-1").read()
            ok += "EXITCODE=0" in txt
            fail += "EXITCODE=0" not in txt
        print("%s: 共 %d，完成成功 %d，失败 %d，未开始/在跑 %d" % (root, len(dirs), ok, fail, run))
        print("逐个：", " ".join("%s=%s" % (d, "ok" if os.path.exists(os.path.join(root, d, "CKRUN_SUCCESS.TXT")) else "..") for d in dirs))
        return

    if not a.spec:
        raise SystemExit("给 --spec 或 --status")
    spec = json.load(open(a.spec, encoding="utf-8"))
    home = R.home_dir(a.home)
    exe = R.resolve_reactor(spec["reactor"])
    meta = R.REGISTRY[exe]
    root = os.path.abspath(spec["root"])
    os.makedirs(root, exist_ok=True)
    base = R.read_lines(spec["template"])
    reac = spec.get("reac")
    fixed = {k: str(v) for k, v in (spec.get("set") or {}).items()}

    dtd = os.path.join(home, "data", "chemkindata.dtd")
    asc = os.path.abspath(spec["asc"])
    tran = spec.get("tran")
    made = []
    for vals in iter_cases(spec["sweep"]):
        name = fmt(spec.get("name", "C{0}"), vals) if spec.get("name") else "_".join(
            "%s%s" % (k, v) for k, v in vals.items())
        d = os.path.join(root, name)
        os.makedirs(d, exist_ok=True)
        sets = dict(fixed)
        sets.update({k: str(v) for k, v in vals.items()})
        lines = R.apply_overrides(base, sets, reac)
        if not any(l.upper().strip() == "END" for l in lines):
            lines.append("END")
        R.write_case(d, lines)
        shutil.copy(asc, os.path.join(d, "mech_gas.asc"))
        extra = ""
        if meta["transport"]:
            t = tran or os.path.join(os.path.dirname(asc), os.path.basename(asc).replace("_gas.asc", "_gtran.asc"))
            if t and os.path.isfile(t):
                shutil.copy(t, os.path.join(d, "mech_gtran.asc"))
                extra += ' -t "mech_gtran.asc"'
            else:
                print("WARN %s 需要 _gtran.asc，缺 --tran" % name)
        if os.path.isfile(dtd):
            shutil.copy(dtd, os.path.join(d, "chemkindata.dtd"))
        bat = os.path.join(d, "run_case.bat")
        with open(bat, "w", encoding="ascii", newline="\r\n") as f:
            f.write(R.BAT_TMPL.format(setup=os.path.join(home, "bin", "run_chemkin_env_setup.bat"),
                                      n=spec.get("threads", 3), exe=exe, extra=extra,
                                      mon=' -m "case.out.mon"'))
        made.append(d)
        print("ok", name)

    master = os.path.join(root, "_run_all.bat")
    with open(master, "w", encoding="ascii", newline="") as f:
        f.write("@echo off\r\n")
        for d in made:
            f.write('call "%s"\r\n' % os.path.join(d, "run_case.bat"))
        f.write("echo ALL_FINISHED\r\n")
    print("\n生成 %d 个算例；主脚本 %s" % (len(made), master))

    if a.launch:
        log = open(os.path.join(root, "_master.log"), "w")
        flags = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS) if os.name == "nt" else 0
        p = subprocess.Popen([master], cwd=root, stdout=log, stderr=subprocess.STDOUT,
                             creationflags=flags, close_fds=True)
        print("已后台启动 pid", p.pid, "→ python ck_batch.py --status \"%s\"" % root)


if __name__ == "__main__":
    main()
