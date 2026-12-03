# -*- coding: utf-8 -*-
"""02_clean.py — 多表对齐、订单级事实表、用户级 RFM 基表与 cohort 基表。

关键治理点
1. customer_id 是订单级标识，customer_unique_id 才是跨订单用户键；
2. order_items 先按 order_id 聚合再关联，避免一对多 join 造成金额膨胀；
3. 营收口径采用支付金额 payment_value，并用商品金额 + 运费做交叉校验；
4. 仅保留 delivered 订单做价值/留存分析；取消、不可用订单不插补。
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
OUT = ROOT / "outputs" / "tables"
OUT.mkdir(parents=True, exist_ok=True)
RANDOM_STATE = 42
ANALYSIS_END = pd.Period("2018-08", "M")  # 2018-09/10 数据仅个位数，视为不完整月


def load(name: str) -> pd.DataFrame:
    return pd.read_pickle(CLEAN / f"{name}.pkl")


def mode_or_none(s: pd.Series):
    m = s.dropna().mode()
    return m.iat[0] if len(m) else None


def build_fact() -> tuple[pd.DataFrame, dict]:
    orders = load("orders")
    customers = load("customers")
    items = load("items")
    payments = load("payments")
    reviews = load("reviews")
    products = load("products")
    translation = load("translation")

    # 品类翻译；缺失品类保留为 unknown，不删除订单项
    prod = products.merge(translation, on="product_category_name", how="left")
    prod["category"] = (
        prod["product_category_name_english"]
        .fillna(prod["product_category_name"])
        .fillna("unknown")
    )

    item_cat = items.merge(prod[["product_id", "category"]], on="product_id", how="left")
    item_cat["category"] = item_cat["category"].fillna("unknown")

    # 订单项先聚合，防止 join 膨胀
    item_agg = (
        item_cat.groupby("order_id")
        .agg(
            item_total=("price", "sum"),
            freight_total=("freight_value", "sum"),
            n_items=("order_item_id", "count"),
            n_sellers=("seller_id", "nunique"),
        )
        .reset_index()
    )
    # 主品类：按订单内该品类商品金额最大者
    cat_rev = (
        item_cat.groupby(["order_id", "category"], as_index=False)["price"].sum()
        .sort_values(["order_id", "price"], ascending=[True, False])
        .drop_duplicates("order_id")
        .rename(columns={"category": "main_category"})
    )

    pay = payments.copy()
    pay["payment_type"] = pay["payment_type"].replace({"not_defined": "other"})
    pay_agg = (
        pay.groupby("order_id")
        .agg(
            pay_total=("payment_value", "sum"),
            n_payments=("payment_sequential", "count"),
            max_installments=("payment_installments", "max"),
        )
        .reset_index()
    )
    # 主支付方式：按支付金额最大者
    pay_main = (
        pay.groupby(["order_id", "payment_type"], as_index=False)["payment_value"].sum()
        .sort_values(["order_id", "payment_value"], ascending=[True, False])
        .drop_duplicates("order_id")
        .rename(columns={"payment_type": "main_payment_type"})
    )

    rev_agg = (
        reviews.groupby("order_id")
        .agg(review_score=("review_score", "mean"), n_reviews=("review_id", "count"))
        .reset_index()
    )

    fact = (
        orders.merge(
            customers[
                ["customer_id", "customer_unique_id", "customer_state", "customer_city"]
            ],
            on="customer_id",
            how="left",
            validate="one_to_one",
        )
        .merge(item_agg, on="order_id", how="left", validate="one_to_one")
        .merge(cat_rev, on="order_id", how="left", validate="one_to_one")
        .merge(pay_agg, on="order_id", how="left", validate="one_to_one")
        .merge(pay_main[["order_id", "main_payment_type"]], on="order_id", how="left", validate="one_to_one")
        .merge(rev_agg, on="order_id", how="left", validate="one_to_one")
    )

    fact["gmv"] = fact["pay_total"].fillna(fact["item_total"].fillna(0) + fact["freight_total"].fillna(0))
    fact["is_delivered"] = fact["order_status"].eq("delivered")
    fact["purchase"] = fact["order_purchase_timestamp"]
    fact["purchase_date"] = fact["purchase"].dt.date
    fact["purchase_month"] = fact["purchase"].dt.to_period("M")
    fact["purchase_year"] = fact["purchase"].dt.year
    fact["purchase_dow"] = fact["purchase"].dt.day_of_week
    fact["purchase_hour"] = fact["purchase"].dt.hour
    fact["delivery_days"] = (
        fact["order_delivered_customer_date"] - fact["purchase"]
    ).dt.total_seconds() / 86400
    fact["estimated_days"] = (
        fact["order_estimated_delivery_date"] - fact["purchase"]
    ).dt.total_seconds() / 86400
    fact["late_days"] = (
        fact["order_delivered_customer_date"] - fact["order_estimated_delivery_date"]
    ).dt.total_seconds() / 86400
    fact["is_late"] = fact["late_days"] > 0

    delivered = fact[fact["is_delivered"]].copy()

    # 金额口径校验：支付金额 vs 商品金额 + 运费
    base = delivered["item_total"].fillna(0) + delivered["freight_total"].fillna(0)
    valid = base > 0
    diff = (delivered.loc[valid, "gmv"] - base[valid]) / base[valid]
    validation = {
        "delivered_orders": int(len(delivered)),
        "gmv_payment": float(delivered["gmv"].sum()),
        "gmv_item_freight": float(base.sum()),
        "gmv_diff_pct": float((delivered["gmv"].sum() / base.sum() - 1) * 100),
        "abs_diff_le_1pct_share": float((diff.abs() <= 0.01).mean()),
        "abs_diff_le_5pct_share": float((diff.abs() <= 0.05).mean()),
        "median_abs_diff_pct": float(diff.abs().median() * 100),
        "orders_missing_item": int(delivered["item_total"].isna().sum()),
        "orders_missing_payment": int(delivered["pay_total"].isna().sum()),
    }

    # 双键 Frequency 对比：证明 customer_id 不能做用户键
    f_order = fact.groupby("customer_id")["order_id"].nunique()
    f_user = fact.groupby("customer_unique_id")["order_id"].nunique()
    key_cmp = pd.DataFrame(
        [
            {
                "key": "customer_id（订单级）",
                "n_keys": int(len(f_order)),
                "f1_share": float((f_order == 1).mean()),
                "f2_share": float((f_order == 2).mean()),
                "f3plus_share": float((f_order >= 3).mean()),
                "max_f": int(f_order.max()),
            },
            {
                "key": "customer_unique_id（用户级）",
                "n_keys": int(len(f_user)),
                "f1_share": float((f_user == 1).mean()),
                "f2_share": float((f_user == 2).mean()),
                "f3plus_share": float((f_user >= 3).mean()),
                "max_f": int(f_user.max()),
            },
        ]
    )

    return fact, {
        "validation": validation,
        "key_comparison": key_cmp.to_dict(orient="records"),
    }


def build_user(fact: pd.DataFrame) -> pd.DataFrame:
    delivered = fact[fact["is_delivered"]].copy()
    snapshot = delivered["purchase"].max() + pd.Timedelta(days=1)
    g = delivered.groupby("customer_unique_id")
    user = pd.DataFrame(
        {
            "first_purchase": g["purchase"].min(),
            "last_purchase": g["purchase"].max(),
            "frequency": g["order_id"].nunique(),
            "monetary": g["gmv"].sum(),
            "n_items": g["n_items"].sum(),
            "state": g["customer_state"].agg(mode_or_none),
            "main_category": g["main_category"].agg(mode_or_none),
            "avg_review": g["review_score"].mean(),
        }
    ).reset_index()
    user["recency"] = (snapshot - user["last_purchase"]).dt.days
    user["tenure_days"] = (user["last_purchase"] - user["first_purchase"]).dt.days
    user["avg_order_value"] = user["monetary"] / user["frequency"]
    user["avg_days_between"] = np.where(
        user["frequency"] > 1, user["tenure_days"] / (user["frequency"] - 1), np.nan
    )
    user["first_cohort"] = user["first_purchase"].dt.to_period("M").astype(str)
    user["last_cohort"] = user["last_purchase"].dt.to_period("M").astype(str)
    user["snapshot_date"] = snapshot.date()
    return user


def build_monthly(fact: pd.DataFrame) -> pd.DataFrame:
    delivered = fact[fact["is_delivered"]].copy()
    m = (
        delivered.groupby("purchase_month")
        .agg(
            gmv=("gmv", "sum"),
            orders=("order_id", "nunique"),
            users=("customer_unique_id", "nunique"),
            items=("n_items", "sum"),
            avg_review=("review_score", "mean"),
            late_rate=("is_late", "mean"),
            avg_delivery_days=("delivery_days", "mean"),
        )
        .reset_index()
    )
    m["aov"] = m["gmv"] / m["orders"]
    full = pd.period_range("2017-01", ANALYSIS_END, freq="M").to_frame(index=False, name="purchase_month")
    m = full.merge(m, on="purchase_month", how="left")
    m["purchase_month"] = m["purchase_month"].astype(str)
    return m


def build_category(fact: pd.DataFrame) -> pd.DataFrame:
    delivered_ids = set(fact.loc[fact["is_delivered"], "order_id"])
    items = load("items")
    products = load("products")
    translation = load("translation")
    prod = products.merge(translation, on="product_category_name", how="left")
    prod["category"] = (
        prod["product_category_name_english"]
        .fillna(prod["product_category_name"])
        .fillna("unknown")
    )
    it = items[items["order_id"].isin(delivered_ids)].merge(
        prod[["product_id", "category"]], on="product_id", how="left"
    )
    it["category"] = it["category"].fillna("unknown")
    cat = (
        it.groupby("category")
        .agg(
            revenue=("price", "sum"),
            freight=("freight_value", "sum"),
            items=("order_item_id", "count"),
            orders=("order_id", "nunique"),
            avg_price=("price", "mean"),
        )
        .reset_index()
        .sort_values("revenue", ascending=False)
    )
    cat["revenue_share"] = cat["revenue"] / cat["revenue"].sum()
    cat["cum_share"] = cat["revenue_share"].cumsum()
    cat["abc"] = np.where(cat["cum_share"] <= 0.80, "A", np.where(cat["cum_share"] <= 0.95, "B", "C"))
    # 修正边界：第一个跨过 80% 的品类仍归 A
    first_over = cat.index[cat["cum_share"] > 0.80]
    if len(first_over):
        cat.loc[: first_over[0], "abc"] = "A"
    first_over95 = cat.index[cat["cum_share"] > 0.95]
    if len(first_over95):
        cat.loc[first_over95[0], "abc"] = "B"
    return cat


def build_cohort(fact: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    delivered = fact[fact["is_delivered"]][["order_id", "customer_unique_id", "purchase"]].copy()
    first = delivered.groupby("customer_unique_id")["purchase"].min().dt.to_period("M")
    delivered["cohort"] = delivered["customer_unique_id"].map(first)
    delivered["order_month"] = delivered["purchase"].dt.to_period("M")
    delivered["month_index"] = (
        delivered["order_month"].apply(lambda p: p.year * 12 + p.month)
        - delivered["cohort"].apply(lambda p: p.year * 12 + p.month)
    )
    sizes = delivered.groupby("cohort")["customer_unique_id"].nunique().rename("cohort_size")
    counts = (
        delivered.groupby(["cohort", "month_index"])["customer_unique_id"]
        .nunique()
        .rename("active_users")
        .reset_index()
    )
    long = counts.merge(sizes, on="cohort", how="left")
    long["retention"] = long["active_users"] / long["cohort_size"]
    long = long[(long["month_index"] >= 0) & (long["month_index"] <= 6)].copy()
    # 只保留有完整 6 个月观察窗口的 cohort：2017-01 ~ 2018-02
    long = long[(long["cohort"] >= pd.Period("2017-01", "M")) & (long["cohort"] <= pd.Period("2018-02", "M"))]
    long["cohort"] = long["cohort"].astype(str)
    matrix = long.pivot(index="cohort", columns="month_index", values="retention").sort_index()
    # 若某 cohort 的观察窗口不足，置空
    for cohort in matrix.index:
        c = pd.Period(cohort, "M")
        max_idx = (ANALYSIS_END - c).n
        for idx in matrix.columns:
            if idx > max_idx:
                matrix.loc[cohort, idx] = np.nan
    return long, matrix


def build_state(fact: pd.DataFrame) -> pd.DataFrame:
    d = fact[fact["is_delivered"]]
    st = (
        d.groupby("customer_state")
        .agg(
            orders=("order_id", "nunique"),
            users=("customer_unique_id", "nunique"),
            gmv=("gmv", "sum"),
            aov=("gmv", "mean"),
            late_rate=("is_late", "mean"),
            avg_delivery_days=("delivery_days", "mean"),
            avg_review=("review_score", "mean"),
        )
        .reset_index()
        .sort_values("gmv", ascending=False)
    )
    st["gmv_share"] = st["gmv"] / st["gmv"].sum()
    st["orders_share"] = st["orders"] / st["orders"].sum()
    return st


def build_funnel(fact: pd.DataFrame) -> pd.DataFrame:
    d = fact[fact["is_delivered"]]
    steps = [
        ("下单", len(fact)),
        ("支付批准", int(fact["order_approved_at"].notna().sum())),
        ("承运交接", int(fact["order_delivered_carrier_date"].notna().sum())),
        ("签收完成", len(d)),
        ("收到评价", int(d["review_score"].notna().sum())),
        ("五星好评", int((d["review_score"] == 5).sum())),
    ]
    out = pd.DataFrame(steps, columns=["step", "orders"])
    out["conversion_from_prev"] = out["orders"] / out["orders"].shift(1)
    out.loc[0, "conversion_from_prev"] = 1.0
    out["conversion_from_start"] = out["orders"] / out["orders"].iloc[0]
    return out


def main() -> None:
    fact, summary = build_fact()
    user = build_user(fact)
    monthly = build_monthly(fact)
    category = build_category(fact)
    cohort_long, cohort_matrix = build_cohort(fact)
    state = build_state(fact)
    funnel = build_funnel(fact)

    # 支付方式月度结构（按订单数）
    d = fact[fact["is_delivered"]]
    pay_mix = (
        d.groupby(["purchase_month", "main_payment_type"])["order_id"]
        .nunique()
        .unstack(fill_value=0)
    )
    pay_mix.index = pay_mix.index.astype(str)
    pay_mix = pay_mix.loc[pay_mix.index >= "2017-01"]
    pay_mix_share = pay_mix.div(pay_mix.sum(axis=1), axis=0)

    # 评价分布
    review_dist = (
        d["review_score"].dropna().astype(int).value_counts().sort_index().rename_axis("score").reset_index(name="orders")
    )
    review_dist["share"] = review_dist["orders"] / review_dist["orders"].sum()

    # 延迟交付与评分
    late_stats = (
        d.groupby("is_late")
        .agg(
            orders=("order_id", "count"),
            avg_score=("review_score", "mean"),
            low_score_rate=("review_score", lambda s: (s <= 2).mean()),
            avg_delivery_days=("delivery_days", "mean"),
        )
        .reset_index()
    )
    late_stats["is_late"] = late_stats["is_late"].map({True: "延迟", False: "准时"})

    outputs = {
        "orders_fact": fact,
        "user_rfm_base": user,
        "monthly": monthly,
        "category_abc": category,
        "cohort_long": cohort_long,
        "state_summary": state,
        "funnel": funnel,
        "pay_mix": pay_mix,
        "pay_mix_share": pay_mix_share,
        "review_dist": review_dist,
        "late_stats": late_stats,
    }
    for name, df in outputs.items():
        df.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig")
    cohort_matrix.to_csv(OUT / "cohort_matrix.csv", encoding="utf-8-sig")

    # SQLite：便于复用与验证
    db_path = OUT / "olist_clean.db"
    if db_path.exists():
        db_path.unlink()
    fact_db = fact.copy()
    for col in fact_db.columns:
        if isinstance(fact_db[col].dtype, pd.PeriodDtype):
            fact_db[col] = fact_db[col].astype(str)
        elif str(fact_db[col].dtype).startswith("datetime"):
            fact_db[col] = fact_db[col].astype(str)
    user_db = user.copy()
    for col in user_db.columns:
        if str(user_db[col].dtype).startswith("datetime"):
            user_db[col] = user_db[col].astype(str)
    with sqlite3.connect(db_path) as conn:
        fact_db.to_sql("orders_fact", conn, index=False, if_exists="replace")
        user_db.to_sql("user_rfm_base", conn, index=False, if_exists="replace")
        monthly.to_sql("monthly", conn, index=False, if_exists="replace")
        category.to_sql("category_abc", conn, index=False, if_exists="replace")
        cohort_long.to_sql("cohort_long", conn, index=False, if_exists="replace")
        state.to_sql("state_summary", conn, index=False, if_exists="replace")

    # 仓库内保留一个轻量 SQLite（全量事实表过大，不进入公开仓库）
    sample_db = OUT / "olist_clean_sample.db"
    if sample_db.exists():
        sample_db.unlink()
    with sqlite3.connect(sample_db) as conn:
        fact_db.sample(n=min(5000, len(fact_db)), random_state=RANDOM_STATE).to_sql(
            "orders_fact_sample", conn, index=False, if_exists="replace"
        )
        user_db.sample(n=min(5000, len(user_db)), random_state=RANDOM_STATE).to_sql(
            "user_rfm_sample", conn, index=False, if_exists="replace"
        )
        monthly.to_sql("monthly", conn, index=False, if_exists="replace")
        category.to_sql("category_abc", conn, index=False, if_exists="replace")
        cohort_long.to_sql("cohort_long", conn, index=False, if_exists="replace")
        state.to_sql("state_summary", conn, index=False, if_exists="replace")
        funnel.to_sql("funnel", conn, index=False, if_exists="replace")

    metrics = {
        "random_state": RANDOM_STATE,
        "analysis_window": ["2017-01", "2018-08"],
        "raw_orders": int(len(fact)),
        "delivered_orders": int(fact["is_delivered"].sum()),
        "delivered_share": float(fact["is_delivered"].mean()),
        "unique_users": int(user.shape[0]),
        "gmv_total": float(d["gmv"].sum()),
        "aov": float(d["gmv"].mean()),
        "aov_median": float(d["gmv"].median()),
        "late_rate": float(d["is_late"].mean()),
        "avg_review": float(d["review_score"].mean()),
        "review_missing": int(d["review_score"].isna().sum()),
        "repeat_users": int((user["frequency"] >= 2).sum()),
        "repeat_rate": float((user["frequency"] >= 2).mean()),
        "f1_share": float((user["frequency"] == 1).mean()),
        "f2_share": float((user["frequency"] == 2).mean()),
        "f3plus_share": float((user["frequency"] >= 3).mean()),
        "max_frequency": int(user["frequency"].max()),
        "recency_median": float(user["recency"].median()),
        "monetary_median": float(user["monetary"].median()),
        "avg_order_value_median": float(user["avg_order_value"].median()),
        "category_count": int(len(category)),
        "abc_counts": category["abc"].value_counts().to_dict(),
        "abc_revenue_share": category.groupby("abc")["revenue"].sum().div(category["revenue"].sum()).to_dict(),
        "cohort_month1_avg": float(cohort_long.loc[cohort_long["month_index"] == 1, "retention"].mean()),
        "cohort_month3_avg": float(cohort_long.loc[cohort_long["month_index"] == 3, "retention"].mean()),
        "cohort_month6_avg": float(cohort_long.loc[cohort_long["month_index"] == 6, "retention"].mean()),
        "late_stats": late_stats.to_dict(orient="records"),
        "payment_value_share": (
            fact[fact["is_delivered"]].groupby("main_payment_type")["gmv"].sum().div(d["gmv"].sum()).sort_values(ascending=False).to_dict()
        ),
        "top_states": state.head(10).to_dict(orient="records"),
        "validation": summary["validation"],
        "key_comparison": summary["key_comparison"],
        "review_dist": review_dist.to_dict(orient="records"),
    }
    (OUT / "metrics_clean.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    print(json.dumps({k: metrics[k] for k in ["delivered_orders", "unique_users", "gmv_total", "aov", "repeat_rate", "late_rate", "avg_review"]}, ensure_ascii=False, indent=2))
    print("已写入", OUT)


if __name__ == "__main__":
    main()
