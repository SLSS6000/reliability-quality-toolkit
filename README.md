# 可靠性试验数据统计工具（CPK / GR&R）

面向石英晶振等元器件的**可靠性试验数据统计与判读**小工具：把环境/老化试验的测量数据，
按规格限算过程能力，按 AIAG 均值极差法算量具 GR&R，最后输出一份可留档的 Markdown 报告。

> 场景说明：泰晶科技主营石英晶体频率元器件，可靠性测试验证与失效分析岗位日常要回答两个问题——
> ① 这批样品的频率偏差过程能力够不够（Cpk）；② 测量系统本身靠不靠得住（%GRR）。
> 本工具把这两件事做成可复现的脚本，替代手工 Excel 计算。

## 功能

| 模块 | 方法 | 输出 |
|---|---|---|
| 过程能力 | Cp / Cpk / Pp / Ppk，支持单侧规格限 | 指标值 + 判定（1.33 / 1.67 分档） |
| 老化漂移 | 各样本 0h→1000h 频率漂移（ppm） | 漂移表 + 最大漂移样本 |
| 量具 GR&R | AIAG 均值极差法（10 件 × 3 人 × 3 次） | EV / AV / GRR / PV / TV、%GRR、ndc + 判定 |
| 报告 | Markdown | `reports/sample_report.md`，可直接归档或贴进测试记录 |

## 目录

```
config.json                规格限与判定阈值
data/aging_frequency.csv   老化试验数据（样本 × 时间点 × 频率）
data/grr_study.csv         量具研究数据（零件 × 检验员 × 重复次数）
src/quality_metrics.py     Cp/Cpk、GR&R 计算核心
src/generate_report.py     读配置 → 计算 → 出报告
scripts/make_sample_data.py 生成示例数据（固定随机种子，可复现）
tests/test_quality_metrics.py 单元测试
reports/sample_report.md   示例输出
```

## 运行

```bash
pip install -r requirements.txt
python scripts/make_sample_data.py     # 如需重新生成示例数据
python src/generate_report.py          # 生成 reports/sample_report.md
python -m unittest discover -s tests -v
```

## 判定准则（与常用质量实践一致）

- 过程能力：Cpk ≥ 1.67 优秀；1.33 ≤ Cpk < 1.67 充足；1.00 ≤ Cpk < 1.33 勉强；< 1.00 不足。
- 量具 GR&R：%GRR < 10% 可接受；10%–30% 有条件接受（视零件重要度与量具成本）；> 30% 不可接受。
- ndc（可区分类别数）≥ 5 视为可用。

## 局限

- 示例数据为模拟数据，仅用于演示方法与流程，不代表任何真实产品或试验结果。
- 过程能力采用单批抽样估计，未做控制图判稳；若要正式判定过程能力，应先确认过程受控。
- GR&R 采用均值极差法，零件数 ≤ 10、检验员 ≤ 3 时精度足够；更大设计建议改用 ANOVA 法。

## 可扩展方向

- 接入示波器 / 频率计的导出文件（CSV 列名映射即可）
- 增加 8D 报告模板导出（D1-D8 结构）
- 增加抽样方案（GB/T 2828.1 AQL）计算器
