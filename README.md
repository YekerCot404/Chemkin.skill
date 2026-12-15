# chemkin-v2(我不小心开branches里面了)

**让 AI 真正会用你机器上的 ANSYS Chemkin —— 不是查文档、不是猜参数、不是用 Cantera 冒充。**

An agent skill that drives a **real** ANSYS Chemkin installation on Windows: it locates the install,
preprocesses mechanisms, runs reactor executables, and parses the actual `.out` files.
No surrogate kinetics libraries, no fabricated numbers.

---

## 它解决什么问题

跟 AI 说「帮我算这个机理在 1500 K、30 atm 下的点火延迟」，常见结果有两种：编一个数，或者写一段 Cantera 代码。
这个 skill 的立场是——**只有 Chemkin 自己算出来的数才算数**。

为此它把 Chemkin 那些没人写进文档的坑都固化成了代码和检查项：

- 反应器 exe 必须先 `CALL run_chemkin_env_setup.bat`，否则缺 DLL（退出码 `-1073741515`）
- `.inp` 必须是单个 CRLF + ASCII；`\r\r\n` 会伪装成"路径错误"（`Failure on C Open Gas-phase Kinetics input`）
- `TIME` 单位就是秒，`REACTIONS  MAXSP=n` 必须写在 `REACTIONS` 行（否则大机理静默丢反应还报 `NO ERRORS`）
- 激波管关键字是 `P1A/P2A/P3A` + `ISHK/RSHK/ZNDC/ISKB`，写 `P1` 直接非法
- 解析 `.out` 要认四种完全不同的表格布局（瞬态分块 / 平衡两列 / 稳态物种表 / 激波分页）

## 与机器无关：先定位，再干活

**没有任何路径写死在代码里。** 所有脚本共用 `scripts/ck_env.py`，按下面的顺序找安装：

1. `--home` 参数
2. 环境变量 `CHEMKIN_HOME`
3. ANSYS 自己的 `AWP_ROOT###` / `ANSYS###_DIR`（装过 ANSYS 就有）
4. 各盘符的 `Program Files\ANSYS Inc\v*\reaction\chemkin*`（大小写、`chemkin` / `chemkin.win64` 命名差异都覆盖）
5. 卸载登记表里 `DisplayName` 含 Chemkin 的 `InstallLocation`
6. `--deep <dir>` 兜底搜索

判定标准是 **`bin\CKPreProcess.exe` 是否存在**，不看目录名 —— 所以自定义安装路径、重命名目录也能认出来。
多版本共存时默认用版本号最高的，要旧版本就 `--home` 指定。版本号从 `v261` 这类路径自动推断成 `2026 R1`。

## 支持范围

| 项 | 状态 |
|---|---|
| 操作系统 | Windows（Chemkin 本身只有 Windows 版；Linux 需 Wine，未验证） |
| Chemkin 版本 | **2026 R1 全量实测**；目录布局与调用方式 2019 R1 起通用；关键字方言按版本可能不同，见下 |
| 反应器 | 已实测：closed / equilibrium / psr / pfr，激波 4 种（ISHK / RSHK / ZNDC / ISKB） |
| 机理规模 | 9 物种 ~ 582 物种（含 PAH）全链路验证；1536 物种需正式 license |
| 依赖 | Python 3.8+，**脚本全部只用标准库**；只有出 Excel/图需要 `openpyxl` + `matplotlib` |

未验证的反应器（PREMIX 火焰、OPPDIF、CRESLAF、SPIN、内燃机、多相等）exe 都能调，但关键字方言没跑通，
skill 里明确标注为"未验证"，并提供三条收敛路径（GUI 生成后抄 `.inp`、`ck_keywords.py` 逐词探测、`ck_dll_strings.py` 从 DLL 抽关键字表），**不会假装它们能用**。

## 快速开始

```bash
git clone <this-repo> chemkin-2026-runner
cd chemkin-2026-runner

python scripts/ck_env.py --find        # 1. 找到你的 Chemkin（版本 + 路径）
python tests/selftest.py               # 2. 端到端自检：预处理 → 跑一个 H2 算例 → 解析（约 1 分钟）
python scripts/ck_doctor.py            # 3. 看全貌：40 个反应器哪些 exe 就绪、dtd、依赖
```

