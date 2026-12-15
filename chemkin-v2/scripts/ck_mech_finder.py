# -*- coding: utf-8 -*-
"""机理获取器：目录里挑一个 → 能直连就下 → 不能直连给链接 → 下完体检能不能用。

三个阶段，对应三种现实情况：

  1) 已知机理（内置目录）：`--catalog` 看清单，`--target "甲烷点火延迟"` 让它推荐
  2) 有 URL：`--get <url>` 直接下载（zip/tar.gz 自动解开）
  3) 拿到手了：`--inspect <dir>` 体检——物种数/反应数/热力学覆盖率/ASCII，
     并给出可以直接粘的 ck_prep 命令

设计原则：
  * **下载成功 ≠ 能用**。官方站点给的压缩包里常混着 Cantera yaml、Fluent 的 .cas、
    别的版本的热力学；`--inspect` 只认能解析出 SPECIES/REACTIONS 的文本。
  * **不绕过任何注册**。需要填表/接受协议的站点，只打印链接和该点哪几个文件。
  * 每次成功下载都写 `MECH_SOURCE.txt`（URL、时间、大小、sha256 前 16 位），
    算例要可复现，来源不能靠记忆。

命令行:
  python ck_mech_finder.py --catalog
  python ck_mech_finder.py --target "甲烷 点火延迟 1 atm"
  python ck_mech_finder.py --get gri30 --out mech/gri30
  python ck_mech_finder.py --get https://example.org/mech.zip --out mech/x
  python ck_mech_finder.py --inspect mech/gri30
"""
import argparse, hashlib, json, os, re, shutil, sys, tarfile, time, urllib.parse, urllib.request, zipfile

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) chemkin-runner/1.0"
KIN_EXT = (".cki", ".mech", ".inp", ".gas", ".chem", ".dat", ".ck")
TH_EXT = (".ckt", ".therm", ".thermo", ".dat")
TR_EXT = (".tran", ".tra", ".dat")

