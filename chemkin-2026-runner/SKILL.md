---
name: chemkin-2026-runner
description: 在 ANSYS Chemkin 2026 R1（Windows）上真实跑闭式均相反应器算例，并把 CRECK 等 CHEMKIN 格式机理修好、编译、批量运行、解析 .out 出 PAH/点火延迟/物种曲线，最后出 Excel 与图片。用于：用户要在 Chemkin 里算 PAHs（苯/萘/芘）、N₂O、点火延迟、滞燃期、物种摩尔分数、温度曲线；要把 CRECK / 生物柴油 / MD（methyl decanoate）机理导入 Chemkin 并解决预处理报错（product array full、reaction does not balance、forrtl severe(61)）；要批量跑多压力多初温工况；要复现既有 Chemkin 算例；要排查 License、CRLF、chemkindata.dtd、DDASPK 不收敛等故障。不用于 Fluent/CFD 网格、不用于 Cantera 或 Python 代理计算。
---

# Chemkin 2026 R1 实操

真实算例、真实 .out、真实机理。**没跑过的数一律不写**；不许用 Cantera / Python 结果冒称 Chemkin 结果；不许把缸内摩尔分数直接当成排放浓度合规结论。

## 环境坐标（已验证）

| 项 | 路径 |
|---|---|
| 安装根 | `D:\Program Files\ANSYS Inc\v261\reaction\chemkin.win64` |
| bin | 上述 `\bin`，含 `run_chemkin_env_setup.bat`、`CKPreProcess.exe`、`CKReactorGenericClosed.exe` |
| 官方样例 | `C:\Users\Cot\chemkin\samples2026R1\` |
| 主机理产物 | `D:\CRECK_mech\ME582_PAH\`（`kinetics.CHEMKIN.MAXSP2.CKI`、`thermo.CHEMKIN.CKT`、`TOT2003.TRAN`、`ME582_PAH_FIX_gas.asc`） |
| 算例目录 | `D:\CRECK_mech\chemkin_runs\<CASE>\` |
| 抽取结果 | `D:\CRECK_mech\result_csv*` |

先 `Test-Path` 确认再动手；路径随机器不同时按实际改，不要照抄。

**Python 解释器**：用 `py` 或 `C:\Users\Cot\AppData\Local\Programs\Python\Python313\python.exe`。裸 `python` 在本机指向 sandbox runtime，里面**没有** matplotlib / openpyxl，脚本会报 `ModuleNotFoundError`。缺包时 `& "…\Python313\python.exe" -m pip install openpyxl matplotlib`。

## 标准流程

1. **确认机理已编译**：存在 `<name>_gas.asc`，且 `_gas.out` 里有 `NO ERRORS FOUND`。没有就先按 [references/mechanism-prep.md](references/mechanism-prep.md) 修 CKI 再跑 `CKPreProcess`。
2. **建算例**：`python scripts/make_cases.py --spec spec.json`，生成 `case.inp`（CRLF）与 `run_case.bat`，并从成功算例目录补 `chemkindata.dtd`。关键字规则见 [references/reactor-keywords.md](references/reactor-keywords.md)。
3. **跑**：`& "C:\Windows\System32\cmd.exe" /c "<CASE>\run_case.bat"`；批量用 `for %%C in (A B C) do call "<根>\%%C\run_case.bat"`。成功标志：出现 `done.txt` 且 `EXITCODE=0`，`case.out` 涨到 MB 级。
4. **取数**：`python scripts/extract_profiles.py --runs <根> --out <结果目录> --t 1e-7`，产出每工况全量曲线 CSV + 指定时刻汇总 CSV。结构见 [references/output-parsing.md](references/output-parsing.md)。
5. **出交付物**：`python scripts/build_report.py --summary <汇总.csv> --out <交付目录>`，生成带原生图表的 Excel 与 PNG。
6. **写清口径**：机理 DOI、编译记录、时间步限制、取值时刻插值方式，写进表内“说明”页。出处清单见 [references/data-sources.md](references/data-sources.md)。

## 必须记住的几条

- `.inp` 必须 **CRLF**；写成 LF 直接 `ERROR condition returned from AURORA`。
- 运行目录必须有 `chemkindata.dtd`（3997 B，从任一成功算例目录复制），否则 `Cannot locate chemkindata.dtd`。
- 裸跑 exe 缺 DLL → 退出码 -1073741515；必须先 `CALL run_chemkin_env_setup.bat`。
- `TIME` 的单位是 **0.01 s**：`TIME 2.0E-5` → 积分到 `2.0E-7 s`，日志写 `Integrating from 0.000 to 0.2000E-006`。按此换算，别凭直觉。
- 582 物种机理刚性极强，步长长期停在 1e-11~1e-9 s：**每 2e-7 s 约 10~20 min（3 线程）**，单个 `case.out` 约 100 MB。排期按这个量级，不要承诺“跑到 0.1 s”。
- 同参数连跑，`case.out` 逐字节相同 → 求解器确定。要误差带只能改参数，重复跑无意义。
- `KLIM OH`、`TIFP` 会把步长压低约 200 倍，除复现旧算例外不要加。
- 只跑到诱导期就说明“不是全程终值”，不要含糊成排放数据。

## 资源

- `scripts/make_cases.py` — 按 JSON 规格批量生成 CRLF 关键字文件与 bat，自动补 dtd。
- `scripts/extract_profiles.py` — 解析 `DDASPK Transient Solution` 分块，导出全量曲线与指定时刻。
- `scripts/build_report.py` — 汇总 CSV → Excel（原生 LineChart）+ PNG。
- `references/mechanism-prep.md` — CKI 报错与修法、预处理输入模板、NOx 分支。
- `references/reactor-keywords.md` — 关键字含义、收敛参数取舍、故障对照表。
- `references/output-parsing.md` — `.out` / `.mon` / XML 结构与解析要点。
- `references/data-sources.md` — 机理 DOI、环境敏感数据来源（GWP、TEF、GB 16297）。
