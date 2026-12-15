# _legacy —— 已归档，不要用

这里的文件是早期版本，被 `scripts/` 与 `assets/templates/` 取代，**不保证能跑**（部分依赖已删除的参数与目录）。

保留原因只有一个：其中的取数/出表逻辑（多工况汇总表的列设计、曲线重采样方式）仍有参考价值。
要出 Excel 与图，用 `scripts/ck_report.py`；要批量扫工况，用 `scripts/ck_batch.py`。

| 文件 | 被谁取代 |
|---|---|
| `make_cases.py` | `scripts/ck_batch.py` |
| `extract_profiles.py` | `scripts/ck_parse.py` |
| `build_report.py` | `scripts/ck_report.py` |
| `reactor-keywords.md` | `references/reactors.md` |
