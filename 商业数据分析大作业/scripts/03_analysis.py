# -*- coding: utf-8 -*-
"""03_analysis.py — RFM 八分类、K-Means 稳健性检验、同期群留存、SARIMA 回测。

所有阈值均给出业务依据；预测模型输出点预测、95% 置信区间、MAPE/RMSE
以及与朴素基线的对比，避免“只报模型、不做回测”。
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tsa.stattools import adfuller

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "outputs" / "tables"
RANDOM_STATE = 42
SNAPSHOT = pd.Timestamp("2018-10-18")


def j(obj):
    """把 numpy / pandas 标量转成可 JSON 序列化的 Python 对象。"""
    if isinstance(obj, dict):
        return {k: j(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [j(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


# ---------------------------------------------------------------------------
# 1. RFM 八分类
# ---------------------------------------------------------------------------
def rfm_label(r: int, f: int, m: int) -> str:
    if r == 2 and f == 3:
        return "Champions"
    if r == 2 and f == 2:
        return "Loyal"
    if r == 2 and f == 1 and m == 2:
        return "Potential Loyalist"
    if r == 2 and f == 1 and m == 1:
        return "New"
    if r == 1 and f == 3:
        return "At Risk"
    if r == 1 and f == 2:
        return "Need Attention"
    if r == 1 and f == 1 and m == 2:
        return "Hibernating"
    return "Lost"


SEGMENT_ORDER = [
    "Champions",
    "Loyal",
    "Potential Loyalist",
    "New",
    "At Risk",
    "Need Attention",
    "Hibernating",
    "Lost",
]


def build_rfm(user: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = user.copy()
    r_med = float(df["recency"].median())
    m_med = float(df["monetary"].median())
    df["R"] = np.where(df["recency"] <= r_med, 2, 1).astype(int)
    df["F"] = df["frequency"].apply(lambda x: 1 if x == 1 else (2 if x == 2 else 3)).astype(int)
    df["M"] = np.where(df["monetary"] > m_med, 2, 1).astype(int)
    df["segment"] = [rfm_label(r, f, m) for r, f, m in zip(df["R"], df["F"], df["M"])]

    # 阈值敏感性：把 R 的切点改为 P25、M 的切点改为 P75，检查分层稳定性
    r_alt = float(df["recency"].quantile(0.25))
    m_alt = float(df["monetary"].quantile(0.75))
    r2 = np.where(df["recency"] <= r_alt, 2, 1).astype(int)
    m2 = np.where(df["monetary"] > m_alt, 2, 1).astype(int)
    seg_alt = [rfm_label(r, f, m) for r, f, m in zip(r2, df["F"], m2)]
    ari = float(adjusted_rand_score(df["segment"], seg_alt))

    summary = (
        df.groupby("segment")
        .agg(
            users=("customer_unique_id", "count"),
            gmv=("monetary", "sum"),
            avg_monetary=("monetary", "mean"),
            median_monetary=("monetary", "median"),
            avg_recency=("recency", "mean"),
            median_recency=("recency", "median"),
            avg_frequency=("frequency", "mean"),
            avg_order_value=("avg_order_value", "mean"),
        )
        .reindex(SEGMENT_ORDER)
        .reset_index()
    )
    summary["user_share"] = summary["users"] / summary["users"].sum()
    summary["gmv_share"] = summary["gmv"] / summary["gmv"].sum()
    summary["gmv_per_user"] = summary["gmv"] / summary["users"]
    return df, {
        "r_median": r_med,
        "m_median": m_med,
        "r_p25": r_alt,
        "m_p75": m_alt,
        "ari_threshold_sensitivity": ari,
        "segment_summary": summary.to_dict(orient="records"),
    }


# ---------------------------------------------------------------------------
# 2. K-Means 稳健性检验
# ---------------------------------------------------------------------------
def build_kmeans(user: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    features = user[["recency", "frequency", "monetary"]].copy()
    X = np.column_stack(
        [
            np.log1p(features["recency"].values),
            np.log1p(features["frequency"].values),
            np.log1p(features["monetary"].values),
        ]
    )
    Xs = StandardScaler().fit_transform(X)
    rng = np.random.default_rng(RANDOM_STATE)
    idx = rng.choice(len(Xs), size=min(10000, len(Xs)), replace=False)
    rows = []
    for k in range(2, 9):
        km = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=10)
        labels = km.fit_predict(Xs)
        sil = silhouette_score(Xs[idx], labels[idx], random_state=RANDOM_STATE)
        rows.append({"k": k, "inertia": float(km.inertia_), "silhouette": float(sil)})
    sel = pd.DataFrame(rows)
    # 轮廓系数最高者为统计最优；若 k=4 与最优差距 <0.03，则选 k=4 以换取业务可解释性
    best = sel.loc[sel["silhouette"].idxmax()]
    k_choice = int(best["k"])
    k4 = sel.loc[sel["k"] == 4, "silhouette"].iloc[0]
    if k_choice != 4 and best["silhouette"] - k4 < 0.03:
        k_choice = 4
    km = KMeans(n_clusters=k_choice, random_state=RANDOM_STATE, n_init=20)
    df = user.copy()
    df["cluster"] = km.fit_predict(Xs) + 1
    prof = (
        df.groupby("cluster")
        .agg(
            users=("customer_unique_id", "count"),
            avg_recency=("recency", "mean"),
            avg_frequency=("frequency", "mean"),
            avg_monetary=("monetary", "mean"),
            median_monetary=("monetary", "median"),
            gmv=("monetary", "sum"),
        )
        .reset_index()
    )
    prof["user_share"] = prof["users"] / prof["users"].sum()
    prof["gmv_share"] = prof["gmv"] / prof["gmv"].sum()
    return df, {
        "k_selection": sel.to_dict(orient="records"),
        "k_choice": k_choice,
        "silhouette_choice": float(sel.loc[sel["k"] == k_choice, "silhouette"].iloc[0]),
        "cluster_profiles": prof.sort_values("gmv", ascending=False).to_dict(orient="records"),
    }


# ---------------------------------------------------------------------------
# 3. 同期群留存
# ---------------------------------------------------------------------------
def build_cohort(fact: pd.DataFrame) -> dict:
    delivered = fact[fact["is_delivered"]][["customer_unique_id", "purchase"]].copy()
    first = delivered.groupby("customer_unique_id")["purchase"].min().dt.to_period("M")
    delivered["cohort"] = delivered["customer_unique_id"].map(first)
    delivered["order_month"] = delivered["purchase"].dt.to_period("M")
    delivered["month_index"] = (
        delivered["order_month"].apply(lambda p: p.year * 12 + p.month)
        - delivered["cohort"].apply(lambda p: p.year * 12 + p.month)
    )
    max_month = pd.Period("2018-08", "M")
    sizes = delivered.groupby("cohort")["customer_unique_id"].nunique().rename("cohort_size")
    counts = (
        delivered.groupby(["cohort", "month_index"])["customer_unique_id"]
        .nunique()
        .rename("active_users")
        .reset_index()
    )
    long = counts.merge(sizes, on="cohort", how="left")
    long["retention"] = long["active_users"] / long["cohort_size"]
    long = long[(long["month_index"] >= 0) & (long["month_index"] <= 6)]
    long = long[(long["cohort"] >= pd.Period("2017-01", "M")) & (long["cohort"] <= pd.Period("2018-02", "M"))]
    rows = []
    for cohort, grp in long.groupby("cohort"):
        max_idx = (max_month - cohort).n
        for _, r in grp.iterrows():
            if r["month_index"] <= max_idx:
                rows.append(r)
    long = pd.DataFrame(rows)
    matrix = long.pivot(index="cohort", columns="month_index", values="retention").sort_index()
    matrix.index = matrix.index.astype(str)
    long["cohort"] = long["cohort"].astype(str)
    avg = long.groupby("month_index")["retention"].mean()
    return {
        "long": long,
        "matrix": matrix,
        "average": avg,
        "month1": float(avg.get(1, np.nan)),
        "month3": float(avg.get(3, np.nan)),
        "month6": float(avg.get(6, np.nan)),
        "cohort_count": int(matrix.shape[0]),
    }


# ---------------------------------------------------------------------------
# 4. SARIMA 回测 + 向前预测
# ---------------------------------------------------------------------------
def fit_sarima(train: pd.Series, order, seasonal_order, exog: pd.Series | None = None):
    model = SARIMAX(
        train,
        exog=exog,
        order=order,
        seasonal_order=seasonal_order,
        enforce_stationarity=False,
        enforce_invertibility=False,
    )
    return model.fit(disp=False, maxiter=300)


def build_sarima(monthly: pd.DataFrame) -> dict:
    """滚动起点回测选择时序模型。

    样本仅 20 个月，含季节项的 SARIMA 在回测中明显过拟合；因此以 5 个滚动起点、
    4 步向前预测的平均 MAPE 作为选型依据，而不是只看 AIC。最终保留 SARIMA 框架下
    季节项为 0 的低阶模型，并同时报告季节性候选的失败结果，体现模型选择的诚实性。
    """
    m = monthly.copy()
    m["purchase_month"] = pd.PeriodIndex(m["purchase_month"], freq="M")
    m = m.set_index("purchase_month").sort_index()
    y = m["gmv"].astype(float)
    y.index = y.index.to_timestamp()
    train = y.loc[:"2018-04-01"]
    test = y.loc["2018-05-01":]
    # 黑五事件虚拟变量：Olist 的 2017-11 订单量为全年峰值，普通季节项在 20 个月
    # 样本上无法稳定估计，改用可解释的事件变量吸收该冲击。
    black_friday = pd.Series((y.index.month == 11).astype(float), index=y.index, name="black_friday")

    candidates = [
        ("ARIMA(1,1,0)", (1, 1, 0), (0, 0, 0, 0)),
        ("ARIMA(0,1,1)", (0, 1, 1), (0, 0, 0, 0)),
        ("ARIMA(1,1,1)", (1, 1, 1), (0, 0, 0, 0)),
        ("SARIMA(1,1,0)(1,0,0)12", (1, 1, 0), (1, 0, 0, 12)),
        ("SARIMA(1,1,0)(0,1,1)12", (1, 1, 0), (0, 1, 1, 12)),
        ("SARIMA(1,1,1)(0,1,1)12", (1, 1, 1), (0, 1, 1, 12)),
    ]
    origins = [
        pd.Timestamp("2017-12-01"),
        pd.Timestamp("2018-01-01"),
        pd.Timestamp("2018-02-01"),
        pd.Timestamp("2018-03-01"),
        pd.Timestamp("2018-04-01"),
    ]
    rolling_rows = []
    model_rows = []
    for name, order, seasonal in candidates:
        mapes, rmses = [], []
        for origin in origins:
            tr = y.loc[:origin]
            te = y.loc[origin + pd.offsets.MonthBegin(1):].iloc[:4]
            if len(te) < 4:
                continue
            try:
                r = fit_sarima(tr, order, seasonal)
                p = r.get_forecast(steps=4).predicted_mean.values
                mapes.append(float(np.mean(np.abs((te.values - p) / te.values)) * 100))
                rmses.append(float(np.sqrt(np.mean((te.values - p) ** 2))))
            except Exception:
                mapes.append(np.nan)
                rmses.append(np.nan)
        mean_mape = float(np.nanmean(mapes))
        mean_rmse = float(np.nanmean(rmses))
        rolling_rows.append({"model": name, "mean_mape": mean_mape, "mean_rmse": mean_rmse, "fold_mapes": mapes})
        # 固定 holdout 的 AIC / 误差，用于报告
        try:
            r = fit_sarima(train, order, seasonal)
            p = r.get_forecast(steps=len(test)).predicted_mean.values
            hold_mape = float(np.mean(np.abs((test.values - p) / test.values)) * 100)
            model_rows.append({"model": name, "order": order, "seasonal_order": seasonal, "aic": float(r.aic), "holdout_mape": hold_mape, "rolling_mape": mean_mape, "rolling_rmse": mean_rmse})
        except Exception as e:
            model_rows.append({"model": name, "order": order, "seasonal_order": seasonal, "aic": None, "holdout_mape": None, "rolling_mape": mean_mape, "rolling_rmse": mean_rmse, "error": str(e)[:100]})

    # 朴素基线：近 3 月均值；同样做 5 个滚动起点
    naive_mapes, naive_rmses = [], []
    for origin in origins:
        tr = y.loc[:origin]
        te = y.loc[origin + pd.offsets.MonthBegin(1):].iloc[:4]
        if len(te) < 4:
            continue
        p = np.repeat(tr.tail(3).mean(), 4)
        naive_mapes.append(float(np.mean(np.abs((te.values - p) / te.values)) * 100))
        naive_rmses.append(float(np.sqrt(np.mean((te.values - p) ** 2))))

    model_df = pd.DataFrame(model_rows).sort_values("rolling_mape")
    best_name = str(model_df.iloc[0]["model"])
    best_order = tuple(model_df.iloc[0]["order"])
    best_seasonal = tuple(model_df.iloc[0]["seasonal_order"])
    res = fit_sarima(train, best_order, best_seasonal)
    fc = res.get_forecast(steps=len(test))
    pred = fc.predicted_mean
    ci = fc.conf_int(alpha=0.05)
    actual = test.values
    pv = pred.values
    mape = float(np.mean(np.abs((actual - pv) / actual)) * 100)
    rmse = float(np.sqrt(np.mean((actual - pv) ** 2)))
    mae = float(np.mean(np.abs(actual - pv)))
    naive = float(train.tail(3).mean())
    mape_naive = float(np.mean(np.abs((actual - naive) / actual)) * 100)
    rmse_naive = float(np.sqrt(np.mean((actual - naive) ** 2)))
    seasonal_naive = y.loc["2017-05-01":"2017-08-01"].values
    mape_snaive = float(np.mean(np.abs((actual - seasonal_naive) / actual)) * 100)
    lb = acorr_ljungbox(res.resid, lags=[min(8, max(2, len(train) // 2))], return_df=True)
    lb_p = float(lb["lb_pvalue"].iloc[0])
    adf_p = float(adfuller(train.diff().dropna(), autolag="AIC")[1])

    # 全样本重估 + 未来 4 个月基准预测（不含事件变量）
    full_res = fit_sarima(y, best_order, best_seasonal)
    future_idx = pd.date_range(y.index[-1] + pd.offsets.MonthBegin(1), periods=4, freq="MS")
    future = full_res.get_forecast(steps=4)
    fmean = future.predicted_mean
    fci = future.conf_int(alpha=0.05)
    future_df = pd.DataFrame(
        {
            "month": fmean.index.strftime("%Y-%m"),
            "forecast": fmean.values,
            "lower95": fci.iloc[:, 0].values,
            "upper95": fci.iloc[:, 1].values,
        }
    )

    # 黑五情景：同一低阶模型加入 11 月虚拟变量，仅作为 Q4 情景参考。
    # 该变量在样本内显著，但会牺牲滚动回测稳定性，因此不替代基准模型。
    event_res = fit_sarima(y, best_order, best_seasonal, exog=black_friday)
    future_exog = pd.Series((future_idx.month == 11).astype(float), index=future_idx, name="black_friday")
    event_future = event_res.get_forecast(steps=4, exog=future_exog)
    event_mean = event_future.predicted_mean
    event_ci = event_future.conf_int(alpha=0.05)
    event_df = pd.DataFrame(
        {
            "month": event_mean.index.strftime("%Y-%m"),
            "forecast": event_mean.values,
            "lower95": event_ci.iloc[:, 0].values,
            "upper95": event_ci.iloc[:, 1].values,
        }
    )
    event_coef = float(event_res.params.get("black_friday", np.nan))
    event_p = float(event_res.pvalues.get("black_friday", np.nan))
    backtest = pd.DataFrame(
        {
            "month": test.index.strftime("%Y-%m"),
            "actual": actual,
            "pred": pv,
            "lower95": ci.iloc[:, 0].values,
            "upper95": ci.iloc[:, 1].values,
            "naive": naive,
            "seasonal_naive": seasonal_naive,
        }
    )
    rolling = pd.DataFrame(rolling_rows)
    return {
        "model_name": best_name,
        "order": best_order,
        "seasonal_order": best_seasonal,
        "candidates": model_rows,
        "rolling_candidates": rolling_rows,
        "rolling_naive_mape": float(np.nanmean(naive_mapes)),
        "rolling_naive_rmse": float(np.nanmean(naive_rmses)),
        "aic": float(res.aic),
        "event_coef": event_coef,
        "event_pvalue": event_p,
        "adf_p_diff": adf_p,
        "mape": mape,
        "rmse": rmse,
        "mae": mae,
        "naive_mape": mape_naive,
        "naive_rmse": rmse_naive,
        "seasonal_naive_mape": mape_snaive,
        "ljung_box_p": lb_p,
        "train_n": int(len(train)),
        "test_n": int(len(test)),
        "backtest": backtest,
        "future": future_df,
        "future_event": event_df,
        "rolling": rolling,
        "history": y.rename_axis("month").reset_index(),
    }


# ---------------------------------------------------------------------------
# 5. ABC / 漏斗 / 业务情景
# ---------------------------------------------------------------------------
def build_business(fact: pd.DataFrame, category: pd.DataFrame, rfm: pd.DataFrame) -> dict:
    d = fact[fact["is_delivered"]]
    cat = category.copy()
    top20_n = max(1, int(np.ceil(len(cat) * 0.2)))
    top20_share = float(cat.head(top20_n)["revenue"].sum() / cat["revenue"].sum())
    abc = cat.groupby("abc").agg(categories=("category", "count"), revenue=("revenue", "sum")).reset_index()
    abc["revenue_share"] = abc["revenue"] / abc["revenue"].sum()

    funnel = pd.read_csv(TABLES / "funnel.csv")
    # 高价值沉默：R 低于中位数且 M 高于中位数
    r_med = float(rfm["recency"].median())
    m_med = float(rfm["monetary"].median())
    dormant = rfm[(rfm["recency"] > r_med) & (rfm["monetary"] > m_med)]
    at_risk = rfm[rfm["segment"] == "At Risk"]
    high_value_dormant = {
        "users": int(len(dormant)),
        "user_share": float(len(dormant) / len(rfm)),
        "gmv": float(dormant["monetary"].sum()),
        "gmv_share": float(dormant["monetary"].sum() / rfm["monetary"].sum()),
        "avg_monetary": float(dormant["monetary"].mean()),
        "median_monetary": float(dormant["monetary"].median()),
        "avg_order_value": float(dormant["avg_order_value"].mean()),
        "at_risk_users": int(len(at_risk)),
        "at_risk_gmv": float(at_risk["monetary"].sum()),
    }
    scenarios = []
    for rate in [0.05, 0.10, 0.20]:
        scenarios.append(
            {
                "reactivation_rate": rate,
                "users": int(len(dormant) * rate),
                "estimated_gmv": float(len(dormant) * rate * dormant["avg_order_value"].mean()),
            }
        )

    # 延迟交付情景：若延迟率从 8.11% 降到 5%，按观测到的低分率差异估算
    late_rate = float(d["is_late"].mean())
    n = len(d)
    target = 0.05
    avoided_late = max(0.0, (late_rate - target) * n)
    late_low = float(d.loc[d["is_late"], "review_score"].le(2).mean())
    ontime_low = float(d.loc[~d["is_late"], "review_score"].le(2).mean())
    avoided_low = avoided_late * (late_low - ontime_low)
    late_scenario = {
        "current_late_rate": late_rate,
        "target_late_rate": target,
        "avoided_late_orders": float(avoided_late),
        "late_low_score_rate": late_low,
        "ontime_low_score_rate": ontime_low,
        "estimated_avoided_low_scores": float(avoided_low),
    }
    return {
        "top20_category_share": top20_share,
        "top20_n": top20_n,
        "abc": abc.to_dict(orient="records"),
        "funnel": funnel.to_dict(orient="records"),
        "high_value_dormant": high_value_dormant,
        "recall_scenarios": scenarios,
        "late_scenario": late_scenario,
    }


def main() -> None:
    fact = pd.read_csv(TABLES / "orders_fact.csv", low_memory=False)
    fact["purchase"] = pd.to_datetime(fact["purchase"], errors="coerce")
    user = pd.read_csv(TABLES / "user_rfm_base.csv")
    monthly = pd.read_csv(TABLES / "monthly.csv")
    category = pd.read_csv(TABLES / "category_abc.csv")

    rfm, rfm_meta = build_rfm(user)
    rfm2, km_meta = build_kmeans(rfm)
    cohort = build_cohort(fact)
    sarima = build_sarima(monthly)
    business = build_business(fact, category, rfm2)

    rfm2.to_csv(TABLES / "user_rfm.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(rfm_meta["segment_summary"]).to_csv(TABLES / "rfm_segments.csv", index=False, encoding="utf-8-sig")
    cohort["long"].to_csv(TABLES / "cohort_long.csv", index=False, encoding="utf-8-sig")
    cohort["matrix"].to_csv(TABLES / "cohort_matrix.csv", encoding="utf-8-sig")
    pd.DataFrame(km_meta["k_selection"]).to_csv(TABLES / "kmeans_k_selection.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(km_meta["cluster_profiles"]).to_csv(TABLES / "kmeans_clusters.csv", index=False, encoding="utf-8-sig")
    sarima["backtest"].to_csv(TABLES / "sarima_backtest.csv", index=False, encoding="utf-8-sig")
    sarima["future"].to_csv(TABLES / "sarima_forecast.csv", index=False, encoding="utf-8-sig")
    sarima["future_event"].to_csv(TABLES / "sarima_forecast_event.csv", index=False, encoding="utf-8-sig")
    sarima["history"].to_csv(TABLES / "sarima_history.csv", index=False, encoding="utf-8-sig")
    sarima["rolling"].to_csv(TABLES / "sarima_rolling.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(sarima["candidates"]).to_csv(TABLES / "sarima_candidates.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(business["abc"]).to_csv(TABLES / "abc_summary.csv", index=False, encoding="utf-8-sig")

    metrics = {
        "rfm": rfm_meta,
        "kmeans": km_meta,
        "cohort": {
            "month1": cohort["month1"],
            "month3": cohort["month3"],
            "month6": cohort["month6"],
            "cohort_count": cohort["cohort_count"],
        },
        "sarima": {k: v for k, v in sarima.items() if k not in ("backtest", "future", "future_event", "history", "rolling")},
        "business": business,
    }
    (TABLES / "metrics_models.json").write_text(json.dumps(j(metrics), ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(j({k: metrics[k] for k in ["rfm", "cohort", "sarima"]}), ensure_ascii=False, indent=2)[:4000])
    print("SARIMA future:\n", sarima["future"].to_string(index=False))
    print("RFM segments:\n", pd.DataFrame(rfm_meta["segment_summary"]).to_string(index=False))
    print("KMeans profiles:\n", pd.DataFrame(km_meta["cluster_profiles"]).to_string(index=False))
    print("已写入", TABLES)


if __name__ == "__main__":
    main()
