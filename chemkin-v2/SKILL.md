---
name: chemkin-2026-runner
description: 在用户本机的 ANSYS Chemkin（Windows；自动定位安装位置与版本，2026 R1 全量实测，2019 R1 起目录布局通用）上真实驱动反应器模型并出结果，不靠猜。用于：用户要在 Chemkin 里算点火延迟/滞燃期/PAH/苯萘芘/N2O/物种摩尔分数/温度曲线/火焰速度/熄火极限/平衡组成/激波管/内燃机 HCCI/SI/DI/CVD/多相/等离子体等；要按目标从网上找并获取对应的 CHEMKIN 机理（GRI/AramcoMech/CRECK/LLNL 等，能直连就自动下载，不能就给出下载链接与步骤，下完自动体检）；要把 CRECK、生物柴油、MD 等 CHEMKIN 机理导入并修好预处理报错（product array full、reaction does not balance、forrtl severe(61)）；要批量扫多压力多初温工况；要复现既有算例；要排查 License、CRLF、chemkindata.dtd、DDASPK 不收敛、缺 DLL、把参数当物种名等故障；要把 .out 变成 Excel 与图。不用于 Fluent/CFD 网格、不用于 Cantera 或任何 Python 代理计算冒充 Chemkin 结果。
---

# Chemkin 实操（真实驱动，不靠猜）

**没跑过的数一律不写。** 不允许 Cantera / Python / 估算冒充 Chemkin 结果；不允许把缸内摩尔分数直接说成排气筒排放合规结论；不允许把"跑到诱导期"含糊成"全程终值"。

所有结论都来自 `.out`。每个算例必须有 `done.txt` 里的 `EXITCODE=0` + `.out` 里的结束段，才算跑完。

## 第 0 步：先定位安装（每台机器都不同，别照抄别人的路径）

```bash
python scripts/ck_env.py --find      # 列出找到的所有安装 + 版本
python scripts/ck_env.py --check     # 体检选中的那个
```

它按 `--home` → `CHEMKIN_HOME` → `AWP_ROOT###`/`ANSYS###_DIR` → 各盘 `Program Files\ANSYS Inc\v*\reaction\chemkin*` → 卸载登记表 → `--deep` 逐级兜底。
**判定只看 `bin\CKPreProcess.exe` 是否存在**，所以 `chemkin.win64` / `chemkin` / 改名目录都能认，多版本共存取版本号最高的那个。

```bash
python scripts/ck_doctor.py          # 安装根、版本、dtd、40 个反应器登记与 exe 状态、依赖
python tests/selftest.py             # 端到端冒烟：定位→预处理→跑一个 H2 算例→解析，2 分钟内出 PASS
```

找不到安装时：先确认用户给的是 `...\reaction` 还是 `...\chemkin.win64`（后者才对），再问是 ANSYS 套装还是独立 Chemkin 安装包。
**找不到就明说找不到，绝不用 Cantera 顶替。**

## 机理从哪来（用户只给了目标、没给机理时）

先别打开模板。用户说"算乙醇的点火延迟"，缺的是**一套能编译的机理**：

```bash
python scripts/ck_mech_finder.py --target "乙醇 点火延迟 20 atm"    # 按目标推荐
python scripts/ck_mech_finder.py --catalog                          # 内置源全表
python scripts/ck_mech_finder.py --get gri30 --out mech/gri30       # 直连：下三个文件
python scripts/ck_mech_finder.py --get creck \
      --path "Gas-Phase/CoreMechanism_C0-C4/SYNGAS_21_62" --out mech/syngas   # 仓库：只取子目录
python scripts/ck_mech_finder.py --inspect mech/gri30               # 体检 + 直接给出 ck_prep 命令
```

**退出码就是行动指令**：`0` 拿到了；`1` 拿到了但缺动力学/热力学，不能用；`2` 参数错；`3` 需要人工或需要 `--path`。
拿到 `3` 时把落地页链接和"该点哪三个文件"讲清楚，**不要自己拼 URL**。

三条硬规则：

