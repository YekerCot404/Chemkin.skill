# 机理获取：从「我要算 A」到「手里有一套能编译的机理」

用户说"算乙醇的点火延迟"，第一件事不是打开模板，而是**搞清用哪套机理、从哪来、能不能用**。
这份文档配 `scripts/ck_mech_finder.py`，三步：**找 → 取 → 验**。

## 1. 三档获取策略

| 档 | 特征 | 做法 | 脚本退出码 |
|---|---|---|---|
| 直连 | 官方站点给了稳定文件 URL（GRI、AramcoMech、Galway 的 C0-C1 NOx） | `--get <id>` 直接下三个文件 | 0 |
| 仓库 | 机理放在 GitHub（CRECK 全家族） | `--get creck --path <方案目录>` 只取那几个文件 | 0；没给 `--path` 返回 3 |
| 人工 | 需要点网页/选文件/填表（LLNL、NUIG 其他机理） | 打印落地页 + 该点哪几个文件，用户手点后 `--inspect` | 3 |

退出码是给 agent 看的信号，不要忽略：
**0 = 拿到了**；**1 = 拿到了但缺热力学/缺动力学，不能用**；**2 = 参数错**；**3 = 需要人工或需要缩小范围**。
拿到 3 时，正确动作是把链接和步骤给用户，**不是去猜一个 URL 硬拼**。

```bash
python scripts/ck_mech_finder.py --catalog                  # 内置目录
python scripts/ck_mech_finder.py --target "甲烷 点火延迟 30 atm"
python scripts/ck_mech_finder.py --get gri30 --out mech/gri30
python scripts/ck_mech_finder.py --get creck --path "Gas-Phase/CoreMechanism_C0-C4/SYNGAS_21_62" --out mech/syngas
python scripts/ck_mech_finder.py --inspect mech/gri30
```

## 2. 目标 → 机理类别

选错类别的典型后果：拿 GRI-Mech 3.0 算柴油自燃、算 PAH、算低温放热——它根本没有那些反应，
算出来"不点火"不是机理有问题，是你用错了工具。

| 目标实验 | 需要的机理特征 | 推荐 |
|---|---|---|
| 激波管/RCM 点火延迟（高温段 >1000 K） | C1-C4 高温化学即可 | GRI-Mech 3.0、AramcoMech 3.0 |
| 点火延迟（低温段 600-900 K，压燃/HCCI） | **必须有低温链烷烃化学**（RO2/QOOH 异构化） | AramcoMech 3.0、NUIGMech、LLNL 大分子 |
| 层流火焰速度 / 火焰结构 | 必须有**输运数据**（`-t _gtran.asc`） | GRI-Mech 3.0、AramcoMech、CRECK H2/CH4 子集 |
| PAH / 碳烟前驱体（苯、萘、芘） | 必须含 PAH 生长反应 | CRECK、LLNL C1-C4 with PAH |
| NOx（热力型/快速型/N2O） | 含 N 化学子机理 | GRI-Mech 3.0（简化）、C0-C1 NOx、CRECK NOx 版 |
| 生物柴油 / 柴油 / 航煤 | 甲酯或大分子烃 + 低温化学 | LLNL 甲基酯、CRECK Diesel-Biodiesel |
| 氨 / 氢 / 合成气 | 小分子 + NOx | C0-C1 NOx、CRECK CarbonFreeFuels_H2-NH3 |
| 热解 / 生物质 / 煤 | 固相 + 液相子机理 | CRECK Solid-Phase / Liquid-Phase |

内置目录之外的机理，用这两句去搜（agent 用自己的搜索工具）：

```
"<燃料> detailed kinetic mechanism CHEMKIN ignition delay" filetype:zip
"<燃料> mechanism site:combustion.llnl.gov OR site:creckmodeling.polimi.it OR site:c3.nuigalway.ie"
```

拿到 URL 直接 `--get <url>`：脚本会下载、自动解 zip/tar.gz、再体检。

## 3. 内置源（都已实测可访问）

