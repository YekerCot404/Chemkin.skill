# -*- coding: utf-8 -*-
"""通用反应器运行器：任意 Chemkin 反应器 exe + 关键字模板 + 机理 .asc → 真实 .out。

设计要点（都是实测踩过的）：
  * 先 CALL run_chemkin_env_setup.bat，否则缺 DLL，退出码 -1073741515。
  * .inp 必须 CRLF + ASCII；LF 会直接 "ERROR condition returned from AURORA"。
  * 工作目录必须有 chemkindata.dtd（从 <home>\\data\\ 复制，不要从旧算例抄）。
  * 默认后台启动（单个算例可能 10~20 min），用 --status 轮询，不要前台干等。
  * 成功判据：done.txt 里 EXITCODE=0，且 .out 有结束段（不是 TASK INTERRUPTED）。

用法:
  python ck_run.py --list
  python ck_run.py --reactor psr --template ../assets/templates/psr.inp --asc h2_gas.asc \\
        --work runs/psr_1000K --reac "H2=0.3,O2=0.15,N2=0.55" --set TAU=0.01 --set TINLET=1000
  python ck_run.py --status runs/psr_1000K
  python ck_run.py --reactor closed --inp my_case.inp --asc mech_gas.asc --work runs/c1 --wait --timeout 600
"""
import argparse, os, shutil, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ck_env  # 统一安装定位：环境变量 → AWP_ROOT → 扫盘，不写死路径

# exe -> 元数据。transport=True 的反应器（PREMIX/OPPDIF/CRESLAF/SPIN）必须给 -t <gtran.asc>
REGISTRY = {
    "CKReactorGenericClosed": dict(lic="AURORA", kind="closed", transport=False,
                                   alias=["closed", "batch", "ignition", "homogeneous", "闭式", "均相", "点火延迟"]),
    "CKReactorGenericPSR": dict(lic="AURORA", kind="steady", transport=False,
                                alias=["psr", "cstr", "搅拌", "全混"]),
    "CKReactorGenericPaSR": dict(lic="PASR", kind="steady", transport=False, alias=["pasr"]),
    "CKReactorClosedPaSR": dict(lic="PASR", kind="closed", transport=False, alias=["closedpasr"]),
    "CKReactorPlugFlow": dict(lic="AURORA", kind="steady", transport=False,
                              alias=["pfr", "plug", "平推流", "管流"]),
    "CKReactorEquilibrium": dict(lic="CHEMKIN", kind="steady", transport=False,
                                 alias=["equilibrium", "equil", "平衡"]),
    "CKReactorMechanismAnalyzer": dict(lic="SURFTHERM", kind="steady", transport=False,
                                       alias=["analyzer", "机理分析", "机理检查"]),
    "CKReactorICEngine": dict(lic="AURORA", kind="closed", transport=False,
                              alias=["hcci", "engine", "发动机", "内燃机"]),
    "CKReactorMultiZone": dict(lic="AURORA", kind="closed", transport=False, alias=["multizone", "多区"]),
    "CKReactorSparkIgnition": dict(lic="AURORA", kind="closed", transport=False, alias=["si", "sengine", "爆震"]),
    "CKReactorDIEngine": dict(lic="AURORA", kind="open", transport=False, alias=["di", "diesel", "柴油"]),
    "CKReactorIncidentShock": dict(lic="SHOCK", kind="closed", transport=False,
                                   alias=["shock", "incident", "激波", "激波管"]),
    "CKReactorReflectedShock": dict(lic="SHOCK", kind="closed", transport=False, alias=["rshock", "反射激波"]),
    "CKReactorFreelyPropagatingFlame": dict(lic="PREMIX", kind="flame", transport=True,
                                            alias=["flame", "flamespeed", "laminar", "火焰", "层流火焰速度"]),
    "CKReactorBurnerStabilizedFlame": dict(lic="PREMIX", kind="flame", transport=True,
                                           alias=["burner", "本生灯", "稳定火焰"]),
    "CKReactorOpposedFlow": dict(lic="OPPDIF", kind="flame", transport=True, alias=["opposed", "对冲"]),
    "CKReactorOpposedFlowExtinction": dict(lic="OPPDIF", kind="flame", transport=True, alias=["extinction", "熄火"]),
    "CKReactorBurnerStabilizedStagnationFlame": dict(lic="OPPDIF", kind="flame", transport=True,
                                                     alias=["stagnation", "滞止"]),
    "CKReactorMarksteinCalculator": dict(lic="OPPDIF", kind="flame", transport=True, alias=["markstein"]),
    "CKReactorSSDRFlameletGenerator": dict(lic="OPPDIF", kind="flame", transport=True, alias=["flamelet"]),
    "CKReactorFlameSpeedLibrary": dict(lic="PREMIX", kind="flame", transport=True, alias=["flame library"]),
    "CKReactorFlammabilityCalculator": dict(lic="PREMIX", kind="steady", transport=True, alias=["flammability", "可燃极限"]),
    "CKReactorHoneycombMonolith": dict(lic="AURORA", kind="steady", transport=False, alias=["monolith", "蜂窝"]),
    "CKReactorPlanarShearFlow": dict(lic="CRESLAF", kind="steady", transport=True, alias=["planar", "通道"]),
    "CKReactorCylindricalShearFlow": dict(lic="CRESLAF", kind="steady", transport=True, alias=["cylinder", "圆管"]),
    "CKReactorPlasmaClosed": dict(lic="AURORA", kind="closed", transport=False, alias=["plasma closed"]),
    "CKReactorPlasmaPSR": dict(lic="AURORA", kind="steady", transport=False, alias=["plasma psr"]),
    "CKReactorPlasmaPlugFlow": dict(lic="AURORA", kind="steady", transport=False, alias=["plasma pfr"]),
    "CKReactorMultiphaseClosed": dict(lic="AURORA", kind="closed", transport=False, alias=["multiphase"]),
    "CKReactorMultiphasePSR": dict(lic="AURORA", kind="steady", transport=False, alias=["multiphase psr"]),
    "CKReactorLPCVDFurnace": dict(lic="OVEND", kind="steady", transport=False, alias=["lpcvd"]),
    "CKReactorLPCVDThermalAnalyzer": dict(lic="TWAFER", kind="steady", transport=False, alias=["twafer"]),
    "CKReactorMixer": dict(lic="AURORA", kind="steady", transport=False, alias=["mixer", "混合器"]),
}

