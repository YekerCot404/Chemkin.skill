# -*- coding: utf-8 -*-
"""Chemkin 2026 环境体检：定位安装、核反应器清单、查 license 痕迹、查 Python 依赖。

用法:
  python ck_doctor.py                 # 人读表格
  python ck_doctor.py --json env.json # 机器可读，供其它脚本复用
"""
import argparse, json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ck_env  # 统一安装定位：不写死盘符/版本

# ReactorModels.csv 缺失时的兜底子集：exe 名（不带 .exe）
FALLBACK_REACTORS = [
    "CKReactorGenericClosed", "CKReactorGenericPSR", "CKReactorGenericPaSR",
    "CKReactorClosedPaSR", "CKReactorPlugFlow", "CKReactorEquilibrium",
    "CKReactorMechanismAnalyzer", "CKReactorICEngine", "CKReactorMultiZone",
    "CKReactorSparkIgnition", "CKReactorDIEngine", "CKReactorIncidentShock",
    "CKReactorReflectedShock", "CKReactorFreelyPropagatingFlame",
    "CKReactorBurnerStabilizedFlame", "CKReactorOpposedFlow",
    "CKReactorOpposedFlowExtinction", "CKReactorMixer",
]


def find_home(explicit=None):
    return ck_env.find_home(explicit)


def read_registry(home):
    """从 data/ReactorModels.csv 读官方反应器登记表（类别、exe、license、进口数）。"""
    csv_p = os.path.join(home, "data", "ReactorModels.csv")
    out = []
    if not os.path.isfile(csv_p):
        return out
    with open(csv_p, encoding="latin-1") as f:
        rows = [r.rstrip("\n").split(",") for r in f]
    if not rows:
        return out
    for r in rows[1:]:
        # 首列（Folder Name）常为空，真实反应器行是 14 个字段
        if len(r) < 14:
            continue
        folder, name, icon, cls, typ, clusterable, mini, maxi, acc, creates, lic, ctypes, anchor, helpmsg = r[:14]
        if not cls.startswith("CKReactor"):
            continue
        out.append({
            "name": name.strip(),
            "exe": cls.strip(),
            "type": typ.strip(),
            "license": lic.strip(),
            "min_inlets": mini.strip(),
            "max_inlets": maxi.strip(),
            "help_anchor": anchor.strip(),
            "desc": helpmsg.strip(),
        })
    return out


def find_dtd(home):
    p = os.path.join(home, "data", "chemkindata.dtd")
    return p if os.path.isfile(p) else None


def scan_license_evidence(home, roots=None):
    """在已有 .out 里找 LicNum 行，判断是正式 license 还是 demo。"""
    hits = []
    roots = roots or [os.path.expanduser("~")]
    for root in roots:
        for dirpath, _, files in os.walk(root):
            for fn in files:
                if not fn.lower().endswith(".out"):
                    continue
                fp = os.path.join(dirpath, fn)
                try:
                    if os.path.getsize(fp) > 40 * 1024 * 1024:
                        continue
                    with open(fp, "rb") as f:
                        head = f.read(20000).decode("latin-1", "ignore")
                    for line in head.splitlines():
                        if "LicNum:" in line:
                            hits.append({"file": fp, "line": line.strip()})
                            break
                except OSError:
                    continue
            if len(hits) >= 5:
                return hits
    return hits


def stray_processes():
    """demo license 报 'max demo users' 时通常是残留进程占着名额。"""
    try:
        out = subprocess.run(["tasklist"], capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return []
    keys = ("chemkin", "java", "CKReactor", "CKPreProcess")
    found = []
    for line in out.splitlines():
        low = line.lower()
        if any(k.lower() in low for k in keys):
            found.append(line.strip())
    return found


def python_deps():
    deps = {}
    for m in ("openpyxl", "matplotlib", "numpy", "lxml"):
        try:
            __import__(m)
            deps[m] = True
        except ImportError:
            deps[m] = False
    deps["_python"] = sys.executable
    return deps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", help="Chemkin 安装根（含 bin/）")
    ap.add_argument("--json", help="把结果写到该 JSON 文件")
    ap.add_argument("--scan-license", action="store_true", help="扫描已有 .out 里的 LicNum")
    a = ap.parse_args()

    home = find_home(a.home)
    info = {"home": home, "ok": bool(home)}
    if not home:
        info["hint"] = ("未找到安装根：用 `python ck_env.py --find` 看扫描结果；"
                        "也可 --home 指定，或设环境变量 CHEMKIN_HOME")
        print(json.dumps(info, ensure_ascii=False, indent=2))
        sys.exit(2)

    info["installs"] = ck_env.find_all()
    info.update({k: v for k, v in ck_env.describe(home).items()
                 if k in ("version", "version_code")})
    bin_dir = os.path.join(home, "bin")
    info["bin"] = bin_dir
    info["env_setup"] = os.path.join(bin_dir, "run_chemkin_env_setup.bat")
    info["env_setup_ok"] = os.path.isfile(info["env_setup"])
    info["dtd"] = find_dtd(home)
    info["dtd_ok"] = bool(info["dtd"])
    info["registry"] = read_registry(home)
    if not info["registry"]:
        info["registry"] = [{"name": e.replace("CKReactor", ""), "exe": e} for e in FALLBACK_REACTORS]

    missing = []
    for r in info["registry"]:
        exe = os.path.join(bin_dir, r["exe"] + ".exe")
        r["exe_ok"] = os.path.isfile(exe)
        if not r["exe_ok"]:
            missing.append(r["exe"])
    info["missing_exe"] = missing
    info["python"] = python_deps()

    if a.scan_license:
        info["license_evidence"] = scan_license_evidence(home)
        info["stray_processes"] = stray_processes()

    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=2)

    print("Chemkin 根 :", home)
    print("版本       :", info.get("version", "未知"))
    print("env setup  :", "OK" if info["env_setup_ok"] else "缺失")
    print("dtd        :", info["dtd"] or "缺失（运行期会报 Cannot locate chemkindata.dtd）")
    print("反应器     :", len(info["registry"]), "个登记，缺失 exe", len(missing), missing[:5])
    others = [x for x in info.get("installs") or []
              if os.path.normcase(x["home"]) != os.path.normcase(home)]
    if others:
        print("其他安装   :", "; ".join("[%s] %s" % (x["version"], x["home"]) for x in others))
    print("Python     :", info["python"]["_python"])
    print("依赖       :", {k: v for k, v in info["python"].items() if k != "_python"})
    if a.scan_license:
        for h in info.get("license_evidence", [])[:3]:
            print("License 迹象:", h["line"])
        if info.get("stray_processes"):
            print("残留进程   :", len(info["stray_processes"]), "个（demo 名额被占时先结束它们）")
    print("\n反应器清单（exe 就绪 = 可直接调用）:")
    for r in info["registry"]:
        print("  %-42s %-8s %-20s %s" % (r["exe"], r.get("type", ""), r.get("license", ""),
                                          "ok" if r["exe_ok"] else "MISSING"))


if __name__ == "__main__":
    main()
