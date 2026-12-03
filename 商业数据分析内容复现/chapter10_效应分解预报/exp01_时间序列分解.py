# -*- coding: utf-8 -*-
"""AirPassengers 航空客流时间序列的效应分解（趋势/季节/随机）。

业务背景：教材第10章用"效应分解方法做预报"，把月度航空客流拆成
          趋势效应(T)、季节效应(S)与随机效应(I)。原始序列呈现明显的
          "波动幅度随水平增大"特征，属乘法模型 Y=T×S×I。
数据来源：chapter10_效应分解预报/data/AirPassengers.csv，
          144 个月（1949-1960），字段 DATE(如 1/1/1949)、AIR(客流数)、ln_AIR。
分析目标：1) 解析为月度 PeriodIndex；2) 画原始与对数序列；
          3) 用 12 个月中心移动平均估计趋势；4) 在对数域做加法分解
          （等价于原域乘法分解），并用 statsmodels 交叉验证；
          5) 计算 12 个月季节指数；6) 输出分解 CSV 与多面板图。
Power BI/WPS → Python 迁移要点：
          WPS/PowerBI 中需手工建辅助列做中心移动平均与季节指数；Python 用
          pandas.rolling + groupby 直接完成，statsmodels.seasonal_decompose 可复核。
          对原序列取对数后，乘法关系 log(Y)=log(T)+log(S)+log(I) 变为加法，
          方差趋于稳定（波动幅度不再随水平放大），便于线性回归/预报。
"""
import sys
from pathlib import Path
import warnings

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import matplotlib.pyplot as plt
from common import (setup_chinese_font, read_csv, save_fig, save_csv,
                    section, report)
from statsmodels.tsa.seasonal import seasonal_decompose
warnings.filterwarnings("ignore")

setup_chinese_font()


def build_decomposition(series):
    """在对数域用 12 个月中心移动平均做经典加法分解，返回各成分 DataFrame。"""
    log_y = np.log(series.astype(float))
    # 2×12 中心移动平均：先算 12 月滑动均值，再做 2 期居中平均，消除相位偏移
    ma12 = log_y.rolling(window=12, center=True).mean()
    trend = ma12.rolling(window=2, center=True).mean()
    # 剔除趋势后按"月份"求平均得到季节指数（加法尺度）
    detr = log_y - trend
    month = pd.Series(log_y.index.month, index=log_y.index, name="month")
    seasonal_by_month = detr.groupby(month).mean()
    seasonal = month.map(seasonal_by_month)
    resid = log_y - trend - seasonal
    return pd.DataFrame({
        "AIR": series.astype(float),
        "ln_AIR": log_y,
        "trend_log": trend,
        "seasonal_log": seasonal,
        "residual_log": resid,
        "month": month,
    }), seasonal_by_month


