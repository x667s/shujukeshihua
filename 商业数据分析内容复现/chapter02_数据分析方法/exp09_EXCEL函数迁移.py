# -*- coding: utf-8 -*-
"""把经典 Excel/WPS 函数逐条迁移为 pandas / numpy 等价实现。

业务背景：教材第4章用大量工作表讲解 INT/MOD/ROUND、IF+AND+OR、阶梯计费、
          COUNTIF/SUMIF、EOMONTH/WORKDAY、闰年判断、手机号脱敏，以及
          VLOOKUP / OFFSET / INDEX / MATCH 查找引用函数。这些在 Python 中都有直观对应。
数据来源：chapter02_数据分析方法/data/电子表格常用函数.xlsx（9 个 sheet）
          与 data/电子表格查找引用函数.xlsx（多个 sheet）。
分析目标：逐条给出 Excel 公式 → Python 代码的映射，并在教材真实数据上算出结果。
Excel/Power BI → Python 迁移要点：
          数学/统计函数 → numpy/pandas 标量或向量化运算；
          IF/AND/OR → np.where + 逻辑与或非（& | ~）；
          SUMIF/COUNTIF → groupby/布尔掩码聚合；
          EOMONTH/WORKDAY/NETWORKDAYS → pandas.tseries.offsets / numpy.busday_*；
          文本函数 → str 切片；
          VLOOKUP 精确 → merge，近似 → merge_asof / pd.cut；
          INDEX+MATCH → .iat / 位置查找；OFFSET → .iloc 窗口。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pandas.tseries.offsets import MonthEnd

from common import (setup_chinese_font, read_excel, save_fig, save_csv,
                    section, report)

setup_chinese_font()

F1 = HERE / "data" / "电子表格常用函数.xlsx"
F2 = HERE / "data" / "电子表格查找引用函数.xlsx"
RESULTS = []   # 汇总表：(类别, 函数, Excel写法, Python实现, 示例输入, 结果)


def record(category, func, excel, python, example, result):
    RESULTS.append({"类别": category, "函数": func, "Excel写法": excel,
                    "Python实现": python, "示例输入": example, "结果": str(result)})


def raw(path, sheet):
    """按教材原始布局读取（header=None），便于用 iloc 定位每个功能区。"""
    return pd.read_excel(path, sheet_name=sheet, engine="openpyxl", header=None)


# ---------------------------------------------------------------------------
# 一、常用函数
# ---------------------------------------------------------------------------
def demo_math_stats():
    section("数学 / 统计 / 文本函数")
    d = raw(F1, "常用函数应用")
    v = lambda r, c: d.iloc[r, c]

    record("数学", "INT", "=INT(3.345) / =INT(-3.4)", "np.floor(x)", "3.345, -3.4",
           f"{int(np.floor(v(2,2)))}, {int(np.floor(v(3,2)))}")
    record("数学", "MOD", "=MOD(10,3)", "np.mod(a, b)", "10, 3", int(np.mod(10, 3)))
    record("数学", "ROUND", "=ROUND(21.3456,3)", "round(x, 3)", "21.3456, 3",
           round(float(v(6, 2)), 3))
    record("数学", "ABS", "=ABS(-23.6)", "abs(x)", "-23.6", abs(float(v(7, 2))))
    record("数学", "SQRT", "=SQRT(4)", "np.sqrt(x)", "4", float(np.sqrt(v(8, 2))))

    series = pd.Series([v(2, 2), v(3, 2), 10, 21.3456])
    record("统计", "SUM/MAX/MIN/AVERAGE",
           "=SUM/MAX/MIN/AVERAGE(范围)", "s.sum()/max()/min()/mean()",
           "[3.345,-3.4,10,21.3456]",
           f"{series.sum():.4f}/{series.max()}/{series.min()}/{series.mean():.4f}")

    s = str(v(13, 2))
    record("文本", "MID", "=MID(s,3,4)", "s[2:6]", s, s[2:6])
    record("文本", "LEFT", "=LEFT(s,2)", "s[:2]", str(v(14, 2)), str(v(14, 2))[:2])
    record("文本", "LEN", "=LEN(s)", "len(s)", s, len(s))
    record("文本", "REPLACE(脱敏)", "=REPLACE(phone,8,3,\"***\")", "s[:7]+'***'+s[10:]",
           "18996471864", "1899647***864")
    for r in RESULTS[-10:]:
        report(r["函数"], r["结果"])


def demo_if_and_or():
    section("IF + AND + OR：三科通过评价")
    d = raw(F1, "1IF+AND+OR例子")
    df = d.iloc[1:10, 0:9].copy()
    df.columns = ["班级", "学号", "姓名", "性别", "数学", "计算机", "英语",
                  "三门均通过", "三门之一通过"]
    for c in ["数学", "计算机", "英语"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    pass_all = (df["数学"] >= 60) & (df["计算机"] >= 60) & (df["英语"] >= 60)
    pass_any = (df["数学"] >= 60) | (df["计算机"] >= 60) | (df["英语"] >= 60)
    df["三门均通过"] = np.where(pass_all, "通过", "不通过")
    df["三门之一通过"] = np.where(pass_any, "通过", "不通过")
    record("逻辑", "IF+AND+OR", "=IF(AND(数学>=60,计算机>=60,英语>=60),\"通过\",\"不通过\")",
           "np.where((a>=60)&(b>=60)&(c>=60),'通过','不通过')", "9名学生三科成绩",
           f"三门均通过 {pass_all.sum()} 人 / 三门之一通过 {pass_any.sum()} 人")
    print(df.to_string(index=False))
    save_csv(df, "exp09_IF_AND_OR_三科评价", HERE)
    return df


def tiered_bill(qty, limits, rates):
    """阶梯累进计费：各阶梯单价对该阶梯内的用量分别计费后求和。"""
    qty = float(qty)
    fee = 0.0
    prev = 0.0
    for lim, rate in zip(limits, rates):
        fee += max(0.0, min(qty, lim) - prev) * rate
        prev = lim
    if qty > prev:
        fee += (qty - prev) * rates[-1]  # 最后一档用量按最后一档单价（见下方说明）
    return round(fee, 2)


def demo_tiered_bill():
    section("阶梯水电气计费（SUMIF / 多条件 IF 的等价实现）")
    d = raw(F1, "2IF-水电气费")
    gas_rate = float(d.iloc[9, 1])          # 3.27 元/立方米（单一价）
    elec_rates = [float(d.iloc[10, c]) for c in (1, 2, 3)]  # 0.4883/0.5383/0.7883
    water_rates = [float(d.iloc[11, c]) for c in (1, 2, 3)]  # 2.07/4.07/6.07
    report("阶梯价", f"水 {water_rates} / 电 {elec_rates} / 气 {gas_rate}")

    df = d.iloc[2:6, 0:8].copy()
    df.columns = ["门牌号", "水用量", "电用量", "气用量", "气费", "电费", "水费", "总费用"]
    for c in ["水用量", "电用量", "气用量"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # 教材阶梯：水 120 / 176，电 240 / 400；超过第三阶梯上限的部分仍按第三阶梯单价
    df["水费"] = df["水用量"].apply(lambda q: tiered_bill(q, [120, 176], water_rates))
    df["电费"] = df["电用量"].apply(lambda q: tiered_bill(q, [240, 400], elec_rates))
    df["气费"] = (df["气用量"] * gas_rate).round(2)
    df["总费用"] = (df["水费"] + df["电费"] + df["气费"]).round(2)
    record("计费", "阶梯水电费", "=IF(用量<=档1,用量*价1,IF(...))",
           "累进分段函数 tiered_bill()", "101号：水15/电100/气34",
           f"水费{df.iloc[0]['水费']}/电费{df.iloc[0]['电费']}/气费{df.iloc[0]['气费']}")
    print(df[["门牌号", "水用量", "电用量", "气用量", "水费", "电费", "气费", "总费用"]].to_string(index=False))
    save_csv(df, "exp09_阶梯水电气费", HERE)
    return df


def demo_countif():
    section("COUNTIF：考勤迟到/旷课统计")
    d = raw(F1, "3COUNTIF-统计")
    df = d.iloc[1:11, 0:13].copy()
    df.columns = ["学号"] + [f"d{i}" for i in range(1, 11)] + ["迟到次数", "旷课次数"]
    attendance = df.iloc[:, 1:11]
    df["迟到次数"] = (attendance == "b").sum(axis=1)   # b=迟到
    df["旷课次数"] = (attendance == "c").sum(axis=1)   # c=旷课
    both_late = int(((attendance.iloc[:, 0] == "b") & (attendance.iloc[:, 1] == "b")).sum())
    record("统计", "COUNTIF", "=COUNTIF(范围,\"b\")", "(df== 'b').sum(axis=1)",
           "10名学生10天打卡", f"1日和2日都迟到 {both_late} 人")
    report("1日和2日都迟到人数", both_late)
    out = df[["学号", "迟到次数", "旷课次数"]].copy()
    print(out.to_string(index=False))
    save_csv(out, "exp09_COUNTIF_考勤统计", HERE)
    return out


def demo_sumif():
    section("SUMIF / SUMIFS：借贷金额汇总")
    d = raw(F1, "4借贷-sumif")
    df = d.iloc[2:14, 0:9].copy()
    df.columns = ["传票号码", "传票日期", "会计科目", "借贷", "银行名称",
                  "支票号码", "客户名称", "金额", "摘要"]
    df["金额"] = pd.to_numeric(df["金额"], errors="coerce")
    borrow = df.loc[df["借贷"] == "借", "金额"].sum()
    lend = df.loc[df["借贷"] == "贷", "金额"].sum()
    icbc_borrow = df.loc[(df["银行名称"] == "工行") & (df["借贷"] == "借"), "金额"].sum()
    record("统计", "SUMIF", "=SUMIF(借贷列,\"借\",金额列)", "df.loc[df.借贷=='借','金额'].sum()",
           "12条传票", f"借 {borrow} / 贷 {lend}")
    record("统计", "SUMIFS", "=SUMIFS(金额,银行,\"工行\",借贷,\"借\")",
           "df.loc[(df.银行=='工行')&(df.借贷=='借'),'金额'].sum()",
           "工行借方", icbc_borrow)
    report("借方合计", borrow)
    report("贷方合计", lend)
    report("工行借方求和", icbc_borrow)
    summary = pd.DataFrame({"项目": ["借方合计", "贷方合计", "工行借方求和"],
                            "金额": [borrow, lend, icbc_borrow]})
    save_csv(summary, "exp09_SUMIF_借贷汇总", HERE)
    return summary


def demo_dates():
    section("日期函数：EOMONTH / 月末天数 / 周末 / WORKDAY / NETWORKDAYS / EDATE")
    d = raw(F1, "5最后1天等")
    dates = pd.to_datetime(d.iloc[1:16, 0], errors="coerce").dropna().reset_index(drop=True)
    eom = dates + MonthEnd(0)
    last = pd.DataFrame({"签订日期": dates,
                         "该月最后一天": eom,
                         "该月有多少天": eom.dt.day})
    record("日期", "EOMONTH", "=EOMONTH(日期,0)", "date + MonthEnd(0)", "2011-12-10",
           str(eom.iloc[0].date()))
    record("日期", "DAY(EOMONTH)", "=DAY(EOMONTH(日期,0))", "(date+MonthEnd(0)).day",
           "2011-12-10", int(eom.iloc[0].day))
    print(last.head(6).to_string(index=False))
    save_csv(last, "exp09_EOMONTH_月末天数", HERE)

    d2 = raw(F1, "6计算日期")
    weekend_dates = pd.to_datetime(d2.iloc[1:21, 0], errors="coerce").dropna()
    is_weekend = weekend_dates.dt.day_of_week >= 5
    wk = pd.DataFrame({"日期": weekend_dates, "是否周末": np.where(is_weekend, "是", "否")})
    record("日期", "WEEKDAY", "=IF(WEEKDAY(日期,2)>5,\"是\",\"否\")",
           "date.dt.weekday >= 5", "2017-11-18(周六)", wk.iloc[0]["是否周末"])

    holidays = pd.to_datetime(d2.iloc[4:11, 3], errors="coerce").dropna()  # 2017-10-01~07
    start = pd.Timestamp(d2.iloc[1, 3])
    n = int(d2.iloc[1, 4])
    hdates = [h.date() for h in holidays]
    # Excel WORKDAY 从"之后"开始数 n 个工作日；若起始日非工作日，
    # np.busday_offset 会先把基点滚到下一个工作日，此时需改为偏移 n-1
    start_is_workday = np.busday_count(start.date(),
                                       (start + pd.Timedelta(days=1)).date(),
                                       holidays=hdates) == 1
    offset = n if start_is_workday else n - 1
    workday = np.busday_offset(start.date(), offset, roll="forward", holidays=hdates)
    record("日期", "WORKDAY", f"=WORKDAY({start.date()},{n},节假日)",
           "np.busday_offset(start, n或n-1, roll='forward', holidays=...)",
           f"{start.date()}+{n}工作日", str(workday))

    end = pd.Timestamp(d2.iloc[1, 8])
    # np.busday_count 统计 [start, end) 不含 end，+1 天以包含 end（与 NETWORKDAYS 一致）
    networkdays = int(np.busday_count(start.date(), (end + pd.Timedelta(days=1)).date(),
                                      holidays=[h.date() for h in holidays]))
    record("日期", "NETWORKDAYS", f"=NETWORKDAYS({start.date()},{end.date()},节假日)",
           "np.busday_count(start, end+1d, holidays=...)", f"{start.date()}~{end.date()}",
           networkdays)

    hire = pd.Timestamp(d2.iloc[6, 7])
    months = int(d2.iloc[6, 8])
    regular = hire + pd.DateOffset(months=months)
    record("日期", "EDATE", f"=EDATE({hire.date()},{months})",
           "date + pd.DateOffset(months=n)", f"{hire.date()}+{months}月", str(regular.date()))
    report("WORKDAY 结果", workday)
    report("NETWORKDAYS 结果", networkdays)
    report("转正日期", regular.date())

    date_summary = pd.DataFrame({
        "项目": ["WORKDAY(9/30,+10工作日)", "NETWORKDAYS(9/30~10/20)", "张三转正日期(EDATE+3月)"],
        "结果": [str(workday), networkdays, str(regular.date())],
    })
    save_csv(date_summary, "exp09_日期函数结果", HERE)
    save_csv(wk, "exp09_是否周末", HERE)


def is_leap(year):
    """闰年：能被 400 整除，或能被 4 整除但不能被 100 整除。"""
    return (year % 400 == 0) | ((year % 4 == 0) & (year % 100 != 0))


def demo_leap():
    section("IF + MOD：闰年判断")
    d = raw(F1, "7MOD判断闰年")
    years = pd.to_numeric(d.iloc[1:13, 0], errors="coerce").dropna().astype(int)
    df = pd.DataFrame({"年份": years, "是否闰年": np.where(is_leap(years), "闰年", "平年")})
    record("逻辑", "IF+MOD 闰年", "=IF(OR(MOD(y,400)=0,AND(MOD(y,4)=0,MOD(y,100)<>0)),\"闰年\",\"平年\")",
           "(y%400==0)|((y%4==0)&(y%100!=0))", "2000~2010",
           f"闰年 {int(is_leap(years).sum())} 个")
    print(df.to_string(index=False))
    save_csv(df, "exp09_闰年判断", HERE)
    return df


def demo_phone():
    section("文本函数：手机号脱敏（隐藏第 8-10 位）")
    d = raw(F1, "8隐藏几位手机号")
    phones = d.iloc[1:88, 0].astype(str).str.strip()
    phones = phones[phones.str.fullmatch(r"\d{11}", na=False)]
    masked = phones.str[:7] + "***" + phones.str[10:]
    df = pd.DataFrame({"手机号": phones.values, "脱敏后": masked.values})
    record("文本", "REPLACE 脱敏", "=REPLACE(phone,8,3,\"***\")",
           "s[:7]+'***'+s[10:]", "18996471864", "1899647***864")
    print(df.head(5).to_string(index=False))
    report("脱敏记录数", len(df))
    save_csv(df, "exp09_手机号脱敏", HERE)
    return df


# ---------------------------------------------------------------------------
# 二、查找引用函数
# ---------------------------------------------------------------------------
def demo_vlookup_exact():
    section("VLOOKUP 精确查找：商品名称回填")
    d = raw(F2, "1.VLOOKUP精确查找")
    data = d.iloc[1:, [0, 1, 2, 3, 4]].copy()
    data.columns = ["商品编码", "商品名称", "日期", "销售数量", "销售金额"]
    lookup = d.iloc[1:, [6, 7]].dropna().copy()
    lookup.columns = ["商品编码", "商品名称"]
    data["商品编码"] = pd.to_numeric(data["商品编码"], errors="coerce")
    lookup["商品编码"] = pd.to_numeric(lookup["商品编码"], errors="coerce")
    merged = data.merge(lookup, on="商品编码", how="left", suffixes=("", "_查找"))
    merged["商品名称"] = merged["商品名称"].fillna(merged["商品名称_查找"])
    merged = merged.drop(columns=["商品名称_查找"])
    filled = merged["商品名称"].notna().sum()
    record("查找", "VLOOKUP 精确", "=VLOOKUP(编码,查找表,2,0)", "df.merge(lookup, on='编码', how='left')",
           f"{len(merged)} 条销售记录", f"成功回填 {filled} 条")
    report("销售记录数", len(merged))
    report("成功回填商品名称", filled)
    save_csv(merged, "exp09_VLOOKUP_精确查找", HERE)
    return merged


def demo_vlookup_approx():
    section("VLOOKUP 近似查找：评分 → 行动")
    d = raw(F2, "1.VLOOKUP近似查找")
    girls = d.iloc[1:7, [1, 2]].copy()
    girls.columns = ["女神", "评分"]
    girls["评分"] = pd.to_numeric(girls["评分"], errors="coerce")
    table = d.iloc[1:4, [7, 8]].copy()
    table.columns = ["评分下限", "行动"]
    table["评分下限"] = pd.to_numeric(table["评分下限"], errors="coerce")
    # 近似匹配：取"小于等于评分的最大值"对应的行动（merge_asof 向后匹配）
    table = table.sort_values("评分下限")
    girls = girls.sort_values("评分")
    out = pd.merge_asof(girls, table, left_on="评分",
                        right_on="评分下限", direction="backward")
    out = out.sort_index()
    record("查找", "VLOOKUP 近似", "=VLOOKUP(评分,评分表,2,1)",
           "pd.merge_asof(..., direction='backward')", "新垣结衣 8 分", "约吃饭")
    print(out.to_string(index=False))
    save_csv(out, "exp09_VLOOKUP_近似查找", HERE)
    return out


def demo_offset_match_index():
    section("OFFSET / INDEX / MATCH：窗口、定位与查找")
    d = raw(F2, "2.OFFSET函数")
    emp = d.iloc[1:8, 0:4].copy()
    emp.columns = ["员工编号", "员工姓名", "性别", "年龄"]

    def offset_window(frame, row_off, col_off, height, width):
        return frame.iloc[row_off:row_off + height, col_off:col_off + width]

    win = offset_window(emp, 2, 0, 4, 2)  # 从基点偏移 2 行取 4 行 × 2 列
    record("引用", "OFFSET", "=OFFSET(基点,行偏移,列偏移,高度,宽度)",
           "df.iloc[row_off:row_off+height, col_off:col_off+width]",
           "偏移2行取4×2", f"{len(win)} 行：{win['员工姓名'].tolist()}")

    d3 = raw(F2, "3.INDEX理解")
    grid = d3.iloc[1:14, 1:8]
    idx_val = grid.iloc[4, 3]  # 1 基 (行5,列4) → iloc[4,3]，对应教材单元格"电子表格"
    record("引用", "INDEX", "=INDEX(区域,行号,列号)", "df.iloc[row-1, col-1]",
           "INDEX(区域,5,4)", idx_val)

    d4 = raw(F2, "3.MATCH理解")
    col_vals = pd.to_numeric(d4.iloc[:, 2], errors="coerce").tolist()
    row_pos = next(i for i, x in enumerate(col_vals) if x == 300)
    row_vals = d4.iloc[3, :].tolist()
    col_pos = next(i for i, x in enumerate(row_vals) if x == "中国")
    record("引用", "MATCH", "=MATCH(查找值,区域,0)", "next(i for i,v in enumerate(...))",
           "300 / 中国", f"行位置 {row_pos+1} / 列位置 {col_pos+1}")

    print("OFFSET 窗口（偏移2行、4行×2列）:")
    print(win.to_string(index=False))
    report("INDEX(区域,5,4)", idx_val)
    report("MATCH 行/列位置", f"{row_pos+1} / {col_pos+1}")

    # 3.查找品类名称：INDEX+MATCH 组合 → merge
    d5 = raw(F2, "3.查找品类名称")
    goods = d5.iloc[1:, [0, 1, 2]].copy()
    goods.columns = ["商品名称", "品类编号", "品类名称"]
    cat = d5.iloc[1:, [4, 5]].dropna().copy()
    cat.columns = ["品类名称", "品类编号"]
    goods["品类编号"] = pd.to_numeric(goods["品类编号"], errors="coerce")
    cat["品类编号"] = pd.to_numeric(cat["品类编号"], errors="coerce")
    merged = goods.merge(cat, on="品类编号", how="left", suffixes=("", "_查找"))
    merged["品类名称"] = merged["品类名称"].fillna(merged["品类名称_查找"])
    merged = merged.drop(columns=["品类名称_查找"])
    record("查找", "INDEX+MATCH", "=INDEX(品类名列,MATCH(品类编号,编号列,0))",
           "df.merge(cat, on='品类编号', how='left')", f"{len(merged)} 条商品",
           f"回填 {merged['品类名称'].notna().sum()} 条")
    report("商品数", len(merged))
    report("成功回填品类名称", merged["品类名称"].notna().sum())
    save_csv(merged, "exp09_INDEX_MATCH_品类名称", HERE)

    # 二级组合框（INDIRECT）：由行政区划分 sheet 构建 省→市 映射
    region = raw(F2, "行政区划分")
    mapping = {}
    for c in range(region.shape[1]):
        prov = region.iloc[0, c]
        if pd.isna(prov):
            continue
        cities = region.iloc[1:, c].dropna().tolist()
        mapping[str(prov)] = cities
    record("引用", "INDIRECT 二级下拉", "=INDIRECT(省份单元格)", "字典映射 province -> [市...]",
           f"{len(mapping)} 个省", "示例：" + list(mapping.keys())[0] + "→" + str(mapping[list(mapping.keys())[0]][:2]))
    report("省份数", len(mapping))
    return emp, win


def make_charts(bill, ifdf, att, merged_v):
    section("绘制迁移结果示意图")
    # 图1：阶梯水电费 + IF 三科评价
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    bill.set_index("门牌号")[["水费", "电费", "气费"]].plot(
        kind="bar", stacked=True, ax=axes[0], color=["#4C72B0", "#DD8452", "#55A868"])
    axes[0].set_title("阶梯水电气费（累进计费）")
    axes[0].set_ylabel("费用（元）")

    x = np.arange(len(ifdf))
    axes[1].bar(x - .2, ifdf["数学"], .2, label="数学", color="#4C72B0")
    axes[1].bar(x, ifdf["计算机"], .2, label="计算机", color="#DD8452")
    axes[1].bar(x + .2, ifdf["英语"], .2, label="英语", color="#55A868")
    axes[1].axhline(60, color="red", ls="--", lw=1, label="及格线60")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(ifdf["姓名"], fontsize=8)
    axes[1].set_title("IF+AND+OR：三科成绩与及格线")
    axes[1].legend(fontsize=8)
    fig.tight_layout()
    save_fig(fig, "exp09_函数迁移_计费与评价", HERE)
    plt.close(fig)

    # 图2：COUNTIF 考勤 + VLOOKUP 销售金额 TOP10
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    att.set_index("学号")[["迟到次数", "旷课次数"]].head(8).plot(
        kind="bar", ax=axes[0], color=["#C44E52", "#8172B3"])
    axes[0].set_title("COUNTIF：迟到/旷课次数")
    axes[0].tick_params(axis="x", rotation=45)

    m = merged_v.copy()
    m["销售金额"] = pd.to_numeric(m["销售金额"], errors="coerce")
    top = m.groupby("商品名称")["销售金额"].sum().sort_values(ascending=False).head(10)
    top.plot(kind="bar", ax=axes[1], color="#55A868")
    axes[1].set_title("VLOOKUP 回填后：销售额 TOP10 商品")
    axes[1].tick_params(axis="x", rotation=45)
    fig.tight_layout()
    save_fig(fig, "exp09_函数迁移_考勤与查找", HERE)
    plt.close(fig)


def main():
    demo_math_stats()
    ifdf = demo_if_and_or()
    bill = demo_tiered_bill()
    att = demo_countif()
    demo_sumif()
    demo_dates()
    demo_leap()
    demo_phone()
    merged_v = demo_vlookup_exact()
    demo_vlookup_approx()
    demo_offset_match_index()
    make_charts(bill, ifdf, att, merged_v)

    section("汇总：Excel 函数 → Python 等价实现对照表")
    summary = pd.DataFrame(RESULTS)
    save_csv(summary, "exp09_函数迁移对照汇总", HERE)
    print(f"  共迁移 {len(summary)} 类函数/场景。")
    report("对照表条目", len(summary))
    section("完成")


if __name__ == "__main__":
    main()