- **下载成功 ≠ 能用**：必须 `--inspect` 无警告（物种数合理、热力学全覆盖、纯 ASCII），再编译到 `NO ERRORS FOUND ON INPUT`。
- **不接 Cantera 的 `.yaml`/`.cti`**，也不做格式转换；那不是 Chemkin 机理。
- 来源、下载时间、`sha256` 会写进 `MECH_SOURCE.txt`，出交付物时抄进"说明与口径"页——否则结论不可复现。

选类别别选错：GRI-Mech 3.0 没有 PAH、没有低温化学，拿它算柴油自燃或碳烟必然"不点火"。
路由表、检索句式、各源实测状态见 [references/mechanism-sourcing.md](references/mechanism-sourcing.md)。

## 标准流程（四步，别跳）

1. **机理进得去**：`ck_prep.py` 把 CKI 编译成 `_gas.asc`（机理还没着落就先走上一节）
   ```bash
   python scripts/ck_prep.py --chem mech.inp --therm therm.dat --name m --work prep1
   python scripts/ck_prep.py --chem mech.inp --therm therm.dat --trans tran.dat --transport-fit --name m --work prep1
   ```
   判据是 `_gas.out` 里出现 `NO ERRORS FOUND ON INPUT`，**不是** exit=0。火焰/对冲/通道类必须加 `--transport-fit --trans`，否则反应器报 `the required gas transport linkfile name is blank`。
   预处理报错（元素不守恒、product array full、severe(61)）→ 先读 [references/mechanism-prep.md](references/mechanism-prep.md)，用 `ck_fix_mech.py` 修。

2. **算例建得对**：`ck_run.py` 选反应器 + 模板 + 工况
   ```bash
   python scripts/ck_run.py --list                       # 反应器别名全表
   python scripts/ck_run.py --reactor psr --template assets/templates/psr.inp \
       --asc prep1/m_gas.asc --work runs/psr_1000K \
       --reac "H2=0.3,O2=0.15,N2=0.55" --set TINLET=1000 --set TAU=0.01
   ```
   默认**后台跑**（单个算例可能十几分钟），立刻返回：
   ```bash
   python scripts/ck_run.py --status runs/psr_1000K
   ```
   看 `EXITCODE`、`.out` 体积、早期报错、`.mon` 末行步长。别在一条命令里干等。

3. **取数**：`ck_parse.py` 自动识别反应器类型
   ```bash
   python scripts/ck_parse.py --out runs/psr_1000K/case.out
   python scripts/ck_parse.py --runs runs --t 1e-7        # 批量 → summary.csv
   ```
   闭式算例给时间序列 CSV + 点火延迟（温升 ΔT 判据）；平衡给初始/平衡两列；PSR/PFR 给出口摩尔分数与出口温度。

4. **交付**：`ck_report.py` 出 Excel（原生图表）+ PNG
   ```bash
   python scripts/ck_report.py --summary runs/summary.csv --out deliver
   ```
   口径写进"说明与口径"页：机理 DOI、编译记录、`TIME` 单位、插值方式、缸内 vs 排气筒的区别。

批量扫工况用 `ck_batch.py`（多压力 × 多初温笛卡尔积 → 一堆算例 + 主 bat + 进度）：

```bash
python scripts/ck_batch.py --spec sweep.json          # 只生成
python scripts/ck_batch.py --spec sweep.json --launch # 后台顺序开跑
python scripts/ck_batch.py --status runs/SWEEP1
```

## 反应器怎么选

先看 [references/reactors.md](references/reactors.md)：40 个反应器的 **exe / license / 进口数 / 已验证状态 / 关键字模板**。
一句话路由：闭式点火 → `closed`；定常燃烧 → `psr`/`pfr`；组成只跟温压有关 → `equilibrium`；层流火焰速度 → `flame`；激波管 → `shock`；缸内 → `hcci`/`si`/`di`。

**已验证零报错的模板：closed / equilibrium / psr / pfr + 激波 4 种（入射 `ISHK`、反射 `RSHK`、ZND `ZNDC`、边界层 `ISKB`）。** 其余反应器 exe 都在、都能调，但关键字方言没验完，用下面三条路收敛，别瞎猜。

## 没验过的反应器：三条收敛路（按性价比排序）

