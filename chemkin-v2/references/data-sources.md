# 出处清单

写报告或表格时只引用以下已核实条目；新增数值前必须重新检索核实，**禁止凭记忆填**。

## 机理文献

| 用途 | 文献 | DOI |
|---|---|---|
| CRECK 层级机理总纲 | Ranzi E. et al., *Hierarchical and comparative kinetic modeling of laminar flame speeds of hydrocarbon and oxygenated fuels*, Prog. Energy Combust. Sci., 2012 | 10.1016/j.pecs.2012.03.003 |
| MD（生物柴油代用）热解 | Rodriguez A. et al., *Kinetic modeling of thermal decomposition of methyl decanoate*, Energy & Fuels, 2016 | 10.1021/acs.energyfuels.6b01164 |
| PAH / 碳粒生成 | Saggese C. et al., Combust. Flame, 2013 | 10.1016/j.combustflame.2013.06.012 |
| 乙炔/苯混合物 PAH 与碳烟 | Sánchez N.E. et al., Energy & Fuels, 2012 | 10.1021/ef301567e |

机理原始来源：CRECK Modeling Group（Politecnico di Milano）公开库；本地 `D:\Kinetic-Mechanisms-main` 另有 22 套 CKI 可作对照。

## 软件与反应器清单出处

| 内容 | 出处 |
|---|---|
| 反应器类别 / exe / license 特性 / 进口数 | `<home>\data\ReactorModels.csv`（ANSYS Chemkin 2026 R1 安装自带） |
| GUI 生成的调用范式 | 官方 `RUNJOB_CKRunProcessor.BAT`（每个 `RUN_000001` 目录内） |
| 官方算例与机理 | `<home>\samples\`（70 个 `.ckprj`）与 `samples2026R1\` |
| 关键字语法 | 本机实测（`ck_keywords.py`）；无本地 HTML 手册，`docs\` 只有 Model Fuel Library PDF |

## 环境敏感数据

| 指标 | 数值 | 来源 |
|---|---|---|
| N₂O GWP100 | 273（AR5 为 265） | IPCC AR6，经 GHG Protocol 2024 汇总表 |
| CH₄ GWP100 非化石 / 化石 | 27.0 / 29.8 | 同上 |
| CO₂ GWP100 | 1 | 同上 |
| BaP TEF | 1 | Nisbet & LaGoy (1992), Regul. Toxicol. Pharmacol. 16:290-300 |
| 芘 TEF / 萘 TEF | 0.001 / 0.001 | 同上 |
| BaP 最高允许排放浓度（沥青、碳素制品生产） | 0.50×10⁻³ mg/m³ | GB 16297—1996 表1 序号 29 |
| BaP 无组织排放监控浓度限值 | 0.01 μg/m³（周界外最高点） | 同上 |

引用格式：
- GHG Protocol GWP 表：`https://ghgprotocol.org/sites/default/files/2024-08/Global-Warming-Potential-Values%20%28August%202024%29.pdf`
- GB 16297—1996：`https://www.mee.gov.cn/image20010518/5302.pdf`
- Nisbet & LaGoy 1992：DOI 10.1016/0273-2300(92)90009-X

## 口径红线

- TEQ = Σ(Cᵢ × TEFᵢ)，用于毒性当量，**不能**当质量浓度。
- 缸内摩尔分数 ≠ 排气筒 mg/m³。中间要走稀释、冷却、采样折算；没有出口条件就不做合规判定，只做趋势与相对比较。
- 硝基-PAH：公开渠道无可直接下载的 CHEMKIN 格式 NPAH 机理（GitHub 检索为空），只可给文献路径（PAH 与 NO₂/NO₃ 非均相硝化、1-硝基芘）+ 自补子机理方案 + 监测流程，**不得编造速率常数**。
- "点着了"必须写明判据（温升 ΔT 还是 dT/dt 峰值）和算到的末时刻；只跑到诱导期就写"不是全程终值"。