BAT_TMPL = """@echo off
CALL "{setup}" >nul 2>&1
set MKL_NUM_THREADS={n}
set OMP_NUM_THREADS={n}
set XERCES_DISABLE_DTD=1
cd /d "%~dp0"
if exist CKRUN_SUCCESS.TXT del /F /Q CKRUN_SUCCESS.TXT
if exist CKRUN_ERROR.TXT del /F /Q CKRUN_ERROR.TXT
{exe} -i case.inp -o case.out -c "mech_gas.asc"{extra}{mon}
set exit_status=%errorlevel%
if %exit_status% gtr 0 echo exit_status=%exit_status% >CKRUN_ERROR.TXT
if %exit_status% equ 0 echo exit_status=%exit_status% >CKRUN_SUCCESS.TXT
echo EXITCODE=%exit_status% > done.txt
exit /b %exit_status%
"""


def home_dir(explicit=None):
    home = ck_env.find_home(explicit)
    if not home:
        raise SystemExit("找不到 Chemkin 安装根：先跑 `python ck_env.py --find`，"
                         "再用 --home 指定（或设环境变量 CHEMKIN_HOME）")
    return home


def resolve_reactor(token):
    t = token.strip()
    if t in REGISTRY:
        return t
    low = t.lower().replace("ckreactor", "").replace(".exe", "")
    for exe, meta in REGISTRY.items():
        if low == exe.lower().replace("ckreactor", ""):
            return exe
        for al in meta["alias"]:
            if low == al.lower().replace(" ", ""):
                return exe
    hits = [e for e, m in REGISTRY.items() if any(low in al.lower().replace(" ", "") for al in m["alias"])]
    if len(hits) == 1:
        return hits[0]
    raise SystemExit("无法确定反应器 %r；候选：%s；用 --list 看全表" % (token, hits or "无"))


def read_lines(path):
    """读关键字文件：剥掉 ! 及其后的注释（Chemkin 侧只留 ASCII），去空行。"""
    with open(path, "rb") as f:
        txt = f.read().decode("latin-1")
    out = []
    for l in txt.split("\n"):
        s = l.split("!")[0].rstrip("\r").rstrip()
        if not s:
            continue
        if any(ord(ch) > 127 for ch in s):
            s = "".join(ch if ord(ch) < 128 else " " for ch in s)
            print("WARN 关键字行含非 ASCII，已换空格：%r" % s)
        out.append(s)
    return out