# ------------------------------------------------------------------ 目录
# access: direct=可直接 HTTP 下载；repo=公开仓库打包；manual=需在网页上选文件/注册
CATALOG = [
    dict(
        id="gri30", name="GRI-Mech 3.0", species=53, reactions=325,
        fuels="CH4 / 天然气 / C1-C2", good_for=["甲烷点火延迟", "层流火焰速度", "NOx(热力型)", "合成气", "燃烧基础验证"],
        access="direct", landing="http://combustion.berkeley.edu/gri_mech/version30/text30.html",
        note="最常用的入门机理。不含 PAH、不含低温化学，别拿它算自燃/爆震/碳烟。",
        files=[("kinetics", "grimech30.dat", "http://combustion.berkeley.edu/gri_mech/version30/files30/grimech30.dat"),
               ("thermo", "thermo30.dat", "http://combustion.berkeley.edu/gri_mech/version30/files30/thermo30.dat"),
               ("transport", "transport.dat", "http://combustion.berkeley.edu/gri_mech/version30/files30/transport.dat")],
    ),
    dict(
        id="aramco3", name="AramcoMech 3.0", species=581, reactions=3037,
        fuels="C1-C4 烃 + 含氧燃料（甲醇/乙醇/DME/丁酮…）", good_for=["点火延迟", "RCM/激波管", "低温氧化", "含氧燃料"],
        access="direct", landing="https://c3.nuigalway.ie/combustionchemistrycentre/mechanismdownloads/",
        note="低温化学齐全，适合压燃/自燃与激波管。581 物种必带 REACTIONS MAXSP，ck_fix_mech.py --maxsp 会自动算。",
        files=[("kinetics", "AramcoMech3.0.MECH",
                "https://www.universityofgalway.ie/media/researchcentres/combustionchemistrycentre/files/mechanismdownloads/aramcomech30/AramcoMech3.0.MECH"),
               ("thermo", "ARAMCOMECH30.THERM",
                "https://www.universityofgalway.ie/media/researchcentres/combustionchemistrycentre/files/mechanismdownloads/aramcomech30/ARAMCOMECH30.THERM"),
               ("transport", "AramcoMech3.0.TRAN",
                "https://www.universityofgalway.ie/media/researchcentres/combustionchemistrycentre/files/mechanismdownloads/aramcomech30/AramcoMech3.0.TRAN")],
    ),
    dict(
        id="c0c1nox", name="C0-C1 NOx (Galway)", species=None, reactions=None,
        fuels="H2 / CO / CH4 + NOx", good_for=["NOx", "合成气", "氢燃烧", "小型快速验证"],
        access="direct", landing="https://c3.nuigalway.ie/combustionchemistrycentre/mechanismdownloads/",
        note="体积小、跑得快，适合先验证链路再上大机理。",
        files=[("kinetics", "C0-C1_NOx.MECH",
                "https://www.universityofgalway.ie/media/researchcentres/combustionchemistrycentre/files/mechanismdownloads/hydrogen-nox/C0-C1_NOx.MECH"),
               ("thermo", "C0-C1_NOx.THERM",
                "https://www.universityofgalway.ie/media/researchcentres/combustionchemistrycentre/files/mechanismdownloads/hydrogen-nox/C0-C1_NOx.THERM"),
               ("transport", "C0-C1_NOx.TRAN",
                "https://www.universityofgalway.ie/media/researchcentres/combustionchemistrycentre/files/mechanismdownloads/hydrogen-nox/C0-C1_NOx.TRAN")],
    ),
    dict(
        id="creck", name="CRECK Modeling 全家族", species=None, reactions=None,
        fuels="H2/CH4/PAH/NOx/生物柴油/柴油/航空煤油/生物质热解",
        good_for=["PAH", "碳烟前驱体", "生物柴油", "柴油", "航空煤油", "热解", "详细机理"],
        access="repo", landing="https://www.creckmodeling.polimi.it/kinetics-mechanisms/",
        repo="CRECKMODELING/Kinetic-Mechanisms", branch="main",
        zip="https://codeload.github.com/CRECKMODELING/Kinetic-Mechanisms/zip/refs/heads/main",
        note="GitHub 官方仓库。用 --path 指到具体方案目录（如 Gas-Phase/CoreMechanism_C0-C4/SYNGAS_21_62），"
             "只下那几个 .CKI/.CKT/.TRAN，不会拉整仓。",
    ),
    dict(
        id="llnl", name="LLNL 详细机理库", species=None, reactions=None,
        fuels="正庚烷/异辛烷/十二烷/甲苯/甲基酯（生物柴油）/碳酸酯…",
        good_for=["柴油", "汽油替代物", "生物柴油", "PAH", "大分子烃"],
        access="manual", landing="https://combustion.llnl.gov/mechanisms",
        note="每个机理页面上有 3 个 CHEMKIN 文件链接（热力学/动力学/输运），浏览器点开即可下；无注册。",
    ),
    dict(
        id="nuig", name="NUIGMech 1.1 / AramcoMech 2.0（Galway 其他机理）", species=None, reactions=None,
        fuels="C1-C4、醇类、烯烃、醚类", good_for=["点火延迟", "含氧燃料", "醇类"],
        access="manual", landing="https://c3.nuigalway.ie/combustionchemistrycentre/mechanismdownloads/",
        note="页面上按燃料分组，直接点 .MECH / .THERM / .TRAN 三个文件；无注册。",
    ),
]

TARGET_ROUTES = [
    (("点火", "滞燃", "ignition", "自燃", "压燃", "hcci", "rcm"), ["aramco3", "gri30", "nuig"]),
    (("火焰速度", "层流", "flame", "premix", "本生", "燃烧速度"), ["gri30", "aramco3"]),
    (("pah", "碳烟", "soot", "苯", "萘", "芘", "多环"), ["creck"]),
    (("nox", "氮氧化物", "no形成"), ["c0c1nox", "gri30", "creck"]),
    (("生物柴油", " biodiesel", "甲酯", "甲基酯", "柴油", "diesel", "航空煤油", "jet"), ["creck", "llnl"]),
    (("氢", "h2", "合成气", "syngas", "co燃烧"), ["c0c1nox", "gri30", "creck"]),
    (("氨", "nh3", "甲醇", "乙醇", "醇"), ["aramco3", "nuig", "creck"]),
    (("热解", "pyrolysis", "生物质", "biomass"), ["creck"]),
]


