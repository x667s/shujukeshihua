# -*- coding: utf-8 -*-
"""信用卡消费额：节日效应剔除 + SARIMA 时间序列预测。

业务背景：教材第10章 WPS/PowerBI "时间序列预测"案例。信用卡日消费额可
          分解为 趋势(T) + 周/月季节(S) + 节日效应(H) + 随机(I)。节假日
          （如春节、黄金周）会造成消费尖峰，属可解释的异常效应，预报前
          应先剔除，否则会污染趋势与季节估计。教材提供两份数据：含节日
          （原始 POS 金额）与去除节日（平滑/归一化后的消费额），正好用于
          对照"效应分解"思想。
数据来源：chapter10_效应分解预报/data/信用卡消费额_含节日.xlsx（sheet pos，
          date/amount，2013-03 每日原始金额）与
          信用卡消费额_去除节日.xlsx（日期/信用卡消费额，剔除节日后的序列，
          2013-03 共 31 天）。
分析目标：1) 载入并对照两条序列；2) 在剔除节日序列上做训练/测试划分，
          对比 naive、seasonal-naive(周) 与 SARIMA 的 MAE/RMSE；
          3) 用 SARIMA 在全序列上拟合，预测未来 N 步并给出置信区间；
          4) 输出预测 CSV 与图表。
Power BI/WPS → Python 迁移要点：
          WPS 的"AI 时间序列预测"是黑箱；Python 用 statsmodels.SARIMAX 显式
          设定 (p,d,q)×(P,D,Q,s)。序列仅 31 天，故取小阶数 (1,1,1) 并在
          对数域拟合以稳定方差、保证数值稳定；周周期 s=7 由 seasonal-naive
          基线体现。全部 warnings 抑制，运行数秒内完成。
"""
import sys
from pathlib import Path
import warnings

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import matplotlib.pyplot as plt
from common import (setup_chinese_font, read_excel, save_fig, save_csv,
                    section, report)
from statsmodels.tsa.statespace.sarimax import SARIMAX
warnings.filterwarnings("ignore")

setup_chinese_font()
HORIZON = 14          # 未来预测步数（天）
TEST_SIZE = 7         # 留出测试集长度（最后一周）


def load_series():
    """读取含节日与去除节日两条日序列，返回 (原始, 清洗) 两个 Series。"""
    raw = read_excel(HERE / "data" / "信用卡消费额_含节日.xlsx", sheet_name="pos")
    raw.columns = [str(c).strip() for c in raw.columns]
    raw["date"] = pd.to_datetime(raw["date"], errors="coerce")
    raw["amount"] = pd.to_numeric(raw["amount"], errors="coerce")
    raw = raw.dropna().set_index("date")["amount"].sort_index()

    cln = read_excel(HERE / "data" / "信用卡消费额_去除节日.xlsx", sheet_name=0)
    cln.columns = [str(c).strip() for c in cln.columns]
    date_col, val_col = cln.columns[0], cln.columns[1]
    cln[date_col] = pd.to_datetime(cln[date_col], errors="coerce")
    cln[val_col] = pd.to_numeric(cln[val_col], errors="coerce")
    cln = cln.dropna().set_index(date_col)[val_col].sort_index()
    cln.name = "cleaned_amount"
    return raw, cln


def fit_sarima_log(train, steps, order=(1, 1, 1), seasonal_order=(0, 0, 1, 7)):
    """在对数域拟合 SARIMA 并预测 steps 步，返回 (均值, 下界, 上界) 原尺度。"""
    log_y = np.log(train.astype(float))
    # 序列短，季节周期用周(s=7)；statsmodels 数值不稳定时逐级回退
    candidates = [
        (order, seasonal_order),
        ((1, 1, 1), (0, 0, 0, 0)),
        ((0, 1, 1), (0, 0, 0, 0)),
    ]
    last_err = None
    for o, so in candidates:
        try:
            model = SARIMAX(log_y, order=o, seasonal_order=so,
                            enforce_stationarity=True,
                            enforce_invertibility=True,
                            trend="n")
            res = model.fit(disp=False, maxiter=150)
            fc = res.get_forecast(steps=steps)
            mean = np.exp(fc.predicted_mean)
            ci = np.exp(fc.conf_int(alpha=0.05))
            return mean, ci.iloc[:, 0], ci.iloc[:, 1], (o, so)
        except Exception as exc:  # pragma: no cover - 数值回退
            last_err = exc
            continue
    raise RuntimeError(f"SARIMA 所有候选阶数均拟合失败: {last_err}")


