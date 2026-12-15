# -*- coding: utf-8 -*-
"""Chemkin 安装定位（所有脚本共用）。不写死盘符与版本号。

定位顺序（先命中先用）:
  1. 命令行 --home（由调用方传进来）
  2. 环境变量 CHEMKIN_HOME
  3. ANSYS 自己的环境变量：AWP_ROOT261 / ANSYS261_DIR …（装过 ANSYS 就有）
  4. 各盘符下的常见安装根：<X>:\\Program Files\\ANSYS Inc\\v*\\reaction\\chemkin*
  5. 卸载登记表里 DisplayName 含 Chemkin 的 InstallLocation
  6. --deep 指定的目录里按深度搜索 bin\\CKPreProcess.exe

判定标准：目录下有 bin\\CKPreProcess.exe（或任意 CKReactor*.exe）。只看这个，
不猜目录名，所以 chemkin.win64 / chemkin / chemkin_261 这类命名都能认。

命令行:
  python ck_env.py --find                 # 列出找到的安装（含版本）
  python ck_env.py --find --json out.json
  python ck_env.py --deep "E:\\somewhere" # 在指定目录深挖
  python ck_env.py --check                # 只检查当前选中的那个
"""
import argparse, glob, json, os, re, string, sys

ENV_KEYS = ("CHEMKIN_HOME",)
AWP_RE = re.compile(r"^AWP_ROOT(\d{3})$", re.I)
ANSYS_DIR_RE = re.compile(r"^ANSYS(\d{3})_DIR$", re.I)
VCODE_RE = re.compile(r"[\\/]v(\d{2})(\d)(?=[\\/]|$)", re.I)


# ---------------------------------------------------------------- 版本号

def version_from_path(path):
    """从 ...\\v261\\... 这样的路径推出版本，返回 (code, label)。"""
    m = VCODE_RE.search(path)
    if not m:
        return None, None
    yy, r = m.group(1), m.group(2)
    year = 2000 + int(yy)
    return "v%s%s" % (yy, r), "%d R%s" % (year, r)


def version_label(code):
    if not code:
        return "未知版本"
    m = re.match(r"v(\d{2})(\d)$", code)
    if not m:
        return code
    return "%d R%s" % (2000 + int(m.group(1)), m.group(2))


BDATE_RE = re.compile(r"(20\d{2})\s*R(\d)")


def version_of(home):
    """路径里没有 vNNN 时（自定义目录），退而读 build_date.txt 的版本串。"""
    code, label = version_from_path(home)
    if label:
        return code, label
    p = os.path.join(home, "build_date.txt")
    if os.path.isfile(p):
        try:
            txt = open(p, encoding="latin-1", errors="ignore").read(800)
        except OSError:
            return None, None
        m = BDATE_RE.search(txt)
        if m:
            return None, "%s R%s" % (m.group(1), m.group(2))
    return None, None


def version_key(home):
    """排序用：版本号越大越优先；没有版本号的排最后。"""
    code, _ = version_from_path(home)
    if not code:
        return (0, 0)
    m = re.match(r"v(\d{2})(\d)$", code)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


# ---------------------------------------------------------------- 校验

def is_chemkin_home(p):
    """只认可执行文件存在，不认目录名。"""
    if not p or not os.path.isdir(p):
        return False
    b = os.path.join(p, "bin")
    if not os.path.isdir(b):
        return False
    if os.path.isfile(os.path.join(b, "CKPreProcess.exe")):
        return True
    try:
        return any(f.lower().startswith("ckreactor") and f.lower().endswith(".exe")
                   for f in os.listdir(b))
    except OSError:
        return False


# ---------------------------------------------------------------- 候选来源

def _drives():
    return [d + ":\\" for d in string.ascii_uppercase if os.path.exists(d + ":\\")]


def _ansys_roots():
    """各盘的 ANSYS 安装根（大小写/空格差异都覆盖）。"""
    subs = ["Program Files\\ANSYS Inc", "Program Files\\Ansys Inc",
            "Program Files (x86)\\ANSYS Inc", "ANSYS Inc", "ANSYS"]
    for d in _drives():
        for s in subs:
            yield os.path.join(d, s)


def _env_candidates():
    for k in ENV_KEYS:
        v = os.environ.get(k)
        if v:
            yield v, "env:" + k
    for k, v in os.environ.items():
        m = AWP_RE.match(k)
        if m and v:
            yield os.path.join(v, "reaction"), "env:" + k
            yield v, "env:" + k
    for k, v in os.environ.items():
        m = ANSYS_DIR_RE.match(k)
        if m and v:
            # ...\v261\ANSYS → 上两级才是 ...\v261
            yield os.path.dirname(os.path.dirname(v.rstrip("\\/"))), "env:" + k


def _registry_candidates():
    try:
        import winreg
    except ImportError:
        return
    keys = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, sub in keys:
        try:
            root = winreg.OpenKey(hive, sub)
        except OSError:
            continue
        for i in range(4096):
            try:
                name = winreg.EnumKey(root, i)
            except OSError:
                break
            try:
                k = winreg.OpenKey(root, name)
                disp = winreg.QueryValueEx(k, "DisplayName")[0]
            except OSError:
                continue
            if "chemkin" not in str(disp).lower():
                continue
            try:
                loc = winreg.QueryValueEx(k, "InstallLocation")[0]
            except OSError:
                continue
            if loc:
                yield loc, "registry:" + str(disp)


