# 机理预处理（CKI → `.asc`）

`CKPreProcess.exe` 把动力学/热力学/输运数据编译成反应器要读的二进制链接文件 `_gas.asc`。**反应器只吃 `.asc`，不吃 `.cki`。**

## 0. 一条命令

```bash
python scripts/ck_prep.py --chem chem.inp --therm therm.dat --name m --work prep1
# 火焰/对冲/通道类还要拟合输运：
python scripts/ck_prep.py --chem chem.inp --therm therm.dat --trans tran.dat --transport-fit --name m --work prep1
# 表面/多相：
python scripts/ck_prep.py --chem chem.inp --therm therm.dat --surf surf.inp --liquid liq.dat --name m --work prep1
```

判据：`<name>_gas.out` 里出现 **`NO ERRORS FOUND ON INPUT`**，且 `_gas.asc` 达 MB 级（582 物种约 11.4 MB，9 物种约 14 KB）。
**exit=0 不等于成功**——必须读 out。

## 1. 输入清单格式（坑最多）

`prep.inp` 是纯文本 `KEY=VALUE`，规则是死的：

- 每行一条，**不能有空行**，行尾**只能有一个 CRLF**，编码 ASCII。
- 写成 `\r\r\n`（CRLF 被翻译两次）→ 实际插入空行 → 报
  `Failure on C Open Gas-phase Kinetics input <path>`，exit **11**
- 真有空行 → 报 `Failure on Fortran Open Gas-phase Kinetics output NULL`，exit **15**
- **这两种报错都不是路径问题**：绝对路径完全可用（已回测，绝对/相对都能跑）。别浪费时间改路径。

标准清单（`ck_prep.py` 生成的就是这个）：

```
IN_CHEM_INPUT=chem.inp
IN_SURF_INPUT=
IN_THERM_DB=therm.dat
IN_TRANS_DB=
IN_LIQUID_DB=
FIT_TRANSPORT_PROPERTIES=0
OUT_CHEM_OUTPUT=m_gas.out
OUT_CHEM_ASC=m_gas.asc
OUT_CHEM_SPECIES=m_gas.asu
OUT_SURF_OUTPUT=
OUT_SURF_ASC=
OUT_SURF_SPECIES=
OUT_TRAN_OUTPUT=m_gtran.out
OUT_TRAN_ASC=m_gtran.asc
OUT_XML_PARAMETERS=m.xml
OUT_COMPOSITION=m.cklmnt
OUT_REACTIONS=m.cktab
```

`FIT_TRANSPORT_PROPERTIES=1` 且给了 `IN_TRANS_DB` 才会产出 `_gtran.asc`。缺输运库时火焰类反应器会报
`the required gas transport linkfile name is blank` + `ERROR in PRSIZE memory allocation routine`。

## 2. CRECK 类机理的两个通病

### 2.1 小数系数缺空格

`0.5C3H7CHO`、`1.5O2` 会被当成一个物种名。症状：`reaction does not balance in elements/mass`。
修：小数点和字母之间插空格 → `0.5 C3H7CHO`。只改这一项**不解决** `product array full`。

```bash
python scripts/ck_fix_mech.py --in chem.inp --out chem_fix.inp --decimal-space --report
```

两条必须守住的边界（都踩过）：

- **只改含箭头的方程式行**。`LOW/ 2.49E+24 ...`、`TROE/ 0.43 1.0E-30 ...`、`PLOG/ ...` 这些续行里是指数写法，
  插空格会变成 `2.49 E+24`，预处理报 `Error...problem finding LOW parameters` / `PLOG requires 4 parameters`。
- **`E`/`e` 后紧跟数字或正负号时不动**：`1.0000E-30` 不能被切成 `1.0000 E-30`。
- 速率参数段（行尾 A b Ea）整体不参与替换，避免 `1.0E10 → 1.0 E10`。

