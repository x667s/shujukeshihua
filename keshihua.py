# -*- coding: utf-8 -*-
"""
复现《第二章 图表(前15).xlsx》和《第二章 图表(后15).xlsx》中的30个图表
运行前请确保两个 Excel 文件路径正确。
"""

import os
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle, Circle

# -----------------------------
# 全局设置
# -----------------------------
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

# ============================
# 【文件路径】请确认与实际一致
# ============================
FILE_1 = r"D:\新建文件夹\《Excel数据可视化 - 从图表到数据大屏》-清华-郭宏远\第二章 图表(前15).xlsx"
FILE_2 = r"D:\新建文件夹\《Excel数据可视化 - 从图表到数据大屏》-清华-郭宏远\第二章 图表(后15).xlsx"

# 输出目录（默认在脚本同目录下的 charts30 文件夹）
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'charts30')
os.makedirs(OUT_DIR, exist_ok=True)


# -----------------------------
# 工具函数（已修复 float 报错）
# -----------------------------
def safe_name(name):
    return re.sub(r'[\\/:*?"<>|]', '_', str(name)).strip()


def save(fig, name, out=OUT_DIR):
    fig.tight_layout()
    fig.savefig(os.path.join(out, safe_name(name) + '.png'), dpi=150, bbox_inches='tight')
    plt.close(fig)


def read_sheet(path, sheet):
    """自动寻找表头行并读取 sheet（保留均值列，删除公式列）"""
    raw = pd.read_excel(path, sheet_name=sheet, header=None)
    raw = raw.dropna(how='all').reset_index(drop=True)
    if raw.empty:
        return pd.DataFrame()

    keywords = [
        '区域', '商品', '月份', '项目名称', '年份', '完成率', '部门', '年龄',
        '刻度值', '实际', '目标', '季度', '销量', '销售量', '项目', '开始日期',
        '作用', '大小', '指针数值'
    ]

    header_idx = 0
    for i in range(min(10, len(raw))):
        row_data = raw.iloc[i]
        if hasattr(row_data, 'tolist'):
            row_list = row_data.tolist()
        else:
            row_list = [row_data]

        vals = []
        for v in row_list:
            if pd.notna(v):
                vals.append(str(v).strip())

        found = False
        for v in vals:
            for k in keywords:
                if k in v:
                    found = True
                    break
            if found:
                break

        if found:
            header_idx = i
            break

    df = raw.iloc[header_idx + 1:].copy()
    df.columns = [
        str(c).strip() if not pd.isna(c) and str(c).strip() != '' else f'col{j}'
        for j, c in enumerate(raw.iloc[header_idx])
    ]

    # 【关键修改】只删除列名中包含“公式”的列（如“D3公式”），保留“均值”列
    df = df.loc[:, ~df.columns.str.contains('公式', na=False)]

    # 全部转为字符串，防止 float 类型进入 matplotlib
    df = df.fillna('').astype(str)
    return df.reset_index(drop=True)

    # 截取表头下面的数据
    df = raw.iloc[header_idx + 1:].copy()

    # 重新设置列名
    df.columns = [
        str(c).strip() if not pd.isna(c) and str(c).strip() != '' else f'col{j}'
        for j, c in enumerate(raw.iloc[header_idx])
    ]
    return df.reset_index(drop=True)


def num(series):
    return pd.to_numeric(series, errors='coerce').fillna(0).tolist()


def simple_bar(df, title, out, name, color='#4e79a7', gradient=False, annotate=True):
    x = df.iloc[:, 1].astype(str).tolist()
    y = num(df.iloc[:, 2])

    fig, ax = plt.subplots(figsize=(8, 4))
    if gradient:
        colors = plt.cm.Blues(np.linspace(0.35, 0.9, len(x)))
        bars = ax.bar(x, y, color=colors)
    else:
        bars = ax.bar(x, y, color=color)

    if annotate:
        for b, v in zip(bars, y):
            ax.text(b.get_x() + b.get_width() / 2, v, f'{v:.0f}',
                    ha='center', va='bottom', fontsize=9)

    ax.set_title(title)
    save(fig, name, out)


# -----------------------------
# 前15个图 (1-15)
# -----------------------------
def draw01(df, name, out):
    simple_bar(df, '渐变柱形图', out, name, gradient=True)


