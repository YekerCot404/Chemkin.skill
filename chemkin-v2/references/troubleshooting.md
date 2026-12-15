# 故障对照表

按"现象 → 原因 → 处理"排。都是本机实测或官方生成脚本里能对上的。

## 1. 启动/环境

| 现象 | 原因 | 处理 |
|---|---|---|
| 退出码 `-1073741515` | 缺 DLL，没设环境 | 先 `CALL <home>\bin\run_chemkin_env_setup.bat` |
| 批处理里只跑了第一个算例 | bat 用 `exit` 把父 cmd 杀了 | 末行改 `exit /b %ERRORLEVEL%` |
| `Cannot locate chemkindata.dtd in the local directory` | 算例目录缺 dtd | 从 `<home>\data\chemkindata.dtd`（3997 B）复制 |
| `Maximum licensed number of demo users already reached` | demo 名额被占 | 结束残留 `java`/`chemkin` 进程，等 30 s；同一时刻只开一个 GUI |
| 582/1536 物种机理必然编译失败 | 学生版限 75 个气相物种 | 换小机理或换正式 license，别修机理 |
| `ModuleNotFoundError: matplotlib/openpyxl` | 用了 sandbox 的裸 `python` | 换 `py` 或 Python313 真实解释器；`-m pip install` |

## 2. 预处理（CKPreProcess）

| 现象 | 原因 | 处理 |
|---|---|---|
| `Failure on C Open Gas-phase Kinetics input <path>`，exit 11 | `prep.inp` 行尾是 `\r\r\n`（CRLF 翻译两次 → 空行） | 重写清单：单 CRLF、无空行。**不是路径问题** |
| `Failure on Fortran Open Gas-phase Kinetics output NULL`，exit 15 | `prep.inp` 里真有唯一空行，KEY 值错位 | 去掉空行 |
| `reaction does not balance in elements/mass`（成片） | 小数系数缺空格（`0.5C3H7CHO`） | `ck_fix_mech.py --decimal-space` |
| `product array full, cannot add ...` / `reactant array full` | 单反应单侧条目 > 6 | 在 `REACTIONS` 行写 `MAXSP=<最大条目+2>`；`ck_fix_mech.py --maxsp` |
| `Error...problem finding LOW/TROE parameters`、`PLOG requires 4 parameters` | 补空格误伤续行，`2.49E+24 → 2.49 E+24` | 回滚，只对含箭头的方程式行补空格（脚本已修） |
| 582 物种编译"NO ERRORS"但有 200 条 `unrecognized REACTION units string ignored` | 长反应被静默丢弃，反应数少 51 条 | 补 `REACTIONS MAXSP=`；核对警告数=0 与反应编号 |
| `forrtl: severe (61)` | 把 MAXSP 当全局开关乱插、或全库转显式 | 回退到 `REACTIONS MAXSP=<n>` 单一写法 |
| 读取输运库失败 | 库里有非 ASCII | `ck_fix_mech.py --clean-encoding` |
| 预处理 exit=0 但 `.asc` 是 0 字节 | 实际失败，只是没检查 | 判据永远看 `NO ERRORS FOUND ON INPUT` |

## 3. 反应器输入