自检：ME582 原始 CKI 修完应是 **22,378 处**；若数到 29,239 处，说明续行被误改。

### 2.2 单反应单侧条目超 6（`product array full` / `reactant array full`）

默认每个反应每侧最多 6 个物种条目。CRECK 里 51 条反应有 7~8 条。

正确修法——**把 `MAXSP` 写在 `REACTIONS` 行上**：

```
REACTIONS  MAXSP=10
```

- 值取"实测单侧最大条目数 + 2"（ME582 最大 8 → 10 够用）
- 别随手写 30：链接文件会按 MAXSP 宽度放大（30 时 gas.asc 43.8 MB，10 时 16.8 MB）
- `REACTIONS` 行原有单位串要保留在 MAXSP 后面：`REACTIONS  MAXSP=10  CAL/MOLE MOLES`

实测四种写法只有一个有效：

| 写法 | 结果 |
|---|---|
| `REACTIONS  MAXSP=10` | OK，0 错误 0 警告，21174 条反应全部解析 |
| `REACTION  MAXSP=6` 抢占一行、方程写下一行 | 语法通过，但条目上限不受影响，仍报 array full |
| `REACTION  MAXSP=6  <方程> <A> <b> <Ea>` 同一行 | 报 `did not find delimiter <=>, =>, or =` |
| 只修小数系数空格 | 仍报 array full |

**最危险的坑是"看起来成功"**：不加 MAXSP 时 582 物种机理也能编译出 `NO ERRORS FOUND`，但会有约 204 条
`Warning...unrecognized REACTION units string ignored...<方程>`，**那 51 条反应被静默丢弃**，链接文件只有 10.9 MB。
加 MAXSP 后同一机理 16.8 MB、警告 0 条、反应数 21174。

所以：产物条目多的机理，判据不能只看 `NO ERRORS FOUND`，还要
① `unrecognized REACTION units` 警告数 = 0；② 反应编号最大值与源文件反应条数对得上。

```bash
python scripts/ck_fix_mech.py --in chem.inp --out chem_fix.inp --decimal-space --maxsp --report
```

`--maxsp` 不给数字即自动取"单侧最大条目 + 2"，`--report` 先看最大条目和超标条数。

### 2.3 输运库编码

`TOT2003.TRAN` 等老库常带非 ASCII 字节，读取失败。用 latin-1 读、非 ASCII 换空格、另存 ASCII，先备份：

```bash
python scripts/ck_fix_mech.py --clean-encoding --in TOT2003.TRAN --out TOT2003_ascii.TRAN
```

实测 `D:\CRECK_mech\ME582_PAH\TOT2003.TRAN`（183,805 B）当前是纯 ASCII，可直接用。

### 2.4 热力学覆盖检查

```bash
python scripts/ck_fix_mech.py --in chem.inp --therm therm.dat --check-thermo
```

报出机理里有、热力学库里没有的物种。缺热力学数据的物种会让预处理直接失败或静默给错 Cp。

## 3. NOx / 多相分支

含 N 机理（如 CRECK NOX537，1536 物种）同样按 2.1 + 2.2 处理（该库小数系数 17,216 处、MAXSP 51 条），可 0 Error 编译通过。

**NOX537 不含 MD 燃料物种**，ME582 的配气（`REAC MD`）不能直接搬过去。要算 N₂O 需另配燃料（CH₄/C₂H₄），或换同时含 MD 与 N 的机理。没有可用配气就如实说明，不要硬跑。

多相/表面机理要给 `IN_SURF_INPUT` / `IN_LIQUID_DB`，产出 `_surf.asc`；反应器调用时用 `-s <surf.asc>`（表面）+ `-c <gas.asc>`。

## 4. 许可

学生版硬限 75 个气相物种，582/1536 物种必然失败。
demo 许可只有一个名额，报 `Maximum licensed number of demo users already reached` 时结束残留 `java`/`chemkin` 进程、等半分钟再试。