def apply_overrides(lines, sets, reac):
    """--set 改已有关键字的值（没有就插到 END 前）；--reac 整体替换 REAC 行。"""
    lines = list(lines)
    for k, v in sets.items():
        hit = False
        for i, l in enumerate(lines):
            parts = l.split()
            if parts and parts[0].upper() == k.upper():
                lines[i] = "%s %s" % (parts[0], v)
                hit = True
        if not hit:
            idx = len(lines) - 1 if lines and lines[-1].upper() == "END" else len(lines)
            lines.insert(idx, "%s %s" % (k, v))
    if reac:
        lines = [l for l in lines if not l.split()[0].upper() == "REAC"]
        idx = len(lines) - 1 if lines and lines[-1].upper() == "END" else len(lines)
        add = []
        total = sum(reac.values())
        if abs(total - 1.0) > 1e-6:
            print("WARN REAC 摩尔分数之和 = %.6f，不是 1；软件按归一化处理，但建议核对" % total)
        for sp, x in reac.items():
            add.append("REAC %s %s" % (sp, x))
        lines[idx:idx] = add
    return lines


def parse_kv_list(items):
    d = {}
    for it in items or []:
        if "=" not in it:
            raise SystemExit("--set/--reac 需要 K=V 形式：%r" % it)
        k, v = it.split("=", 1)
        d[k.strip()] = v.strip()
    return d


def write_case(work, lines):
    with open(os.path.join(work, "case.inp"), "w", encoding="ascii", newline="") as f:
        f.write("\r\n".join(lines) + "\r\n")


