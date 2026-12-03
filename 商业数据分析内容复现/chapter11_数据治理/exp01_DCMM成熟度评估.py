# -*- coding: utf-8 -*-
"""DCMM 数据管理能力成熟度自评工具（结构化实现，方法级演练）。

业务背景：教材第11章"数据治理介绍"为纯标准/规范章节，涉及
          GB/T 36073-2018《数据管理能力成熟度评估模型 DCMM》、
          GB/T 34960.5-2018《信息技术服务 治理 第5部分：数据治理规范》、
          《银行业金融机构数据治理指引》等。DCMM 把数据管理能力划分为
          8 大能力域，每个能力域按 5 级成熟度（1 初始级 ~ 5 优化级）评估，
          用于组织自评与改进路线图制定。
数据来源：本章无表格数据（标准/规范/指引 PDF 仅供参考，不解析）。
分析目标：1) 用结构化数据定义 8 大能力域与 5 级成熟度；
          2) 提供示例问卷（每域若干题，0-5 分）；3) 计算各域得分、总分、
          对应成熟度等级；4) 绘制雷达图并输出等级汇总 CSV。
Power BI/WPS → Python 迁移要点：
          标准条文/评分逻辑难以在 PowerBI 中结构化复用；Python 用数据类/字典
          把"能力域-问卷-评分-定级"完整编码，形成可重复运行的自评工具，
          企业只需替换示例分数即可落地。
重要说明：本脚本是基于公开标准框架的"方法级"实现，问卷与分数均为示例
          （非标准全文、非官方评估结论），仅演示 DCMM 自评的计算流程。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import matplotlib.pyplot as plt
from common import (setup_chinese_font, save_fig, save_csv, section, report)
setup_chinese_font()

# ---------- 8 大能力域（GB/T 36073-2018 DCMM） ----------
CAPABILITY_AREAS = [
    "数据战略", "数据治理", "数据架构", "数据应用",
    "数据安全", "数据质量", "标准规范", "数据生存周期",
]

# ---------- 5 级成熟度 ----------
LEVELS = [
    (1, "初始级", "无统一管理，项目驱动、零散开展", 0.0, 1.5),
    (2, "受管理级", "已建立基本制度与角色，局部可管理", 1.5, 2.5),
    (3, "稳健级", "组织级标准化流程，全公司推广执行", 2.5, 3.5),
    (4, "量化管理级", "量化指标度量与过程管控，数据驱动决策", 3.5, 4.5),
    (5, "优化级", "持续改进、行业领先，预测性优化", 4.5, 5.01),
]

# ---------- 示例问卷（每域 3 题，分值 0-5；仅为演示数据 ） ----------
# 结构: {能力域: [(题目, 示例分), ...]}
QUESTIONNAIRE = {
    "数据战略": [
        ("是否制定组织级数据战略并与业务战略对齐", 3),
        ("是否明确数据战略目标、年度规划与责任主体", 2),
        ("是否有战略执行情况的定期评估与调整机制", 2),
    ],
    "数据治理": [
        ("是否设立数据治理组织与数据负责人(CDO/数据官)", 3),
        ("是否建立数据制度、流程与沟通机制", 2),
        ("是否对治理成效进行考核与追责", 1),
    ],
    "数据架构": [
        ("是否建立企业级数据模型与主题域划分", 3),
        ("是否有统一的数据集成与元数据管理体系", 2),
        ("是否对数据架构进行版本管理与演进控制", 2),
    ],
    "数据应用": [
        ("是否有统一的数据分析与报表服务平台", 4),
        ("是否支持自助分析与数据服务 API 化", 3),
        ("是否有数据价值评估与业务成效跟踪", 2),
    ],
    "数据安全": [
        ("是否建立数据分级分类与访问权限体系", 3),
        ("是否有数据脱敏、加密与审计机制", 3),
        ("是否定期开展安全评估与合规检查", 2),
    ],
    "数据质量": [
        ("是否定义数据质量规则与校验指标体系", 3),
        ("是否有数据质量问题发现、跟踪与闭环流程", 2),
        ("是否对关键数据质量指标进行监控与度量", 2),
    ],
    "标准规范": [
        ("是否发布统一的数据标准(基础/指标/代码)", 3),
        ("是否有标准落地的系统校验与贯标流程", 2),
        ("是否建立标准变更管理与版本维护机制", 1),
    ],
    "数据生存周期": [
        ("是否对数据采集、存储、归档、销毁全过程管理", 2),
        ("是否定义数据保留期限与归档策略", 2),
        ("是否有历史数据血缘与销毁审计记录", 1),
    ],
}


def score_to_level(score):
    """把 0-5 分映射到 (等级编号, 等级名称, 等级说明)。"""
    for num, name, desc, lo, hi in LEVELS:
        if lo <= score < hi:
            return num, name, desc
    return 5, "优化级", "持续改进、行业领先，预测性优化"


def main():
    section("第11章 exp01：DCMM 数据管理能力成熟度自评（示例数据）")
    report("能力域数量", len(CAPABILITY_AREAS))
    report("成熟度等级", " / ".join(f"{n}{name}" for n, name, *_ in LEVELS))

    section("1. 计算各能力域得分")
    rows = []
    for area in CAPABILITY_AREAS:
        items = QUESTIONNAIRE[area]
        scores = np.array([s for _, s in items], dtype=float)
        area_score = float(scores.mean())
        num, name, desc = score_to_level(area_score)
        rows.append({
            "能力域": area,
            "题目数": len(items),
            "域得分": round(area_score, 2),
            "成熟度等级": num,
            "等级名称": name,
            "等级说明": desc,
        })
    area_df = pd.DataFrame(rows)
    print(area_df.to_string(index=False))
    save_csv(area_df, "exp01_能力域成熟度", HERE)

    section("2. 计算总体得分与成熟度等级")
    overall = float(area_df["域得分"].mean())
    num, name, desc = score_to_level(overall)
    report("总体得分", round(overall, 2))
    report("总体成熟度", f"{num}级 {name}（{desc}）")
    summary = pd.DataFrame([
        {"指标": "总体得分", "值": round(overall, 2)},
        {"指标": "总体成熟度等级", "值": f"{num}级 {name}"},
        {"指标": "等级说明", "值": desc},
        {"指标": "最弱能力域", "值": area_df.loc[area_df["域得分"].idxmin(), "能力域"]},
        {"指标": "最强能力域", "值": area_df.loc[area_df["域得分"].idxmax(), "能力域"]},
        {"指标": "评估说明", "值": "方法级示例实现，分数为演示数据，非官方评估结论"},
    ])
    save_csv(summary, "exp01_总体评估摘要", HERE)

    section("3. 绘制八域成熟度雷达图")
    labels = CAPABILITY_AREAS
    values = area_df["域得分"].tolist()
    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    values_plot = values + values[:1]
    angles_plot = angles + angles[:1]
    fig = plt.figure(figsize=(8, 8))
    ax = fig.add_subplot(111, polar=True)
    ax.plot(angles_plot, values_plot, "o-", color="#1f77b4", lw=2)
    ax.fill(angles_plot, values_plot, color="#1f77b4", alpha=0.25)
    ax.set_xticks(angles)
    ax.set_xticklabels(labels, fontsize=11)
    ax.set_ylim(0, 5)
    ax.set_yticks([1, 2, 3, 4, 5])
    ax.set_yticklabels(["1初始", "2受管理", "3稳健", "4量化", "5优化"], fontsize=8)
    ax.set_title(f"DCMM 八域能力雷达图（总体：{num}级 {name}，得分 {overall:.2f}）", pad=24)
    ax.grid(alpha=0.4)
    fig.tight_layout()
    save_fig(fig, "exp01_成熟度雷达图", HERE)
    plt.close(fig)

    section("4. 等级分布柱状图")
    fig, ax = plt.subplots(figsize=(9, 4))
    bars = ax.bar(area_df["能力域"], area_df["域得分"],
                  color=plt.cm.viridis(np.array(area_df["域得分"]) / 5))
    ax.axhline(overall, color="#d62728", ls="--", label=f"总体 {overall:.2f}")
    ax.set_ylim(0, 5)
    ax.set_ylabel("域得分(0-5)")
    ax.set_title("各能力域成熟度得分")
    ax.legend(); ax.grid(alpha=0.3, axis="y")
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    for b, v in zip(bars, area_df["域得分"]):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.06, f"{v:.2f}",
                ha="center", fontsize=8)
    fig.tight_layout()
    save_fig(fig, "exp01_各域得分柱状图", HERE)
    plt.close(fig)

    section("完成")
    report("输出", "exp01_能力域成熟度.csv / exp01_总体评估摘要.csv + 2 张图")


if __name__ == "__main__":
    main()