def draw02(df, name, out):
    x = df.iloc[:, 1].tolist()
    y = num(df.iloc[:, 2])

    # 优先取“均值”列（第 4 列，索引 3），如果取不到就自己算
    mean_val = np.mean(y) if y else 0
    if df.shape[1] >= 4:
        col_numeric = pd.to_numeric(df.iloc[:, 3], errors='coerce').dropna()
        if len(col_numeric) > 0:
            mean_val = float(col_numeric.iloc[0])

    fig, ax = plt.subplots(figsize=(8, 4))
    bars = ax.bar(range(len(x)), y, color='#4e79a7')

    # 均值水平虚线
    ax.axhline(mean_val, color='red', ls='--', lw=2, label=f'均值 {mean_val:.0f}')

    # 柱子上标数值
    for b, v in zip(bars, y):
        ax.text(b.get_x() + b.get_width() / 2, v, f'{v:.0f}',
                ha='center', va='bottom', fontsize=9)

    # 在均值线右侧再标一个数值，方便看到均线对应的值
    ax.text(len(x) - 0.5, mean_val, f'  {mean_val:.0f}',
            color='red', va='bottom', fontsize=10)

    ax.set_xticks(range(len(x)))
    ax.set_xticklabels(x)
    ax.legend()
    ax.set_title('带均值柱形图')
    save(fig, name, out)


def draw03(df, name, out):
    simple_bar(df, '渐变圆角柱形图', out, name, gradient=True)


def draw04(df, name, out):
    simple_bar(df, '标注柱形图', out, name, color='#f28e2b')


def draw05(df, name, out):
    q = df.iloc[:, 1].astype(str).tolist()
    sales = num(df.iloc[:, 2])
    profit = num(df.iloc[:, 3])

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(q, sales, label='销售额', color='#4e79a7')
    ax.bar(q, profit, bottom=sales, label='利润额', color='#f28e2b')

    for i, (s, p) in enumerate(zip(sales, profit)):
        ax.text(i, s + p, f'{s + p:.0f}', ha='center', va='bottom', fontsize=9)

    ax.legend()
    ax.set_title('层叠柱形图')
    save(fig, name, out)


def draw06(df, name, out):
    regions = df.iloc[:, 1].astype(str).tolist()
    y22 = num(df.iloc[:, 3])
    y21 = num(df.iloc[:, 5])

    fig, ax = plt.subplots(figsize=(8, 4))
    y = np.arange(len(regions))
    ax.barh(y, [-v for v in y22], color='#4e79a7', label='2022年销量')
    ax.barh(y, y21, color='#f28e2b', label='2021年销量')
    ax.axvline(0, color='gray', lw=1)

    for i, v in enumerate(y22):
        ax.text(-v, i, str(v), ha='right', va='center', fontsize=9)
    for i, v in enumerate(y21):
        ax.text(v, i, str(v), ha='left', va='center', fontsize=9)

    ax.set_yticks(y)
    ax.set_yticklabels(regions)
    ax.legend()
    ax.set_title('蝴蝶图')
    save(fig, name, out)


def draw07(df, name, out):
    regions = df.iloc[:, 1].astype(str).tolist()
    y22 = num(df.iloc[:, 2])
    y21 = num(df.iloc[:, 3])

    fig, ax = plt.subplots(figsize=(8, 4))
    y = np.arange(len(regions))
    ax.barh(y, [-v for v in y22], color='#4e79a7', label='2022年')
    ax.barh(y, y21, color='#f28e2b', label='2021年')
    ax.axvline(0, color='gray', lw=1)

    for i, v in enumerate(y22):
        ax.text(-v, i, f'{v:.0%}', ha='right', va='center', fontsize=9)
    for i, v in enumerate(y21):
        ax.text(v, i, f'{v:.0%}', ha='left', va='center', fontsize=9)

    ax.set_yticks(y)
    ax.set_yticklabels(regions)
    ax.legend()
    ax.set_title('蝴蝶图（REPT）')
    save(fig, name, out)


def draw08(df, name, out):
    regions = df.iloc[:, 1].astype(str).tolist()
    sales = num(df.iloc[:, 2])
    yoy = num(df.iloc[:, 5])

    fig, ax = plt.subplots(figsize=(9, 4))
    bars = ax.bar(regions, sales, color='#4e79a7')

    for b, v, r in zip(bars, sales, yoy):
        ax.text(b.get_x() + b.get_width() / 2, v,
                f'{v:.0f}\n{r:.1%}', ha='center', va='bottom', fontsize=9)

    ax.set_title('数值百分比')
    save(fig, name, out)


