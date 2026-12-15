# 反应器全表与关键字方言

来源：`<home>\data\ReactorModels.csv`（官方登记表）+ 本机逐台实测。
**"验证"列的判定标准**：本机用 9 物种 H2 机理真跑过，`EXITCODE=0` 且无 ERROR 行。

## 1. 路由总表

| 类别 | 反应器 | exe | license | 进口 | 验证 |
|---|---|---|---|---|---|
| 0-D 闭式 | 闭式均相 | `CKReactorGenericClosed` | AURORA | 0 | ✅ 跑通 |
| 0-D 闭式 | 闭式等离子体 | `CKReactorPlasmaClosed` | AURORA | 0 | — |
| 0-D 闭式 | 闭式多相 | `CKReactorMultiphaseClosed` | AURORA | 0 | — |
| 0-D 闭式 | 闭式等离体多相 | `CKReactorMultiphasePlasmaClosed` | AURORA | 0 | — |
| 0-D 开式 | PSR（全混） | `CKReactorGenericPSR` | AURORA | 1–999 | ✅ 跑通 |
| 0-D 开式 | PaSR | `CKReactorGenericPaSR` | PASR | 1–999 | — |
| 0-D 开式 | 闭式 PaSR | `CKReactorClosedPaSR` | PASR | 0 | — |
| 0-D 开式 | 等离子体 PSR | `CKReactorPlasmaPSR` | AURORA | 1–999 | — |
| 0-D 开式 | 多相 PSR | `CKReactorMultiphasePSR` | AURORA | 1–999 | — |
| 0-D 开式 | 多相等离体 PSR | `CKReactorMultiphasePlasmaPSR` | AURORA | 1–999 | — |
| 流动 | PFR（平推流） | `CKReactorPlugFlow` | AURORA | 1–999 | ✅ 跑通 |
| 流动 | 等离子体 PFR | `CKReactorPlasmaPlugFlow` | AURORA | 1–999 | — |
| 流动 | 蜂窝整体式 | `CKReactorHoneycombMonolith` | AURORA | 1–999 | — |
| 流动 | 平面剪切流 | `CKReactorPlanarShearFlow` | CRESLAF | 1 | — |
| 流动 | 圆柱剪切流 | `CKReactorCylindricalShearFlow` | CRESLAF | 1 | — |
| 火焰 | 自由传播层流火焰（火焰速度） | `CKReactorFreelyPropagatingFlame` | PREMIX | 1 | ⚠️ 半成品 |
| 火焰 | 本生灯稳定火焰 | `CKReactorBurnerStabilizedFlame` | PREMIX | 1 | — |
| 火焰 | 预混滞止火焰 | `CKReactorBurnerStabilizedStagnationFlame` | OPPDIF | 1 | — |
| 火焰 | 对冲流火焰 | `CKReactorOpposedFlow` | OPPDIF | 2 | — |
| 火焰 | 对冲流熄火 | `CKReactorOpposedFlowExtinction` | OPPDIF | 2 | — |
| 火焰 | 火焰速度库 | `CKReactorFlameSpeedLibrary` | PREMIX | 1 | — |
| 火焰 | 可燃极限 | `CKReactorFlammabilityCalculator` | PREMIX | 0 | — |
| 火焰 | Markstein 数 | `CKReactorMarksteinCalculator` | OPPDIF | 1 | — |
| 火焰 | 扩散火焰面生成 | `CKReactorSSDRFlameletGenerator` | OPPDIF | 2 | — |
| 火焰 | 火焰面带粒子库 | `CKReactorFlameletParticleLibrary` | RDINTERNAL | 2 | — |
| 内燃机 | HCCI | `CKReactorICEngine` | AURORA | 0 | — |
| 内燃机 | 多区 HCCI | `CKReactorMultiZone` | AURORA | 0 | — |
| 内燃机 | SI 爆震分区 | `CKReactorSparkIgnition` | AURORA | 0 | — |
| 内燃机 | DI 柴油 | `CKReactorDIEngine` | AURORA | 1–999 | — |
| 激波 | 入射激波 | `CKReactorIncidentShock` | SHOCK | 0 | ✅ ISHK / ISKB |
| 激波 | 反射激波 | `CKReactorReflectedShock` | SHOCK | 0 | ✅ RSHK |
| CVD | 旋转盘 | `CKReactorRotatingDiskCVD` | SPIN | 1–999 | — |
| CVD | 滞止流 | `CKReactorStagnationFlowCVD` | SPIN | 1–999 | — |
| LPCVD | 炉管 | `CKReactorLPCVDFurnace` | OVEND | 1–999 | — |
| LPCVD | 热分析 | `CKReactorLPCVDThermalAnalyzer` | TWAFER | 0 | — |
| 其它 | 化学平衡 | `CKReactorEquilibrium` | CHEMKIN | 0 | ✅ 跑通 |
| 其它 | 机理分析 | `CKReactorMechanismAnalyzer` | SURFTHERM | 0 | — |
| 其它 | 气体混合器 | `CKReactorMixer` | AURORA | 1–999 | — |
| 其它 | 点火进度变量库 | `CKReactorIgnitionProgressVariableLibrary` | AURORA | 0 | — |
| 其它 | 气体分流器 | 无独立 exe（网络内建） | — | — | — |

