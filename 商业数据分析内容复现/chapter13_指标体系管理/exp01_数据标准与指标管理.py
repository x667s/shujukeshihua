# -*- coding: utf-8 -*-
"""数据标准与指标管理：标准分布、指标字典、维度树与质量校验。

业务背景：教材第13章"指标体系管理"含《基础数据标准编制模板》与《指标
          数据标准编制模板》。数据标准管理把数据项的管理/业务/技术属性
          结构化（标准编号、定义、归口部门、口径、代码规则等）；指标标准
          进一步定义业务口径、技术口径(SQL)、计量单位、频率、维度。维度树
          把维度按层级组织成父子关系，是报表钻取与指标分析的基础。
数据来源：chapter13_指标体系管理/data/基础数据标准编制模板.xlsx
          （数据标准项模板说明 / 标准分布统计(部门×主题透视) / 客户主题为例）；
          chapter13_指标体系管理/data/指标数据标准编制模板.xlsx
          （说明 / 标准定义 / 维度定义 / 维度值代码定义 / 维度树-账户维度）。
分析目标：1) 加载并清洗标准/指标表；2) 从"标准定义"构建指标字典
          （指标名/业务口径/技术口径/单位/频率/主责部门/维度）；
          3) 复现"标准分布统计"(按部门/主题计数)并校验合计；
          4) 从"维度树-账户维度"的 6 级 类型名称/值域 列构建父子维度树；
          5) 数据质量校验：缺失口径、空定义、孤儿节点；
          6) 输出清洗后指标字典、分布、维度树 CSV 与图表。
Power BI/WPS → Python 迁移要点：
          Excel 透视表/手工维度表难以复用；Python 用 read_excel 定位表头、
          长表 melt、层级栈构建树，并自动做数据质量校验，形成可重复流水线。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import matplotlib.pyplot as plt
from common import (setup_chinese_font, read_excel, save_fig, save_csv,
                    section, report)
setup_chinese_font()

BASE = HERE / "data" / "基础数据标准编制模板.xlsx"
IND = HERE / "data" / "指标数据标准编制模板.xlsx"


def is_blank(x):
    """判断空值/占位符（NaN、空串、'/'、'nan'）。"""
    if pd.isna(x):
        return True
    s = str(x).strip()
    return s == "" or s in {"/", "nan", "None", "NA", "-"}


# ---------- 1. 指标字典 ----------
def build_indicator_dictionary():
    """从"标准定义"sheet 构建指标字典，并做空值清洗。"""
    raw = read_excel(IND, sheet_name="标准定义", header=1)
    raw = raw.dropna(subset=["编号"])
    keep = ["编号", "业务主题", "一级分类", "二级分类", "中文名称",
            "指标业务含义", "指标业务口径", "计量单位", "基本频率",
            "维度", "技术口径", "主责部门", "指标类型", "指标状态"]
    use = [c for c in keep if c in raw.columns]
    dic = raw[use].copy()
    dic = dic.rename(columns={
        "中文名称": "指标名称", "指标业务口径": "业务口径",
        "技术口径": "技术口径(SQL)", "基本频率": "统计频率",
        "计量单位": "单位", "主责部门": "主责部门",
    })
    # 维度列拆成列表数量
    dic["维度数"] = dic["维度"].apply(
        lambda x: 0 if is_blank(x) else len([d for d in str(x).split(",") if d.strip()]))
    return dic


# ---------- 2. 标准分布统计 ----------
def build_distribution():
    """读取部门×主题透视表，复现标准分布并校验合计。"""
    pivot = read_excel(BASE, sheet_name="标准分布统计", header=3)
    pivot = pivot.rename(columns={"Row Labels": "主题"})
    pivot = pivot.dropna(subset=["主题"])
    pivot = pivot[pivot["主题"] != "Grand Total"].copy()
    depts = [c for c in pivot.columns if c not in ("主题", "Grand Total")]

    # 数值化
    for c in depts + ["Grand Total"]:
        pivot[c] = pd.to_numeric(pivot[c], errors="coerce").fillna(0).astype(int)

    # 复算每行合计，与原表 Grand Total 对照
    pivot["复算合计"] = pivot[depts].sum(axis=1)
    pivot["一致"] = pivot["复算合计"] == pivot["Grand Total"]
    report("分布表行数(主题数)", len(pivot))
    report("部门数", len(depts))
    report("行合计全部一致", str(bool(pivot["一致"].all())))
    report("标准总条数", int(pivot["Grand Total"].sum()))

    # 长表：主题 × 部门 → 数量（便于 PowerBI 复现）
    long = pivot.melt(id_vars=["主题"], value_vars=depts,
                      var_name="部门", value_name="标准数量")
    long = long[long["标准数量"] > 0].reset_index(drop=True)
    return pivot, long, depts


# ---------- 3. 维度树 ----------
def build_dimension_tree():
    """从 6 级 类型名称/值域 列用层级栈构建 parent-child 维度树。"""
    raw = read_excel(IND, sheet_name="维度树-账户维度", header=0)
    # 列定位
    cols = list(raw.columns)
    def col(name):
        return next((c for c in cols if str(c).strip() == name), None)

    root_name = None
    nodes = []
    last_value = {}  # level -> 值域
    for _, r in raw.iterrows():
        # 维度大类（根节点）通常在首行
        big = r.get(col("维度大类"))
        if not is_blank(big) and root_name is None:
            root_name = str(big).strip()
            nodes.append({"node_id": 0, "层级": 0, "父节点": None,
                          "节点名称": root_name, "维度类型名称": "维度大类",
                          "定义": "", "口径": ""})
        # 找本行最深的有值域的层级
        deepest = 0
        for lvl in range(1, 7):
            v = r.get(col(f"{_cn(lvl)}级维度值域"))
            if not is_blank(v):
                deepest = lvl
        if deepest == 0:
            continue
        value = str(r.get(col(f"{_cn(deepest)}级维度值域"))).strip()
        typename = r.get(col(f"{_cn(deepest)}级维度类型名称"))
        typename = "" if is_blank(typename) else str(typename).strip()

        # 父节点：更低层级中最近的非空值域
        parent = None
        for lvl in range(deepest - 1, 0, -1):
            if lvl in last_value and last_value[lvl] is not None:
                parent = last_value[lvl]
                break
        if parent is None:
            parent = root_name
        definition = r.get(col("定义")); kou = r.get(col("口径"))
        nodes.append({
            "node_id": len(nodes), "层级": deepest, "父节点": parent,
            "节点名称": value, "维度类型名称": typename,
            "定义": "" if is_blank(definition) else str(definition).strip(),
            "口径": "" if is_blank(kou) else str(kou).strip(),
        })
        # 更新栈：清除更深层级
        last_value[deepest] = value
        for lvl in range(deepest + 1, 7):
            last_value[lvl] = None

    tree = pd.DataFrame(nodes)
    return tree


def _cn(n):
    return {1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六"}[n]


# ---------- 4. 数据质量校验 ----------
def quality_check(indicator, basic_customer, dim_def, dim_value, tree):
    issues = []
    # 指标字典：业务口径/技术口径/业务含义 缺失
    for _, r in indicator.iterrows():
        for f in ["业务口径", "技术口径(SQL)", "指标业务含义"]:
            if is_blank(r.get(f)):
                issues.append({"对象类型": "指标", "对象": r.get("指标名称"),
                               "问题": f"缺失{f}"})
    # 客户主题标准：标准业务定义 缺失
    for _, r in basic_customer.iterrows():
        if is_blank(r.get("标准业务定义")):
            issues.append({"对象类型": "数据标准", "对象": r.get("标准中文名称"),
                           "问题": "缺失标准业务定义"})
    # 维度定义 / 维度值代码定义：业务定义/维度值定义 缺失
    for _, r in dim_def.iterrows():
        if is_blank(r.get("业务定义")):
            issues.append({"对象类型": "维度定义", "对象": r.get("维度名称"),
                           "问题": "缺失业务定义"})
    for _, r in dim_value.iterrows():
        if is_blank(r.get("维度值定义")):
            issues.append({"对象类型": "维度值", "对象": r.get("维度值"),
                           "问题": "缺失维度值定义"})
    # 维度树：定义/口径缺失、孤儿节点
    names = set(tree["节点名称"])
    for _, r in tree.iterrows():
        if r["层级"] > 0:
            if is_blank(r["定义"]):
                issues.append({"对象类型": "维度树节点", "对象": r["节点名称"],
                               "问题": "缺失定义"})
            if is_blank(r["口径"]):
                issues.append({"对象类型": "维度树节点", "对象": r["节点名称"],
                               "问题": "缺失口径"})
            if r["父节点"] not in names:
                issues.append({"对象类型": "维度树节点", "对象": r["节点名称"],
                               "问题": "孤儿节点(父不存在)"})
    dq = pd.DataFrame(issues)
    report("数据质量问题数", len(dq))
    return dq


def draw_distribution(long, depts):
    """部门标准数量柱状图。"""
    by_dept = long.groupby("部门")["标准数量"].sum().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.bar(by_dept.index, by_dept.values, color="#1f77b4")
    ax.set_title("各部门数据标准数量分布（按归口部门汇总）")
    ax.set_ylabel("标准数量")
    plt.setp(ax.get_xticklabels(), rotation=35, ha="right")
    ax.grid(alpha=0.3, axis="y")
    for i, v in enumerate(by_dept.values):
        ax.text(i, v + 3, str(int(v)), ha="center", fontsize=8)
    fig.tight_layout()
    save_fig(fig, "exp01_标准分布柱状图", HERE)
    plt.close(fig)


def draw_tree(tree):
    """维度树横向层级可视化（节点按层级排布并连到父节点）。"""
    # 按层级、节点顺序排 y 坐标
    nodes = tree.sort_values(["层级", "node_id"]).reset_index(drop=True)
    ypos = {name: i for i, name in enumerate(nodes["节点名称"])}
    fig, ax = plt.subplots(figsize=(14, 10))
    ax.set_xlim(-0.5, 7); ax.set_ylim(-1, len(nodes)); ax.axis("off")
    ax.set_title("账户维度树（层级结构）", fontsize=15, fontweight="bold")
    colors = ["#333", "#1f77b4", "#2ca02c", "#ff7f0e", "#d62728", "#9467bd", "#17becf"]
    for _, r in nodes.iterrows():
        lvl = int(r["层级"]); y = ypos[r["节点名称"]]
        ax.scatter(lvl, y, s=90, color=colors[lvl % len(colors)], zorder=3)
        ax.text(lvl + 0.12, y, r["节点名称"], va="center", fontsize=9)
        if r["父节点"] in ypos:
            py = ypos[r["父节点"]]
            ax.plot([lvl - 1, lvl], [py, y], color="#aaa", lw=1.2, zorder=1)
        ax.text(-0.5, y, f"L{lvl}", va="center", fontsize=7, color="#888")
    fig.tight_layout()
    save_fig(fig, "exp01_维度树", HERE)
    plt.close(fig)


def main():
    section("第13章 exp01：数据标准与指标管理")
    # 基础标准表（剔除尾部空白占位行，保留有标准编号的真实记录）
    basic_customer = read_excel(BASE, sheet_name="客户主题为例", header=1)
    basic_customer = basic_customer.dropna(subset=["标准编号"]).reset_index(drop=True)
    # 指标模板表
    dim_def = read_excel(IND, sheet_name="维度定义", header=0)
    dim_value = read_excel(IND, sheet_name="维度值代码定义", header=0)

    section("1. 构建指标字典")
    indicator = build_indicator_dictionary()
    report("指标条数", len(indicator))
    print(indicator[["指标名称", "业务口径", "单位", "统计频率",
                     "主责部门", "维度数"]].to_string(index=False))
    save_csv(indicator, "exp01_指标字典", HERE)

    section("2. 标准分布统计（复现透视表并按部门汇总）")
    pivot, long, depts = build_distribution()
    save_csv(pivot, "exp01_标准分布复现", HERE)
    save_csv(long, "exp01_标准分布_长表", HERE)
    print(long.groupby("部门")["标准数量"].sum().sort_values(ascending=False).to_string())
    draw_distribution(long, depts)

    section("3. 构建账户维度树")
    tree = build_dimension_tree()
    report("节点数(含根)", len(tree))
    report("最大层级", int(tree["层级"].max()))
    # 缩进文本展示
    for _, r in tree.iterrows():
        print("    " * int(r["层级"]) + ("└─ " if r["层级"] else "") + r["节点名称"])
    save_csv(tree, "exp01_维度树", HERE)
    draw_tree(tree)

    section("4. 数据质量校验")
    dq = quality_check(indicator, basic_customer, dim_def, dim_value, tree)
    save_csv(dq, "exp01_数据质量问题", HERE)
    if len(dq):
        print(dq.to_string(index=False))
    else:
        report("结果", "未发现缺失口径/空定义/孤儿节点")

    section("5. 维度值与维度定义清单（清洗后）")
    save_csv(dim_def, "exp01_维度定义", HERE)
    save_csv(dim_value, "exp01_维度值代码定义", HERE)
    report("维度定义条数", len(dim_def))
    report("维度值代码条数", len(dim_value))

    section("完成")
    report("输出", "指标字典 / 标准分布(复现+长表) / 维度树 / 数据质量问题 + 2 张图")


if __name__ == "__main__":
    main()