def draw09(df, name, out):
    goods = df.iloc[:, 1].astype(str).tolist()
    y21 = num(df.iloc[:, 2])
    y22 = num(df.iloc[:, 3])

    x = np.arange(len(goods))
    w = 0.35

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(x - w / 2, y21, w, label='2021销量', color='#4e79a7')
    ax.bar(x + w / 2, y22, w, label='2022销量', color='#f28e2b')

    for i, (a, b) in enumerate(zip(y21, y22)):
        ax.text(i - w / 2, a, str(a), ha='center', va='bottom', fontsize=9)
        ax.text(i + w / 2, b, str(b), ha='center', va='bottom', fontsize=9)

    ax.set_xticks(x)
    ax.set_xticklabels(goods)
    ax.legend()
    ax.set_title('对比柱形图')
    save(fig, name, out)


def draw10(df, name, out):
    tasks = df.iloc[:, 1].astype(str).tolist()
    starts = pd.to_datetime(df.iloc[:, 2], errors='coerce')
    days = num(df.iloc[:, 3])
    progress = num(df.iloc[:, 4])

    fig, ax = plt.subplots(figsize=(10, 5))
    y = np.arange(len(tasks))

    for i, (s, d, p) in enumerate(zip(starts, days, progress)):
        if pd.isna(s):
            continue
        ax.barh(i, d, left=s, color=plt.cm.RdYlGn(p), height=0.5)
        ax.text(s, i, f'{p:.0%}', va='center', ha='right', fontsize=9)

    ax.set_yticks(y)
    ax.set_yticklabels(tasks)
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
    ax.set_title('甘特图')
    save(fig, name, out)


def draw11(df, name, out):
    months = df.iloc[:, 2].astype(str).tolist()
    sales = num(df.iloc[:, 3])

    fig, ax = plt.subplots(figsize=(9, 4))
    x = np.arange(len(months))
    ax.plot(x, sales, marker='o', color='#4e79a7', linewidth=2)
    ax.set_xticks(x)
    ax.set_xticklabels(months, rotation=45)
    ax.set_title('平滑折线图')
    save(fig, name, out)


def draw12(df, name, out):
    months = df.iloc[:, 1].astype(str).tolist()
    rates = num(df.iloc[:, 2])

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(months, rates, marker='D', color='#f28e2b', linewidth=2, markersize=8)

    for i, v in enumerate(rates):
        ax.text(i, v, f'{v:.1%}', ha='center', va='bottom', fontsize=9)

    ax.set_title('菱形走势图')
    save(fig, name, out)


def draw13(df, name, out):
    months = df.iloc[:, 1].astype(str).tolist()
    y21 = num(df.iloc[:, 2])
    y22 = num(df.iloc[:, 3])

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(months, y21, marker='o', label='2021年')
    ax.plot(months, y22, marker='s', label='2022年')
    ax.legend()
    ax.set_title('对比折线图')
    save(fig, name, out)


def draw14(df, name, out):
    vals = pd.to_numeric(df.iloc[:, 1], errors='coerce').dropna()
    val = float(vals.iloc[0]) if len(vals) else 0.85

    fig, ax = plt.subplots(figsize=(5, 5))
    ax.pie([val, 1 - val],
           colors=['#4e79a7', '#e0e0e0'],
           startangle=90,
           counterclock=False,
           wedgeprops=dict(width=0.3))
    ax.text(0, 0, f'{val:.0%}', ha='center', va='center', fontsize=20)
    ax.set_title('单值圆环图')
    save(fig, name, out)


def draw15(df, name, out):
    vals = pd.to_numeric(df.iloc[:, 1], errors='coerce').dropna()
    val = float(vals.iloc[0]) if len(vals) else 0.65

    fig, ax = plt.subplots(figsize=(5, 5))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')

    circle = Circle((0.5, 0.5), 0.4, facecolor='none', edgecolor='#4e79a7', lw=3)
    ax.add_patch(circle)

    rect = Rectangle((0.1, 0.1), 0.8, 0.8 * val,
                     facecolor='#4e79a7', alpha=0.6)
    ax.add_patch(rect)
    ax.text(0.5, 0.5, f'{val:.0%}', ha='center', va='center', fontsize=18)
    ax.set_title('水球图')
    save(fig, name, out)