def evaluate(y):
    """训练/测试划分，对比三种预测方法的 MAE / RMSE。"""
    train, test = y.iloc[:-TEST_SIZE], y.iloc[-TEST_SIZE:]
    # 1) naive：重复最后一个观测
    naive = pd.Series([train.iloc[-1]] * len(test), index=test.index)
    # 2) seasonal-naive(周)：用上一周同一天的训练观测
    snaive_vals = []
    for k in range(len(test)):
        idx = len(train) - 7 + (k % 7)
        snaive_vals.append(train.iloc[idx] if idx >= 0 else train.iloc[k % len(train)])
    snaive = pd.Series(snaive_vals, index=test.index)
    # 3) SARIMA
    fc_mean, _, _, used = fit_sarima_log(train, len(test))
    sarima = pd.Series(fc_mean.values, index=test.index)

    def metrics(pred):
        err = np.asarray(pred, dtype=float) - test.values.astype(float)
        return np.mean(np.abs(err)), np.sqrt(np.mean(err ** 2))

    rows = []
    for name, pred in [("naive", naive), ("seasonal_naive(7)", snaive), ("SARIMA", sarima)]:
        mae, rmse = metrics(pred)
        rows.append({"方法": name, "MAE": round(mae, 4), "RMSE": round(rmse, 4)})
    result = pd.DataFrame(rows)
    report("SARIMA 实际使用阶数", str(used))
    print(result.to_string(index=False))
    return result, test, naive, snaive, sarima


def main():
    section("第10章 exp02：信用卡消费额 节日效应剔除 + SARIMA 预测")
    raw, cln = load_series()
    report("含节日序列", f"{len(raw)} 天 均值={raw.mean():.0f}（原始POS金额）")
    report("去除节日序列", f"{len(cln)} 天 均值={cln.mean():.2f}（归一化消费额）")

    section("1. 含节日 vs 去除节日 序列对照（效应分解思想）")
    fig, ax1 = plt.subplots(figsize=(11, 5))
    ax1.plot(raw.index, raw.values, color="#1f77b4", label="含节日(原始金额)")
    ax1.set_ylabel("原始POS金额(元)", color="#1f77b4"); ax1.tick_params(axis="y", labelcolor="#1f77b4")
    ax2 = ax1.twinx()
    ax2.plot(cln.index, cln.values, color="#d62728", label="去除节日(归一化)")
    ax2.set_ylabel("去除节日消费额", color="#d62728"); ax2.tick_params(axis="y", labelcolor="#d62728")
    ax1.set_title("趋势 + 周季节 + 节日效应 + 随机：剔除节日前后对照")
    ax1.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, "exp02_节日效应对照", HERE)
    plt.close(fig)

    section("2. 留出法评估：naive / seasonal-naive / SARIMA")
    metrics, test, naive, snaive, sarima = evaluate(cln)
    save_csv(metrics, "exp02_模型对比", HERE)
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(test.index, test.values, "o-", label="真实值", color="k")
    ax.plot(test.index, naive.values, "s--", label="naive", alpha=0.8)
    ax.plot(test.index, snaive.values, "^--", label="seasonal-naive(7)", alpha=0.8)
    ax.plot(test.index, sarima.values, "d-", label="SARIMA", color="#d62728", lw=2)
    ax.set_title("测试集预测对比（最后一周）")
    ax.legend(); ax.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, "exp02_测试集预测对比", HERE)
    plt.close(fig)

    section(f"3. 全序列拟合 SARIMA，预测未来 {HORIZON} 步")
    fc_mean, lower, upper, used = fit_sarima_log(cln, HORIZON)
    future_index = pd.date_range(cln.index.max() + pd.Timedelta(days=1),
                                 periods=HORIZON, freq="D")
    forecast_df = pd.DataFrame({
        "date": future_index,
        "预测均值": np.round(fc_mean.values, 4),
        "CI下界": np.round(lower.values, 4),
        "CI上界": np.round(upper.values, 4),
    })
    save_csv(forecast_df, "exp02_未来预测", HERE)
    report("预测阶数", str(used))
    report("未来7日预测均值", round(float(np.mean(fc_mean.iloc[:7])), 2))
    print(forecast_df.to_string(index=False))

    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(cln.index, cln.values, label="历史(去除节日)", color="#1f77b4")
    ax.plot(future_index, fc_mean.values, label="SARIMA预测", color="#d62728", lw=2)
    ax.fill_between(future_index, lower.values, upper.values,
                    color="#d62728", alpha=0.2, label="95%置信区间")
    ax.axvline(cln.index.max(), color="gray", ls="--", lw=1)
    ax.set_title(f"信用卡消费额 SARIMA{used} 未来 {HORIZON} 天预测")
    ax.set_xlabel("日期"); ax.set_ylabel("消费额(去除节日)")
    ax.legend(); ax.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, "exp02_未来预测", HERE)
    plt.close(fig)

    section("完成")
    report("输出", "exp02_模型对比.csv / exp02_未来预测.csv + 3 张图")


if __name__ == "__main__":
    main()
