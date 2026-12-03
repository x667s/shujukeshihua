# -*- coding: utf-8 -*-
"""指标体系设计：从贷款 App 业务目标到 KPI 树与指标依赖图的程序化构建。

业务背景：某银行希望提升贷款 App 的申请转化与放款规模。指标体系设计采用教材
    "两步法"：Step1 明确组名、业务场景、核心目标、策略、指标拆分、口径与分析
    维度；Step2 逐条定义 KPI（名称、计算规则、值、口径、事件、维度、指标类型、
    关联指标）。本实验在空模板上填入一个具体的"贷款 App 申请转化漏斗"场景，
    并以明确标注的【示例数据】演示基础指标如何汇总、派生指标如何由基础指标计算。
数据来源：data/指标体系设计模板.xlsx（Step1 为字段表头；Step2 含 12 条 KPI 定义，
    覆盖注册→进件→审核→放款的漏斗及转化、通过率、件均等派生指标）。
分析目标：(1) 加载模板并 programmatically 构建分层 KPI 树（目标层/漏斗阶段层/
    转化率层/明细层，区分基础指标与派生指标）；(2) 从派生指标的计算规则解析其
    依赖的基础指标，绘制指标依赖图；(3) 用【示例数据】计算各指标的汇总值与
    派生值；(4) 输出 KPI 定义表与图表。
Power BI/WPS → Python 迁移要点：Excel 中手工填表/连线 → pandas 结构化定义表 +
    规则解析；DAX CALCULATE/DIVIDE 度量值 → 从计算规则字符串解析分子/分母并计算；
    PPT/Visio 手工指标树 → matplotlib FancyBboxPatch +箭头绘制。

指标设计方法论（METRIC）：
  * MECE 原则：漏斗各阶段指标相互独立、完全穷尽——注册、进件、审核通过、放款
    逐层递进，不重叠不遗漏，可由"基础指标 + 转化率"完整还原业务过程。
  * 指标 = 维度 + 度量 + 汇总规则：例如"进件用户数"= 维度（时间/渠道/新老客）
    + 度量（申请贷款用户数）+ 汇总规则（去重计数）；"审核通过率" = 维度
    + 度量（通过数/进件数）+ 汇总规则（先分别求和再相除）。
  * 基础指标（根指标）直接来自事件计数/金额求和；派生指标由基础指标按计算规则
    生成，形成可追溯的依赖关系（DAG），避免口径二义性。
"""

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.gridspec import GridSpec

from common import (setup_chinese_font, read_excel, save_fig, save_csv,
                    section, report, DATA)

setup_chinese_font()

GOAL = "贷款App申请转化漏斗健康度"
# 模板 Step2 未单列、但被派生指标公式引用的基础指标（本实验补充定义）
EXTRA_BASE = {
    "注册用户30天内申请贷款数": "注册完成客户在 30 天内提交贷款申请的用户数",
    "系统自动审核通过用户数": "风控系统自动审批通过的用户数",
    "人工审核通过用户数": "人工复核审批通过的用户数",
    "合同结清数": "贷款合同已结清的笔数",
    "合同结清30天内再次进件数": "合同结清后 30 天内再次提交申请的用户数",
}
FORMULA_RE = re.compile(r"^\s*([^/]+?)\s*/\s*([^/]+?)\s*$")


def load_template():
    """读取 Step1/Step2，返回 (Step1原始表, 清洗后的 Step2 定义表)。"""
    path = HERE / "data" / "指标体系设计模板.xlsx"
    step1 = read_excel(path, sheet_name="Step1", header=None)

    raw = read_excel(path, sheet_name="Step2", header=None)
    cols = [str(c).strip() if pd.notna(c) else "指标层级"
            for c in raw.iloc[0].tolist()]
    defs = raw.iloc[1:].copy()
    defs.columns = cols
    defs = defs.reset_index(drop=True)
    defs["指标层级"] = defs["指标层级"].ffill()
    defs = defs.rename(columns={"指标名称（KPI)": "指标名称"})
    defs = defs.dropna(subset=["指标名称"])
    keep = ["指标层级", "指标名称", "计算规则", "值", "口径", "事件",
            "维度", "指标类型", "关联指标", "备注"]
    return step1, defs[keep].reset_index(drop=True)