| 现象 | 原因 | 处理 |
|---|---|---|
| `ERROR condition returned from AURORA`，几 KB 就退出 | `.inp` 是 LF 行尾 | 重写为单 CRLF + ASCII |
| `ERROR...ILLEGAL KEYWORD` + `ERROR READING DATA FOR KEYWORD X` | 这个反应器不认 `X` | `ck_keywords.py --probe` 换词 |
| `A PROBLEM TYPE MUST BE PROVIDED` | 缺问题类型（TP/HP 等） | 按家族补；见 reactors.md 语法字典 |
| `(INITIAL) VOLUME MUST BE SPECIFIED` | 缺 `VOL` | 补 `VOL <cm3>` |
| `FLOW RATE IS NOT PROVIDED FOR OPEN PSR(s)` / `NO RESIDENCE TIME OR FLOW RATE SPECIFIED` | 开式反应器缺流量/停留时间 | 补 `TAU` 或 `MASSFLOW` |
| `T INLET MUST BE SPECIFIED FOR "ENRG" PROBLEMS` | 缺进口温度 | 补 `TINLET <K>` |
| `NO (INITIAL) REACTOR TEMPERATURE IS SPECIFIED OR ESTIMATED` | 缺初值温度 | 补 `TEMP <K>` |
| `failure opening the gas-phase linkfile named chem.asc` | 没给 `-c`，默认找 `chem.asc` | 加 `-c <mech>_gas.asc` |
| `the required gas transport linkfile name is blank` + `ERROR in PRSIZE memory allocation routine` | 火焰/对冲/通道类没给 `-t` | `ck_prep.py --transport-fit --trans` + `ck_run.py --tran` |
| `Error in CKXNUM` / `Error processing keyword TEMP` | PREMIX 方言里 `TEMP` 的字段数不同 | 别照 AURORA 写法；走 GUI 生成或 `ck_keywords.py` |
| `ERROR READING DATA FOR KEYWORD INLET` | 单反应器里误用网络用的 `INLET` | 删掉，用 `REAC`+`TINLET`+`TAU` |
| 激波：`Error processing keyword INIT` | 激波输入不要写 `INIT` | 首词直接用 `ISHK`/`ISKB`/`RSHK`/`ZNDC`/`ZNDB` |
| 激波：`SHOCK SPEED OR MACH NOT SPECIFIED` | 没给 `VSHK` 或 `VSMACH` | 二选一给上（反射段也用 `VSMACH`） |
| 激波：`ERROR...ILLEGAL KEYWORD` 指向 `P1`/`PRES`/`TEMP` | 压力词是 `P1A`/`P2A`/`P3A`（atm），没有 `P1` | 改词 |
| 激波：`DIAMETER .NOT. SPECIFIED` / `VISCOSITY COEFFICIENT NOT SPECIFIED` | `ISKB`/`ZNDB` 要边界层参数 | 补 `DIAM`（cm）与 `VISC` |
| 激波：`CONDITIONS BEFORE INCIDENT SHOCK AND BEHIND REFLECTED SHOCK GIVEN` | 反射算例同时给了 `T1/P1A` 和 `T3` | 去掉 `T3`，只给入射侧 + `VSMACH` |
| 激波：`FINAL TIME NOT SPECIFIED` | 用了 `ENDTIME` | 改成 `TIME` |
| 火焰：`either TPRO or TPROF is required` / `TFIX NOT GIVEN FOR A FREE FLAME` | PREMIX 要温度剖面 + 固定温度点 | 见 `flame_premixed_PARTIAL.inp` 的缺项清单；`TEMP` 只吃 2 个值 |
| 火焰：`TFIXT, temperature must be positive` | `TFIXT` 是温度值不是位置 | 给正温度；位置由 `TFIX` 指定 |
| 火焰：`TUNBURNT is required for TPROF` | 用 `TPROF` 就得给未燃温度 | 补 `TUNBURNT <K>`，或改用 `TPRO` |

## 4. 求解器

| 现象 | 原因 | 处理 |
|---|---|---|
| `too many IDID=-1 tries within one time step` | 刚性 + 重试上限 | 加 `IDIDMAX 100000` |
| `TROUBLE IN THE TRANSIENT SOLVER DDASPK` | 同上，已终止 | 同 `IDIDMAX`；或放宽 `ATOL`；或缩短 `TIME` |
| 卡在 `Integrating from 0.000` 很久、`.mon` 一直刷 1e-11 | 正常刚性 | 耐心等；确认不是 LF 早退 |
| 只输出 1 个时间点 | 提前崩溃 | 看 `.out` 尾部错误，别当算完 |
| 出口温度 ≈ 进口温度、无 `Peak gas temperature` | PSR 收敛到熄火支 | 抬 `TEMP` 初值到 1500 K 附近重跑 |
| 步长突然被压 200 倍 | 加了 `KLIM OH` / `TIFP` | 非复现旧算例就删掉 |

## 5. 交付

| 现象 | 原因 | 处理 |
|---|---|---|
| summary 里物种列全空 | 目标时刻超出该工况实际末时刻 | 正确行为；留空并在表里标注实际末时刻 |
| Excel 里图表空白 | 曲线 CSV 列名没有 `t_s`/数值 | 检查 `ck_parse.py` 是否走的是 nonzero 分支 |
| 图里某物种掉到 1e-30 | 摩尔分数为 0，对数轴下限处理 | 正常；图注说明"0 按 1e-30 显示" |

## 6. GUI 路线（只在必须用界面时）

- 只能经桌面快捷方式启动（`Chemkin 2026 R1.lnk`）。
- 模型库拖拽/单击都放不进 Diagram View；可行方式是**复制官方样例 `.ckprj` 再改工况**。
- `Open…` 对话框须在 File Name 框按 Enter 才生效；树节点双击打开。
- 必须先跑 Run Pre-Processor（把 `.cks` 写成 `Run_Result=PREPROCESS_OK_42`），否则 Run Calculations 报未完成预处理。
- 长算例在 GUI 里可能卡死；能用命令行就用命令行。
- **GUI 的最大价值是"生成一次 `.inp` 给 CLI 抄"**，见 SKILL.md 三条收敛路。