| id | 名称 | 规模 | 获取 | 实测 |
|---|---|---|---|---|
| `gri30` | GRI-Mech 3.0 | 53 物种 / 325 反应 | 直连 3 文件 | 已下载 29 KB + 17 KB + 8 KB，编译 `NO ERRORS` |
| `aramco3` | AramcoMech 3.0 | 581 物种 / 3037 反应 | 直连 3 文件 | 已下载并编译、真跑，见 §6 |
| `c0c1nox` | C0-C1 NOx（Galway） | H2/CO/CH4 + NOx | 直连 3 文件 | 小体积，适合先验证链路 |
| `creck` | CRECK 全家族 | 按方案 14~582 物种 | GitHub 仓库，`--path` 取子目录 | 已取 SYNGAS_21_62（21/62）并跑通 |
| `llnl` | LLNL 机理库 | 正庚烷/异辛烷/甲苯/甲酯… | 人工点页面 | 落地页已核 |
| `nuig` | NUIGMech / AramcoMech 2.0 | C1-C4、醇、烯、醚 | 人工点页面 | 落地页已核 |

CRECK 仓库结构（实测）：`Gas-Phase/` 32.9 MB，下面 `CarbonFreeFuels_H2-NH3`、`CoreMechanism_C0-C4`、
`Diesel-Biodiesel`（26 MB）、`Gasoline-Biogasoline`、`Non-Hydrocarbon_Kinetics`；
每个方案目录里是 `kinetics.CHEMKIN.CKI` + `thermo.CHEMKIN.CKT` + `TOT2003.TRAN` 三件套 + README。
`--path` 不指到具体方案目录是取不到能直接用的东西的。

## 4. 验：下载成功 ≠ 能用

`--inspect` 检查四件事，任何一项不过都别往下跑：

| 检查 | 不合格的表现 | 后果 |
|---|---|---|
| 有动力学文件 | 只有 `.yaml`/`.cti`（Cantera 格式） | 本技能不接；Chemkin 也不吃 |
| 物种数 > 0 且与预期相符 | 解析出 0 个物种 | 文件其实是别的软件格式/被 HTML 包了 |
| 热力学覆盖全部物种 | `警告: N 个物种缺热力学数据` | 预处理报 `species has no thermodynamic data` |
| 纯 ASCII | `警告: 含 N 个非 ASCII 字节` | 预处理报 `Failure on C Open Gas-phase Kinetics input` |

过了这四项，再去 `ck_prep.py` 编译，判据是 `_gas.out` 里出现 `NO ERRORS FOUND ON INPUT`。
**编译不过就回头修机理或换机理，不要改模板迁就。**

大机理额外两条（前面踩过）：
- 物种数多时 `REACTIONS  MAXSP=` 必须写在 `REACTIONS` 行，`ck_fix_mech.py --maxsp` 会自动算；
- 学生版硬限 75 个气相物种，581 物种在 demo/学生版上必然失败。

## 5. 记录：算例必须可复现

`--get` 成功会在目标目录写 `MECH_SOURCE.txt`：

```
# 机理来源记录（ck_mech_finder.py 生成，算例复现用）
# 下载时间: 2026-12-15 00:12:44
kinetics        29134 B  sha256:a7726208619d27b5  http://combustion.berkeley.edu/.../grimech30.dat
thermo          17346 B  sha256:8d918b771aa965fe  http://combustion.berkeley.edu/.../thermo30.dat
transport        8118 B  sha256:e2ef4437568311ad  http://combustion.berkeley.edu/.../transport.dat
```

出交付物时，机理版本与来源写进 `ck_report.py` 的"说明与口径"页：
**"这是哪套机理、哪一版、从哪下的、什么时候下的"**，缺一项结论就不可复现。

## 6. 实测样例（可直接复现）

**GRI-Mech 3.0 → 甲烷点火**

