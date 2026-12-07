# -*- coding: utf-8 -*-
"""生成示例试验数据（固定随机种子，可复现）。

数据为模拟数据，不对应任何真实产品或试验结果。
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOMINAL = 26.0          # MHz
SAMPLE_DRIFT = 6.0      # ppm 量级的样品间分散


def aging_data(seed: int = 20261207) -> pd.DataFrame:
    rng = np.random.RandomState(seed)
    samples = ["S%02d" % i for i in range(1, 13)]
    rows = []
    for s in samples:
        base_ppm = rng.normal(0, SAMPLE_DRIFT)          # 初始偏差
        aging_rate = rng.uniform(2.0, 9.0)              # ppm / 1000h
        for hours in (0, 500, 1000):
            drift = aging_rate * hours / 1000.0
            noise = rng.normal(0, 1.2)                  # 测量噪声
            freq = NOMINAL * (1 + (base_ppm + drift + noise) * 1e-6)
            rows.append({"sample": s, "hours": hours, "freq_mhz": round(freq, 6)})
    return pd.DataFrame(rows)


def grr_data(seed: int = 20261207) -> pd.DataFrame:
    rng = np.random.RandomState(seed + 1)
    parts = np.linspace(-20, 20, 10)                    # 零件间真实差异（ppm）
    operators = ["A", "B", "C"]
    op_bias = {"A": 0.6, "B": -0.4, "C": 0.9}           # 检验员偏倚
    rows = []
    for i, p in enumerate(parts, start=1):
        for op in operators:
            for trial in (1, 2, 3):
                value = p + op_bias[op] + rng.normal(0, 1.5)
                rows.append({
                    "part": "P%02d" % i,
                    "operator": op,
                    "trial": trial,
                    "value": round(float(value), 2),
                })
    return pd.DataFrame(rows)


def main() -> None:
    data_dir = os.path.join(BASE, "data")
    os.makedirs(data_dir, exist_ok=True)
    aging_data().to_csv(os.path.join(data_dir, "aging_frequency.csv"), index=False)
    grr_data().to_csv(os.path.join(data_dir, "grr_study.csv"), index=False)
    print("示例数据已生成 ->", data_dir)


if __name__ == "__main__":
    main()
