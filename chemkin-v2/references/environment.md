# 环境与安装定位

## 1. 第一步永远是「找到安装」——不要假设路径

Chemkin 的安装位置随 ANSYS 版本、盘符、自定义路径而变化，本技能**不写死任何路径**。
统一入口是 `scripts/ck_env.py`：

```bash
python scripts/ck_env.py --find        # 列出所有找到的安装（含版本）
python scripts/ck_env.py --check       # 体检当前选中的那个
python scripts/ck_env.py --deep "D:\Program Files"   # 上面都没找到时，在指定目录深挖
```

定位顺序（先命中先用，全部找不到才报错）：

| 顺序 | 来源 | 说明 |
|---|---|---|
| 1 | `--home` 参数 | 用户明确给了就用它，不做猜测 |
| 2 | 环境变量 `CHEMKIN_HOME` | 指向**含 `bin\CKPreProcess.exe` 的那层** |
| 3 | `AWP_ROOT261` / `ANSYS261_DIR` 等 | 装过 ANSYS 就由安装器写进系统环境变量，最可靠 |
| 4 | 各盘符常见根：`<X>:\Program Files\ANSYS Inc\v*\reaction\chemkin*` | 覆盖 C/D/E…、大小写差异、`chemkin` / `chemkin.win64` 命名差异 |
| 5 | 卸载登记表里 `DisplayName` 含 Chemkin 的 `InstallLocation` | 少数自定义安装能在这里命中 |
| 6 | `--deep <dir>` | 兜底，按深度搜 `bin\CKPreProcess.exe` |

**判定标准只看文件，不看目录名**：目录下有 `bin\CKPreProcess.exe`（或任意 `CKReactor*.exe`）就是安装根。
所以 `...\chemkin.win64`、`...\chemkin`、`...\chemkin_261`、甚至改名后的目录都能认出来。

### 多版本共存

同一台机器装两个版本很常见。`ck_env.py --find` 会全部列出，脚本默认取**版本号最高**的那个；
要指定旧版本就 `--home`，或临时 `set CHEMKIN_HOME=<旧版本根>`。

版本号从路径里的 `vNNN` 推：`v261` → 2026 R1，`v252` → 2025 R2，`v241` → 2024 R1，`v191` → 2019 R1。
推不出来时显示「未知版本」，不影响运行（只要 `bin` 齐）。

### 找不到时怎么办

按这个顺序排查，别凭猜：

