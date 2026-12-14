# 机理预处理（CKI → .asc）

## 1. 调用方式

`CKPreProcess.EXE -i <输入清单>`，输入清单是纯文本 `KEY=VALUE` 行（UTF-8/ASCII，CRLF 更稳）：

```
IN_CHEM_INPUT=<kinetics.cki 绝对路径>
IN_SURF_INPUT=
IN_THERM_DB=<thermo 绝对路径>
IN_TRANS_DB=<tran 绝对路径>
IN_LIQUID_DB=
FIT_TRANSPORT_PROPERTIES=1
OUT_CHEM_OUTPUT=<name>_gas.out
OUT_CHEM_ASC=<name>_gas.asc
OUT_CHEM_SPECIES=<name>_gas.asu
OUT_SURF_OUTPUT=
OUT_SURF_ASC=
OUT_SURF_SPECIES=
OUT_TRAN_OUTPUT=<name>_gtran.out
OUT_TRAN_ASC=<name>_gtran.asc
OUT_XML_PARAMETERS=<name>.xml
OUT_COMPOSITION=<name>.cklmnt
OUT_REACTIONS=<name>.cktab
```

bat 模板（必须先 setup 环境）：

```bat
@echo off
CALL "D:\Program Files\ANSYS Inc\v261\reaction\chemkin.win64\bin\run_chemkin_env_setup.bat"
SET "PATH=%PATH%;C:\Windows\System32;C:\Windows;C:\Windows\System32\Wbem"
SET MKL_NUM_THREADS=1
SET OMP_NUM_THREADS=1
SET XERCES_DISABLE_DTD=1
CKPreProcess.EXE -i "<输入清单绝对路径>"
exit /b %errorlevel%
```

判据：`_gas.out` 内出现 `NO ERRORS FOUND`，且 `.asc` 体积达 MB 级（582 物种约 11.4 MB）。exit=0 不等于成功，必须读 out。

## 2. CRECK 类机理的两个通病

### 2.1 小数系数缺空格

写法 `0.5C3H7CHO`、`1.5O2` 会被当成一个物种名。修：在小数点和字母之间插空格 → `0.5 C3H7CHO`。全库上万处，用正则批量处理：

```python
import re
t = open(cki, encoding="latin-1").read()
t = re.sub(r"(?<![\w.])(\d*\.\d+)([A-Z])", r"\1 \2", t)
```

对照症状：报 `reaction does not balance in elements/mass`。**只改小数不解决 product array full。**

### 2.2 单反应产物条目超限

症状：`product array full, cannot add ...0.5C3H7CHO`，紧随其后一堆元素不守恒。默认每个反应最多 6 个产物条目。

修法（唯一有效）：只把**产物条目 >6** 的那几十条转成显式单行，其余保持隐式：

```
REACTION  MAXSP=<条目数+2>   lhs => rhs   A  b  Ea
```

- `MAXSP` 要 ≥ 实际条目数 + 2（留余量）。
- 三速率参数（A、b、Ea）必须与隐式写法一致，单位按 CHEMKIN 默认（cm-mol-s-cal）。

### 2.3 无效尝试（别重复走）

| 做法 | 结果 |
|---|---|
| 在 `REACTIONS` 前单独插一行 `REACTION MAXSP=20` | Fortran `forrtl: severe (61)` |
| 全部 2 万条反应统一转显式 | 同样 `severe (61)` |
| 只修小数系数空格 | 错误数不变（仍 103 条） |

## 3. 输运库编码

`TOT2003.TRAN` 带 18 个非 ASCII 字符会让读取失败。用 `latin-1` 读入、把非 ASCII 换成空格、另存 ASCII，先备份 `.bak_orig`。

## 4. NOx 分支

含 N 机理（如 CRECK NOX537，1536 物种）同样按 2.1 + 2.2 处理（该库小数系数 17,216 处、MAXSP 51 条），可 0 Error 编译通过。

注意：**NOX537 不含 MD 燃料物种**，ME582 的配气（`REAC MD`）不能直接搬过去。要算 N₂O 需另配燃料（如 CH4/C2H4），或改用同时含 MD 与 N 的机理。没有可用配气就不要硬跑，如实说明。

## 5. 学生版 / 许可

学生版硬限 75 个气相物种，582/1536 物种必然失败；demo 许可只有一个名额，报 `Maximum licensed number of demo users already reached` 时结束残留 java 进程等半分钟再试。
