# -*- coding: utf-8 -*-
"""相关分析：Pearson 相关系数、显著性检验与一元线性回归。

业务背景：企业想探究"投入成本(x)"与"产出收益(y)"之间是否存在线性关系。通过计算 Pearson
          相关系数及其显著性 p 值，判断两者线性相关的方向与强度；再拟合一元线性回归方程
          y = a·x + b，用散点图+拟合直线与残差图直观展示拟合效果。
数据来源：data/3-1相关分析.xlsx 的"原始数据"工作表（y、x 两列，58 组观测）。
分析目标：① 用 scipy.stats.pearsonr 计算相关系数 r 与双侧 p 值；② 用 scipy.stats.linregress
          求斜率、截距、R² 与标准误；③ 绘制带拟合直线的散点图和残差图；④ 输出结果 CSV。
Excel/Power BI → Python 迁移要点：Power BI 中用 CORREL() 求相关系数、用散点图趋势线
          得到回归方程；Python 中直接用 scipy.stats 给出 r/p 与回归统计量，并用 matplotlib
          绘制拟合线与残差诊断图，统计口径更透明、可复现。
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from scipy import stats

from common import (setup_chinese_font, read_csv, read_excel, save_fig,
                    save_csv, section, report, DATA)

setup_chinese_font()


def load_and_clean():
    """读取原始数据并清洗：强转数值、剔除缺失，返回 x/y Series。"""
    df = read_excel(HERE / "data" / "3-1相关分析.xlsx", sheet_name="原始数据")
    for col in ("x", "y"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    before = len(df)
    df = df.dropna(subset=["x", "y"])
    if len(df) < before:
        print(f"  [清洗] 剔除 {before - len(df)} 条 x/y 缺失或非数值的脏记录")
    return df


def compute_stats(df):
    """计算 Pearson 相关系数与显著性、一元线性回归统计量。"""
    x, y = df["x"].values, df["y"].values
    r, p = stats.pearsonr(x, y)
    reg = stats.linregress(x, y)  # slope, intercept, rvalue, pvalue, stderr
    fitted = reg.slope * x + reg.intercept
    residual = y - fitted
    summary = pd.DataFrame({
        "指标": ["样本量n", "Pearson相关系数r", "显著性p值(双侧)", "判定系数R²",
               "回归斜率a", "回归截距b", "斜率标准误", "回归方程"],
        "数值": [len(df), f"{r:.6f}", f"{p:.6e}", f"{reg.rvalue**2:.6f}",
               f"{reg.slope:.6f}", f"{reg.intercept:.6f}", f"{reg.stderr:.6f}",
               f"y = {reg.slope:.4f}x + {reg.intercept:.4f}"],
    })
    detail = df.copy()
    detail["拟合值"] = fitted
    detail["残差"] = residual
    return summary, detail, (r, p, reg)


def plot_scatter_fit(detail, reg, r, p):
    """绘制散点图与拟合直线。"""
    x, y = detail["x"], detail["y"]
    xs = np.linspace(x.min(), x.max(), 100)
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.scatter(x, y, c="#3498db", alpha=0.75, s=45, edgecolors="white", label="观测点")
    ax.plot(xs, reg.slope * xs + reg.intercept, color="#e74c3c", lw=2,
            label=f"拟合线: y={reg.slope:.3f}x{reg.intercept:+.3f}")
    ax.set_xlabel("投入成本 x")
    ax.set_ylabel("产出收益 y")
    ax.set_title(f"x 与 y 的散点图与线性回归拟合  (r={r:.4f}, p={p:.2e})")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, "exp06_散点与拟合直线", HERE)
    plt.close(fig)


def plot_residuals(detail):
    """绘制残差图（残差 vs 拟合值），用于检验线性模型残差的随机性。"""
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(detail["拟合值"], detail["残差"], c="#16a085", alpha=0.75,
               s=45, edgecolors="white")
    ax.axhline(0, color="#e74c3c", ls="--", lw=1.5)
    ax.set_xlabel("拟合值 ŷ")
    ax.set_ylabel("残差 (y - ŷ)")
    ax.set_title("线性回归残差图")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, "exp06_残差图", HERE)
    plt.close(fig)


def main():
    section("实验6 相关分析")
    df = load_and_clean()
    report("有效样本量", len(df))
    report("x 范围", f"{df['x'].min():.2f} ~ {df['x'].max():.2f}")
    report("y 范围", f"{df['y'].min():.2f} ~ {df['y'].max():.2f}")

    summary, detail, (r, p, reg) = compute_stats(df)
    report("Pearson 相关系数 r", f"{r:.6f}")
    report("显著性 p 值(双侧)", f"{p:.6e}")
    report("判定系数 R²", f"{reg.rvalue**2:.6f}")
    report("回归方程", f"y = {reg.slope:.4f}x + {reg.intercept:.4f}")

    strength = "极强" if abs(r) >= 0.8 else "强" if abs(r) >= 0.6 else \
               "中等" if abs(r) >= 0.4 else "弱" if abs(r) >= 0.2 else "极弱"
    direction = "正" if r > 0 else "负"
    report("相关强度判断", f"{direction}向{strength}线性相关" +
           ("（p<0.05，显著）" if p < 0.05 else "（p≥0.05，不显著）"))

    section("相关与回归分析结果")
    print(summary.to_string(index=False))

    save_csv(summary, "exp06_相关与回归结果", HERE)
    save_csv(detail, "exp06_回归拟合明细", HERE)
    plot_scatter_fit(detail, reg, r, p)
    plot_residuals(detail)
    print("\n实验6 完成。")


if __name__ == "__main__":
    main()