# -----------------------------
# 后15个图 (16-30)
# -----------------------------
def draw16(df, name, out):
    vals = pd.to_numeric(df.iloc[:, 1], errors='coerce').dropna()
    val = float(vals.iloc[0]) if len(vals) else 0.65

    fig, ax = plt.subplots(figsize=(5, 5))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')

    circle = Circle((0.5, 0.5), 0.4, facecolor='none', edgecolor='#4e79a7', lw=3)
    ax.add_patch(circle)

    water_level = 0.1 + 0.8 * val
    x = np.linspace(0.1, 0.9, 200)
    y = water_level + 0.03 * np.sin(10 * x)
    ax.fill_between(x, 0.1, y, color='#4e79a7', alpha=0.6)

    ax.text(0.5, 0.5, f'{val:.0%}', ha='center', va='center', fontsize=18)
    ax.set_title('波浪水球图')
    save(fig, name, out)


def draw17(df, name, out):
    labels = df.iloc[:, 1].astype(str).tolist()
    vals = num(df.iloc[:, 2])

    fig, ax = plt.subplots(figsize=(5, 5))
    ax.pie(vals,
           labels=labels,
           autopct='%1.1f%%',
           startangle=90,
           counterclock=False,
           wedgeprops=dict(width=0.4, edgecolor='w'))
    ax.set_title('玉玦图')
    save(fig, name, out)


def draw18(df, name, out):
    depts = df.iloc[:, 1].astype(str).tolist()
    nums = num(df.iloc[:, 2])

    fig, ax = plt.subplots(figsize=(8, 4))
    y = np.arange(len(depts))
    ax.barh(y, nums, color='#4e79a7', height=0.5)

    for i, v in enumerate(nums):
        ax.text(v, i, str(v), va='center', ha='left', fontsize=9)

    ax.set_yticks(y)
    ax.set_yticklabels(depts)
    ax.set_title('跑道图')
    save(fig, name, out)


def draw19(df, name, out):
    labels = df.iloc[:, 1].astype(str).tolist()
    vals = num(df.iloc[:, 2])

    fig = plt.figure(figsize=(6, 6))
    ax = fig.add_subplot(111, projection='polar')

    theta = np.linspace(0, 2 * np.pi, len(vals), endpoint=False)
    width = 2 * np.pi / len(vals) * 0.9
    ax.bar(theta, vals, width=width,
           color=plt.cm.Set3(np.linspace(0, 1, len(vals))),
           alpha=0.8)

    ax.set_xticks(theta)
    ax.set_xticklabels(labels)
    ax.set_title('南丁格尔圆饼图', pad=20)
    save(fig, name, out)


def draw20_ring(df, name, out):
    labels = df.iloc[:, 1].astype(str).tolist()
    vals = num(df.iloc[:, 2])

    fig = plt.figure(figsize=(6, 6))
    ax = fig.add_subplot(111, projection='polar')

    theta = np.linspace(0, 2 * np.pi, len(vals), endpoint=False)
    width = 2 * np.pi / len(vals) * 0.9
    ax.bar(theta, vals, width=width, bottom=0.2,
           color=plt.cm.Set3(np.linspace(0, 1, len(vals))),
           alpha=0.8)

    ax.set_xticks(theta)
    ax.set_xticklabels(labels)
    ax.set_title('南丁格尔圆环图', pad=20)
    save(fig, name, out)


def draw20_ppt(df, name, out):
    labels = df.iloc[:, 1].astype(str).tolist()
    vals = num(df.iloc[:, 2])

    fig = plt.figure(figsize=(6, 6))
    ax = fig.add_subplot(111, projection='polar')

    theta = np.linspace(0, 2 * np.pi, len(vals), endpoint=False)
    width = 2 * np.pi / len(vals) * 0.9
    ax.bar(theta, vals, width=width,
           color=plt.cm.Set3(np.linspace(0, 1, len(vals))),
           alpha=0.8)

    ax.set_xticks(theta)
    ax.set_xticklabels(labels)
    ax.set_title('南丁格尔（PPT）', pad=20)
    save(fig, name, out)