`selftest.py` 打印 `PASS` 就说明这条链路在**你这台机器**上通了。它用的是仓库自带的 9 物种 H2 机理，
不碰你自己的机理，也不需要联网。

日常用法（以一个 CRECK 机理的点火延迟为例）：

```bash
# 机理 → 链接文件（判据是 _gas.out 里出现 NO ERRORS FOUND，不是 exit=0）
python scripts/ck_prep.py --chem kinetics.CHEMKIN.CKI --therm thermo.CHEMKIN.CKT \
      --trans TOT2003.TRAN --transport-fit --name mech582 --work prep582

# 跑工况（默认后台，长算例不要前台干等）
python scripts/ck_run.py --reactor closed \
      --template assets/templates/closed_homogeneous.inp \
      --asc prep582/mech582_gas.asc --work runs/T1500_P30 \
      --reac "CH4=0.095,N2=0.752,O2=0.153" --set TEMP=1500 --set PRES=30 --set TIME=2.0E-5

python scripts/ck_run.py --status runs/T1500_P30      # 看 EXITCODE / 早期报错 / 步长
python scripts/ck_parse.py --out runs/T1500_P30/case.out
```

批量扫描用 `ck_batch.py`（多压力 × 多初温），出交付物用 `ck_report.py`（Excel 原生图表 + PNG）。

## 机理从哪来：找得到就下，下不了给链接

用户往往只有目标（"算乙醇点火延迟"），没有机理。`ck_mech_finder.py` 把这件事拆成三档，**下载成功 ≠ 能用**：

```bash
python scripts/ck_mech_finder.py --target "乙醇 点火延迟 20 atm"     # 按目标推荐机理类别
python scripts/ck_mech_finder.py --catalog                           # 内置源：GRI / AramcoMech / CRECK / LLNL / Galway
python scripts/ck_mech_finder.py --get gri30 --out mech/gri30        # 直连：自动下 3 个文件
python scripts/ck_mech_finder.py --get creck \
      --path "Gas-Phase/CoreMechanism_C0-C4/SYNGAS_21_62" --out mech/syngas   # 仓库：只取子目录
python scripts/ck_mech_finder.py --inspect mech/gri30                # 体检 + 直接生成 ck_prep 命令
```

| 情况 | 行为 | 退出码 |
|---|---|---|
| 官方给了稳定文件 URL | 直接下载（失败自动换 CDN / raw 源） | 0 |
| 机理在 GitHub 上 | GitHub API 列文件 + CDN 逐个取，只下 `--path` 那一套 | 0；没给 `--path` 给 3 |
| 需要点网页/选文件/填表 | 打印落地页与该点哪三个文件，让用户手点 | 3 |
| 下到了但缺热力学或缺动力学 | 明确报"不能用"，不硬跑 | 1 |

`--inspect` 检查四件事：有动力学文件、物种数解析得出来、热力学覆盖全部物种、纯 ASCII。
任何一项不过就停下——这四类问题正是预处理报 `species has no thermodynamic data` /
`Failure on C Open Gas-phase Kinetics input` 的真实原因。

每次成功下载都会写 `MECH_SOURCE.txt`（URL、下载时间、大小、sha256 前 16 位），
算例要可复现，机理版本不能靠记忆。

实测样例（本仓库已验证）：GRI-Mech 3.0 → 53 物种/325 反应 → CH4/air 1500 K、10 atm 闭式点火，
`T_end = 2766 K`，`τ_ign = 2.63e-4 s`；AramcoMech 3.0 → 581 物种/3037 反应 → 同工况 `τ_ign = 4.20e-4 s`；
CRECK `SYNGAS_21_62` → 21 物种/62 反应 → 合成气 1200 K，`τ_ign = 9.0e-5 s`。
三套都是下载 → 体检 → 编译 → 真跑出来的数。详见 [references/mechanism-sourcing.md](references/mechanism-sourcing.md)。

## 作为 Agent Skill 使用

本仓库同时是一份可直接加载的技能包（`SKILL.md` 为入口）。把整个目录放进你所用 agent 的 skills 目录即可，例如：

```bash
# 通用做法：放到 agent 读取的 skills 路径下
cp -r chemkin-2026-runner ~/.claude/skills/          # Claude Code
#  其他支持本地 skill 的客户端：放进其 skills 目录
```