`CKReactorSplitter` 在登记表里有、`bin` 里没有 exe：分流器只在反应器网络内部生效。

## 2. 已跑通的四套关键字（可直接用）

### 2.1 闭式均相 `closed`（点火延迟 / 物种演化 / PAH）

```
ENRG                解气相能量方程（要温升就必须）
TRAN                瞬态 DDASPK
PRES 30.0           恒定压力 atm
QLOS 0.0            壁面热损 cal/s，0=绝热
TEMP 1500.0         初始温度 K
REAC MD 0.0238      初始摩尔分数，每个组分一行，和为 1
REAC N2 0.7711
REAC O2 0.2051
IDIDMAX 100000      单个时间步允许的 IDID=-1 重试次数；不给会在刚性处终止
ADAP                自适应时间步
ASTEPS 20
ATOL 1.0E-14        1E-20 会把步长压到 1e-10 s
RTOL 1.0E-7
TIME 2.0E-5         结束时间，**单位秒**
GFAC 1.0            反应速率总倍率
IEEE_CHECK_USUAL 0  放宽浮点检查
END
```

不给体积时软件按 `Initial volume = 1.0 cm3`，日志有 `WARNING...NO REACTOR VOLUME IS GIVEN`，定容可忽略。

### 2.2 化学平衡 `equilibrium`

```
TP                  等温等压（STANJAN）；也可 HP
TEMP 1500.0         K
PRES 1.0            atm
REAC H2 0.3
REAC O2 0.15
REAC N2 0.55
END
```

输出 `case.out` 里 `Mol Fractions` 是两列表：`物种  初始摩尔分数  平衡摩尔分数`，另有 P/T/V/H/U/S/W 两列对照。

### 2.3 PSR `psr` 与 PFR `pfr`（共用同一套方言）

```
PRES 1.0            atm
VOL 1.0             反应器体积 cm3
TINLET 1000.0       进口温度 K ← 少了报 "T INLET MUST BE SPECIFIED FOR ENRG PROBLEMS"
TAU 0.01            停留时间 s（或 MASSFLOW 给流量）
ADIABATIC           绝热；等温改 ISOTHERMAL
TEMP 1000.0         初值/估计温度 K ← 少了报 "NO (INITIAL) REACTOR TEMPERATURE..."
REAC H2 0.3
REAC O2 0.15
REAC N2 0.55
END
```

实测确认的 PSR 合法关键字：
`TRANSIENT ENRG TRAN PRES TEMP TIME VOL VOLUME MASSFLOW VEL VELOCITY TAU QLOS QLOSS ADAP ASTEPS ATOL RTOL IDIDMAX GFAC KLIM TIFP PRNT MOLE MASS AREA DIAM DIAMETER INLET PRESSURE TEMPERATURE MAXIT ADIABATIC ISOTHERMAL MOLEFRACTION MASSFRACTION TEMPS OXID FUEL`
实测非法：`MOLFLOW RESIDENCE_TIME MIX TOL CONSTP CONSTV DILUTION PRINT FILM SRATE VMIX RAD RADIATION`

**PSR 多稳态陷阱**：同一进气条件可同时存在"着火支"和"熄火支"。初温给低了（如 1000 K）可能收敛到出口≈进口温度的熄火解。要着火支就把 `TEMP` 初值抬到 1500 K 以上重跑；报告里必须写清是哪一支。

`INLET` 是给多进口网络用的关键字，单独跑 PSR 时写 `INLET 1` 会报 `ERROR READING DATA FOR KEYWORD INLET`，别用；直接用 `REAC` + `TINLET` + `TAU`。

### 2.4 已验证命令（9 物种 H2 机理，本机实跑）

