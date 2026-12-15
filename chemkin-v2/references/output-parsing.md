# 输出结构与解析

`ck_parse.py` 会自动识别格式，这里写清它认什么，以及手工核对时看哪里。

## 1. 先看这四处判断好不好

| 位置 | 期望 | 说明 |
|---|---|---|
| `done.txt` | `EXITCODE=0` | `ck_run.py` 写；官方 GUI 写 `CKRUN_SUCCESS.TXT` |
| `.out` 开头 banner | `ANSYS Chemkin 2026 R1` + `LicNum:` | 有 LicNum 才是真跑过 |
| `.out` 尾部 | 正常结束段 | 出现 `TASK INTERRUPTED` / `ERROR condition returned from ...` 就是挂了 |
| `.out.mon` 末行 | `Time x.xxE-05, step x.xxE-11 successful` | 判断进展与刚性 |

`.out` 只有几 KB 就退出 = 输入侧错误（LF 行尾 / 缺 dtd / 缺关键字），别当成"算完了"。

## 2. 闭式/瞬态（`closed` 家族）

按 `DDASPK Transient Solution at Time =` 切块，每块：

```
DDASPK Transient Solution at Time =   1.2653E-06 seconds
TEMPERATURE  2.0E+03 K
REACTOR GAS PHASE MOLE FRACTIONS
   <SP>  =  1.23E-04
```

- 时间取块首 `seconds` 前的数；温度用 `TEMPERATURE\s+([0-9.E+\-]+)\s*K`
- 物种用 `(\w+)\s*=\s*([0-9]\.?[0-9]*E[+-][0-9]+)`，同段同名取首个
- 文件可能 100+ MB 且含非 ASCII → **必须 latin-1 读**，逐块处理，别先整体 split 再复制多份
- 点火延迟：`ck_parse.py` 默认按"温升达到 ΔT=400 K 的时刻"给 `τ_ign`，同时给 `dT/dt` 峰值时刻作对照。报告里写清用的是哪个判据

## 3. 化学平衡（`equilibrium`）

```
  MIXTURE:         INITIAL STATE:      EQUILIBRIUM STATE:
 P (atm)               1.0000E+00          1.0000E+00
 T (K)                 1.5000E+03          1.5000E+03
 ...
 Mol Fractions
 H2                    3.0000E-01          9.9716E-05
 H2O                   0.0000E+00          3.5281E-01
```

两列固定顺序：**初始态 / 平衡态**。`ck_parse.py` 输出 `<SP>_eq` 列。

## 4. PSR / PFR 等稳态（`AURORA` 家族）

输出里有多张表，容易看错：

1. `INLET CONDITIONS ...  Species  mole_frac  moles/sec ...` ← **进口**，不是结果
2. `DETAILED SPECIES BALANCE` ← 进出口流量平衡，不是摩尔分数
3. 反应器出口表 ← **要的是这张**

`ck_parse.py` 取"最后一个表头含 `mole_frac` 的物种表"，并抓这些标量：

- `T_out_K`：`Outlet and reactor temperature =  2680.1  Kelvin`
- `P_out_bar`：`Outlet and reactor pressure`
- `T_reactor_K`：最后一个 `TEMPERATURE  2680.0525  K`（注意跳过 `TEMPERATURE (FIXED)/(INLET)` 行）
- `T_peak_K` / `P_peak_bar`：`Peak gas temperature = 1428. K`（只有着火/放热时才有这一段）
- `massflow_g_s`：`produces an estimated inlet mass flow rate) = 2.984E-02 gm/sec`

**没找到 `Peak gas temperature` 不等于解析失败**：PSR 可能停在熄火支（出口温度 ≈ 进口温度），这时没有峰值段。先确认是不是收敛到了非着火解。

## 5. 激波管（SHOCK）

输出分两段：

1. **状态表**（先出现）：三列 `INCIDENT SHOCK / INCIDENT SHOCK / REFLECTED SHOCK`，
   行是 `PRESSURE (atm)`、`TEMPERATURE (K)`、`DENSITY (g/cc)`、`VELOCITY (cm/s)`、`MACH No.`；
   入射模型只有两列（波前 / 波后）。反射模型另有 `REFLECTED SHOCK VELOCITY (cm/s):`
2. **时间表**：每页一个表头
   `T(sec) TEMP(K) PRES(atm) RHO(g/cc) MEAN WT AREA(cm^2) VEL(cm/s) LAB TIME(sec)`，
   紧跟 `MOLE FRACTIONS:` + 物种名（每行 8 个）+ 每个时间点一行 8 个数、再跟若干缩进的摩尔分数行。

解析要点（`ck_parse.py` 已实现）：

- 数据行判据用"8 个数字且第 2 列 > 50 K"，**不要靠缩进**：数据行前有 2 个空格，摩尔分数行缩进 13 个，都不顶格。
- 摩尔分数行的个数按 `ceil(物种数/8)` 算，跟物种名列表 zip。
- 点火延迟以**波后温度**（第一行）为基准，不是激波前的 T1。
- ZND 算例里 `ZNDC` 会把波速覆盖成 CJ 速度，输出会打印 "the given shock speed" 作对照，别拿它当输入值。
## 6. `.out.mon`

每行 `Time  x.xxxE-05, step  x.xxxE-11 successful (Error= ..., N iterations, order=k)`。

- 步长长期 1e-11 说明刚性顶到容量上限，**不是卡死**
- 密集 `failed (maximum iterations exceeded)` → 放宽 `RTOL` 或加 `IDIDMAX`
- `ck_run.py --status` 会打末 3 行

## 7. XML（可选）

`-x` 输出 `XMLdata.zip`，解开后 `XMLdata*.xml` 里有 `solutionsize`（物种数、时间点数）与每个时间点的 `state`（mass/mole fraction）。
只在需要精确结构化数据或校验时用；日常取数走 `.out` 更快。注意：582 物种算例的 XML 可到 100 MB 级，别在默认流程里开。

## 8. 取值时刻插值

软件不保证输出点正好落在目标时刻（如 0.1 μs）。做法：相邻两点**线性插值**，并在交付里写明"是插值"；不平滑、不外推、不补点。目标时刻超出实际末时刻 → 留空，**不要拿末值顶替**。

## 9. 重复性

同参数重跑，`.out` 逐字节相同（实测三份各 101,476,858 B）。所以"重复三次"只能证明确定性，不能造误差棒；要范围就改初温/压力/容差。