def build_scenario():
    """在空模板 Step1 上填入具体业务场景（示例业务场景）。"""
    return {
        "组名": "贷款App增长分析组【示例场景】",
        "业务场景描述": "用户在手机银行完成注册后，可在贷款专区点击申请，经风控审批后放款；"
                 "柜台渠道并存。需在 MECE 的漏斗框架下监控各环节转化。",
        "核心目标": "提升贷款申请转化率与放款规模",
        "制定策略": "按渠道、新老客、时间拆解漏斗；用转化率定位流失环节，用件均监控放款质量",
        "指标拆分": "注册→进件→审核通过→放款，逐层拆基础指标与派生转化率",
        "明确口径": "指标=维度+度量+汇总规则；人数按申请书编号去重，金额按成功放款求和",
        "明确分析维度": "渠道大类、渠道小类、新老客、时间",
    }


def enrich_definitions(defs):
    """补充模板未单列的基础指标，并修正关联指标笔误。"""
    rows = defs.to_dict("records")
    existing = {r["指标名称"] for r in rows}
    for name, desc in EXTRA_BASE.items():
        if name not in existing:
            rows.append({
                "指标层级": "依赖补充", "指标名称": name,
                "计算规则": desc, "值": "人数", "口径": desc, "事件": None,
                "维度": "新老客、渠道、时间", "指标类型": "基础指标",
                "关联指标": None, "备注": "模板未单列，为派生指标依赖补充的基础指标",
            })
    out = pd.DataFrame(rows)
    # 模板中"放款转化率"的关联指标"通过用户数"为"审核通过用户数"的笔误
    out["关联指标"] = out["关联指标"].replace(
        {"通过用户数": "审核通过用户数"})
    return out.reset_index(drop=True)


def parse_formula(expr):
    """解析形如 'A/B' 的计算规则，返回 (分子, 分母)；非除法返回 None。"""
    if pd.isna(expr):
        return None
    m = FORMULA_RE.match(str(expr))
    if not m:
        return None
    return m.group(1).strip(), m.group(2).strip()


def make_sample_data():
    """生成【示例数据】：月份 × 渠道粒度的基础指标（数值为示意，非真实业务数据）。"""
    rows = [
        # 月份, 渠道大类, 注册, 30天进件, 进件, 审核通过, 系统通过, 人工通过,
        # 放款用户, 放款金额, 合同结清, 结清30天复贷
        ("2021-03", "手机银行", 5000, 1200, 1500, 1050, 800, 250, 900, 90000000, 700, 140),
        ("2021-04", "手机银行", 5200, 1300, 1600, 1150, 900, 250, 1000, 102000000, 750, 150),
        ("2021-05", "手机银行", 4800, 1150, 1450, 1010, 800, 210, 870, 89000000, 720, 145),
        ("2021-03", "理财经理（柜台）", 800, 300, 400, 300, 120, 180, 250, 37500000, 200, 50),
        ("2021-04", "理财经理（柜台）", 850, 320, 420, 315, 130, 185, 260, 39000000, 210, 54),
        ("2021-05", "理财经理（柜台）", 700, 250, 350, 252, 100, 152, 205, 30750000, 180, 45),
    ]
    cols = ["月份", "渠道大类", "注册用户数", "注册用户30天内申请贷款数",
            "进件用户数", "审核通过用户数", "系统自动审核通过用户数",
            "人工审核通过用户数", "放款用户数", "放款金额",
            "合同结清数", "合同结清30天内再次进件数"]
    df = pd.DataFrame(rows, columns=cols)
    # 一致性校验：审核通过 = 系统通过 + 人工通过
    assert (df["审核通过用户数"] ==
            df["系统自动审核通过用户数"] + df["人工审核通过用户数"]).all()
    return df


def compute_metrics(defs, sample):
    """按定义表计算基础指标汇总值与派生指标（先汇总再相除），返回 (定义表, 派生明细)。"""
    base_names = defs.loc[defs["指标类型"] == "基础指标", "指标名称"].tolist()
    totals = {name: float(sample[name].sum()) for name in base_names}

    derived = defs[defs["指标类型"] == "派生指标"].copy()
    summary_values = dict(totals)
    detail = sample[["月份", "渠道大类"]].copy()
    for name in base_names:
        detail[name] = sample[name]

    for _, r in derived.iterrows():
        parts = parse_formula(r["计算规则"])
        if parts is None:
            continue
        num, den = parts
        a, b = totals.get(num, np.nan), totals.get(den, np.nan)
        summary_values[r["指标名称"]] = a / b if (pd.notna(b) and b != 0) else 0.0
        detail[r["指标名称"]] = np.where(
            sample[den] != 0, sample[num] / sample[den], 0.0)

    unit_map = {"人数": "人", "金额": "元", "百分比": "%"}
    out = defs.copy()
    out["示例汇总值"] = out["指标名称"].map(summary_values)
    out["单位"] = out["值"].map(unit_map).fillna("-")
    out["示例汇总值"] = out["示例汇总值"].round(4)
    return out, detail


