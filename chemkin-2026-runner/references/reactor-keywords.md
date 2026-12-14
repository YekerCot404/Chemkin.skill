# 闭式均相反应器关键字文件

## 完整可用样例（582 物种 CRECK，30 atm / 1500 K）

```
ENRG
TRAN
PRES 30.0
QLOS 0.0
TEMP 1500.0
REAC MD 0.0238
REAC N2 0.7711
REAC O2 0.2051
IDIDMAX 100000
ADAP
ASTEPS 20
ATOL 1.0E-14
RTOL 1.0E-7
TIME 2.0E-5
GFAC 1.0
IEEE_CHECK_USUAL 0
END
```

- 行尾 **CRLF**，ASCII 编码。
- `REAC` 给的是摩尔分数，三者之和应为 1（`0.0238+0.7711+0.2051=1.0000`）。
- 未给体积时软件按 `Initial volume = 1.0 cm3` 处理，日志会出现 `WARNING...NO REACTOR VOLUME IS GIVEN`，定容即可忽略。

## 关键字含义

| 关键字 | 作用 | 取舍 |
|---|---|---|
| `ENRG` | 启用能量方程（温升） | PAH / 点火类必须有；只算等温组成可去掉 |
| `TRAN` | 瞬态求解（DDASPK） | 必须 |
| `PRES <atm>` | 恒定压力 | 用 atm |
| `TEMP <K>` | 初始温度 | — |
| `QLOS 0.0` | 壁面热损 | 0 = 绝热；要模拟散热再给正值 |
| `REAC <sp> <X>` | 初始摩尔分数 | 每个组分一行 |
| `TIME <v>` | 积分目标时间，**单位 0.01 s** | `2.0E-5` → 2e-7 s |
| `IDIDMAX <n>` | 单个时间步内允许的 IDID=-1 重试次数 | 不加会在 ~1.2e-5 s 报 `too many IDID=-1 tries within one time step`。给 1e5 |
| `ADAP` | 自适应时间步 | 建议保留 |
| `ASTEPS 20` | 每轮自适应点数 | 20 可用 |
| `ATOL` / `RTOL` | 绝对/相对容差 | `1E-14` / `1E-7` 是可用折中；`ATOL 1E-20` 会把步长压到 1e-10 s |
| `GFAC 1.0` | 反应速率总倍率 | 1.0 |
| `IEEE_CHECK_USUAL 0` | 放宽浮点检查 | 0 |
| `KLIM OH` | OH 上限（抑制刚性） | **会显著压低步长，非复现旧算例不要加** |
| `TIFP` | 温度/压力自平衡开关 | 同上，去掉后步长可放大约 200 倍 |
| `PRNT <n>` | 输出打印级别 | 影响 .out 体积，默认即可 |

## 调用与批处理

```bat
@echo off
CALL "D:\Program Files\ANSYS Inc\v261\reaction\chemkin.win64\bin\run_chemkin_env_setup.bat"
set PATH=C:\Windows\System32;%PATH%
set MKL_NUM_THREADS=3
set OMP_NUM_THREADS=3
set XERCES_DISABLE_DTD=1
cd /d "<算例目录>"
CKReactorGenericClosed -i "case.inp" -o "case.out" -x "case_XML.zip" -m "case.out.mon" -c "<mechanism_gas.asc>"
echo EXITCODE=%ERRORLEVEL% > done.txt
```

`-c` 指向预处理产出的 `.asc`（链接文件），不是 `.cki`。

批量：

```bat
@echo off
for %%C in (P30_T1450 P30_T1500 P30_T1550) do (
  call "D:\runs\%%C\run_case.bat"
)
echo ALL_FINISHED
```

单个算例耗时可能 10~20 min，用后台任务跑并在前台轮询日志；不要在一次 PowerShell 调用里阻塞等待。

## 故障对照

| 现象 | 原因 | 处理 |
|---|---|---|
| `ERROR condition returned from AURORA`（几 KB 就退出） | `.inp` 是 LF 行尾 | 重写为 CRLF |
| `Cannot locate chemkindata.dtd in the local directory` | 目录缺 dtd | 从成功算例复制 3997 B 的 `chemkindata.dtd` |
| 退出码 -1073741515 | 缺 DLL / 未设环境 | 先 `CALL run_chemkin_env_setup.bat` |
| `too many IDID=-1 tries within one time step` | 刚性 + 重试上限 | 加 `IDIDMAX 100000` |
| `TROUBLE IN THE TRANSIENT SOLVER DDASPK` | 同上，已终止 | 同 IDIDMAX；或放宽 ATOL；或缩短 TIME |
| `License CheckOut Failed / demo users already reached` | demo 名额被占 | 结束残留 chemkin/java 进程后重试；同一时刻只开一个 GUI |
| 卡在 `Integrating from 0.000` 很久、`.mon` 一直刷步长 1e-11 | 正常刚性 | 耐心等；确认不是 LF 早退 |
| 只输出 1 个时间点 | 提前崩溃 | 看 `.out` 尾部错误，别当成算完了 |

## GUI 路线（仅在必须用界面时）

- 只能经桌面快捷方式启动（`Chemkin 2026 R1.lnk`，Win+R）。
- 模型库拖拽/单击都放不进 Diagram View；可行方式是复制官方样例 `closed_homogeneous__ignition_delay.ckprj` 再改工况。
- `Open…` 对话框须在 File Name 框按 Enter 才生效；树节点双击打开。
- 必须先跑 Run Pre-Processor（把 `.cks` 写成 `Run_Result=PREPROCESS_OK_42`），否则 Run Calculations 报未完成预处理。
- 长算例在 GUI 里可能卡死；能用命令行就用命令行。