1. `Test-Path "<候选>\bin\CKPreProcess.exe"` 确认是不是安装根（很多人给的是 `...\reaction` 而不是 `...\chemkin.win64`）；
2. 看 `C:\Program Files\ANSYS Inc\` 与 `D:\Program Files\ANSYS Inc\` 下有哪些 `v*`；
3. 问用户「Chemkin 是从 ANSYS 套装装的，还是单独的 Chemkin 安装包？」——老版单独安装是 `<root>\chemkin\prog` 布局；
4. 实在没有：本技能全部脚本都会明确报「找不到安装根」，**此时不要用 Cantera 或任何 Python 库伪造结果**。

## 2. 安装布局（2019 之后各版本一致）

```
<home>\                        例：<盘符>:\Program Files\ANSYS Inc\v261\reaction\chemkin.win64
├── bin\                所有 exe、DLL、run_chemkin_env_setup.bat、run_chemkin.bat、chemkin.jar
├── data\               chemkindata.dtd、chemkinproject.dtd、ReactorModels.csv、criticalProperties.csv
├── docs\               一般只有 PDF（Model Fuel Library 手册），没有 HTML 关键字手册
├── samples\            官方算例与 *.ckprj
├── images\             GUI 图标
├── include\ lib\ source_public\ drivers_cpp\ user_routines\ utilities\
└── build_date.txt      版本串（如 "2026 R1 (12-Jan-2026 ...)"）
```

**没有本地 HTML 手册**：`chemkin.jar` 里全是 `.class`。所以反应器关键字不能靠查文档，只有三条路：
`ck_keywords.py` 实测、`ck_dll_strings.py` 从 DLL 里抽字符串表、或让 GUI 跑一次再抄它生成的 `.inp`。

## 3. 关键文件

| 文件 | 作用 |
|---|---|
| `bin\run_chemkin_env_setup.bat` | 设 PATH/MKL/版本号。**任何 exe 调用前必须先 CALL 它**，否则缺 DLL，退出码 `-1073741515` |
| `bin\run_chemkin_env_setup_part2.bat` | 上者的内层，做 ReadRelinfo 与 PATH 拼接 |
| `data\chemkindata.dtd` | 运行期 XML 校验，必须复制到算例目录（`XERCES_DISABLE_DTD=1` 也要复制，历史版本行为不一致） |
| `data\ReactorModels.csv` | **官方反应器登记表**：类别、`CKReactor*` 类名、开/闭、进口数上下限、license 特性、帮助锚点。`ck_doctor.py` 读它建全表 |
| `bin\chemkin.jar` | GUI 主体（`com.chemkin.workbench.RDWorkbench`） |
| `bin\CKPreProcess.exe` | 机理预处理，`-i <KEY=VALUE 清单>` |

## 4. 反应器 exe 与 license 特性

`data\ReactorModels.csv` 的 `License` 列决定该反应器吃哪个许可：`AURORA`（多数 0-D/1-D）、
`PREMIX`（预混火焰）、`OPPDIF`（对冲/滞止）、`CRESLAF`（通道流）、`SHOCK`（激波管）、
`PASR`、`SPIN`（旋转盘/滞止 CVD）、`OVEND`、`TWAFER`、`CHEMKIN`（平衡）、`SURFTHERM`（机理分析）。

许可分三类，报错原话不同：

- **正式 license**：`.out` 头部有 `LicNum:` 行，能跑全部反应器。
- **demo**：报 `Maximum licensed number of demo users already reached` —— 说明名额被占，结束残留 `java` / `chemkin` / `CKReactor*` 进程，等半分钟，同一时刻只开一个 GUI。
- **学生版**：硬限 **75 个气相物种**。582 / 1536 物种机理必然编译失败，这是许可限制，不是机理写错。

`CKReactor*` 的 exe 大多是几十 KB 的壳，真正计算在 `auroradll.dll` / `shockdll.dll` / `premixdll.dll` 等 27~44 MB 的 DLL 里。
同一份 exe 的报错前缀可能仍是 `AURORA` / `PSR FATAL ERROR`，**不要拿报错里的模块名反推反应器类型**。

## 5. 版本差异与兼容边界

| 项 | 结论 |
|---|---|
| 目录布局 / exe 命名 / `run_chemkin_env_setup.bat` | 2019 R1 起基本一致，本技能按通用布局写 |
| 关键字方言（激波 `ISHK/P1A`、火焰 `TGRID/TFIXT` 等） | **只保证在 2026 R1 实测过**；旧版本可能词不同或行为不同 |
| 输出文件格式（`.out` 表格列） | 本技能解析器按 2026 R1 的列布局写，旧版本列可能少 |
| 模板 `.inp` | 全部在 2026 R1 跑通；换版本先跑一个小算例验证，别直接上大机理 |

换到非 2026 R1 的机器，正确的做法不是"照着模板硬跑"，而是：

1. `python scripts/ck_env.py --check` 看版本；
2. 拿模板跑一个 9 物种小算例（`tests/` 里有现成的 H2 机理）；
3. 报 `ILLEGAL KEYWORD` 就用 `ck_keywords.py --probe` 重新探该反应器的词表；
4. 把差异记进 `references/reactors.md`，而不是改模板迁就一台机器。

## 6. 样例与路径别名

`*.cks`（Chemkin Set，纯文本 `KEY=VALUE`）里用两个别名：

- `@SAMPLES@` → `<home>\samples`
- `@DATA@` → 数据目录

`.cks` 只描述**预处理输入**（`IN_CHEM_INPUT` / `IN_THERM_DB` / `IN_TRANS_DB` / `FIT_TRANSPORT_PROPERTIES` / `Run_Result=PREPROCESS_OK_42`），
**不包含反应器关键字**。键里的特殊字符用反斜杠转义（`Chemistry\ Set\ Name=...`）。

`.ckprj`（工程文件）是**二进制/加密容器**（首字节 `6A 33 45 70 67 30 4F 6E 48`，非 zip 非 gzip），
不要试图解析它提取关键字——不可行。要拿关键字只能让 GUI 跑一次。

## 7. GUI 生成的运行目录长什么样

```
<case>__<model>_<日期时间>\RUN_000001\
├── closed_homogeneous__ignition_delay.inp      ← 该反应器的权威关键字文件
├── RUNJOB_CKRunProcessor.BAT                   ← 官方调用范式（ck_run.py 已复刻）
├── chemkindata.dtd
├── *.out / *.out.mon
├── XMLdata*_1.xml.zip / XMLdata*_2.xml         ← -x 产物
├── CKRUN_SUCCESS.TXT / CKRUN_ERROR.TXT         ← 官方成功/失败标记
└── FIRST_*.out                                 ← 早期输出快照
```

`RUNJOB_CKRunProcessor.BAT` 的关键几行：

```bat
CALL "<home>\bin\run_chemkin_env_setup.bat"
SET MKL_NUM_THREADS=1 & SET OMP_NUM_THREADS=1 & SET XERCES_DISABLE_DTD=1
COPY /Y "<home>\data\chemkindata.dtd" "<run dir>"
CKReactorGenericClosed -i "case.inp" -o "case.out" -x "XMLdata.zip" -m "case.out.mon" -c "<mech>_gas.asc"
if %exit_status% equ 0 echo exit_status=0 >CKRUN_SUCCESS.TXT
```

## 8. 机理文件放哪

仓库**不带**任何第三方机理（版权与体积都不合适）。用户的机理（CRECK、GRI-Mech、USC-Mech 等）由用户自己放，
通常是 `kinetics.CHEMKIN.CKI` + `thermo.CHEMKIN.CKT` + `TOT2003.TRAN` 三件套，先 `ck_prep.py` 编译成 `*_gas.asc`。
路径一律当参数传，不要写进模板。

`tests/` 里有一个 9 物种 H2 机理，只用于冒烟测试和自检，不用于真实研究。

## 9. Python 环境

脚本只用标准库，**不需要 pip 装任何东西**就能跑预处理 / 运行 / 解析。
只有 `ck_report.py` 出 Excel 与图需要 `openpyxl` + `matplotlib`（可选）。

```bash
python -c "import sys; print(sys.executable)"    # 确认是哪个解释器
```

Windows 上常见坑：`python` 指向 Microsoft Store 占位符或某个精简 runtime，`import openpyxl` 失败。
用 `py -3` 或显式解释器路径；缺包再 `python -m pip install openpyxl matplotlib`。