def wrap_label(text, width=8):
    """将长中文标签折行，便于在节点框内显示。"""
    text = str(text)
    return "\n".join(text[i:i + width] for i in range(0, len(text), width))


def draw_box(ax, x, y, text, fc, w=2.3, h=0.95, fontsize=8):
    patch = FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                           boxstyle="round,pad=0.02,rounding_size=0.08",
                           facecolor=fc, edgecolor="#555555", linewidth=1.0,
                           alpha=0.95, zorder=2)
    ax.add_patch(patch)
    ax.text(x, y, wrap_label(text), ha="center", va="center",
            fontsize=fontsize, zorder=3)


def arrow(ax, x1, y1, x2, y2, color="#777777", style="-|>",
          linestyle="-", alpha=0.8, rad=0.0, lw=1.1):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle=style, color=color, lw=lw,
                                linestyle=linestyle, alpha=alpha,
                                shrinkA=0, shrinkB=0,
                                connectionstyle=f"arc3,rad={rad}"))


def draw_tree(ax):
    """绘制分层 KPI 树。"""
    nodes = [
        (GOAL, "目标", 0, 5.5, None),
        ("注册用户数", "基础", 1, 1.5, GOAL),
        ("进件用户数", "基础", 1, 4.0, GOAL),
        ("审核通过用户数", "基础", 1, 6.5, GOAL),
        ("放款用户数", "基础", 1, 9.0, GOAL),
        ("30天内新客进件转化率", "派生", 2, 2.75, "进件用户数"),
        ("审核通过率", "派生", 2, 5.25, "审核通过用户数"),
        ("放款转化率", "派生", 2, 7.5, "放款用户数"),
        ("放款金额", "基础", 2, 9.5, "放款用户数"),
        ("机器审核通过率", "派生", 3, 3.9, "审核通过率"),
        ("人工审核通过率", "派生", 3, 5.9, "审核通过率"),
        ("30天内复贷转化率", "派生", 3, 7.9, "放款用户数"),
        ("放款件均", "派生", 3, 9.9, "放款金额"),
    ]
    ypos = {0: 9.3, 1: 7.2, 2: 4.8, 3: 2.3}
    color = {"目标": "#34495E", "基础": "#5DADE2", "派生": "#F5B041"}
    width = {0: 2.2, 1: 2.35, 2: 2.0, 3: 2.0}
    # 父子连线
    for name, typ, lvl, x, parent in nodes:
        if parent is None:
            continue
        pl = next(n[2] for n in nodes if n[0] == parent)
        px = next(n[3] for n in nodes if n[0] == parent)
        arrow(ax, px, ypos[pl] - 0.475, x, ypos[lvl] + 0.475,
              color="#95A5A6", lw=1.0)
    # 漏斗主流程箭头
    for x1, x2 in [(1.5, 4.0), (4.0, 6.5), (6.5, 9.0)]:
        arrow(ax, x1 + 1.15, ypos[1], x2 - 1.15, ypos[1],
              color="#2C3E50", lw=1.6)
    ax.text(5.5, 6.35, "漏斗主流程 →", ha="center", fontsize=8, color="#2C3E50")
    # 节点
    for name, typ, lvl, x, _ in nodes:
        draw_box(ax, x, ypos[lvl], name, color[typ], w=width[lvl],
                 h=1.0 if lvl in (0, 1) else 0.95)
    ax.set_xlim(0, 11)
    ax.set_ylim(1.2, 10.4)
    ax.axis("off")
    ax.set_title("（左）贷款 App 指标体系树：目标 → 漏斗阶段 → 转化率 → 明细",
                 fontsize=12, fontweight="bold")
    handles = [plt.Rectangle((0, 0), 1, 1, fc=c) for c in
               ["#34495E", "#5DADE2", "#F5B041"]]
    ax.legend(handles, ["核心目标", "基础指标", "派生指标"],
              loc="lower left", fontsize=9, frameon=False)