def expand_under(root):
    """<root>\\v*\\reaction\\chemkin* 以及 <root>\\v*\\reaction 本身。"""
    pats = [os.path.join(root, "v*", "reaction", "chemkin*"),
            os.path.join(root, "v*", "reaction", "chemkin"),
            os.path.join(root, "chemkin*"),
            os.path.join(root, "reaction", "chemkin*")]
    for p in pats:
        for hit in glob.glob(p):
            yield hit


def deep_search(root, max_depth=5):
    """在指定目录里按深度找 bin\\CKPreProcess.exe。"""
    root = os.path.abspath(root)
    base = root.rstrip("\\/").count(os.sep)
    for dirpath, dirnames, filenames in os.walk(root):
        if dirpath.count(os.sep) - base > max_depth:
            dirnames[:] = []
            continue
        if "CKPreProcess.exe" in filenames:
            yield os.path.dirname(dirpath) if os.path.basename(dirpath).lower() == "bin" else dirpath


# ---------------------------------------------------------------- 主查询

def find_all(deep=None):
    """返回 [{home, version, source}]，按版本从新到旧。"""
    seen, out = set(), []

    def add(p, src):
        if not p:
            return
        p = os.path.normpath(os.path.abspath(p))
        key = os.path.normcase(p)          # Windows 大小写不敏感，去重要用 normcase
        if key in seen or not is_chemkin_home(p):
            return
        seen.add(key)
        out.append({"home": p, "version": version_of(p)[1] or "未知版本", "source": src})

    for p, src in _env_candidates():
        add(p, src)
        for hit in expand_under(p):
            add(hit, src + "/glob")

    for root in _ansys_roots():
        for hit in expand_under(root):
            add(hit, "scan:" + root)

    for p, src in _registry_candidates():
        add(p, src)
        for hit in expand_under(p):
            add(hit, src + "/glob")

    if deep:
        for hit in deep_search(deep):
            add(hit, "deep:" + os.path.abspath(deep))

    out.sort(key=lambda d: version_key(d["home"]), reverse=True)
    return out


def find_home(explicit=None):
    """给脚本用：显式优先，其次环境变量，最后自动扫描里版本最新的那个。"""
    if explicit:
        return explicit if is_chemkin_home(explicit) else None
    env = os.environ.get("CHEMKIN_HOME")
    if env and is_chemkin_home(env):
        return env
    allc = find_all()
    return allc[0]["home"] if allc else None


def describe(home):
    """体检信息，供 ck_doctor / 文档复用。"""
    bin_dir = os.path.join(home, "bin")
    exes = []
    try:
        exes = sorted(f for f in os.listdir(bin_dir)
                      if f.lower().startswith("ckreactor") and f.lower().endswith(".exe"))
    except OSError:
        pass
    code, label = version_of(home)
    return {
        "home": home,
        "version_code": code,
        "version": label or "未知版本",
        "bin": bin_dir,
        "env_setup": os.path.join(bin_dir, "run_chemkin_env_setup.bat"),
        "env_setup_ok": os.path.isfile(os.path.join(bin_dir, "run_chemkin_env_setup.bat")),
        "dtd": os.path.join(home, "data", "chemkindata.dtd"),
        "dtd_ok": os.path.isfile(os.path.join(home, "data", "chemkindata.dtd")),
        "registry_csv": os.path.join(home, "data", "ReactorModels.csv"),
        "registry_csv_ok": os.path.isfile(os.path.join(home, "data", "ReactorModels.csv")),
        "reactor_exe_count": len(exes),
        "samples": os.path.join(home, "samples"),
        "samples_ok": os.path.isdir(os.path.join(home, "samples")),
    }


def main():
    ap = argparse.ArgumentParser(description="定位 Chemkin 安装（不写死路径）")
    ap.add_argument("--find", action="store_true", help="列出所有找到的安装")
    ap.add_argument("--check", action="store_true", help="只体检选中的安装")
    ap.add_argument("--deep", help="在该目录里深挖 bin\\CKPreProcess.exe")
    ap.add_argument("--home", help="直接指定安装根（含 bin/ 的那层）")
    ap.add_argument("--json", help="结果写入该 JSON 文件")
    a = ap.parse_args()

    if a.home:
        if not is_chemkin_home(a.home):
            print("不是有效的 Chemkin 安装根（缺 bin\\CKPreProcess.exe）：", a.home)
            sys.exit(2)
        home = a.home
        found = [{"home": home, "version": version_of(home)[1] or "未知版本",
                  "source": "--home"}]
    else:
        found = find_all(deep=a.deep)
        home = found[0]["home"] if found else None

    if a.find or not home:
        if not found:
            print("没找到 Chemkin 安装。可以：")
            print("  1) python ck_env.py --home \"<...>\\v261\\reaction\\chemkin.win64\"")
            print("  2) 设环境变量 CHEMKIN_HOME 指向同一目录")
            print("  3) python ck_env.py --deep \"D:\\Program Files\"")
            sys.exit(2)
        print("找到 %d 个 Chemkin 安装（版本从新到旧）：" % len(found))
        for d in found:
            print("  [%s] %-14s  %s" % (d["version"], d["home"], d["source"]))

    info = describe(home)
    print("\n当前使用：%s（%s）" % (info["home"], info["version"]))
    print("  env setup :", "OK" if info["env_setup_ok"] else "缺失")
    print("  dtd       :", info["dtd"] if info["dtd_ok"] else "缺失")
    print("  反应器 exe:", info["reactor_exe_count"], "个")
    print("  样例目录  :", "有" if info["samples_ok"] else "无")

    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"found": found, "selected": info}, f, ensure_ascii=False, indent=2)
        print("已写", a.json)


if __name__ == "__main__":
    main()