```bash
python scripts/ck_mech_finder.py --get gri30 --out mech/gri30
python scripts/ck_prep.py --chem mech/gri30/grimech30.dat --therm mech/gri30/thermo30.dat \
      --trans mech/gri30/transport.dat --transport-fit --name gri --work prep_gri
python scripts/ck_run.py --reactor closed --template assets/templates/closed_homogeneous.inp \
      --asc prep_gri/gri_gas.asc --work runs/ch4_1500K_10atm \
      --reac "CH4=0.095,N2=0.752,O2=0.153" --set TEMP=1500 --set PRES=10 --set TIME=1.0E-3 --wait
```

结果（2026 R1 实测）：`EXITCODE=0`，135 个时间点，`T_end = 2766 K`，点火延迟 `2.63e-4 s`（ΔT=400 K 判据）。

**CRECK SYNGAS_21_62 → 合成气点火**

```bash
python scripts/ck_mech_finder.py --get creck \
      --path "Gas-Phase/CoreMechanism_C0-C4/SYNGAS_21_62" --out mech/syngas
python scripts/ck_prep.py --chem mech/syngas/kinetics.CHEMKIN.CKI \
      --therm mech/syngas/thermo.CHEMKIN.CKT --trans mech/syngas/TOT2003.TRAN \
      --transport-fit --name syn --work prep_syn
python scripts/ck_run.py --reactor closed --template assets/templates/closed_homogeneous.inp \
      --asc prep_syn/syn_gas.asc --work runs/syngas_1200K \
      --reac "CO=0.2,H2=0.1,O2=0.1,N2=0.6" --set TEMP=1200 --set PRES=1 --set TIME=1.0E-3 --wait
```

结果：`EXITCODE=0`，`T_end = 2521 K`，`τ_ign = 9.0e-5 s`。

**AramcoMech 3.0 → 甲烷点火（581 物种大机理）**

```bash
python scripts/ck_mech_finder.py --get aramco3 --out mech/aramco3
python scripts/ck_prep.py --chem mech/aramco3/AramcoMech3.0.MECH \
      --therm mech/aramco3/ARAMCOMECH30.THERM --name am3 --work prep_am3
```

实测：下载 712 KB + 517 KB + 153 KB；体检 **581 物种 / 3037 反应 / 1570 个热力学记录全覆盖**；
编译 `NO ERRORS FOUND`，`gas.asc` 2.24 MB（**这套不需要 MAXSP**，只有 538 条 `extra thermo parameters found` 格式提示，
不是错误——判据仍是 `unrecognized REACTION units` 为 0）；闭式 CH4/air 1500 K、10 atm 跑 5e-4 s，
`T_end = 2775 K`，`τ_ign = 4.20e-4 s`。

同一工况下 GRI 给 `2.63e-4 s`、Aramco 给 `4.20e-4 s`：**机理选择本身就会改变答案**，
所以报告里必须写清用的是哪套机理，不能只写"Chemkin 算的"。

## 7. 陷阱清单

1. **`.yaml` / `.cti` 不是 CHEMKIN 机理**。Cantera 格式要转换才可能用，本技能不提供转换，也不拿它当 Chemkin 输入。
2. **"mechanism only" 常常不含热力学**：GRI 的 `grimech30.dat` 就是纯动力学，必须配 `thermo30.dat`。少一个文件预处理必失败。
3. **CRECK 整仓 ≠ 一套机理**，它是多套自洽子集。必须指到方案目录。
4. **别用 `--max-mb` 默认值硬拉大仓库**：慢网环境下先 `--get creck` 看结构（只走 API，不下文件），再决定 `--path`。
5. **网络受限时的顺序**：CDN（jsDelivr）→ raw.githubusercontent → 整仓 zip → 直接把链接给用户。
   实测同一网络下整仓 zip 约 13 KB/s，逐文件走 CDN 是秒级。
6. **版权**：这些机理大多允许科研使用但要求引用。仓库里不打包任何第三方机理，只存下载脚本与来源记录；
   把机理二次分发到自己的公开仓库前先看原站条款。
7. **机理版本会更新**：`MECH_SOURCE.txt` 里的时间和 sha256 就是用来锁版本的，报告里别只写"用了 CRECK"。
