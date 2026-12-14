# 输出结构

## case.out

每个时间点一段，段首：

```
DDASPK Transient Solution at Time =  1.2653E-06 seconds
```

段内给出：

```
TEMPERATURE  2.0E+03 K
REACTOR GAS PHASE MOLE FRACTIONS
   <SP>  =  1.23E-04
```

解析要点：

- 按 `DDASPK Transient Solution at Time =` 切块，取每块第一个 `seconds` 前的时间值。
- 温度用正则 `TEMPERATURE\s+([0-9.E+\-]+)\s*K`。
- 物种用 `(\w+)\s*=\s*([0-9]\.?[0-9]*E[+-][0-9]+)`，同段内同名取首个（`setdefault`）。
- 文件常含非 ASCII 字节 → 以 `latin-1` 读入再正则，勿用 utf-8。
- 文件可达 100+ MB，逐块处理，不要先 split 整个字符串再保存多份副本。

成功标志：`done.txt` 里 `EXITCODE=0`，`.out` 末尾有结束段而非 `TASK INTERRUPTED`。

## case.out.mon

每行 `Time  x.xxxE-05, step  x.xxxE-11 successful (Error= ..., N iterations, order=k)`。

- 快速判断进展：末行时间和 step 大小。
- 步长长期 1e-11 说明刚性已顶到容量上限，不是卡死。
- 出现 `failed (maximum iterations exceeded)` 密集时，考虑放宽 RTOL 或加 IDIDMAX。

## XML（可选）

`-x` 输出 zip；解出的 `XMLdata*.xml` 内含 `solutionsize`（物种数、时间点数）与每个时间点的 `state`（`mass fraction` / `mole fraction`）。仅在需要精确结构化数据或校验时用；日常取数走 `.out` 更快。

## 取值时刻插值

软件不保证输出点正好落在目标时刻（如 0.1 μs）。做法：在相邻两点间线性插值，并**在交付里写明是插值**，不要平滑、不要外推、不要补点。

```python
def interp(rows, t, i):
    for a, b in zip(rows, rows[1:]):
        if a[0] <= t <= b[0] and b[0] > a[0]:
            w = (t - a[0]) / (b[0] - a[0])
            return a[i] + w * (b[i] - a[i])
    return float("nan")
```

目标时刻超出某工况实际算到的末时刻时返回 NaN 并在表里留空，**不要拿末值顶替**。

## 重复性

同参数重跑，`.out` 逐字节相同（实测三份各 101,476,858 B）。因此“重复三次”只能验证可复现性，不能造出误差棒；要范围就改初温/压力/容差。