def draw_dependency(ax, defs):
    """绘制派生指标对基础指标的依赖关系图（DAG 的二部图视角）。"""
    base_names = defs.loc[defs["指标类型"] == "基础指标", "指标名称"].tolist()
    derived = defs[defs["指标类型"] == "派生指标"].reset_index(drop=True)
    bx, dx = 1.9, 8.7
    by = np.linspace(9.3, 0.9, len(base_names))
    dy = np.linspace(9.3, 1.4, len(derived))
    base_y = dict(zip(base_names, by))
    derived_y = dict(zip(derived["指标名称"], dy))

    # 依赖连线：分子蓝色、分母绿色
    for _, r in derived.iterrows():
        parts = parse_formula(r["计算规则"])
        if not parts:
            continue
        num, den = parts
        ry = derived_y[r["指标名称"]]
        if num in base_y:
            arrow(ax, bx + 1.5, base_y[num], dx - 1.5, ry,
                  color="#2E86AB", linestyle="-", alpha=0.45, rad=0.05, lw=1.2)
        if den in base_y:
            arrow(ax, bx + 1.5, base_y[den], dx - 1.5, ry,
                  color="#27AE60", linestyle="--", alpha=0.45, rad=0.05, lw=1.2)

    for name, y in base_y.items():
        draw_box(ax, bx, y, name, "#5DADE2", w=2.9, h=0.52, fontsize=7)
    for name, y in derived_y.items():
        draw_box(ax, dx, y, name, "#F5B041", w=2.9, h=0.62, fontsize=7)

    ax.set_xlim(0, 10.6)
    ax.set_ylim(0.3, 10.4)
    ax.axis("off")
    ax.set_title("（右）指标依赖图：派生指标 ← 基础指标",
                 fontsize=12, fontweight="bold")
    ax.plot([], [], color="#2E86AB", lw=1.5, label="分子来源")
    ax.plot([], [], color="#27AE60", lw=1.5, ls="--", label="分母来源")
    ax.legend(loc="lower center", fontsize=8, frameon=False, ncol=2)


def draw_chart(defs):
    fig = plt.figure(figsize=(20, 10))
    fig.suptitle("贷款 App 指标体系：分层树与依赖关系（示例场景）",
                 fontsize=16, fontweight="bold")
    gs = GridSpec(1, 2, figure=fig, wspace=0.18)
    draw_tree(fig.add_subplot(gs[0, 0]))
    draw_dependency(fig.add_subplot(gs[0, 1]), defs)
    save_fig(fig, "指标体系树与依赖关系图", HERE)
    plt.close(fig)


def main():
    section("1. 加载教材模板 Step1 / Step2")
    step1, defs = load_template()
    report("Step1 表头（原始为空模板）", ", ".join(str(c) for c in step1.iloc[0]))
    report("Step2 原始 KPI 条数", len(defs))
    print(defs[["指标名称", "指标类型", "关联指标"]].to_string(index=False))

    section("2. 填入具体业务场景（Step1）")
    scenario = build_scenario()
    for k, v in scenario.items():
        report(k, v)

    section("3. 构建 KPI 定义表并解析依赖")
    full_defs = enrich_definitions(defs)
    report("补充后 KPI 条数", len(full_defs))
    report("基础指标数", int((full_defs["指标类型"] == "基础指标").sum()))
    report("派生指标数", int((full_defs["指标类型"] == "派生指标").sum()))
    for _, r in full_defs[full_defs["指标类型"] == "派生指标"].iterrows():
        report(f"依赖[{r['指标名称']}]", f"{r['计算规则']} → {parse_formula(r['计算规则'])}")

    section("4. 示例数据与指标计算（数据为示意，非真实业务）")
    sample = make_sample_data()
    print("【示例数据·基础指标】（月份 × 渠道大类，6 行）")
    print(sample.to_string(index=False))
    calc_defs, detail = compute_metrics(full_defs, sample)
    view = calc_defs[["指标层级", "指标名称", "指标类型", "计算规则",
                      "示例汇总值", "单位"]]
    print("\n【KPI 定义表·示例汇总值】")
    print(view.to_string(index=False))

    section("5. 输出 CSV")
    save_csv(pd.DataFrame([scenario]), "Step1_业务场景定义", HERE)
    save_csv(sample, "示例数据_基础指标", HERE)
    save_csv(detail, "示例数据_派生指标计算明细", HERE)
    save_csv(calc_defs, "KPI定义表", HERE)
    overview = calc_defs[["指标名称", "指标类型", "计算规则",
                          "示例汇总值", "单位", "维度", "关联指标"]]
    save_csv(overview, "KPI计算汇总", HERE)

    section("6. 绘制指标树与依赖图")
    draw_chart(calc_defs)
    print("\n全部完成：指标体系设计已生成。")


if __name__ == "__main__":
    main()