```bash
python scripts/ck_run.py --reactor closed --template assets/templates/closed_homogeneous.inp \
    --asc prep1/h2_gas.asc --work runs/c1 --reac "H2=0.3,O2=0.15,N2=0.55" \
    --set TEMP=1000 --set PRES=1.0 --set TIME=1.0E-4 --wait --timeout 180
# → EXITCODE=0，102 个时间点，t_end=1.000e-04 s，T_end=1001 K

python scripts/ck_run.py --reactor psr --template assets/templates/psr.inp \
    --asc prep1/h2_gas.asc --work runs/psr1 --reac "H2=0.3,O2=0.15,N2=0.55" \
    --set TINLET=1000 --set TEMP=1500 --set TAU=0.01 --wait
# → EXITCODE=0，出口温度 2680 K，H2O 0.284 / H2 0.038

python scripts/ck_run.py --reactor equilibrium --template assets/templates/equilibrium.inp \
    --asc prep1/h2_gas.asc --work runs/eq1 --reac "H2=0.3,O2=0.15,N2=0.55" --set TEMP=1500 --wait
# → EXITCODE=0，平衡态 H2O 0.3528 / N2 0.6470
```

### 2.5 激波管 `shock`（入射 / 反射 / ZND）

关键字表是从 `bin\shockdll.dll` 的字符串表里直接取到的（见第 4 节第 1.5 步），再逐个实测确认：

| 词 | 含义 | 实测 |
|---|---|---|
| `ISHK` | 入射激波，不做边界层修正 | ✅ |
| `ISKB` | 入射激波 + 边界层修正（**必须**加 `DIAM`、`VISC`） | ✅ |
| `RSHK` | 反射激波（用 `VSMACH` 给反射激波马赫数） | ✅ |
| `ZNDC` | ZND 爆轰，波速自动取 CJ 速度 | ✅ |
| `ZNDB` | ZND + 边界层（要 `DIAM`、`VISC`） | 未单独跑 |
| `VSHK` / `VSMACH` | 激波速度 cm/s / 激波马赫数，二选一 | ✅ |
| `T1` `T2` `T3` | 波前 / 波后 / 反射后温度 K | ✅ |
| `P1A` `P2A` `P3A` | 对应压力，**单位 atm** | ✅ |
| `RHO1` `RHO2` `RHO3` | 对应密度 g/cc | ✅ |
| `TIME` | 结束时间 s | ✅ |
| `DIAM` `VISC` | 管径 cm、黏度系数（ISKB/ZNDB 必填） | ✅ 能给过，物理含义待核 |
| `REAC` | 初始摩尔分数 | ✅ |
| `INIT` | — | ❌ 写了报 `Error processing keyword INIT` |
| `P1/P2/P3`、`PRES`、`TEMP`、`MACH`、`ENDTIME`、`VSRMACH`、`VRS` | — | ❌ 全 ILLEGAL 或无效 |

实测数据（9 物种 H2 机理）：

| 工况 | 结果 |
|---|---|
| `VSHK 1.5E5` + 空气 | 波后 21.96 atm / 1283 K / 0.00602 g/cc，Mach 4.31 |
| `VSMACH 6.0` + H2 0.3/O2 0.15/N2 0.55 | 波后 2156 K → 1.0e-5 s 点火到 3426 K |
| `RSHK` + `VSMACH 2.5` + 空气 | 入射后 7.167 atm/634 K，反射后 30.6 atm/1003 K，反射波速 3.611e4 cm/s |
| `ZNDC` + H2 混合气 | CJ 速度 1.985e5 cm/s，波后 27.79 atm/1546 K，输出 ZND 诱导长度 |

输出格式与闭式完全不同：先一段"BEFORE/AFTER THE SHOCK"状态表，再是每页一个表头
`T(sec) TEMP(K) PRES(atm) RHO(g/cc) MEAN WT AREA(cm^2) VEL(cm/s) LAB TIME(sec)` + 摩尔分数块。
`ck_parse.py` 已支持，会出 `t/T/P/rho/vel + 各物种` 的曲线 CSV，并按"波后温度"为基准算点火延迟。

## 3. 各家族方言差异（为什么不能一套模板打通）

| 家族 | 与 AURORA 0-D 的差别 |
|---|---|
| **AURORA 0-D**（closed/PSR/PFR/PaSR/内燃机/多相） | 基准方言。开式要 `TINLET`+`TAU`/`MASSFLOW`+`VOL` |
| **PREMIX**（火焰速度/本生灯/可燃极限） | 必须 `-t _gtran.asc`；`TEMP` 的字段数与写法不同（写 `TEMP 300.0` 会 `Error processing keyword TEMP, please check syntax`）；有网格/火焰速度初值类关键字 |
| **OPPDIF**（对冲/滞止/熄火/Markstein） | 必须 `-t`；双进口（各给 `REAC`+温度+速度/流量）；有 `AXIS`/`XF` 类的坐标与驻点控制 |
| **SHOCK**（入射/反射/ZND） | 问题类型由首词决定：`ISHK`/`ISKB`（入射，B=带边界层）/`RSHK`（反射）/`ZNDC`/`ZNDB`（ZND 爆轰）。压力词是 `P1A`/`P2A`/`P3A`（atm），**不是 P1**；波速 `VSHK`（cm/s）或 `VSMACH`；时间只认 `TIME` |
| **CRESLAF**（平面/圆柱剪切流） | 必须 `-t`；通道几何与表面机理；进口是"1" |
| **SPIN / OVEND / TWAFER**（CVD/LPCVD） | 晶圆/炉管几何、表面机理 `_surf.asc`，多半还要 `--surf` |

