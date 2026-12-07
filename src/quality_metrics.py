# -*- coding: utf-8 -*-
"""可靠性 / 质量数据统计核心。

两类指标：
1. 过程能力：Cp、Cpk、Pp、Ppk（支持双侧或单侧规格限）
2. 量具重复性与再现性：GR&R（AIAG MSA 手册 均值-极差法）
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

# AIAG MSA 手册均值-极差法系数（d2* 的倒数）
K1 = {2: 0.8862, 3: 0.5908, 4: 0.4857}
K2 = {2: 0.7071, 3: 0.5231}
K3 = {
    2: 0.7071, 3: 0.5231, 4: 0.4467, 5: 0.4030, 6: 0.3742,
    7: 0.3534, 8: 0.3375, 9: 0.3249, 10: 0.3146,
}


@dataclass
class Capability:
    """过程能力计算结果。"""

    n: int
    mean: float
    std_within: float
    std_overall: float
    cp: float
    cpk: float
    pp: float
    ppk: float
    verdict: str

    def as_dict(self) -> dict:
        return dict(self.__dict__)


@dataclass
class GRR:
    """GR&R 计算结果（均值-极差法）。"""

    n_parts: int
    n_operators: int
    n_trials: int
    ev: float
    av: float
    grr: float
    pv: float
    tv: float
    pct_ev: float
    pct_av: float
    pct_grr: float
    ndc: float
    verdict: str

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def capability_verdict(cpk: float, ok: float = 1.33, excellent: float = 1.67) -> str:
    if math.isnan(cpk):
        return "无规格限，无法判定"
    if cpk >= excellent:
        return "过程能力优秀（Cpk ≥ %.2f）" % excellent
    if cpk >= ok:
        return "过程能力充足（%.2f ≤ Cpk < %.2f）" % (ok, excellent)
    if cpk >= 1.0:
        return "过程能力勉强（1.00 ≤ Cpk < %.2f），需改进" % ok
    return "过程能力不足（Cpk < 1.00），必须整改"


def capability(values, lsl: float | None = None, usl: float | None = None,
               ok: float = 1.33, excellent: float = 1.67) -> Capability:
    """计算 Cp / Cpk / Pp / Ppk。

    values: 测量值序列；lsl/usl: 规格下限/上限，可只给一侧。
    单批抽样下组内与整体标准差取同值，故 Cp 与 Pp、Cpk 与 Ppk 相等。
    """
    x = np.asarray([float(v) for v in values], dtype=float)
    if x.size < 2:
        raise ValueError("过程能力至少需要 2 个数据点")
    if lsl is None and usl is None:
        raise ValueError("LSL 与 USL 不能同时为空")

    mean = float(x.mean())
    s = float(x.std(ddof=1))

    cp = pp = float("nan")
    if lsl is not None and usl is not None and s > 0:
        cp = (usl - lsl) / (6 * s)
        pp = (usl - lsl) / (6 * s)

    if s > 0:
        upper = (usl - mean) / (3 * s) if usl is not None else math.inf
        lower = (mean - lsl) / (3 * s) if lsl is not None else math.inf
        cpk = min(upper, lower)
    else:
        # 零变异：若所有点都在规格内则能力视为无穷大
        inside = ((lsl is None or mean >= lsl) and (usl is None or mean <= usl))
        cpk = math.inf if inside else -math.inf

    ppk = cpk
    return Capability(
        n=int(x.size), mean=mean, std_within=s, std_overall=s,
        cp=cp, cpk=cpk, pp=pp, ppk=ppk,
        verdict=capability_verdict(cpk, ok, excellent),
    )


def grr_verdict(pct_grr: float, ndc: float, accept: float = 10,
                conditional: float = 30, min_ndc: int = 5) -> str:
    if pct_grr < accept and ndc >= min_ndc:
        return "量具可接受（%%GRR < %g%%，ndc ≥ %d）" % (accept, min_ndc)
    if pct_grr <= conditional:
        return "有条件接受（%g%% ≤ %%GRR ≤ %g%%），需结合零件重要度评估" % (accept, conditional)
    return "不可接受（%%GRR > %g%%），测量系统需改进" % conditional


def grr(df: pd.DataFrame, part_col: str = "part", operator_col: str = "operator",
        trial_col: str = "trial", value_col: str = "value",
        accept: float = 10, conditional: float = 30, min_ndc: int = 5) -> GRR:
    """AIAG 均值-极差法计算 GR&R。数据为长表：零件、检验员、重复次数、测量值。"""
    for col in (part_col, operator_col, trial_col, value_col):
        if col not in df.columns:
            raise ValueError("缺少列：%s" % col)

    n_parts = df[part_col].nunique()
    n_ops = df[operator_col].nunique()
    n_trials = df[trial_col].nunique()
    if n_parts < 2 or n_ops < 2 or n_trials < 2:
        raise ValueError("GR&R 至少需要 2 个零件、2 名检验员、2 次重复")

    cell_range = df.groupby([part_col, operator_col])[value_col].apply(
        lambda s: float(s.max() - s.min()))
    r_bar = float(cell_range.mean())

    part_means = df.groupby(part_col)[value_col].mean()
    op_means = df.groupby(operator_col)[value_col].mean()
    x_diff = float(op_means.max() - op_means.min())

    k1 = K1.get(n_trials, K1[3])
    k2 = K2.get(n_ops, K2[3])
    k3 = K3.get(n_parts, K3[10])

    ev = r_bar * k1
    av_sq = (x_diff * k2) ** 2 - (ev ** 2) / (n_parts * n_trials)
    av = math.sqrt(av_sq) if av_sq > 0 else 0.0
    grr_v = math.hypot(ev, av)

    r_p = float(part_means.max() - part_means.min())
    pv = r_p * k3
    tv = math.hypot(grr_v, pv)

    pct_ev = 100 * ev / tv if tv else 0.0
    pct_av = 100 * av / tv if tv else 0.0
    pct_grr = 100 * grr_v / tv if tv else 0.0
    ndc = 1.41 * pv / grr_v if grr_v else math.inf

    return GRR(
        n_parts=n_parts, n_operators=n_ops, n_trials=n_trials,
        ev=ev, av=av, grr=grr_v, pv=pv, tv=tv,
        pct_ev=pct_ev, pct_av=pct_av, pct_grr=pct_grr, ndc=ndc,
        verdict=grr_verdict(pct_grr, ndc, accept, conditional, min_ndc),
    )


def aging_drift(df: pd.DataFrame, nominal_mhz: float, time_col: str = "hours",
                sample_col: str = "sample", value_col: str = "freq_mhz") -> pd.DataFrame:
    """计算各样本相对 0h 的频率漂移（ppm），数据需含 0h 基线。"""
    rows = []
    for sample, sub in df.groupby(sample_col):
        sub = sub.sort_values(time_col)
        base = sub.iloc[0]
        for _, row in sub.iloc[1:].iterrows():
            drift = (row[value_col] - base[value_col]) / nominal_mhz * 1e6
            dev = (row[value_col] - nominal_mhz) / nominal_mhz * 1e6
            rows.append({
                "sample": sample,
                "hours": int(row[time_col]),
                "freq_mhz": float(row[value_col]),
                "drift_ppm": drift,
                "deviation_ppm": dev,
            })
    return pd.DataFrame(rows)
