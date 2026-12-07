# -*- coding: utf-8 -*-
"""读取配置与数据，输出可靠性试验统计报告（Markdown）。"""
from __future__ import annotations

import json
import math
import os

import pandas as pd

from quality_metrics import aging_drift, capability, grr

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def fmt(v: float, digits: int = 3) -> str:
    if v is None:
        return "-"
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return "∞" if v > 0 else "-∞"
    return ("%%.%df" % digits) % v


def build_report(cfg: dict, aging: pd.DataFrame, grr_df: pd.DataFrame) -> str:
    nominal = cfg["aging"]["nominal_mhz"]
    tol = cfg["aging"]["tol_ppm"]
    usl, lsl = nominal * (1 + tol * 1e-6), nominal * (1 - tol * 1e-6)

    dev = (aging["freq_mhz"] - nominal) / nominal * 1e6
    cap = capability(dev, lsl=-tol, usl=tol,
                     ok=cfg["capability_limits"]["ok"],
                     excellent=cfg["capability_limits"]["excellent"])

    drift = aging_drift(aging, nominal)
    worst = drift.loc[drift["drift_ppm"].abs().idxmax()]
    mean_drift = drift[drift["hours"] == drift["hours"].max()]["drift_ppm"].mean()

    g = grr(grr_df,
            accept=cfg["grr"]["accept_pct"],
            conditional=cfg["grr"]["conditional_pct"],
            min_ndc=cfg["grr"]["min_ndc"])

    lines = []
    lines.append("# 可靠性试验数据统计报告")
    lines.append("")
    lines.append("> 示例报告，数据为模拟数据，仅用于演示统计方法与判读流程。")
    lines.append("")
    lines.append("## 1. 试验信息")
    lines.append("")
    lines.append("| 项目 | 内容 |")
    lines.append("|---|---|")
    lines.append("| 标称频率 | %.3f MHz |" % nominal)
    lines.append("| 频率允许偏差 | ±%g ppm（USL %.6f MHz / LSL %.6f MHz） |" % (tol, usl, lsl))
    lines.append("| 样本数 | %d |" % aging["sample"].nunique())
    lines.append("| 测试时间点 | %s h |" % " / ".join(str(int(t)) for t in sorted(aging["hours"].unique())))
    lines.append("| 测量点数 | %d |" % len(aging))
    lines.append("")
    lines.append("## 2. 频率偏差过程能力")
    lines.append("")
    lines.append("| 指标 | 数值 |")
    lines.append("|---|---|")
    lines.append("| 均值 | %s ppm |" % fmt(cap.mean))
    lines.append("| 组内标准差 σ | %s ppm |" % fmt(cap.std_within))
    lines.append("| Cp | %s |" % fmt(cap.cp))
    lines.append("| Cpk | %s |" % fmt(cap.cpk))
    lines.append("| Pp | %s |" % fmt(cap.pp))
    lines.append("| Ppk | %s |" % fmt(cap.ppk))
    lines.append("")
    lines.append("**判定：%s**" % cap.verdict)
    lines.append("")
    lines.append("## 3. 老化漂移（相对 0h）")
    lines.append("")
    lines.append("| 样本 | 时间(h) | 频率(MHz) | 偏差(ppm) | 漂移(ppm) |")
    lines.append("|---|---|---|---|---|")
    for _, r in drift.sort_values("drift_ppm", key=lambda s: s.abs(), ascending=False).head(5).iterrows():
        lines.append("| %s | %d | %.6f | %s | %s |" % (
            r["sample"], r["hours"], r["freq_mhz"], fmt(r["deviation_ppm"], 2), fmt(r["drift_ppm"], 2)))
    lines.append("")
    lines.append("最大漂移样本：**%s**（%s ppm，%d h）；末次时间点平均漂移 %s ppm。" % (
        worst["sample"], fmt(worst["drift_ppm"], 2), int(worst["hours"]), fmt(mean_drift, 2)))
    lines.append("")
    lines.append("## 4. 量具 GR&R（%d 零件 × %d 检验员 × %d 次）" % (g.n_parts, g.n_operators, g.n_trials))
    lines.append("")
    lines.append("| 指标 | 数值 |")
    lines.append("|---|---|")
    lines.append("| 重复性 EV | %s |" % fmt(g.ev))
    lines.append("| 再现性 AV | %s |" % fmt(g.av))
    lines.append("| GRR | %s |" % fmt(g.grr))
    lines.append("| 零件变差 PV | %s |" % fmt(g.pv))
    lines.append("| 总变差 TV | %s |" % fmt(g.tv))
    lines.append("| %%EV | %s %% |" % fmt(g.pct_ev, 1))
    lines.append("| %%AV | %s %% |" % fmt(g.pct_av, 1))
    lines.append("| %%GRR | %s %% |" % fmt(g.pct_grr, 1))
    lines.append("| ndc | %s |" % fmt(g.ndc, 1))
    lines.append("")
    lines.append("**判定：%s**" % g.verdict)
    lines.append("")
    lines.append("## 5. 结论与建议")
    lines.append("")
    lines.append("1. 频率偏差过程能力：%s。" % cap.verdict)
    if not math.isnan(cap.cpk) and cap.cpk < cfg["capability_limits"]["ok"]:
        lines.append("2. Cpk 未达 1.33，建议排查来料一致性、老化筛选条件与测量重复性，必要时收紧工艺窗口。")
    else:
        lines.append("2. Cpk 达标，维持现有工艺与筛选条件，按周期复测跟踪漂移趋势。")
    lines.append("3. 量具：%s。" % g.verdict)
    if g.pct_grr > cfg["grr"]["accept_pct"]:
        lines.append("4. %%GRR 超过 %g%%，优先核查检验员手法差异与夹具重复定位，再评估是否需要更换量具。" %
                     cfg["grr"]["accept_pct"])
    else:
        lines.append("4. 测量系统可用于当前公差带下的判定，建议按周期做 GR&R 复核。")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    cfg = load_config(os.path.join(BASE, "config.json"))
    aging = pd.read_csv(os.path.join(BASE, "data", "aging_frequency.csv"))
    grr_df = pd.read_csv(os.path.join(BASE, "data", "grr_study.csv"))
    report = build_report(cfg, aging, grr_df)

    out_dir = os.path.join(BASE, "reports")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "sample_report.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write(report)
    print(report)
    print("\n报告已写入:", out)


if __name__ == "__main__":
    main()