之后直接说人话：「用 Chemkin 算这个机理的点火延迟」「帮我看看 Chemkin 装哪了」「这个机理预处理报 product array full 怎么修」，
agent 会按 `SKILL.md` 的第 0 步先定位你的安装，再走预处理 → 运行 → 解析。

## 目录结构

```
chemkin-2026-runner/
├── SKILL.md                  技能入口：路由、四步流程、硬事实表、已验证覆盖
├── scripts/
│   ├── ck_env.py             安装定位（跨版本/跨盘符，所有脚本共用）
│   ├── ck_mech_finder.py     机理获取：源目录、目标推荐、直连下载、仓库按路径取、下完体检
│   ├── ck_doctor.py          环境体检：版本、dtd、40 反应器 exe 状态、依赖
│   ├── ck_prep.py            CKI → .asc（含输运拟合、错误归因）
│   ├── ck_fix_mech.py        机理修：小数补空格、REACTIONS MAXSP=、编码清洗
│   ├── ck_run.py             通用运行器（任意反应器 + 关键字覆盖 + 后台 + 状态）
│   ├── ck_batch.py           多维工况批量扫描
│   ├── ck_parse.py           .out 解析（闭式/平衡/稳态/激波自动分流）
│   ├── ck_report.py          Excel + PNG 交付
│   ├── ck_keywords.py        关键字方言探测（LEGAL/ILLEGAL、缺项清单）
│   └── ck_dll_strings.py     从家族 DLL 抽关键字表
├── assets/templates/         8 个已验证 .inp 模板 + 1 个标注清楚缺项的火焰半成品
├── references/               环境定位、机理获取、机理修法、反应器方言、输出解析、故障对照、数据出处
└── tests/
    ├── selftest.py           端到端冒烟测试
    └── h2/                   9 物种 H2 机理（仅用于自检，版权干净）
```

## 常见问题

**找不到 Chemkin**：先确认你给的是 `...\reaction\chemkin.win64` 而不是 `...\reaction`（判定依据是 `bin\CKPreProcess.exe`）。
还不行就 `python scripts/ck_env.py --deep "D:\Program Files"`。

**`Maximum licensed number of demo users already reached`**：demo 名额被占。结束残留的 `java` / `chemkin` / `CKReactor*` 进程，等半分钟，同一时刻只开一个 GUI。

**学生版报物种数超限**：学生版硬限 **75 个气相物种**，582 / 1536 物种机理必然失败。这是许可限制，不是机理写错。

**旧版本报 `ILLEGAL KEYWORD`**：本 skill 的关键字是 2026 R1 实测的。用 `ck_keywords.py --probe` 在你自己的版本上重探一遍，
差异记进 `references/reactors.md`；不要为了让模板跑起来去删关键字。

**`.out` 解析不出来**：先看 `ck_parse.py --out` 打印的"识别类型"。若为 `unknown`，说明该反应器输出布局还没收录——
把 `.out` 头的表头发过来，加一个 parser 就行。

## 诚实原则（这个项目的底线）

1. 没跑过的数不写；跑失败就报失败，不改口径凑结论。
2. 不用 Cantera、不用 Python 常微分方程积分、不用经验关联式冒充 Chemkin 结果。
3. 未验证的反应器明确标"未验证"，并给出验证路径，而不是给一个看起来合理的输入。
4. 学生版/试用版的限制如实说明，不把"编译失败"包装成"算完了"。

## 贡献

欢迎补反应器方言（尤其 PREMIX 火焰、OPPDIF、CRESLAF）、补旧版本验证、补 `.out` 解析器。
提交时请附上：Chemkin 版本、反应器 exe 名、`case.inp`、`done.txt` 里的 `EXITCODE`、以及 `.out` 的关键片段。
**只接受真实跑通的结论**——这是这个仓库唯一有价值的资产。

## License

MIT，见 [LICENSE](LICENSE)。

`references/data-sources.md` 里引用的机理（CRECK、GRI-Mech 等）版权归各自作者；本仓库**不打包任何第三方机理**，
`tests/h2/` 只含 9 物种 H2 机理（速率常数取自公开文献，热力学为 NASA 标准多项式），仅用于自检。
