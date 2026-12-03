# -*- coding: utf-8 -*-
"""六类基础图表分析方法：趋势、对比、构成、分布、关系、桑基图。

业务背景：数据分析的"基础范式"之外，最常用的是六类以图表为载体的方法——
        看随时间变化（趋势）、比高低（对比）、看占比（构成）、看集中与离散（分布）、
        看两变量联系（关系）、看流量走向（桑基图）。
数据来源：chapter02_数据分析方法/data/ 下 1趋势分析.xlsx ~ 6桑吉图.xlsx。
分析目标：用 Python 复现教材中 Excel/Power BI 的六类图形，并给出可复用的绘图代码。
Excel/Power BI → Python 迁移要点：
        1) 教材数据以"多区块拼贴"方式放在同一 sheet，Python 用 iloc 精确分块提取；
        2) Excel 图表对象 → matplotlib 子图；饼图/堆叠图/直方图/箱线图一一对应；
        3) Power BI 没有原生桑基图（需插件），这里用 matplotlib 的贝塞尔曲线
           自绘"宽度 ∝ 流量"的带状流（ribbon），零第三方依赖。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path

from common import (setup_chinese_font, read_excel, save_fig, save_csv,
                    section, report)

setup_chinese_font()

PALETTE = ["#4C72B0", "#DD8452", "#55A868", "#C44E52", "#8172B3",
           "#937860", "#DA8BC3", "#8C8C8C"]


# ---------------------------------------------------------------------------
# 数据提取：教材把多张表拼在同一个 sheet 的不同区块，按区块 iloc 取出
# ---------------------------------------------------------------------------
def load_trend():
    """1趋势分析.xlsx：三个区块（近10年订单量 / 周处理时长 / 月订单量）。"""
    df = read_excel(HERE / "data" / "1趋势分析.xlsx", sheet_name="趋势图", header=None)
    year = pd.to_numeric(df.iloc[2:13, 1], errors="coerce")
    qty = pd.to_numeric(df.iloc[2:13, 2], errors="coerce")
    trend = pd.DataFrame({"year": year.astype("Int64"), "订单量": qty}).dropna()
    # 周平均处理时长区块（表头在 iloc 17 行）
    wk = pd.to_numeric(df.iloc[18:29, 2], errors="coerce")
    week = pd.DataFrame({"周": df.iloc[18:29, 1].values, "平均处理时长": wk.values}).dropna()
    # 月订单量区块（表头在 iloc 34 行）
    mon = pd.to_numeric(df.iloc[35:47, 2], errors="coerce")
    mom = pd.to_numeric(df.iloc[35:47, 3], errors="coerce")
    month = pd.DataFrame({"月": pd.to_numeric(df.iloc[35:47, 1], errors="coerce").values,
                          "订单量": mon.values, "环比增幅": mom.values}).dropna()
    return trend, week, month


def load_compare():
    """2对比分析.xlsx：产品订单量对比 / 排序对比 / 客户画像雷达数据。"""
    df = read_excel(HERE / "data" / "2对比分析.xlsx", sheet_name="对比分析", header=None)
    cmp = pd.DataFrame({"产品类型": df.iloc[2:13, 1].values,
                        "订单量": pd.to_numeric(df.iloc[2:13, 2], errors="coerce").values}).dropna()
    srt = pd.DataFrame({"产品类型": df.iloc[17:29, 1].values,
                        "订单量": pd.to_numeric(df.iloc[17:29, 2], errors="coerce").values}).dropna()
    radar = pd.DataFrame({"维度": df.iloc[37:43, 1].values,
                          "得分": pd.to_numeric(df.iloc[37:43, 2], errors="coerce").values}).dropna()
    return cmp, srt, radar


def load_composition():
    """3构成分析.xlsx：各产品销售量 / 近五年各产品销量矩阵。"""
    df = read_excel(HERE / "data" / "3构成分析.xlsx", sheet_name="构成分析", header=None)
    share = pd.DataFrame({"产品类型": df.iloc[3:7, 1].values,
                          "销售量": pd.to_numeric(df.iloc[3:7, 2], errors="coerce").values}).dropna()
    cols = ["年"] + [str(x) for x in df.iloc[16, 1:4].tolist()]
    matrix = df.iloc[17:22, 0:4].copy()
    matrix.columns = cols
    matrix["年"] = pd.to_numeric(matrix["年"], errors="coerce")
    for c in cols[1:]:
        matrix[c] = pd.to_numeric(matrix[c], errors="coerce")
    return share, matrix


def load_distribution():
    """4分布分析.xlsx：门店客流量时间序列 / 用户客单价 / 用户年龄。"""
    df = read_excel(HERE / "data" / "4分布分析.xlsx", sheet_name="分布分析", header=None)
    flow = pd.to_numeric(df.iloc[1:, 2], errors="coerce").dropna()
    price = pd.to_numeric(df.iloc[1:, 20], errors="coerce").dropna()   # 客单价
    age = pd.to_numeric(df.iloc[2:, 11], errors="coerce").dropna()     # 年龄
    return flow, price, age


def relationship_from_sheet():
    """5关系分析.xlsx：分类×分类 / 分类×连续 / 连续×连续三块。"""
    df = read_excel(HERE / "data" / "5关系分析.xlsx", sheet_name="关系图", header=None)
    mask = df[1].astype(str).str.startswith("营销活动")
    catcat = df.loc[mask, [1, 2, 3]].copy()
    catcat.columns = ["营销活动", "下单用户", "未下单用户"]
    catcat["下单用户"] = pd.to_numeric(catcat["下单用户"], errors="coerce")
    catcat["未下单用户"] = pd.to_numeric(catcat["未下单用户"], errors="coerce")
    catcat = catcat.dropna()

    catcont = df.iloc[1:, [11, 12, 13, 14]].copy()
    catcont.columns = ["用户id", "营销活动1", "营销活动2", "营销活动3"]
    for c in catcont.columns[1:]:
        catcont[c] = pd.to_numeric(catcont[c], errors="coerce")
    catcont = catcont.dropna(subset=["用户id"])

    contcont = df.iloc[1:, [24, 25]].copy()
    contcont.columns = ["产出收益", "投入成本"]
    for c in contcont.columns:
        contcont[c] = pd.to_numeric(contcont[c], errors="coerce")
    contcont = contcont.dropna()
    return catcat, catcont, contcont


def load_sankey():
    """6桑吉图.xlsx：ID/来源/目标/流量/描述。"""
    df = read_excel(HERE / "data" / "6桑吉图.xlsx", sheet_name="Sheet1")
    df = df.dropna(subset=["来源", "目标", "流量"]).copy()
    df["流量"] = pd.to_numeric(df["流量"], errors="coerce")
    return df.dropna(subset=["流量"])


# ---------------------------------------------------------------------------
# 手绘桑基图：节点按拓扑深度分层，流量带的宽度 ∝ 流量
# ---------------------------------------------------------------------------
def sankey_layout(links):
    """根据 (来源, 目标, 流量) 计算节点层级与纵向布局。"""
    nodes = {}
    for s, t, v in links:
        nodes.setdefault(s, {"in": 0.0, "out": 0.0})
        nodes.setdefault(t, {"in": 0.0, "out": 0.0})
        nodes[s]["out"] += v
        nodes[t]["in"] += v
    depth = {n: 0 for n in nodes}
    for _ in range(len(nodes)):
        changed = False
        for s, t, _v in links:
            if depth[t] < depth[s] + 1:
                depth[t] = depth[s] + 1
                changed = True
        if not changed:
            break
    layers = {}
    for n, d in depth.items():
        layers.setdefault(d, []).append(n)
    return nodes, depth, layers


def _ribbon(ax, x0, x1, y0, y1, w0, w1, color, alpha=0.42):
    """用三次贝塞尔曲线画一条上下边界平滑过渡的流量带。"""
    c = (x1 - x0) * 0.5
    verts = [
        (x0, y0 - w0 / 2),
        (x0 + c, y0 - w0 / 2),
        (x1 - c, y1 - w1 / 2),
        (x1, y1 - w1 / 2),
        (x1, y1 + w1 / 2),
        (x1 - c, y1 + w1 / 2),
        (x0 + c, y0 + w0 / 2),
        (x0, y0 + w0 / 2),
        (x0, y0 - w0 / 2),
    ]
    codes = [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4,
             Path.LINETO, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.CLOSEPOLY]
    ax.add_patch(PathPatch(Path(verts, codes), facecolor=color,
                           edgecolor="none", alpha=alpha, zorder=2))


def draw_sankey(ax, sankey_df, title="用户行为路径桑基图（带宽 ∝ 流量）"):
    """在给定 Axes 上手绘桑基图。"""
    links = list(zip(sankey_df["来源"], sankey_df["目标"], sankey_df["流量"]))
    nodes, depth, layers = sankey_layout(links)
    maxd = max(depth.values())

    # 节点高度 ∝ 吞量（max(入, 出)）
    value = {n: max(v["in"], v["out"]) for n, v in nodes.items()}
    vmax = max(value.values())
    total_h, gap = 0.92, 0.02
    height = {n: total_h * value[n] / vmax for n in nodes}
    pos = {}  # name -> (x, y_center)
    for d in sorted(layers):
        group = sorted(layers[d])
        sum_h = sum(height[n] for n in group) + gap * (len(group) - 1)
        y = 0.04 + (total_h - sum_h) / 2
        for n in group:
            pos[n] = (d / max(maxd, 1), y + height[n] / 2)
            y += height[n] + gap

    scale = total_h / vmax  # 流量 -> 图上宽度
    node_w = 0.012
    # 每个节点流出的累计偏移 / 流入的累计偏移（按对方节点纵向位置排序）
    out_off = {n: 0.0 for n in nodes}
    in_off = {n: 0.0 for n in nodes}
    outgoing = {}
    incoming = {}
    for s, t, v in links:
        outgoing.setdefault(s, []).append((t, v))
        incoming.setdefault(t, []).append((s, v))
    for s in outgoing:
        outgoing[s].sort(key=lambda tv: pos[tv[0]][1])
    for t in incoming:
        incoming[t].sort(key=lambda ts: pos[ts[0]][1])

    for s, t, v in links:
        xs, ys = pos[s]
        xt, yt = pos[t]
        w = v * scale
        y0 = ys - height[s] / 2 + out_off[s] + w / 2
        y1 = yt - height[t] / 2 + in_off[t] + w / 2
        out_off[s] += w
        in_off[t] += w
        color = PALETTE[depth[s] % len(PALETTE)]
        _ribbon(ax, xs + node_w, xt, y0, y1, w, w, color)

    # 画节点方块与标签
    for n, (x, y) in pos.items():
        rect = Rectangle((x, y - height[n] / 2), node_w, height[n],
                         facecolor=PALETTE[depth[n] % len(PALETTE)],
                         edgecolor="white", linewidth=0.6, zorder=3)
        ax.add_patch(rect)
        ha = "right" if depth[n] == maxd else "left"
        ax.text(x - 0.006 if ha == "right" else x + node_w + 0.006, y, n,
                ha=ha, va="center", fontsize=8)

    ax.set_xlim(-0.28, 1.28)
    ax.set_ylim(0, 1)
    ax.set_title(title, fontsize=11)
    ax.axis("off")


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main():
    section("1. 趋势分析：近 10 年订单量")
    trend, week, month = load_trend()
    report("年份区间", f"{trend['year'].min()} ~ {trend['year'].max()}")
    report("订单量峰值", f"{trend.loc[trend['订单量'].idxmax(),'year']} 年 / {trend['订单量'].max()} 个")
    save_csv(trend, "exp07_趋势分析_近10年订单量", HERE)

    section("2. 对比分析：不同产品订单量")
    cmp, srt, radar = load_compare()
    report("产品数", len(cmp))
    save_csv(cmp, "exp07_对比分析_产品订单量", HERE)

    section("3. 构成分析：产品销售量占比")
    share, matrix = load_composition()
    share["占比"] = share["销售量"] / share["销售量"].sum()
    report("占比合计", round(share["占比"].sum(), 4))
    save_csv(share, "exp07_构成分析_销售量占比", HERE)
    save_csv(matrix, "exp07_构成分析_近5年销量矩阵", HERE)

    section("4. 分布分析：客单价与年龄的四分位数")
    flow, price, age = load_distribution()
    stats = pd.DataFrame({
        "指标": ["客单价", "年龄", "门店客流量"],
        "最小值": [price.min(), age.min(), flow.min()],
        "Q1(25%)": [price.quantile(.25), age.quantile(.25), flow.quantile(.25)],
        "中位数": [price.median(), age.median(), flow.median()],
        "Q3(75%)": [price.quantile(.75), age.quantile(.75), flow.quantile(.75)],
        "最大值": [price.max(), age.max(), flow.max()],
        "均值": [price.mean(), age.mean(), flow.mean()],
    })
    print(stats.round(2).to_string(index=False))
    save_csv(stats, "exp07_分布分析_四分位数", HERE)

    section("5. 关系分析：分类×分类 / 分类×连续 / 连续×连续")
    catcat, catcont, contcont = relationship_from_sheet()
    corr = contcont["投入成本"].corr(contcont["产出收益"])
    report("投入成本 vs 产出收益 相关系数", round(corr, 4))
    save_csv(catcat, "exp07_关系分析_营销活动下单对比", HERE)
    save_csv(catcont, "exp07_关系分析_营销活动销售额", HERE)
    save_csv(contcont, "exp07_关系分析_投入产出", HERE)

    section("6. 桑基图：用户行为路径流量")
    sankey = load_sankey()
    report("流量记录数", len(sankey))
    report("总流量", int(sankey["流量"].sum()))
    save_csv(sankey, "exp07_桑基图_流量数据", HERE)

    # ---------------- 多面板汇总图 ----------------
    fig, axes = plt.subplots(3, 2, figsize=(15, 15))
    fig.suptitle("六类基础分析方法汇总", fontsize=16, fontweight="bold")

    # (1) 趋势：折线图
    ax = axes[0, 0]
    ax.plot(trend["year"].astype(str), trend["订单量"], marker="o", color=PALETTE[0], lw=2)
    ax.axhline(trend["订单量"].mean(), ls="--", color="gray", lw=1,
               label=f"均值 {trend['订单量'].mean():.0f}")
    ax.set_title("① 趋势分析：近10年订单量（折线图）")
    ax.set_ylabel("订单量（个）")
    ax.legend(fontsize=8)
    ax.tick_params(axis="x", rotation=45)

    # (2) 对比：柱形图
    ax = axes[0, 1]
    ax.bar(cmp["产品类型"].astype(str), cmp["订单量"], color=PALETTE[1], alpha=.85)
    ax.set_title("② 对比分析：不同产品订单量（柱形图）")
    ax.set_ylabel("订单量（个）")
    ax.tick_params(axis="x", rotation=45)

    # (3) 构成：饼图
    ax = axes[1, 0]
    ax.pie(share["销售量"], labels=share["产品类型"].astype(str), autopct="%1.1f%%",
           startangle=90, colors=PALETTE[:len(share)], textprops={"fontsize": 9})
    ax.set_title("③ 构成分析：销售量占比（饼图）")

    # (4) 分布：直方图 + 箱线图（双轴示意）
    ax = axes[1, 1]
    ax.hist(price, bins=12, color=PALETTE[2], alpha=.7, density=True, label="客单价分布")
    ax.axvline(price.median(), color="red", ls="--", lw=1.5,
               label=f"中位数 {price.median():.1f}")
    ax.set_title("④ 分布分析：客单价直方图 + 四分位")
    ax.legend(fontsize=8)

    # (5) 关系：分组柱形 + 散点
    ax = axes[2, 0]
    x = np.arange(len(catcat))
    w = .36
    ax.bar(x - w / 2, catcat["下单用户"], w, label="下单用户", color=PALETTE[0])
    ax.bar(x + w / 2, catcat["未下单用户"], w, label="未下单用户", color=PALETTE[1])
    ax.set_xticks(x)
    ax.set_xticklabels(catcat["营销活动"].astype(str), fontsize=8)
    ax.set_title("⑤ 关系分析：分类×分类（分组柱形图）")
    ax.legend(fontsize=8)

    # (6) 桑基图
    ax = axes[2, 1]
    draw_sankey(ax, sankey, "⑥ 桑基图：用户行为路径")

    fig.tight_layout(rect=[0, 0, 1, .97])
    save_fig(fig, "exp07_六类分析方法_汇总", HERE)
    plt.close(fig)

    # 关系分析补充图：分类×连续 + 连续×连续
    fig2, axes2 = plt.subplots(1, 2, figsize=(13, 5))
    ax = axes2[0]
    x2 = np.arange(len(catcont))
    for i, c in enumerate(["营销活动1", "营销活动2", "营销活动3"]):
        ax.bar(x2 + (i - 1) * .27, catcont[c], .27, label=c, color=PALETTE[i])
    ax.set_xticks(x2)
    ax.set_xticklabels(catcont["用户id"].astype(str), fontsize=7)
    ax.set_title("分类×连续变量：各营销活动销售额")
    ax.legend(fontsize=8)

    ax = axes2[1]
    ax.scatter(contcont["投入成本"], contcont["产出收益"], color=PALETTE[4], s=45, alpha=.8)
    z = np.polyfit(contcont["投入成本"], contcont["产出收益"], 1)
    xs = np.linspace(contcont["投入成本"].min(), contcont["投入成本"].max(), 50)
    ax.plot(xs, np.polyval(z, xs), "r--", lw=1.5, label=f"r={corr:.2f}")
    ax.set_title("连续×连续变量：投入成本 vs 产出收益（散点图）")
    ax.set_xlabel("投入成本")
    ax.set_ylabel("产出收益")
    ax.legend(fontsize=8)
    fig2.tight_layout()
    save_fig(fig2, "exp07_关系分析_补充图", HERE)
    plt.close(fig2)

    # 独立高清桑基图
    fig3, ax3 = plt.subplots(figsize=(12, 7))
    draw_sankey(ax3, sankey, "用户行为路径桑基图（流带宽度 ∝ 流量）")
    save_fig(fig3, "exp07_桑基图_高清", HERE)
    plt.close(fig3)

    section("完成")
    print("  已输出六类分析方法的图表与 8 份 CSV。")


if __name__ == "__main__":
    main()
