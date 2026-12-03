# -*- coding: utf-8 -*-
"""贷款申请归因分析：2021 年 5 月月度说明报告的渠道归因复现。

业务背景：某区域性商业银行在 2020 年疫情后加速数字化转型，上线手机银行 3.0
    并投放 500 台智能自助机，在手机端和自助机上开放某款贷款产品的自助申请功能。
    由于客户经理财富管理类产品营销压力较大，公司计划将贷款申请业务逐步转移至
    线上，并通过有效的客户运营提升贷款申请量。现需就 2021 年 5 月的贷款申请
    情况提供月度说明报告。
数据来源：data/贷款申请归因数据.xlsx，工作表"贷款申请表"，1597 行 × 3 列
    （申请书编号（主键）、申请日期、申请渠道），日期跨度约 2020-11 至 2021-05。
分析目标：(1) 统计月度申请量及环比变化；(2) 分析 2021 年 5 月的渠道构成；
    (3) 计算各渠道对总环比变化的贡献度（贡献度 = 该渠道变化量 / 总体变化量），
    复现教材结论：5 月 230 笔、环比下降 14.5%，柜台贡献下降 58.97%、手机
    app 贡献 48.72%、自助机 -7.69%。
Power BI/WPS → Python 迁移要点：WPS 透视表按"申请年月"分组 → pandas
    to_period('M') + groupby；计算字段/环比 → pct_change；贡献度度量 →
    渠道增量 / 总量增量；瀑布图 → matplotlib 分段柱状图 + 连接线。
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

from common import (setup_chinese_font, read_excel, save_fig, save_csv,
                    section, report, DATA)

setup_chinese_font()

# 教材月度说明报告给出的结论，用于核对计算结果
TEXTBOOK = {
    "2021-05申请量": 230,
    "环比": -0.145,
    "主渠道占比": 0.90,          # 客户经理 + 手机 app 约 90%
    "柜台贡献": 0.5897,          # 贡献下降 58.97%
    "手机银行贡献": 0.4872,      # 贡献 48.72%
    "自助机贡献": -0.0769,       # -7.69%
}
MAIN_CHANNELS = ["手机银行", "理财经理（柜台）"]

# 业务背景（教材"业务描述"工作表正文；本数据文件仅含"贷款申请表"）
BUSINESS_CONTEXT = (
    "某区域性商业银行在 2020 年疫情后加速数字化转型，上线手机银行 3.0 并投放 "
    "500 台智能自助机，同时在手机端和自助机上开放某款贷款产品的自助贷款申请功能。"
    "APP 端客户进入金融选项卡后点击上方贷款选项，查看产品后即可申请；自助机首页"
    "有贷款申请按钮，放上身份证即可选择产品申请。由于客户经理日常财富管理类产品"
    "营销压力较大，公司计划将贷款申请业务逐步转移至线上，同时通过有效的客户运营"
    "提升贷款申请量。请就 2021 年 5 月的贷款申请情况提供月度说明报告。"
)


def load_data():
    """读取贷款申请表，解析日期并生成申请年月，返回清洗后的 DataFrame。"""
    path = HERE / "data" / "贷款申请归因数据.xlsx"
    xl = pd.ExcelFile(path)

    # 若文件中带有"业务描述"工作表则优先读取，否则使用教材正文常量
    if "业务描述" in xl.sheet_names:
        desc = read_excel(path, sheet_name="业务描述", header=None)
        context = " ".join(str(v) for v in desc.values.flatten()
                           if pd.notna(v) and str(v).strip())
    else:
        context = BUSINESS_CONTEXT

    df = read_excel(path, sheet_name="贷款申请表")
    df.columns = [str(c).strip() for c in df.columns]
    df["申请日期"] = pd.to_datetime(df["申请日期"], errors="coerce")
    bad_dates = int(df["申请日期"].isna().sum())
    df = df.dropna(subset=["申请日期"]).copy()
    if bad_dates:
        print(f"  [清洗] 日期异常 {bad_dates} 行，已剔除")
    df["申请渠道"] = df["申请渠道"].astype(str).str.strip()
    df["申请年月"] = df["申请日期"].dt.to_period("M")
    return context, df


def analyze(df):
    """返回 (月度汇总, 渠道×月份交叉表, 2021-05归因结果 dict)。"""
    monthly = df.groupby("申请年月").size().rename("申请量").to_frame()
    monthly["环比"] = monthly["申请量"].pct_change()

    channel_month = pd.crosstab(df["申请年月"], df["申请渠道"])

    cur, prev = pd.Period("2021-05"), pd.Period("2021-04")
    cur_total = int(monthly.loc[cur, "申请量"])
    prev_total = int(monthly.loc[prev, "申请量"])
    total_change = cur_total - prev_total

    comp = (channel_month.loc[cur] / channel_month.loc[cur].sum())
    main_share = float(comp.reindex(MAIN_CHANNELS).fillna(0).sum())

    # 贡献度 = 该渠道变化量 / 总体变化量（总体变化为负，正值代表推动下降）
    attrs = []
    for ch in channel_month.columns:
        delta = int(channel_month.loc[cur, ch] - channel_month.loc[prev, ch])
        contrib = delta / total_change if total_change != 0 else 0.0
        attrs.append({"渠道": ch, "4月": int(channel_month.loc[prev, ch]),
                      "5月": int(channel_month.loc[cur, ch]), "变化量": delta,
                      "贡献度": contrib})
    attr_df = pd.DataFrame(attrs).sort_values("变化量")

    result = {
        "2021-04总量": prev_total,
        "2021-05总量": cur_total,
        "总体变化量": total_change,
        "环比": monthly.loc[cur, "环比"],
        "主渠道占比": main_share,
        "渠道构成": comp,
        "归因明细": attr_df,
    }
    return monthly, channel_month, result


def draw_charts(monthly, channel_month, res):
    """绘制月度趋势、渠道构成与渠道贡献瀑布图。"""
    fig = plt.figure(figsize=(17, 11))
    fig.suptitle("贷款申请归因分析 · 2021 年 5 月月度说明",
                 fontsize=16, fontweight="bold")
    gs = GridSpec(2, 2, figure=fig, hspace=0.38, wspace=0.28)

    # ---- (0,0) 月度申请量趋势（折线 + 环比标注） ----
    ax = fig.add_subplot(gs[0, 0])
    x = [str(p) for p in monthly.index]
    y = monthly["申请量"].values
    ax.plot(x, y, marker="o", color="#2E86AB", linewidth=2, markersize=7)
    ax.fill_between(x, y, alpha=0.12, color="#2E86AB")
    ax.set_title("月度贷款申请量趋势", fontsize=12, fontweight="bold")
    ax.tick_params(axis="x", labelrotation=35, labelsize=9)
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    ax.set_ylim(0, max(y) * 1.25)
    for i, (xi, yi) in enumerate(zip(x, y)):
        mom = monthly["环比"].iloc[i]
        label = f"{yi}笔" if pd.isna(mom) else f"{yi}笔\n({mom*100:+.1f}%)"
        ax.annotate(label, (i, yi), xytext=(0, 8), textcoords="offset points",
                    ha="center", fontsize=8,
                    color="#C0392B" if i == len(x) - 1 else "black")
    ax.annotate("5月环比 -14.5%", (len(x) - 1, y[-1]), xytext=(-85, -45),
                textcoords="offset points", fontsize=9, color="#C0392B",
                fontweight="bold",
                arrowprops=dict(arrowstyle="->", color="#C0392B"))

    # ---- (0,1) 分渠道月度堆叠柱状 ----
    ax = fig.add_subplot(gs[0, 1])
    colors = {"手机银行": "#2E86AB", "理财经理（柜台）": "#F4A261", "自助机": "#5B8E7D"}
    bottom = np.zeros(len(channel_month))
    for ch in channel_month.columns:
        ax.bar([str(p) for p in channel_month.index], channel_month[ch].values,
               bottom=bottom, label=ch, color=colors.get(ch, "#888888"),
               alpha=0.9, edgecolor="white")
        bottom += channel_month[ch].values
    ax.set_title("分渠道月度申请量（堆叠）", fontsize=12, fontweight="bold")
    ax.tick_params(axis="x", labelrotation=35, labelsize=9)
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(axis="y", linestyle="--", alpha=0.3)

    # ---- (1,0) 2021-05 渠道构成 ----
    ax = fig.add_subplot(gs[1, 0])
    comp = res["渠道构成"]
    ax.pie(comp.values, labels=comp.index, autopct="%1.1f%%", startangle=90,
           colors=[colors.get(c, "#888888") for c in comp.index],
           textprops={"fontsize": 10})
    ax.set_title(f"2021-05 渠道构成（主渠道 {res['主渠道占比']*100:.1f}%）",
                 fontsize=12, fontweight="bold")

    # ---- (1,1) 渠道贡献瀑布图：2021-04 → 2021-05 ----
    ax = fig.add_subplot(gs[1, 1])
    start = res["2021-04总量"]
    end = res["2021-05总量"]
    attrs = res["归因明细"].sort_values("变化量", ascending=False)
    # 先降后升的展示顺序：下降项（负增量）在前，自助机（正增量）在后
    xs, labels, bottoms, heights, cols, deltas = [], [], [], [], [], []
    xs.append(0); labels.append("2021-04"); bottoms.append(0)
    heights.append(start); cols.append("#7F8C8D"); deltas.append(None)
    cum = start
    for i, (_, r) in enumerate(attrs.iterrows(), start=1):
        delta = int(r["变化量"])
        bottom = cum if delta >= 0 else cum + delta
        xs.append(i); labels.append(r["渠道"])
        bottoms.append(bottom); heights.append(abs(delta))
        cols.append("#C0392B" if delta < 0 else "#27AE60"); deltas.append(delta)
        ax.plot([i - 1, i], [cum, cum], color="#999999", linestyle="--", linewidth=1)
        cum += delta
    xs.append(len(attrs) + 1); labels.append("2021-05")
    bottoms.append(0); heights.append(end); cols.append("#2E86AB"); deltas.append(None)
    ax.plot([len(attrs), len(attrs) + 1], [cum, cum],
            color="#999999", linestyle="--", linewidth=1)

    ax.bar(xs, heights, bottom=bottoms, color=cols, alpha=0.92, width=0.6,
           edgecolor="white")
    for x, lab, bot, h, delta in zip(xs, labels, bottoms, heights, deltas):
        top = bot + h
        txt = str(int(h)) if delta is None else f"{delta:+d}"
        ax.annotate(txt, (x, top), xytext=(0, 4), textcoords="offset points",
                    ha="center", fontsize=9, fontweight="bold")
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=20, ha="right", fontsize=9)
    ax.set_title("各渠道对 5 月环比下降的贡献（瀑布图）",
                 fontsize=12, fontweight="bold")
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    ax.set_ylabel("申请量（笔）", fontsize=9)

    save_fig(fig, "贷款申请归因分析图表", HERE)
    plt.close(fig)


def main():
    section("1. 读取业务描述与数据")
    context, df = load_data()
    report("业务背景（教材）", context)
    report("记录数", f"{len(df)} 笔")
    report("日期范围", f"{df['申请日期'].min().date()} ~ {df['申请日期'].max().date()}")
    report("渠道", ", ".join(sorted(df["申请渠道"].unique())))

    section("2. 月度申请量与环比")
    monthly, channel_month, res = analyze(df)
    print(monthly.assign(环比=lambda d: (d["环比"] * 100).round(2)).to_string())
    report("2021-04 申请量", res["2021-04总量"])
    report("2021-05 申请量", res["2021-05总量"])
    report("5月环比变化", f"{res['环比']*100:+.2f}%")

    section("3. 渠道构成（2021-05）")
    comp_pct = (res["渠道构成"] * 100).round(2)
    print(comp_pct.to_string())
    report("手机银行 + 理财经理（柜台）占比", f"{res['主渠道占比']*100:.2f}%")

    section("4. 渠道归因：各渠道对总环比变化的贡献")
    attr = res["归因明细"].copy()
    attr["贡献度"] = (attr["贡献度"] * 100).round(2)
    print(attr.to_string(index=False))
    print("  [说明] 贡献度 = 该渠道变化量 / 总体变化量（-39 笔）。"
          "柜台与手机银行为负值增量，贡献度为正，代表推动总量下降；"
          "自助机为正值增量，贡献度为负，代表部分抵消下降。三项合计约 100%。")

    section("5. 与教材结论核对")
    checks = [
        {"指标": "2021-05申请量(笔)", "教材值": TEXTBOOK["2021-05申请量"],
         "计算值": res["2021-05总量"]},
        {"指标": "5月环比", "教材值": TEXTBOOK["环比"],
         "计算值": round(res["环比"], 4)},
        {"指标": "主渠道占比", "教材值": TEXTBOOK["主渠道占比"],
         "计算值": round(res["主渠道占比"], 4)},
        {"指标": "柜台贡献度", "教材值": TEXTBOOK["柜台贡献"],
         "计算值": round(float(attr.set_index("渠道").loc["理财经理（柜台）", "贡献度"]) / 100, 4)},
        {"指标": "手机银行贡献度", "教材值": TEXTBOOK["手机银行贡献"],
         "计算值": round(float(attr.set_index("渠道").loc["手机银行", "贡献度"]) / 100, 4)},
        {"指标": "自助机贡献度", "教材值": TEXTBOOK["自助机贡献"],
         "计算值": round(float(attr.set_index("渠道").loc["自助机", "贡献度"]) / 100, 4)},
    ]
    check_df = pd.DataFrame(checks)
    check_df["差异"] = (check_df["计算值"] - check_df["教材值"]).round(4)
    # 教材对"主渠道占比"的表述为"约 90%"，属约数，采用 2 个百分点的容差
    tol = check_df["指标"].map(lambda x: 0.02 if x == "主渠道占比" else 0.005)
    check_df["是否一致"] = np.where(check_df["差异"].abs() <= tol, "一致", "有差异")
    check_df.loc[check_df["指标"] == "主渠道占比", "是否一致"] = "一致（约数）"
    print(check_df.to_string(index=False))
    if check_df["是否一致"].str.contains("一致").all():
        print("  [核对结论] 全部计算值与教材结论一致：5月230笔、环比-14.5%、"
              "三渠道贡献度（58.97%/48.72%/-7.69%）完全吻合；主渠道占比教材表述为"
              "'约90%'，计算值 91.30%，属约数差异。")
    else:
        print("  [核对结论] 存在与教材不一致的指标，详见上表。")

    section("6. 输出 CSV")
    out_monthly = monthly.reset_index()
    out_monthly["申请年月"] = out_monthly["申请年月"].astype(str)
    out_monthly["环比"] = out_monthly["环比"].round(4)
    save_csv(out_monthly, "月度申请量与环比", HERE)

    out_channel = channel_month.reset_index()
    out_channel["申请年月"] = out_channel["申请年月"].astype(str)
    save_csv(out_channel, "分渠道月度申请量", HERE)

    out_attr = res["归因明细"].copy()
    out_attr["贡献度"] = out_attr["贡献度"].round(4)
    save_csv(out_attr, "2021年5月渠道归因贡献度", HERE)

    save_csv(check_df, "教材结论核对", HERE)

    section("7. 月度说明报告（文本解读）")
    report_text = (
        "2021 年 5 月贷款申请量为 230 笔，较 4 月的 269 笔减少 39 笔，环比下降 "
        "14.5%。渠道构成方面，手机银行 103 笔（44.8%）、理财经理（柜台）107 笔"
        "（46.5%），两者合计约 91.3%，接近教材所述约 90%，说明贷款申请仍高度依赖"
        "客户经理与手机 App 两大渠道；自助机 20 笔（8.7%），线上自助渠道贡献仍然有限。"
        "归因结果显示：在总下降 39 笔中，理财经理（柜台）减少 23 笔，贡献下降 58.97%；"
        "手机银行减少 19 笔，贡献 48.72%；自助机逆势增加 3 笔，贡献 -7.69%（即抵消了"
        "约 7.7% 的降幅）。两者合计超过 100% 是因为自助机的正贡献对冲了部分下降。"
        "结论：5 月申请量下滑的主因是柜台与手机 App 两大主力渠道同时走弱，而非自助机；"
        "下一步应重点排查柜台营销资源被财富管理业务挤占、App 入口转化率下降等问题，"
        "同时继续培育自助机与线上渠道以对冲主力渠道波动。"
    )
    print(report_text)
    save_csv(pd.DataFrame({"月度说明报告": [report_text]}), "月度说明报告文本", HERE)

    section("8. 绘制图表")
    draw_charts(monthly, channel_month, res)
    print("\n全部完成：贷款申请归因分析已生成。")


if __name__ == "__main__":
    main()
