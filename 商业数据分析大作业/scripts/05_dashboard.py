# -*- coding: utf-8 -*-
"""05_dashboard.py — Streamlit 交互式分析大屏。

运行：
    streamlit run scripts/05_dashboard.py
组件（≥6）：
1) 5 个 KPI 卡；2) 日期范围；3) 州多选；4) 品类多选；5) RFM 分层多选；
6) 月度 GMV 趋势；7) RFM 结构；8) 州订单排行；9) 支付结构；10) 明细表。
所有图表由筛选后的同一份事实表驱动，实现联动与下钻。
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "outputs" / "tables"

st.set_page_config(page_title="Olist 用户价值与留存分析", page_icon="📊", layout="wide", initial_sidebar_state="expanded")

NAVY = "#0B3C5D"
TEAL = "#1D7874"
CORAL = "#E76F51"
GOLD = "#E9C46A"
SLATE = "#486581"


def read_table(name: str, **kwargs):
    """优先读全量 CSV；仓库/云端无全量时读压缩 CSV（.csv.gz）。"""
    for suffix in (".csv", ".csv.gz"):
        path = TABLES / f"{name}{suffix}"
        if path.exists():
            return pd.read_csv(path, **kwargs)
    raise FileNotFoundError(f"缺少 {name}.csv(.gz)，请先运行 python run_all.py")


@st.cache_data(show_spinner=False)
def load_data():
    fact = read_table("orders_fact", low_memory=False, parse_dates=["purchase"])
    fact = fact[fact["is_delivered"]].copy()
    fact["purchase_date"] = fact["purchase"].dt.date
    user = read_table("user_rfm")
    state = read_table("state_summary")
    cat = read_table("category_abc")
    return fact, user, state, cat


def fmt_money(x: float) -> str:
    return f"R$ {x/1e6:.2f}M" if x >= 1e6 else f"R$ {x:,.0f}"


def main() -> None:
    fact, user, state, cat = load_data()
    st.title("Olist 电商用户价值与留存分析大屏")
    st.caption("2017.01—2018.08 · Brazilian E-Commerce Public Dataset · 全 Python（Streamlit + Plotly）实现，未使用 Power BI / Tableau")

    # ---------------- 侧边栏筛选器 ----------------
    with st.sidebar:
        st.header("筛选器")
        min_d, max_d = fact["purchase_date"].min(), fact["purchase_date"].max()
        date_range = st.date_input("日期范围", value=(min_d, max_d), min_value=min_d, max_value=max_d)
        states = st.multiselect("客户州", sorted(fact["customer_state"].dropna().unique()), default=[])
        cats = st.multiselect("品类", sorted(fact["main_category"].dropna().unique()), default=[])
        segs = st.multiselect("RFM 分层", sorted(user["segment"].dropna().unique()), default=[])
        pays = st.multiselect("支付方式", sorted(fact["main_payment_type"].dropna().unique()), default=[])
        st.divider()
        st.caption("说明：筛选器同时作用于 KPI、趋势、结构、排行和明细表；分层筛选会先过滤用户，再回筛订单。")

    mask = (fact["purchase_date"] >= date_range[0]) & (fact["purchase_date"] <= date_range[1])
    if states:
        mask &= fact["customer_state"].isin(states)
    if cats:
        mask &= fact["main_category"].isin(cats)
    if pays:
        mask &= fact["main_payment_type"].isin(pays)
    if segs:
        allowed = set(user.loc[user["segment"].isin(segs), "customer_unique_id"])
        mask &= fact["customer_unique_id"].isin(allowed)
    f = fact[mask].copy()
    uids = set(f["customer_unique_id"].unique())
    u = user[user["customer_unique_id"].isin(uids)]

    if f.empty:
        st.warning("当前筛选条件下没有订单，请放宽筛选。")
        return

    # ---------------- KPI ----------------
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("GMV", fmt_money(f["gmv"].sum()), f"{f['order_id'].nunique():,} 单")
    c2.metric("订单量", f"{f['order_id'].nunique():,}", f"{f['customer_unique_id'].nunique():,} 位用户")
    c3.metric("客单价", f"R$ {f['gmv'].mean():,.1f}", f"中位数 R$ {f['gmv'].median():,.1f}")
    repeat = (u["frequency"] >= 2).mean() if len(u) else 0
    c4.metric("复购率", f"{repeat:.1%}", "F≥2 用户")
    ontime = 1 - f["is_late"].mean()
    c5.metric("准时交付率", f"{ontime:.1%}", f"延迟 {f['is_late'].mean():.1%}")

    st.divider()

    # ---------------- 趋势 + RFM ----------------
    left, right = st.columns([2.2, 1])
    with left:
        m = f.groupby(f["purchase"].dt.to_period("M")).agg(gmv=("gmv", "sum"), orders=("order_id", "nunique")).reset_index()
        m["purchase"] = m["purchase"].dt.to_timestamp()
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=m["purchase"], y=m["gmv"], mode="lines+markers", name="GMV", line=dict(color=TEAL, width=2.5), fill="tozeroy", fillcolor="rgba(29,120,116,0.12)"))
        fig.update_layout(title="月度 GMV 趋势", height=360, margin=dict(l=10, r=10, t=50, b=10), yaxis_title="GMV（R$）", xaxis_title=None,
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color=SLATE))
        st.plotly_chart(fig, use_container_width=True)

    with right:
        seg = u.groupby("segment").agg(users=("customer_unique_id", "count"), gmv=("monetary", "sum")).reset_index()
        seg["gmv_share"] = seg["gmv"] / seg["gmv"].sum()
        fig = px.pie(seg, names="segment", values="gmv_share", hole=0.55, title="RFM 分层 GMV 结构",
                     color="segment", color_discrete_sequence=px.colors.qualitative.T10)
        fig.update_layout(height=360, margin=dict(l=10, r=10, t=50, b=10), paper_bgcolor="rgba(0,0,0,0)", font=dict(color=SLATE))
        st.plotly_chart(fig, use_container_width=True)

    # ---------------- 州 + 支付 ----------------
    left2, right2 = st.columns(2)
    with left2:
        st_df = f.groupby("customer_state").agg(orders=("order_id", "nunique"), gmv=("gmv", "sum")).reset_index().sort_values("orders", ascending=False).head(12)
        fig = px.bar(st_df, x="orders", y="customer_state", orientation="h", title="重点州订单量",
                     color="orders", color_continuous_scale="Teal", labels={"orders": "订单量", "customer_state": "州"})
        fig.update_layout(height=340, margin=dict(l=10, r=10, t=50, b=10), coloraxis_showscale=False,
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color=SLATE))
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(fig, use_container_width=True)

    with right2:
        pay = f["main_payment_type"].value_counts(normalize=True).reset_index()
        pay.columns = ["payment_type", "share"]
        fig = px.bar(pay, x="payment_type", y="share", title="支付方式订单占比", color="payment_type",
                     color_discrete_sequence=[TEAL, CORAL, GOLD, "#B56576", "#8FA3B8"], text_auto=".1%")
        fig.update_layout(height=340, margin=dict(l=10, r=10, t=50, b=10), showlegend=False,
                          yaxis_tickformat=".0%", xaxis_title=None, yaxis_title="订单占比",
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color=SLATE))
        st.plotly_chart(fig, use_container_width=True)

    # ---------------- 下钻 + 明细 ----------------
    st.subheader("分层下钻与订单明细")
    drill = st.selectbox("选择下钻维度", ["全部", "Champions", "Loyal", "Potential Loyalist", "New", "At Risk", "Need Attention", "Hibernating", "Lost"])
    detail = f
    if drill != "全部":
        ids = set(u.loc[u["segment"] == drill, "customer_unique_id"])
        detail = f[f["customer_unique_id"].isin(ids)]
    cols = ["order_id", "purchase_date", "customer_state", "main_category", "gmv", "review_score", "is_late"]
    st.dataframe(
        detail[cols].sort_values("purchase_date", ascending=False).head(500),
        use_container_width=True,
        column_config={
            "gmv": st.column_config.NumberColumn("GMV（R$）", format="%.2f"),
            "review_score": st.column_config.NumberColumn("评分", format="%.0f"),
            "is_late": st.column_config.CheckboxColumn("延迟"),
        },
    )
    st.caption(f"当前筛选：{len(detail):,} 单 · {detail['customer_unique_id'].nunique():,} 位用户。明细最多展示 500 行，支持排序与下载。")
    st.download_button("下载当前明细 CSV", detail[cols].to_csv(index=False).encode("utf-8-sig"), "olist_filtered.csv", "text/csv")


if __name__ == "__main__":
    main()