def draw22(df, name, out):
    value = 76

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.set_xlim(-1.2, 1.2)
    ax.set_ylim(-0.2, 1.2)
    ax.axis('off')

    theta = np.linspace(np.radians(225), np.radians(-45), 100)
    x = np.cos(theta)
    y = np.sin(theta)
    ax.plot(x, y, color='#4e79a7', lw=8)

    ang = np.radians(225 - (value - 50) / 100 * 270)
    ax.plot([0, 0.8 * np.cos(ang)], [0, 0.8 * np.sin(ang)],
            color='red', lw=3)
    ax.add_patch(Circle((0, 0), 0.05, color='red'))
    ax.text(0, 0.9, f'{value}', ha='center', fontsize=16)
    ax.set_title('仪表盘图')
    save(fig, name, out)


def draw23(df, name, out):
    years = df.iloc[:, 1].astype(str).tolist()
    sales = num(df.iloc[:, 2])

    yoy = [np.nan] + [
        sales[i] / sales[i - 1] - 1 if sales[i - 1] != 0 else np.nan
        for i in range(1, len(sales))
    ]

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(years, sales, color='#4e79a7', label='销售量')

    ax2 = ax.twinx()
    ax2.plot(years, yoy, color='#f28e2b', marker='o', label='同比')
    ax2.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, pos: f'{x:.0%}'))

    ax.set_title('柱形折线图')
    save(fig, name, out)


def draw24(df, name, out):
    goods = df.iloc[:, 1].astype(str).tolist()
    actual = num(df.iloc[:, 2])
    target = num(df.iloc[:, 3])

    x = np.arange(len(goods))

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(x, actual, color='#4e79a7', label='实际销量')
    ax.scatter(x, target, color='red', marker='_', s=500, label='目标销量')

    ax.set_xticks(x)
    ax.set_xticklabels(goods)
    ax.legend()
    ax.set_title('目标柱形图')
    save(fig, name, out)


def draw25(df, name, out):
    goods = df.iloc[:, 1].astype(str).tolist()
    actual = num(df.iloc[:, 2])
    target = num(df.iloc[:, 3])
    pass_ = num(df.iloc[:, 4])
    good = num(df.iloc[:, 5])
    exc = num(df.iloc[:, 6])

    fig, ax = plt.subplots(figsize=(9, 4))
    y = np.arange(len(goods))

    for i in range(len(goods)):
        ax.barh(i, pass_[i], color='#d9d9d9', height=0.6)
        ax.barh(i, good[i], left=pass_[i], color='#bfbfbf', height=0.6)
        ax.barh(i, exc[i], left=pass_[i] + good[i], color='#a6a6a6', height=0.6)
        ax.barh(i, actual[i], color='#4e79a7', height=0.2)
        ax.plot([target[i], target[i]], [i - 0.3, i + 0.3], color='red', lw=2)

    ax.set_yticks(y)
    ax.set_yticklabels(goods)
    ax.set_title('子弹图')
    save(fig, name, out)


def draw26(df, name, out):
    regions = df.iloc[:, 1].astype(str).tolist()
    sales = num(df.iloc[:, 2])
    placeholder = num(df.iloc[:, 3])
    yoy = num(df.iloc[:, 4])

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(regions, sales, color='#4e79a7')
    ax.scatter(regions, placeholder, color='#f28e2b', s=80, label='占位')

    for i, (v, r) in enumerate(zip(sales, yoy)):
        ax.text(i, v, f'{v}\n{r:.0%}', ha='center', va='bottom', fontsize=9)

    ax.legend()
    ax.set_title('柱形圆')
    save(fig, name, out)


def draw27(df, name, out):
    regions = df.iloc[:, 1].astype(str).tolist()
    y22 = num(df.iloc[:, 2])
    y21 = num(df.iloc[:, 3])
    yoy = num(df.iloc[:, 4])

    x = np.arange(len(regions))
    w = 0.35

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(x - w / 2, y22, w, label='2022销量', color='#4e79a7')
    ax.bar(x + w / 2, y21, w, label='2021销量', color='#f28e2b')

    ax2 = ax.twinx()
    ax2.plot(x, yoy, color='red', marker='o', label='同比')
    ax2.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, p: f'{v:.0%}'))

    ax.set_xticks(x)
    ax.set_xticklabels(regions)
    ax.legend(loc='upper left')
    ax2.legend(loc='upper right')
    ax.set_title('簇状柱形折线图')
    save(fig, name, out)