## 4. 未知方言收敛协议（四步）

**第 0 步：让 GUI 生成一次**（最省时间）。桌面快捷方式 → 打开同名 `.ckprj` → Run → 从 `RUN_000001\*.inp` 抄走关键字文件，之后全走 CLI。

**第 1 步：要缺项清单**

```bash
python scripts/ck_keywords.py --hints --exe CKReactorXxx --base 半成品.inp --asc m_gas.asc
```

输出的是解析器原话，按顺序补。已见过的语法（可直接对症）：

| 原话 | 缺什么 |
|---|---|
| `A PROBLEM TYPE MUST BE PROVIDED` | 问题类型关键字（TP/HP/…，各家族不同） |
| `(INITIAL) VOLUME MUST BE SPECIFIED` | `VOL` |
| `FLOW RATE IS NOT PROVIDED FOR OPEN PSR(s)` / `NO RESIDENCE TIME OR FLOW RATE SPECIFIED` | `TAU` 或 `MASSFLOW` |
| `T INLET MUST BE SPECIFIED FOR "ENRG" PROBLEMS` | `TINLET` |
| `NO (INITIAL) REACTOR TEMPERATURE IS SPECIFIED OR ESTIMATED` | `TEMP`（初值） |
| `FINAL TIME NOT SPECIFIED` / `SHOCK SPEED OR MACH NOT SPECIFIED` / `ANY TWO OF (T1,P1,RHO1)...` | 该家族自己的时间/波速/状态关键字 |
| `ERROR...ILLEGAL KEYWORD` + `ERROR READING DATA FOR KEYWORD X` | `X` 这个词不认识 |

**第 1.5 步：直接读 DLL 里的关键字表**（比盲探快一个数量级，激波就是这么破的）

每个反应器家族都有专属 DLL（`shockdll.dll`、`premixdll.dll`、`oppdifdll.dll`、`auroradll.dll`…），
关键字名以连续字符串存在 DLL 里。把可读字符串抽出来、找已知词的地址、看它邻居：

```bash
python scripts/ck_dll_strings.py "D:\...\chemkin.win64\bin\shockdll.dll" --locate CNTN,RHO1,T1
python scripts/ck_dll_strings.py "D:\...\chemkin.win64\bin\shockdll.dll" --range 0x6cb700 0x6cb7a0
```

激波那次就一眼看到整表：`CNTN ISHK ISKB RSHK ZNDC ZNDB VSHK VSMACH VRS VSRMACH T1 T2 T3 P1A P2A P3A RHO1 RHO2 RHO3 RLGAS RLMIX`。
注意表里可能有"输出标签"混排（`VRS`、`TSTR` 就属于这种，写进输入无效），所以拿到表后仍要逐词实测。

**第 2 步：探合法词**（一个词一次，结果可靠）

```bash
python scripts/ck_keywords.py --probe --exe CKReactorXxx --base 半成品.inp --asc m_gas.asc
```

内置词库覆盖 AURORA/PREMIX/OPPDIF/SHOCK 高频词约 90 个；也可 `--cands my.txt` 自带候选。

**第 3 步：填值到不报错**，然后 `--hints` 复查，直到零 ERROR、`EXITCODE=0`，再把这套写进 `assets/templates/` 并把本文件的"验证"列改成 ✅。

## 5. 模板现状

| 模板 | 状态 |
|---|---|
| `closed_homogeneous.inp` / `equilibrium.inp` / `psr.inp` / `pfr.inp` | ✅ 实测零错误 |
| `shock_incident.inp`（ISHK）/ `shock_reflected.inp`（RSHK）/ `shock_znd.inp`（ZNDC）/ `shock_incident_BL.inp`（ISKB） | ✅ 实测 `EXITCODE=0` |
| `flame_premixed_PARTIAL.inp` | ⚠️ 半成品：缺"温度剖面 + 固定温度点 + 网格"的正确组合 |

`flame_premixed_PARTIAL.inp` 里已写清报错原话和已确认语义（`TEMP` 只吃 2 个值、`TFIXT` 是温度值、
`TPROF` 还要 `TUNBURNT`）。剩下的缺口用第 4 节第 0 步（GUI 生成一次抄 `.inp`）最快，
其次是 `ck_dll_strings.py --family premix` 拿到全表后继续填。