# ------------------------------------------------------------------ 下载
def _req(url, timeout=60, headers=None):
    h = {"User-Agent": UA}
    h.update(headers or {})
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout)


def download(url, dst, timeout=120, retries=2, max_mb=None, quiet=False):
    """带进度、带体积上限。先写 .part，成功才改名——半截文件不会被当成下好了。"""
    last = None
    for i in range(retries + 1):
        part = dst + ".part"
        try:
            with _req(url, timeout) as r:
                total = int(r.headers.get("Content-Length") or 0)
                if max_mb and total and total > max_mb * 1024 * 1024:
                    raise RuntimeError("文件 %s 约 %.1f MB，超过 --max-mb %s；改用手动下载"
                                       % (os.path.basename(dst), total / 1024 / 1024, max_mb))
                got, mark = 0, time.time()
                with open(part, "wb") as f:
                    while True:
                        chunk = r.read(1 << 16)
                        if not chunk:
                            break
                        f.write(chunk)
                        got += len(chunk)
                        if not quiet and time.time() - mark > 3:
                            print("    ... %.1f MB%s" % (got / 1048576,
                                                         " / %.1f MB" % (total / 1048576) if total else ""))
                            mark = time.time()
            os.replace(part, dst)
            return os.path.getsize(dst)
        except Exception as e:          # 网络抖动/临时 5xx 才重试
            last = e
            try:
                os.remove(part)
            except OSError:
                pass
            if isinstance(e, RuntimeError) or i >= retries:
                break
            time.sleep(2 + 2 * i)
    raise RuntimeError("下载失败 %s：%s" % (url, last))


# ---------------------------------------------------------------- GitHub 仓库
def gh_tree(repo, branch, timeout=60):
    url = "https://api.github.com/repos/%s/git/trees/%s?recursive=1" % (repo, branch)
    with _req(url, timeout, {"Accept": "application/vnd.github+json"}) as r:
        data = json.load(r)
    return data.get("tree") or []


def gh_quote(path):
    return "/".join(urllib.parse.quote(seg) for seg in path.split("/"))


def gh_fetch(repo, branch, prefix, outdir, timeout=120, max_mb=None):
    """只取 prefix 下的文件；逐个走 CDN（比整仓 zip 快得多），CDN 失败退回 raw。"""
    tree = gh_tree(repo, branch, timeout)
    blobs = [t for t in tree
             if t.get("type") == "blob" and t["path"].startswith(prefix.rstrip("/") + "/")]
    if not blobs:
        # 允许 prefix 本身是文件
        blobs = [t for t in tree if t.get("type") == "blob" and t["path"] == prefix]
    if not blobs:
        print("  仓库里没有这个路径：%s" % prefix)
        return None
    total = sum(t.get("size") or 0 for t in blobs)
    print("  命中 %d 个文件，共 %.2f MB" % (len(blobs), total / 1048576))
    if max_mb and total > max_mb * 1024 * 1024:
        print("  超过 --max-mb %s，放弃自动下载。可用 --path 缩小范围，或手动取。" % max_mb)
        return None

    entries = []
    for t in blobs:
        rel = t["path"][len(prefix.rstrip("/")) + 1:] if t["path"] != prefix else os.path.basename(prefix)
        dst = os.path.join(outdir, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(dst) or outdir, exist_ok=True)
        tries = [
            "https://cdn.jsdelivr.net/gh/%s@%s/%s" % (repo, branch, gh_quote(t["path"])),
            "https://raw.githubusercontent.com/%s/%s/%s" % (repo, branch, gh_quote(t["path"])),
        ]
        ok = False
        for u in tries:
            try:
                size = download(u, dst, timeout, retries=0, quiet=True, max_mb=max_mb)
                ok = True
                break
            except Exception:
                continue
        if not ok:
            print("    跳过（两个源都失败）：%s" % rel)
            continue
        entries.append(dict(role=os.path.splitext(rel)[1].lstrip(".").lower() or "file",
                            url=tries[0], size=size, sha16=sha16(dst)))
        print("    %-52s %9d B" % (rel[-52:], size))
    if entries:
        write_source(outdir, entries)
    return entries