def main():
    section("第10章 exp01：AirPassengers 时间序列效应分解")

    # ---------- 1. 读取与清洗 ----------
    df = read_csv(HERE / "data" / "AirPassengers.csv")
    df = df.dropna(subset=["DATE", "AIR"])
    df["AIR"] = pd.to_numeric(df["AIR"], errors="coerce")
    df = df.dropna(subset=["AIR"])
    # DATE 形如 1/1/1949（月/日/年）
    dt = pd.to_datetime(df["DATE"], format="%m/%d/%Y", errors="coerce")
    df = df.loc[dt.notna()].copy()
    df["DATE"] = dt.loc[dt.notna()]
    df = df.set_index(pd.PeriodIndex(df["DATE"], freq="M")).sort_index()
    series = df["AIR"].astype(float)
    series.index = series.index.to_timestamp()
    report("样本区间", f"{series.index.min():%Y-%m} ~ {series.index.max():%Y-%m}")
    report("样本量", f"{len(series)} 个月")
    report("客流均值", round(series.mean(), 1))

    section("2. 原始序列 vs 对数序列（验证对数稳定方差）")
    fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    axes[0].plot(series.index, series.values, color="#1f77b4")
    axes[0].set_title("原始月度客流 AIR（波动幅度随水平增大 → 乘法模型）")
    axes[0].set_ylabel("客流数")
    axes[0].grid(alpha=0.3)
    axes[1].plot(series.index, np.log(series.values), color="#d62728")
    axes[1].set_title("对数序列 ln(AIR)（波动幅度趋于恒定 → 加法模型）")
    axes[1].set_ylabel("ln(客流)")
    axes[1].grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, "exp01_原始与对数序列", HERE)
    plt.close(fig)

    # ---------- 3. 手工分解（对数域加法） ----------
    section("3. 12 个月中心移动平均分解（对数域加法 = 原域乘法）")
    decomp, seasonal_by_month = build_decomposition(series)
    # statsmodels 交叉验证：原域乘法 + 对数域加法
    sm_mul = seasonal_decompose(series, model="multiplicative", period=12)
    sm_add = seasonal_decompose(np.log(series), model="additive", period=12)
    decomp["sm_mul_trend"] = sm_mul.trend.values
    decomp["sm_mul_seasonal"] = sm_mul.seasonal.values
    decomp["sm_mul_resid"] = sm_mul.resid.values
    decomp["sm_add_resid"] = sm_add.resid.values
    decomp.index.name = "date"
    save_csv(decomp.reset_index(), "exp01_分解结果", HERE)
    report("手工分解残差均值(应≈0)", round(decomp["residual_log"].mean(), 6))
    report("手工分解残差标准差", round(decomp["residual_log"].std(), 4))

    # ---------- 4. 季节指数 ----------
    section("4. 各月季节指数（对数域，均值≈0 表示无季节净偏移）")
    season_tbl = pd.DataFrame({
        "月份": seasonal_by_month.index,
        "季节指数_log": seasonal_by_month.values,
        "乘法季节因子": np.exp(seasonal_by_month.values),
    })
    season_tbl["乘法季节因子"] = season_tbl["乘法季节因子"].round(4)
    report("季节指数均值", round(seasonal_by_month.mean(), 6))
    report("最强旺季月份", int(season_tbl.loc[season_tbl["乘法季节因子"].idxmax(), "月份"]))
    report("最弱淡季月份", int(season_tbl.loc[season_tbl["乘法季节因子"].idxmin(), "月份"]))
    save_csv(season_tbl, "exp01_季节指数", HERE)
    print(season_tbl.to_string(index=False))

    # ---------- 5. 多面板图 ----------
    section("5. 绘制分解多面板图")
    fig, axes = plt.subplots(4, 1, figsize=(11, 11), sharex=True)
    axes[0].plot(series.index, series.values, label="原始 AIR", color="#1f77b4")
    axes[0].plot(series.index, np.exp(decomp["trend_log"]), label="趋势×季节(拟合)",
                 color="#d62728", ls="--", alpha=0.8)
    axes[0].set_title("(a) 原始序列与中心移动平均趋势")
    axes[0].legend(loc="upper left"); axes[0].grid(alpha=0.3)
    axes[1].plot(decomp.index, decomp["trend_log"], color="#2ca02c")
    axes[1].set_title("(b) 趋势成分 log(T)（12月中心移动平均）")
    axes[1].grid(alpha=0.3)
    axes[2].plot(decomp.index, decomp["seasonal_log"], color="#ff7f0e")
    axes[2].set_title("(c) 季节成分 log(S)（按月的季节指数）")
    axes[2].grid(alpha=0.3)
    axes[3].plot(decomp.index, decomp["residual_log"], color="#9467bd", lw=0.9)
    axes[3].axhline(0, color="k", lw=0.8)
    axes[3].set_title("(d) 随机成分 log(I)（残差）")
    axes[3].grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, "exp01_分解多面板", HERE)
    plt.close(fig)

    # 季节因子柱状图
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(season_tbl["月份"].astype(int), season_tbl["乘法季节因子"], color="#17becf")
    ax.axhline(1.0, color="k", ls="--", lw=1)
    ax.set_xticks(range(1, 13))
    ax.set_xlabel("月份"); ax.set_ylabel("乘法季节因子")
    ax.set_title("各月乘法季节因子（>1 为旺季，<1 为淡季）")
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    save_fig(fig, "exp01_月份季节因子", HERE)
    plt.close(fig)

    section("完成")
    report("输出", "exp01_分解结果.csv / exp01_季节指数.csv + 4 张图")


if __name__ == "__main__":
    main()