def draw28(df, name, out):
    months = df.iloc[:, 1].astype(str).tolist()
    monthly = num(df.iloc[:, 2])

    quarterly = []
    for i in range(0, len(monthly), 3):
        q = sum(monthly[i:i + 3])
        quarterly.extend([q] * min(3, len(monthly) - i))

    fig, ax = plt.subplots(figsize=(10, 4))
    x = np.arange(len(months))
    ax.bar(x, monthly, color='#4e79a7', label='月度销量', width=0.6)
    ax.bar(x, quarterly, color='#f28e2b', alpha=0.3, label='季度销量', width=1.0)

    ax.set_xticks(x)
    ax.set_xticklabels(months, rotation=45)
    ax.legend()
    ax.set_title('复合柱形图')
    save(fig, name, out)


def draw29(df, name, out):
    regions = df.iloc[:, 1].astype(str).tolist()
    rates = num(df.iloc[:, 2])

    fig, ax = plt.subplots(figsize=(8, 4))
    y = np.arange(len(regions))

    for i, r in enumerate(rates):
        ax.plot([0, 1], [i, i], color='#d9d9d9', lw=8, solid_capstyle='round')
        ax.plot([0, r], [i, i], color='#4e79a7', lw=8, solid_capstyle='round')
        ax.scatter(r, i, color='#f28e2b', s=120, zorder=3)
        ax.text(r, i, f'{r:.0%}', ha='center', va='bottom', fontsize=9)

    ax.set_yticks(y)
    ax.set_yticklabels(regions)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, p: f'{v:.0%}'))
    ax.set_title('滑珠图')
    save(fig, name, out)


def draw30(df, name, out):
    regions = df.iloc[:, 1].astype(str).tolist()
    r22 = num(df.iloc[:, 2])
    r21 = num(df.iloc[:, 3])

    fig, ax = plt.subplots(figsize=(8, 4))
    y = np.arange(len(regions))

    for i, (a, b) in enumerate(zip(r22, r21)):
        ax.plot([0, 1], [i, i], color='#d9d9d9', lw=6, solid_capstyle='round')
        ax.scatter(a, i, color='#4e79a7', s=100,
                   label='2022' if i == 0 else '')
        ax.scatter(b, i, color='#f28e2b', s=100,
                   label='2021' if i == 0 else '')
        ax.text(a, i, f'{a:.0%}', ha='center', va='bottom', color='#4e79a7', fontsize=9)
        ax.text(b, i, f'{b:.0%}', ha='center', va='top', color='#f28e2b', fontsize=9)

    ax.set_yticks(y)
    ax.set_yticklabels(regions)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, p: f'{v:.0%}'))
    ax.legend()
    ax.set_title('对比滑珠图')
    save(fig, name, out)


# -----------------------------
# 分发表
# -----------------------------
funcs_1 = [
    draw01, draw02, draw03, draw04, draw05,
    draw06, draw07, draw08, draw09, draw10,
    draw11, draw12, draw13, draw14, draw15
]

funcs_2 = [
    draw16, draw17, draw18, draw19, draw20_ring,
    draw20_ppt, draw22, draw23, draw24, draw25,
    draw26, draw27, draw28, draw29, draw30
]


def process_file(path, funcs):
    xls = pd.ExcelFile(path)
    for i, sheet in enumerate(xls.sheet_names):
        if i >= len(funcs):
            break
        try:
            df = read_sheet(path, sheet)
            if df.empty or len(df.columns) < 2:
                print(f'跳过 {sheet}：数据为空或列数不足')
                continue
            funcs[i](df, sheet, OUT_DIR)
            print(f'已生成：{sheet}')
        except Exception as e:
            print(f'处理 {sheet} 失败：{e}')


# -----------------------------
# 主入口
# -----------------------------
if __name__ == '__main__':
    for f in (FILE_1, FILE_2):
        if not os.path.exists(f):
            raise FileNotFoundError(f"找不到文件：{f}")

    print("开始处理：第二章 图表(前15).xlsx")
    process_file(FILE_1, funcs_1)

    print("\n开始处理：第二章 图表(后15).xlsx")
    process_file(FILE_2, funcs_2)

    print(f"\n全部完成，图片已保存到：{os.path.abspath(OUT_DIR)}")