def gh_overview(repo, branch, timeout=60):
    """没给 --path 时，把仓库结构打出来让人挑，而不是闷头下整仓。"""
    tree = gh_tree(repo, branch, timeout)
    dirs = {}
    for t in tree:
        if t.get("type") != "blob":
            continue
        parts = t["path"].split("/")
        for d in range(1, min(len(parts), 4)):
            key = "/".join(parts[:d])
            dirs[key] = dirs.get(key, 0) + (t.get("size") or 0)
    print("仓库 %s（%d 个文件）的目录与体积：" % (repo, len(tree)))
    for k in sorted(dirs):
        if k.count("/") <= 1:
            print("  %-58s %7.2f MB" % (k, dirs[k] / 1048576))
    print("\n用 --path 指定到具体方案目录，只下那几个文件，例如：")
    print('  python scripts/ck_mech_finder.py --get %s --path "Gas-Phase/CoreMechanism_C0-C4/SYNGAS_21_62" --out mech/syngas'
          % "creck")


def sha16(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def extract(archive, outdir):
    """zip / tar.gz 都解开，返回解出的顶层条目列表。"""
    os.makedirs(outdir, exist_ok=True)
    before = set(os.listdir(outdir))
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as z:
            z.extractall(outdir)
    elif tarfile.is_tarfile(archive):
        with tarfile.open(archive) as t:
            t.extractall(outdir)
    else:
        return []
    return sorted(set(os.listdir(outdir)) - before)


def write_source(dirpath, entries):
    p = os.path.join(dirpath, "MECH_SOURCE.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write("# 机理来源记录（ck_mech_finder.py 生成，算例复现用）\n")
        f.write("# 下载时间: %s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
        for e in entries:
            f.write("%-10s %12d B  sha256:%s  %s\n" % (e["role"], e["size"], e["sha16"], e["url"]))
    return p


# ------------------------------------------------------------------ 体检
def read_text(path, limit=8 << 20):
    with open(path, "rb") as f:
        raw = f.read(limit)
    return raw.decode("latin-1"), raw


def parse_species(text):
    m = re.search(r"^[ \t]*(?:SPECIES|SPEC)\b(.*?)^[ \t]*END\b", text, re.S | re.M | re.I)
    if not m:
        return []
    # 只按空白切：物种名可以含逗号（C3H51-2,3OOH），但不能含空格
    toks = re.split(r"\s+", m.group(1).strip())
    out = []
    for t in toks:
        t = t.split("!")[0].strip()
        if t and t.upper() not in ("END", "SPECIES", "SPEC"):
            out.append(t)
    return out


def count_reactions(text):
    m = re.search(r"^[ \t]*(?:REACTIONS?|REAC)\b[^\n]*\n(.*?)^[ \t]*END\b", text, re.S | re.M | re.I)
    block = m.group(1) if m else text
    skip = re.compile(r"^(LOW|HIGH|TROE|SRI|CHEB|PLOG|REV|DUP|DUPLICATE|FORD|RORD|UNITS|ELEMENTS|SPECIES|THERMO|END)\b", re.I)
    n = 0
    for ln in block.splitlines():
        s = ln.strip()
        if not s or s.startswith("!"):
            continue
        if skip.match(s):
            continue
        if not re.search(r"<=>|=>|=", s):
            continue
        # 反应行：等号后面至少还有两个数值（A, b, Ea）；纯注释/单位行排除
        rhs = re.split(r"<=>|=>|=", s, maxsplit=1)[-1]
        nums = re.findall(r"[-+]?\d*\.?\d+(?:[EeDd][-+]?\d+)?", rhs)
        if len(nums) >= 2:
            n += 1
    return n


def parse_thermo_species(text):
    """THERMO 段按 4 行一组取物种名（前 18 字符）。"""
    if "THERMO" not in text.upper():
        return []
    lines = text.splitlines()
    i = next((k for k, l in enumerate(lines) if l.strip().upper().startswith("THERMO")), None)
    if i is None:
        return []
    body = [l for l in lines[i + 1:] if l.strip() and not l.lstrip().startswith("!")]
    while body and re.fullmatch(r"[\d\.\sEe+\-]+", body[0]):
        body.pop(0)
    names = []
    for k in range(0, len(body) - 3, 4):
        head = body[k][:18].strip()
        if not head:
            continue
        nm = head.split()[0]
        if re.fullmatch(r"[A-Za-z0-9\(\)\*\+\-,\.#]+", nm):
            names.append(nm)
    return names


def looks_like_thermo(text):
    return "THERMO" in text.upper() and len(parse_thermo_species(text)) > 0


def looks_like_transport(text):
    """输运库没有表头，靠形态认：物种名 + 序号（整数或小数）+ 4~6 个参数列。"""
    head = text[:200000]
    if re.search(r"^\s*!VERSION", head, re.M | re.I):
        return True
    rows = re.findall(r"^[A-Za-z0-9\(\)\*\+\-,\.]+\s+[-+]?\d+(?:\.\d+)?\s+[-+]?\d+\.\d{2,}",
                      head, re.M)
    return len(rows) >= 8


def looks_like_kinetics(path, text):
    up = text[:400000].upper()
    if "REACTIONS" in up and "SPECIES" in up:
        return True
    if re.search(r"^[ \t]*SPECIES\b", up, re.M) and re.search(r"<=>|=>", text[:400000]):
        return True
    return False


def inspect(directory, verbose=True):
    kinetics, thermo, transport, others = [], [], [], []
    for root, dirs, files in os.walk(directory):
        if os.path.basename(root).startswith("."):
            dirs[:] = []
            continue
        depth = root[len(os.path.abspath(directory)):].count(os.sep)
        if depth > 3:
            dirs[:] = []
            continue
        for fn in files:
            p = os.path.join(root, fn)
            try:
                if os.path.getsize(p) > 60 << 20:
                    continue
                text, raw = read_text(p)
            except OSError:
                continue
            low = fn.lower()
            if low.endswith((".zip", ".tar", ".gz", ".yaml", ".yml", ".pdf", ".exe", ".dll")):
                others.append((p, "跳过（非文本/非机理格式）"))
                continue
            nonascii = sum(1 for b in raw[:1 << 20] if b > 127)
            if looks_like_kinetics(p, text):
                kinetics.append((p, text, nonascii))
                continue
            if looks_like_thermo(text):
                thermo.append((p, text))
                continue
            if looks_like_transport(text):
                transport.append((p, text))
                continue
            if low.endswith(KIN_EXT + TH_EXT + TR_EXT):
                others.append((p, "扩展名像机理但内容不符（可能是别的软件格式）"))

    kin = None
    if kinetics:
        kin = max(kinetics, key=lambda t: len(parse_species(t[1])) or 0)
    sp = parse_species(kin[1]) if kin else []
    rx = count_reactions(kin[1]) if kin else 0
    th_names = []
    th = None
    if thermo:
        th = max(thermo, key=lambda t: len(parse_thermo_species(t[1])))
        th_names = parse_thermo_species(th[1])

    missing = []
    if sp and th_names:
        have = {n.upper() for n in th_names}
        missing = [s for s in sp if s.upper() not in have]

    info = dict(directory=os.path.abspath(directory), kinetics=None, species=len(sp),
                reactions=rx, thermo=None, thermo_species=len(th_names),
                transport=None, missing_thermo=missing[:20], missing_thermo_count=len(missing),
                nonascii=(kin[2] if kin else 0),
                files=dict(kinetics=[p for p, _, _ in kinetics],
                           thermo=[p for p, _ in thermo],
                           transport=[p for p, _ in transport],
                           other=[p for p, _ in others]))
    if kin:
        info["kinetics"] = kin[0]
    if th:
        info["thermo"] = th[0]
    if transport:
        info["transport"] = max(transport, key=lambda t: os.path.getsize(t[0]))[0]

    if verbose:
        print("机理体检：%s" % info["directory"])
        print("  动力学   : %s" % (info["kinetics"] or "未找到"))
        print("  物种数   : %d" % info["species"])
        print("  反应数   : %d" % info["reactions"])
        print("  热力学   : %s（%d 个物种）" % (info["thermo"] or "未找到", info["thermo_species"]))
        print("  输运     : %s" % (info["transport"] or "无（只有火焰/对冲/通道类需要）"))
        if info["nonascii"]:
            print("  警告     : 动力学文件含 %d 个非 ASCII 字节，预处理前先清洗" % info["nonascii"])
        if missing:
            print("  警告     : %d 个物种缺热力学数据：%s%s"
                  % (len(missing), ", ".join(missing[:8]), " …" if len(missing) > 8 else ""))
        for p, why in others[:5]:
            print("  忽略     : %s（%s）" % (os.path.basename(p), why))
        if info["kinetics"] and info["thermo"] and not missing:
            print("\n可用。下一步：")
            print('  python scripts/ck_prep.py --chem "%s" --therm "%s"%s --name mech --work prep_mech'
                  % (info["kinetics"], info["thermo"],
                     (' --trans "%s" --transport-fit' % info["transport"]) if info["transport"] else ""))
            print("判据是 <work>/mech_gas.out 里出现 NO ERRORS FOUND ON INPUT，不是 exit=0。")
        elif not info["kinetics"]:
            print("\n没有可用的 CHEMkin 动力学文件。若这是 Cantera 的 .yaml/.cti，本技能不接（需要真 CHEMKIN 机理）。")
        elif not info["thermo"]:
            print("\n缺热力学文件，预处理会报 species has no thermodynamic data。去来源补 .CKT/.THERM。")
        if os.path.isfile(os.path.join(directory, "MECH_SOURCE.txt")):
            print("\n来源记录：")
            for ln in open(os.path.join(directory, "MECH_SOURCE.txt"), encoding="utf-8").read().splitlines()[2:]:
                print("  " + ln)
    return info


# ------------------------------------------------------------------ 获取
def get(item, outdir, timeout, path=None, max_mb=None):
    os.makedirs(outdir, exist_ok=True)
    entries = []
    if item["access"] == "direct":
        for role, name, url in item["files"]:
            dst = os.path.join(outdir, name)
            size = download(url, dst, timeout, max_mb=max_mb)
            entries.append(dict(role=role, url=url, size=size, sha16=sha16(dst)))
            print("  下载 %-9s %8d B  %s" % (role, size, name))
        write_source(outdir, entries)
        print("\n来源：%s" % item["landing"])
        print("注意：%s" % item.get("note", ""))
        return inspect(outdir)

    if item["access"] == "repo":
        repo, branch = item.get("repo"), item.get("branch", "main")
        if repo:
            try:
                if not path:
                    print("  这是整仓（含多套方案）。先看结构再挑：\n")
                    gh_overview(repo, branch, timeout)
                    return dict(directory=os.path.abspath(outdir), repo=True, need_path=True)
                print("  从 %s@%s 取 %s" % (repo, branch, path))
                ent = gh_fetch(repo, branch, path, outdir, timeout, max_mb)
                if ent:
                    print("\n来源：https://github.com/%s/tree/%s/%s" % (repo, branch, path))
                    print("注意：%s" % item.get("note", ""))
                    return inspect(outdir)
                print("  逐个下载没成功，退回整仓打包（可能很慢）…")
            except Exception as e:
                print("  GitHub API 不可用（%s），退回整仓打包…" % e)

        tmp = os.path.join(outdir, "_repo.zip")
        print("  下载仓库包 %s" % item["zip"])
        size = download(item["zip"], tmp, timeout, max_mb=max_mb)
        tops = extract(tmp, outdir)
        try:
            os.remove(tmp)
        except OSError:
            pass
        print("  解出 %d 个顶层条目：%s" % (len(tops), ", ".join(tops[:8])))
        print("\n这是整仓，不是单个机理。到子目录里挑燃料，然后：")
        print('  python scripts/ck_mech_finder.py --inspect "<子目录>"')
        write_source(outdir, [dict(role="repo", url=item["zip"], size=size, sha16="(目录)")])
        return dict(directory=os.path.abspath(outdir), repo=True, top=tops)

    # manual
    print("这个源需要人工点两下（无注册，但路径不能硬拼）：")
    print("  打开 : %s" % item["landing"])
    print("  下载 : %s" % item.get("note", "动力学 + 热力学（+ 输运）三个文件"))
    print("  放好 : 放到一个目录，然后运行")
    print("         python scripts/ck_mech_finder.py --inspect \"<那个目录>\"")
    return None


def get_url(url, outdir, timeout, max_mb=None):
    os.makedirs(outdir, exist_ok=True)
    name = os.path.basename(url.split("?")[0]) or "download.bin"
    dst = os.path.join(outdir, name)
    print("  下载 %s" % url)
    size = download(url, dst, timeout)
    print("  %8d B  %s" % (size, name))
    if zipfile.is_zipfile(dst) or tarfile.is_tarfile(dst):
        tops = extract(dst, outdir)
        print("  解出 %d 个顶层条目" % len(tops))
        try:
            os.remove(dst)
        except OSError:
            pass
    write_source(outdir, [dict(role="url", url=url, size=size, sha16="(见文件)")])
    return inspect(outdir)


# ------------------------------------------------------------------ 推荐
def recommend(target):
    t = target.lower()
    picks, why = [], []
    for keys, ids in TARGET_ROUTES:
        if any(k.lower() in t for k in keys):
            for i in ids:
                if i not in picks:
                    picks.append(i)
                    why.append((i, keys[0]))
    if not picks:
        picks = ["gri30", "aramco3", "creck"]
        why = [(i, "无明确匹配，给通用三档") for i in picks]
    print("目标：%s\n" % target)
    for i, k in why:
        item = next(x for x in CATALOG if x["id"] == i)
        print("  %-9s %-28s  %s" % (i, item["name"], item.get("note", "")))
        print("            %s" % item["landing"])
    print("\n拿法：python scripts/ck_mech_finder.py --get <id> --out mech/<id>")
    print("找不到想要的？按下面句式搜，再 --get <url>：")
    print('  "<燃料> detailed mechanism CHEMKIN ignition delay filetype:zip"')
    print('  "<燃料> mechanism site:combustion.llnl.gov OR site:creckmodeling.polimi.it"')


def main():
    ap = argparse.ArgumentParser(description="机理获取与体检（下载失败不伪造文件）")
    ap.add_argument("--catalog", action="store_true", help="列出内置机理目录")
    ap.add_argument("--target", help="用一句话描述目标实验，给出推荐机理")
    ap.add_argument("--get", help="机理 id（如 gri30）或直接给 URL")
    ap.add_argument("--path", help="仓库型机理的子目录，如 Gas-Phase/CoreMechanism_C0-C4/SYNGAS_21_62")
    ap.add_argument("--out", help="下载/解压目录")
    ap.add_argument("--inspect", help="体检某目录里拿到的机理文件")
    ap.add_argument("--json", help="把结果写到该 JSON 文件")
    ap.add_argument("--timeout", type=int, default=120, help="单个文件下载超时秒数")
    ap.add_argument("--max-mb", type=float, help="自动下载体积上限；超过就只给链接不硬下")
    a = ap.parse_args()

    if a.catalog:
        print("%-9s %-30s %-7s %-7s %s" % ("id", "名称", "物种", "反应", "获取方式"))
        for it in CATALOG:
            print("%-9s %-30s %-7s %-7s %s" % (it["id"], it["name"], it.get("species") or "-",
                                               it.get("reactions") or "-", it["access"]))
            print("          %s" % it["landing"])
        print("\n--get <id> 直接用；access=manual 的会打印链接让你手点。")
        return 0

    if a.target:
        recommend(a.target)
        return 0

    if a.get:
        item = next((x for x in CATALOG if x["id"] == a.get.lower()), None)
        outdir = a.out or os.path.join("mech", a.get if item else "download")
        if item:
            print("获取 %s（%s）" % (item["name"], item["access"]))
            info = get(item, outdir, a.timeout, path=a.path, max_mb=a.max_mb)
        else:
            if not re.match(r"^https?://", a.get):
                print("既不是内置 id，也不是 http(s) 链接：%r" % a.get)
                print("用 --catalog 看 id，或 --target \"<目标>\" 让它推荐。")
                return 2
            info = get_url(a.get, outdir, a.timeout, max_mb=a.max_mb)
        if a.json and info:
            with open(a.json, "w", encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False, indent=2)
        if info and info.get("need_path"):
            return 3
        return 0 if info and info.get("kinetics") else (3 if info is None else 1)

    if a.inspect:
        if not os.path.isdir(a.inspect):
            print("目录不存在：%s" % a.inspect)
            return 2
        info = inspect(a.inspect)
        if a.json:
            with open(a.json, "w", encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False, indent=2)
        return 0 if (info["kinetics"] and info["thermo"] and not info["missing_thermo_count"]) else 1

    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