1. **GUI 生成一次，抄 `.inp`，再走 CLI**（最快、最可靠）。桌面快捷方式 `Chemkin <版本>.lnk` 启动 → 打开 `<home>\samples` 里同名 `.ckprj` → Run 一次 → 在 `RUN_000001/` 里拿到它写出来的 `*.inp` 和 `RUNJOB_CKRunProcessor.BAT`。这份 `.inp` 就是该反应器的权威方言，拿回来喂 `ck_run.py --inp`。
2. **探测器问方言**：`ck_keywords.py` 逐词单独跑，判定 LEGAL / ILLEGAL；`--hints` 直接把"缺什么"列成清单。
   ```bash
   python scripts/ck_keywords.py --hints --exe CKReactorIncidentShock --base shock.inp --asc m_gas.asc
   python scripts/ck_keywords.py --probe --exe CKReactorIncidentShock --base shock.inp --asc m_gas.asc
   ```
3. **官方样例改造**：`<home>\samples\` 下 70 个 `.ckprj` 覆盖全部反应器，配套机理与参数都在 `samples2026R1\`。

## 必须记住的硬事实（都实测过）

| 事实 | 说明 |
|---|---|
| `TIME` 单位是**秒**，1:1 | 实测 `TIME 2.0E-5 → 2.0E-5 s`、`TIME 0.2 → 0.2 s`。旧资料里"0.01 s 单位"是错的，别再按它换算 |
| `.inp` 必须单个 CRLF + ASCII | 写成 LF → `ERROR condition returned from AURORA`；CRLF 被翻译两次（`\r\r\n`）→ 预处理器报 `Failure on C Open Gas-phase Kinetics input`（假象，不是路径问题） |
| `chemkindata.dtd` 放工作目录 | 权威位置 `<home>\data\chemkindata.dtd`（3997 B），别从旧算例抄。缺了报 `Cannot locate chemkindata.dtd` |
| 先 `CALL run_chemkin_env_setup.bat` | 裸跑 exe 缺 DLL → 退出码 `-1073741515` |
| bat 里用 `exit /b` | 用 `exit` 会把上游批处理一起杀掉，批量只能跑第一个 |
| `-c` 指 `_gas.asc` | 不是 `.cki`；输运类另加 `-t _gtran.asc` |
| 582 物种机理很慢 | 步长长期 1e-11~1e-9 s；跑 1e-5 s 约 1 分钟，跑到 1e-3 s 要几十分钟（3 线程） |
| 同参数重跑逐字节相同 | 求解器确定性。要误差带只能改初温/压力/容差，重复跑造不出误差棒 |
| PSR 有多个稳态 | 初温给低了会收敛到"熄火支"（出口≈进口温度）。要着火支就把 `TEMP` 初值抬到 1500 K 附近再跑 |
| `KLIM OH`、`TIFP` 会把步长压低约 200 倍 | 除复现旧算例外不要加 |
| 条目多的机理必须写 `REACTIONS  MAXSP=<n>` | 写在 `REACTIONS` 行才有效（写在 `REACTION` 前无效）。不写时 582 物种机理也能报 `NO ERRORS`，但那 51 条长反应被静默丢弃，链接文件只有 10.9 MB 而非 16.8 MB。判据：`unrecognized REACTION units` 警告数 = 0 |
| 安装路径与版本一律现场查 | 不同机器盘符/版本都不同，所有脚本走 `ck_env.find_home()`；换机器先 `ck_env.py --find` + `tests/selftest.py` |
| 关键字方言只保证 2026 R1 | 目录布局 2019 R1 起通用；但激波/火焰等关键字是 2026 R1 逐词实测的，旧版本报 `ILLEGAL KEYWORD` 就用 `ck_keywords.py --probe` 重探，别改模板凑 |

完整故障对照见 [references/troubleshooting.md](references/troubleshooting.md)。

## 本版实测覆盖（2026-12-14，本机真跑）

| 链路 | 机理 | 结果 |
|---|---|---|
| closed 点火 | 9 物种 H2（`h2_gas.asc` 14 KB） | `EXITCODE=0`，102 个时间点，1000 K 未点火（诱导期 ~1e-3 s） |
| PSR 三工况 | 同上 | 出口 2639 / 2680 / 2719 K（TINLET 900/1000/1100），`summary.csv` 3 行 |
| equilibrium | 同上 | H2O 0.3528、N2 0.6470（1500 K，1 atm） |
| PFR | 同上 | 同 PSR 模板直接通过 |
| 批处理→解析→出表 | 同上 | `Chemkin结果汇总.xlsx` + `图_工况物种对比.png` |
| **582 物种 CRECK** | `kinetics.CHEMKIN.CKI` + `thermo.CHEMKIN.CKT` + `TOT2003.TRAN` | 修机理 → `NO ERRORS`、0 警告、21174 条反应；`gas.asc` 16.8 MB + `gtran.asc` 33.4 MB |
| 582 物种反应器 | 同上 | closed 跑 1e-5 s 成功；PSR（CH4/air，TINLET 1200，TAU 0.01）出口 2618.6 K |
| 激波 入射 | 9 物种 H2 | `VSHK 1.5E5` 空气 → 21.96 atm/1283 K；`VSMACH 6.0` H2 混合气 → 1.0e-5 s 点火到 3426 K |
| 激波 反射 | 同上 | `RSHK`+`VSMACH 2.5` 空气 → 反射后 30.6 atm/1003 K |
| 激波 ZND | 同上 | `ZNDC` → CJ 速度 1.985e5 cm/s，ZND 诱导长度段正常输出 |
| 激波 边界层 | 同上 | `ISKB`+`DIAM`+`VISC` → `EXITCODE=0` |

没跑通的只剩 `flame`/`premix` 家族（模板 `flame_premixed_PARTIAL.inp`）：已知必须先给 `-t` 输运链接文件、`TEMP` 只吃 2 个值，但"温度剖面 + 固定温度点 + 网格"的组合还没配对，别在没跑通前对外给火焰速度。

## 资源

- `scripts/ck_env.py` — **安装定位**（环境变量/注册表/多盘扫描，不写死路径，多版本取最新）
- `scripts/ck_mech_finder.py` — **机理获取**：内置源目录、目标推荐、直连下载、仓库按路径取、下完体检
- `scripts/ck_doctor.py` — 环境体检、版本、反应器清单、依赖检查、license 痕迹
- `scripts/ck_prep.py` — CKI→`.asc`，含输运拟合与错误归因
- `scripts/ck_fix_mech.py` — 小数系数补空格、`REACTIONS MAXSP=` 写入、编码清洗、热力学覆盖检查
- `scripts/ck_run.py` — 通用运行器（任意反应器 + 模板 + 工况覆盖 + 后台 + 状态）
- `scripts/ck_batch.py` — 多维工况扫描与批量进度
- `scripts/ck_parse.py` — `.out` 解析（闭式/平衡/稳态/激波自动分流）
- `scripts/ck_report.py` — Excel（原生 LineChart）+ PNG
- `scripts/ck_keywords.py` — 关键字方言探测（LEGAL/ILLEGAL + 缺项清单）
- `scripts/ck_dll_strings.py` — 从家族 DLL 里读关键字表（找新方言的最快入口）
- `tests/selftest.py` + `tests/h2/` — 9 物种 H2 机理的端到端冒烟测试（换机器先跑这个）
- `assets/templates/` — 已验证模板 8 个（closed/equilibrium/psr/pfr + 激波 ISHK/RSHK/ZNDC/ISKB）+ 半成品 1 个（flame_premixed_PARTIAL）
- `references/environment.md` — **安装定位与多版本/换机器检查**、目录布局、样例、`.cks`/`.ckprj` 结构
- `references/mechanism-sourcing.md` — **机理从哪找/怎么下/怎么验**、目标→机理类别路由、各源实测状态、陷阱
- `references/mechanism-prep.md` — 预处理与 CRECK 修法
- `references/reactors.md` — 反应器全表 + 已验证关键字 + 各家族方言差异
- `references/output-parsing.md` — `.out`/`.mon`/XML 结构与解析要点
- `references/troubleshooting.md` — 报错 → 原因 → 处理
- `references/data-sources.md` — 机理 DOI、GWP/TEF/GB 16297 等出处与口径红线