def status(work):
    work = os.path.abspath(work)
    out = os.path.join(work, "case.out")
    done = os.path.join(work, "done.txt")
    succ = os.path.join(work, "CKRUN_SUCCESS.TXT")
    err = os.path.join(work, "CKRUN_ERROR.TXT")
    print("work   :", work)
    if os.path.exists(done):
        print("done   :", open(done, encoding="latin-1").read().strip())
        print("marker :", "SUCCESS" if os.path.exists(succ) else ("ERROR" if os.path.exists(err) else "-"))
        state = "finished"
    else:
        print("done   : 还没结束（进程在跑，或 bat 未启动）")
        state = "running"
    if os.path.isfile(out):
        size = os.path.getsize(out)
        print("out    : %.1f MB" % (size / 1048576.0))
        txt = open(out, "rb").read(400000).decode("latin-1", "ignore")
        bad = [l.strip() for l in txt.splitlines()
               if "ERROR" in l.upper() or "ILLEGAL" in l.upper() or "TASK INTERRUPTED" in l.upper()]
        for l in bad[:6]:
            print("  ! ", l)
        if not bad:
            print("  (无早期报错)")
    else:
        print("out    : 尚未生成")
        state = "broken" if state == "finished" else state
    mon = out + ".mon"
    if os.path.isfile(mon) and os.path.getsize(mon) > 200:
        with open(mon, "rb") as f:
            f.seek(max(0, os.path.getsize(mon) - 800))
            tail = f.read().decode("latin-1", "ignore").strip().splitlines()[-3:]
        print("mon    :", " | ".join(t.strip() for t in tail))
    return state


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--reactor", help="反应器别名或 exe 名，如 psr / CKReactorGenericPSR")
    ap.add_argument("--template", help="关键字模板（assets/templates/*.inp）")
    ap.add_argument("--inp", help="直接用已有的关键字文件")
    ap.add_argument("--asc", help="预处理产出的 <name>_gas.asc")
    ap.add_argument("--tran", help="输运链接文件 _gtran.asc（transport 类必需，缺省同目录自动找）")
    ap.add_argument("--work", help="算例目录")
    ap.add_argument("--set", action="append", metavar="K=V", help="覆盖/追加关键字，可多次")
    ap.add_argument("--reac", help="初始摩尔分数，如 'H2=0.3,O2=0.15,N2=0.55'")
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--xml", action="store_true", help="额外输出 XML（-x），体积大")
    ap.add_argument("--mon", action="store_true", default=True, help="输出 .mon 监控文件（默认开）")
    ap.add_argument("--no-mon", dest="mon", action="store_false")
    ap.add_argument("--wait", action="store_true", help="前台等待（短算例用；长算例别用）")
    ap.add_argument("--timeout", type=int, default=0, help="配合 --wait，秒")
    ap.add_argument("--status", help="查询某算例状态")
    ap.add_argument("--home")
    a = ap.parse_args()

    if a.list:
        print("%-40s %-10s %-8s %s" % ("EXE", "LICENSE", "类型", "别名"))
        for exe, m in sorted(REGISTRY.items()):
            print("%-40s %-10s %-8s %s" % (exe, m["lic"], m["kind"], ",".join(m["alias"][:5])))
        return

    if a.status:
        status(a.status)
        return

    if not a.reactor or not a.work:
        raise SystemExit("需要 --reactor 与 --work（或用 --status 查状态）")
    if not a.template and not a.inp:
        raise SystemExit("需要 --template 或 --inp")

    exe = resolve_reactor(a.reactor)
    meta = REGISTRY[exe]
    home = home_dir(a.home)
    work = os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)

    if a.inp and a.template:
        raise SystemExit("--inp 与 --template 二选一")
    src = a.inp or a.template
    lines = read_lines(src)
    if not lines:
        raise SystemExit("关键字文件为空：%s" % src)
    reac = None
    if a.reac:
        reac = {}
        for pair in a.reac.split(","):
            k, _, v = pair.partition("=")
            reac[k.strip()] = float(v)
    lines = apply_overrides(lines, parse_kv_list(a.set), reac)
    if not any(l.upper().strip() == "END" for l in lines):
        lines.append("END")
    write_case(work, lines)

    # 机理链接文件
    asc = os.path.abspath(a.asc) if a.asc else None
    if not asc or not os.path.isfile(asc):
        raise SystemExit("需要 --asc 指向 <name>_gas.asc（先跑 ck_prep.py）")
    shutil.copy(asc, os.path.join(work, "mech_gas.asc"))
    extra = ""
    if meta["transport"]:
        tran = a.tran
        if not tran:
            cand = os.path.join(os.path.dirname(asc), os.path.basename(asc).replace("_gas.asc", "_gtran.asc"))
            if os.path.isfile(cand):
                tran = cand
        if not tran or not os.path.isfile(tran):
            print("WARN 该反应器需要输运链接文件（-t）。请用 --tran 指定 _gtran.asc，"
                  "或在 ck_prep.py 里加 --transport-fit --trans <输运库>。否则会报 "
                  "'the required gas transport linkfile name is blank'")
        else:
            shutil.copy(tran, os.path.join(work, "mech_gtran.asc"))
            extra += ' -t "mech_gtran.asc"'
    if a.xml:
        extra += ' -x "case_XML.zip"'

    dtd = os.path.join(home, "data", "chemkindata.dtd")
    if os.path.isfile(dtd):
        shutil.copy(dtd, os.path.join(work, "chemkindata.dtd"))
    else:
        print("WARN data/chemkindata.dtd 不存在，运行会报 Cannot locate chemkindata.dtd")

    mon = ' -m "case.out.mon"' if a.mon else ""
    bat = os.path.join(work, "run_case.bat")
    with open(bat, "w", encoding="ascii", newline="\r\n") as f:
        f.write(BAT_TMPL.format(setup=os.path.join(home, "bin", "run_chemkin_env_setup.bat"),
                                n=a.threads, exe=exe, extra=extra, mon=mon))

    print("exe    :", exe, "| lic:", meta["lic"], "| 类型:", meta["kind"])
    print("inp    :")
    for l in lines:
        print("   ", l)
    print("work   :", work)

    log = open(os.path.join(work, "console.log"), "w")
    flags = 0
    if os.name == "nt":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    p = subprocess.Popen([bat], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                         creationflags=flags, close_fds=True)
    print("started: pid", p.pid, "（后台）。轮询：python ck_run.py --status \"%s\"" % work)
    if not a.wait:
        return
    t0 = time.time()
    while True:
        if os.path.exists(os.path.join(work, "done.txt")):
            break
        if a.timeout and time.time() - t0 > a.timeout:
            print("超时 %ds，进程仍在跑；用 --status 继续观察" % a.timeout)
            return
        time.sleep(5)
    status(work)


if __name__ == "__main__":
    main()
