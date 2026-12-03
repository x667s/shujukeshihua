# -*- coding: utf-8 -*-
"""paper_content.py — 3000—4000 字精简版正文（按模板章节）。

保留评分点：合规获取、清洗治理、≥3 个模型、参数依据、回测与置信区间、
12 张模板复现、8 张业务图、交互大屏、3—5 条建议、AI 披露。
"""
from __future__ import annotations


def pct(x: float, d: int = 2) -> str:
    return f"{x * 100:.{d}f}%"


def blocks(c: dict, m: dict) -> list[tuple]:
    rfm = {x["segment"]: x for x in m["rfm"]["segment_summary"]}
    b = m["business"]
    late = {x["is_late"]: x for x in c["late_stats"]}
    out: list[tuple] = []
    a = out.append

    # 1 引言
    a(("h1", "1 引言"))
    a(("h2", "1.1 研究背景"))
    a(("p", "Olist 是巴西的一个电商平台，把中小卖家接入统一的市场、支付和物流网络。Kaggle 公开的 Brazilian E-Commerce Public Dataset 覆盖 2016 年 9 月至 2018 年 10 月的 99,441 笔订单，包含订单、客户、订单项、支付、评价、商品、卖家、地理坐标和品类翻译九张表。数据保留了从下单、支付、承运到签收的完整时间戳，适合做用户级价值与留存分析。"))
    a(("p", "这份数据有一个必须处理的结构：`customer_id` 是订单级标识，每笔订单一个；跨订单稳定的用户键是 `customer_unique_id`。用前者做频次统计，Frequency 会几乎全部等于 1，RFM 的“忠诚度”维度会被人为抹平。"))

    a(("h2", "1.2 研究目的"))
    a(("p", "本文回答四个问题：用户价值如何分布；首购后留存如何衰减；未来 4 个月 GMV 的合理区间；延迟交付与低分评价是什么关系。对应做法是：在正确用户键和金额口径下构建 RFM 八分类，用同期群量化留存，用滚动回测选择时序模型并输出 95% 置信区间，用 K-Means、ABC/Pareto 和漏斗做交叉验证，最后给出可执行建议。"))

    a(("h2", "1.3 研究意义"))
    a(("p", "方法上，本文把用户键治理和金额防膨胀校验放在建模之前，用可复现的对照表说明错误键会带来什么偏差。业务上，本文没有停留在“维护 Champions”，而是发现 Olist 的营收主体是高价值一次客，运营重点因此转向首购后 30 天转化和高价值沉默客召回。"))

    # 2 数据准备
    a(("h1", "2 数据准备与预处理"))
    a(("h2", "2.1 数据源介绍"))
    a(("p", "主数据源为 Kaggle 上的 Brazilian E-Commerce Public Dataset by Olist（https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce）。九个 CSV 合计约 155 万行、126 MB；主表是订单表，客户、商品、卖家是维度表，订单项、支付、评价是事实表，地理表提供 zip 前缀到经纬度的映射，翻译表把葡语品类名转成英语。"))
    a(("table", "表 1  Olist 九张表的规模与用途",
       ["表名", "行数", "粒度/主键", "本文用途"],
       [
           ["olist_orders_dataset", "99,441", "order_id", "状态、购买/承运/签收/预计送达"],
           ["olist_customers_dataset", "99,441", "customer_id", "customer_unique_id、州、城市"],
           ["olist_order_items_dataset", "112,650", "order_id + item_id", "商品、卖家、价格、运费"],
           ["olist_order_payments_dataset", "103,886", "order_id + seq", "支付方式、分期、金额"],
           ["olist_order_reviews_dataset", "99,224", "review_id", "评分（本文不用文本）"],
           ["olist_products_dataset", "32,951", "product_id", "品类、重量、尺寸"],
           ["olist_sellers_dataset", "3,095", "seller_id", "卖家州、城市"],
           ["olist_geolocation_dataset", "1,000,163", "zip + 经纬度", "地理审计（不进主模型）"],
           ["product_category_name_translation", "71", "品类名", "葡语品类名翻译"],
       ],
       [5.0, 2.2, 4.0, 5.4], "数据来源：Kaggle Olist 数据集，作者整理。"))

    a(("h2", "2.2 合规获取方式"))
    a(("p", "数据通过 Kaggle 官方 API 的公开下载端点获取，属于课程附件 A 的“官方下载文件 / Python 数据接口库”白名单方式。`scripts/00_download.py` 以流式方式下载官方 ZIP 并解压，不含网页解析、模拟登录、Selenium、Scrapy 或 requests+HTML 抓取逻辑。获取日期为 2026-10-29，原始 ZIP 为 44,717,580 字节。"))

    a(("h2", "2.3 数据来源合规声明"))
    a(("quote", "数据源：Brazilian E-Commerce Public Dataset by Olist；获取方式：Kaggle 官方 API 公开下载（非爬虫）；获取日期：2026-10-29；许可：CC BY-NC-SA 4.0；用途：课程学习与非商业研究；隐私：数据已匿名化，本文不做重识别、不展示可识别个人信息；再分发：原始 CSV 不进入公开仓库。"))

    a(("h2", "2.4 数据集概述"))
    a(("p", "表关系为：`customers` 1—N `orders`，`orders` 1—N `order_items`，`order_items` N—1 `products`、N—1 `sellers`，`orders` 1—N `order_payments`、1—N `order_reviews`。用户级指标统一按 `customer_unique_id` 聚合。"))
    a(("p", "2016 年 9—12 月只有 329 笔订单，属于冷启动；2018 年 9、10 月只有 16 和 4 笔，属于截断月。分析窗口取 2017-01 至 2018-08 共 20 个完整月。主表使用全量数据，不抽样；K-Means 轮廓系数在 10,000 个随机样本上计算，`random_state=42`。清洗结果导出 CSV、JSON 指标和 SQLite（`outputs/tables/olist_clean.db`）。"))

    # 3 清洗治理
    a(("h1", "3 数据清洗与治理"))
    a(("h2", "3.1 数据清洗"))
    a(("p", "订单表 `order_delivered_customer_date` 缺失 2,965 条（2.98%），主要是取消、不可用或未签收订单；`order_approved_at` 缺失 160 条，`order_delivered_carrier_date` 缺失 1,783 条。这些字段不插补，插补会伪造履约事实。营收与留存只保留 `delivered` 订单，履约分析把缺失视为“未完成”。商品品类名缺失 610 条（1.85%），标记 `unknown`，不删订单项。"))
    a(("p", "七张核心表均无主键重复。地理表有 1,000,163 行，但只有 19,015 个 zip 前缀，约 98.1% 的行是同一前缀下的多条坐标；本文按 zip 取中位经纬度做审计，主模型用客户州字段，避免行数放大。订单项价格没有 0 或负值；支付金额与“商品金额+运费”的差异中位数为 0.00%，99.74% 的订单差异在 1% 以内。高客单长尾不截尾，可视化用对数轴、中位数和分位数。"))

    a(("h2", "3.2 数据转换"))
    a(("p", "时间戳统一为 `datetime64`，金额为 `float64`，评分为可空整数；品类名翻译后映射为中文简称。以购买时间为基准派生月份、星期、小时、签收天数、预计天数、是否延迟。核心指标定义为："))
    a(("formula", "GMV_o = Σ payment_value(o)", "(1)"))
    a(("formula", "R_u = t_snapshot − max(t_purchase(u)),  t_snapshot = 2018-10-18", "(2)"))
    a(("formula", "F_u = count(distinct order_id(u)),  M_u = Σ GMV_o", "(3)"))
    a(("p", "快照日取最大购买日期的后一天，保证 Recency 非负；支付缺失仅 1 笔，用商品金额加运费兜底。用户表还派生客单价 `M/F`、平均复购间隔和首购月；订单表派生主品类（订单内金额最大）和主支付方式（支付金额最大）。"))

    a(("h2", "3.3 数据整合"))
    a(("p", "整合顺序是：订单表左连接客户表（一对一）；订单项先按 `order_id` 聚合为商品金额、运费、件数、卖家数；支付先按 `order_id` 聚合为支付总额、笔数、最大分期，并取金额最大的支付方式；评价按 `order_id` 聚合平均分。所有连接都用 `validate='one_to_one'` 或聚合后的一对一校验，防止一对多膨胀。"))
    a(("p", "96,478 笔 delivered 订单的支付总额为 R$15,422,605，商品金额加运费为 R$15,419,774，差异仅 0.0184%；99.74% 的订单差异在 1% 以内，中位绝对差异为 0.00%。如果直接把订单项表和支付表按 `order_id` 连接再求和，多行支付会被重复计算，金额会被放大。"))
    a(("p", "用户键的对照更直接：以 `customer_id` 聚合时，99,441 个键的 F 全部为 1；以 `customer_unique_id` 聚合时，96,096 个用户中 F=1 占 96.88%，F=2 占 2.86%，F≥3 占 0.26%，最大频次 17。前者会让 RFM 的 F 维度失效，后者才能识别 3.00% 的复购用户。"))
    a(("table", "表 2  两种用户键下的 Frequency 分布",
       ["用户键", "键数", "F=1", "F=2", "F≥3", "最大 F"],
       [
           ["customer_id（订单级）", "99,441", "100.00%", "0.00%", "0.00%", "1"],
           ["customer_unique_id（用户级）", "96,096", "96.88%", "2.86%", "0.26%", "17"],
       ],
       [5.0, 2.2, 2.4, 2.4, 2.4, 2.0], "数据来源：作者根据 Olist 数据计算；统计口径为全部订单。"))

    # 4 模型
    a(("h1", "4 商业分析模型"))
    a(("h2", "4.1 模型选型"))
    a(("p", "本文用 RFM 回答“谁贡献营收”，用同期群回答“留存如何衰减”，用 SARIMAX 回答“未来 GMV 的区间”，三者是核心模型。K-Means 检验八分类是否稳健，ABC/Pareto 解释品类结构，漏斗和延迟分析定位体验瓶颈。每个模型至少对应一张图、一个指标和一条结论。"))

    a(("h2", "4.2 参数与阈值设定依据"))
    a(("p", "Olist 的 Frequency 极度右偏：93,358 名有效用户中 F=1 占 97.00%，F=2 占 2.76%，F≥3 仅 0.24%。五分位会把 97% 的用户压进同一箱，因此 F 采用业务分箱：1 为一次性，2 为复购，3 为≥3 次。R 和 M 用中位数切分，R 的中位数为 219 天，M 的中位数为 R$107.78；R≤219 为“近期”，M>107.78 为“高价值”。三者组合归并为 Champions、Loyal、Potential Loyalist、New、At Risk、Need Attention、Hibernating、Lost 八类。"))
    a(("p", "同期群只保留 2017-01 至 2018-02 的 14 个 cohort，保证每个 cohort 至少有 6 个月观察窗口；M0 定义为 100%，M1—M6 为观察期。月度 GMV 序列为 2017-01 至 2018-08 共 20 个点，一阶差分后 ADF 检验 p=0.0006，取 d=1；训练集 2017-01—2018-04，测试集 2018-05—2018-08。样本不足两个完整季节周期，本文用 5 个滚动起点、每次 4 步向前的平均 MAPE 选型，而不是只看 AIC。K-Means 对 R、F、M 做 `log1p` 后标准化，在 k=2—8 之间用 10,000 个样本计算轮廓系数。"))

    a(("h2", "4.3 模型计算与验证"))
    a(("p", "RFM 的结果与直觉相反。Champions 只有 142 人（0.15%），贡献 0.50% 的 GMV；Loyal 1,407 人（1.51%），贡献 2.66%；两者合计 1.66% 的用户、3.16% 的 GMV。真正撑起营收的是两类一次性高价值客：Potential Loyalist 22,542 人（24.15%），贡献 38.19%；Hibernating 21,669 人（23.21%），贡献 37.15%。两类合计 44,211 人（47.36%），贡献 75.33% 的 GMV；低价值一次性客（New+Lost）46,346 人（49.64%），只贡献 19.07%。"))
    a(("table", "表 3  RFM 八分层结果（按 GMV 占比排序）",
       ["分层", "用户数", "用户占比", "GMV 占比", "平均 M（R$）", "平均 R（天）", "平均 F"],
       [
           [x["segment"], f"{x['users']/1000:.1f}k" if x["users"] >= 1000 else str(x["users"]),
            pct(x["user_share"], 1), pct(x["gmv_share"], 1), f"{x['avg_monetary']:,.0f}",
            f"{x['avg_recency']:.0f}", f"{x['avg_frequency']:.2f}"]
           for x in sorted(m["rfm"]["segment_summary"], key=lambda z: -z["gmv_share"])
       ],
       [4.8, 2.2, 2.3, 2.3, 2.8, 2.6, 2.0], "数据来源：作者根据 Olist 数据计算；用户数单位为千人（k），delivered 订单口径。"))
    a(("p", "八分类的边界带有主观性。把 R 的切点从 P50 改为 P25（114 天）、M 的切点从 P50 改为 P75（R$182.56），重新分层后与基准分层的调整兰德指数（ARI）仅 0.215。个体归属并不稳定，但“高价值/低价值”“近期/沉默”的大方向稳定，因此后文把八类压缩为四个行动组，避免过度细分。"))
    a(("p", "同期群的首月留存只有 0.47%，第 3 个月 0.25%，第 6 个月 0.26%。留存不是平滑衰减，而是在 M1 就跌到 0.5% 以下，之后在 0.2%—0.3% 的低位波动；14 个 cohort 的 M1 在 0.2%—0.7% 之间，没有 cohort 出现“养成”趋势。整体复购率 3.00% 与 M1 留存并不矛盾：前者统计“至少买过两次”，时间窗是整段 2017—2018 年；后者要求精确落在下一个月。"))
    a(("p", "时序模型最终选择 ARIMA(1,1,0)（季节项为 0）。滚动 MAPE 为 8.70%，优于 3 月均值基线的 9.22%；固定 holdout 的 MAPE 为 9.04%，RMSE 为 R$105,683，但这一窗口的朴素基线更好（6.08%，R$64,491）。本文如实报告这一矛盾：ARIMA 的优势在跨起点的平均稳定性，而不是单点碾压。Ljung-Box 在 8 阶滞后下 p=0.362，残差接近白噪声。"))
    a(("table", "表 4  时序模型滚动回测与固定 holdout 对比",
       ["模型", "滚动 MAPE", "Holdout MAPE", "Holdout RMSE（R$）", "说明"],
       [
           ["ARIMA(1,1,0)", "8.70%", "9.04%", "105,683", "最终基准模型"],
           ["ARIMA(0,1,1)", "9.67%", "9.07%", "—", "滚动略差"],
           ["ARIMA(1,1,1)", "13.42%", "9.71%", "—", "参数过多"],
           ["SARIMA(1,1,0)(1,0,0)12", "17.16%", "25.07%", "—", "季节项过拟合"],
           ["SARIMA(1,1,0)(0,1,1)12", "20.41%", "26.34%", "—", "季节差分过拟合"],
           ["3 月均值基线", "9.22%", "6.08%", "64,491", "强基线"],
       ],
       [5.2, 3.0, 3.0, 3.6, 3.6], "数据来源：作者根据 Olist 月度 GMV 计算；滚动 MAPE 为 5 个起点的平均。"))
    a(("p", "95% 置信区间随步长扩大：基准情景下 2018-09—12 的 GMV 约为 1.005M、0.996M、1.000M、0.998M R$，区间从 [0.735M, 1.275M] 扩大到 [0.592M, 1.405M]。2017-11 的 GMV 为 1.15M，高于前后月份的 0.75M—0.95M；加入“11 月=1”虚拟变量后，系数为 R$356,358（p=0.0117），11 月情景预测 1.346M R$，95% 区间 [1.024M, 1.668M]。该变量只用于 Q4 情景，不替代基准模型，因为它在滚动回测中会降低稳定性（MAPE 约 10.4%）。"))
    a(("p", "K-Means 的 k=2 轮廓系数最高（0.717），k=3 降至 0.409，k=4 为 0.394。两簇为：一次性客 90,557 人（97.00%），贡献 94.40% 的 GMV；复购客 2,801 人（3.00%），贡献 5.60%。两簇与 RFM 八类的 ARI 仅 0.037，说明 K-Means 抓到的是“复购/不复购”，而不是八分类。ABC 分析中，A 类 18 个品类贡献 81.29%，B 类 16 个贡献 13.95%，C 类 40 个只贡献 4.77%。漏斗前四环节转化率都在 98% 以上，最后从“收到评价”到“五星好评”只有 59.17%。延迟订单 7,826 单，低分率 52.85%，准时订单 88,652 单，低分率 9.14%，相差 5.8 倍。"))

    # 5 可视化
    a(("h1", "5 Python 数据分析与可视化"))
    a(("h2", "5.1 数据探索性分析"))
    a(("p", "月度 GMV 从 2017-01 的 0.12M R$ 增至 2017-11 的 1.15M R$，随后在 0.95M—1.15M 之间平台化；2018 年 1—8 月 GMV 同比增长 19.9%，订单量增长 19.7%，客单价从 R$160.7 微升至 R$161.0，增长主要靠订单量。评分呈 J 型：5 星 59.17%，1 星 9.73%，平均 4.16，低分率 12.80%。SP 贡献 41.98% 的订单和 37.42% 的 GMV；延迟率 RJ 13.47%、BA 14.04%、ES 12.23%，SP 5.89%、PR 5.00%。"))

    a(("h2", "5.2 可视化模板复现"))
    a(("p", "对照《Excel数据可视化——从图表到数据大屏》复现 12 种模板，正文只展示 4 张关键图（图 1、2、7、8），其余 8 张（图 3—6、9—12）见附录 C；表 C1 给出全部映射。"))
    a(("figgrid", [
        ("fig01_gradient_bar_states.png", "图 1  各州订单量：渐变柱形图（2.1.1）"),
        ("fig02_mean_bar_category_score.png", "图 2  品类平均评分 vs 全平台均值（2.1.2）"),
    ]))
    a(("p", "图 1—2 把订单地理集中与品类体验放在一起：SP 占 42.0%，床品家纺评分 4.01，是 A 类中最低。"))
    a(("figgrid", [
        ("fig07_smooth_line_gmv.png", "图 7  月度 GMV 与 3 月均线：平滑折线图（2.2.1）"),
        ("fig08_compare_line_orders.png", "图 8  2017 vs 2018 月度订单：对比折线图（2.2.3）"),
    ]))
    a(("p", "图 7—8 看趋势：黑五尖峰后回落，2018 增速从 +809% 收敛到 +50%，高增长主要来自低基数。"))
    a(("p", "附录 C 补充了层叠柱形、标注柱形、蝴蝶图、数值百分比、单值圆环、仪表盘、柱形折线、滑珠图 8 张模板图，覆盖支付结构、客单价、同期增长、准时率、评分和品类迁移。"))

    a(("h2", "5.3 业务模型图"))
    a(("p", "正文展示 5 张业务图（图 14—17、20），图 13、18、19 见附录 C；RFM 散点、漏斗和 K-Means 的结论已在 4.3 节给出。"))
    a(("fig", "fig14_rfm_share.png", "图 14  RFM 八层的用户占比与 GMV 占比", 12.8, "数据来源：Olist delivered 订单；按 GMV 占比排序。"))
    a(("p", "图 14 的错位比数值更值得看：预算应优先投向 44,211 名高价值一次客，而不是 142 名 Champions。"))
    a(("fig", "fig15_cohort_heatmap.png", "图 15  同期群留存热力图（M1—M6）", 12.8, "数据来源：Olist delivered 订单；14 个 cohort，空白为观察窗口不足。"))
    a(("p", "图 15 的 M1 仅 0.47%，低留存是结构性现象；首购后 30 天是唯一可干预窗口。"))
    a(("fig", "fig16_sarima_forecast.png", "图 16  GMV 预测：基准模型 + 黑五情景（95% CI）", 12.8, "数据来源：Olist 月度 GMV；ARIMA(1,1,0)，2018-09—12 为预测。"))
    a(("p", "图 16 的基准预测走平，黑五情景 11 月抬到 1.35M；区间 1.02M—1.67M，Q4 备货应按区间而非点值。"))
    a(("fig", "fig17_pareto_category.png", "图 17  品类帕累托与 ABC 分类", 12.8, "数据来源：Olist delivered 订单；商品成交额（price，不含运费）。"))
    a(("p", "图 17 的 A 类 18 个品类贡献 81.29%，选品应优先覆盖这些品类。"))
    a(("fig", "fig20_late_review.png", "图 20  延迟交付与评分分布", 12.8, "数据来源：Olist delivered 订单；评分缺失 646 单已剔除。"))
    a(("p", "图 20 的延迟订单低分率是准时订单的 5.8 倍；这是相关关系，需 A/B 或准实验验证。"))

    a(("h2", "5.4 交互式可视化大屏"))
    a(("p", "大屏用 Streamlit + Plotly + Pandas 实现，入口为 `streamlit run scripts/05_dashboard.py`。10 个组件包括 5 个 KPI 卡、日期范围、州、品类、RFM 分层、支付方式筛选器，以及月度 GMV 趋势、RFM 结构、州排行、支付结构、分层下钻和明细表。筛选器同时驱动所有图表与明细；改变 RFM 分层会先过滤用户，再回筛订单。图 21 是静态布局预览，交互版与它同源数据。"))
    a(("fig", "fig21_dashboard.png", "图 21  交互式大屏静态布局预览（与 Streamlit 页面同源数据）", 13.0, "说明：本图为 Python 绘制的静态布局预览，交互版见 scripts/05_dashboard.py；未使用 Power BI/Tableau。"))

    # 6 案例
    a(("h1", "6 商业案例分析"))
    a(("h2", "6.1 案例背景"))
    a(("p", "Olist 的收入来自交易佣金与支付服务，单笔佣金有限，获客成本要靠复购或高客单摊薄。3.00% 的复购率、0.47% 的首月留存说明它更接近“一次性交易市场”，而不是“会员制复购市场”。机会在结构里：47.36% 的高价值一次客贡献 75.33% 的 GMV，其中 21,669 名 Hibernating 已经沉默，召回成本低于拉新。"))

    a(("h2", "6.2 结果解读"))
    a(("p", "数据支持“价值不对称”，但修正了“忠诚客贡献多数营收”的叙事。Champions 与 Loyal 只有 1.66% 的用户、3.16% 的 GMV；高价值一次客才是营收主体。复购在首月断崖；延迟订单低分率 52.85%，是准时订单 9.14% 的 5.8 倍，但这是相关关系。Q4 的黑五效应显著，11 月情景 1.35M R$，比基准 1.00M 高约 35%。"))

    a(("h2", "6.3 商业建议"))
    a(("p", "**建议一：首购后 30 天二次转化。** 针对 44,211 名高价值一次客，在第 7、20、30 天分阶段触达；按 2% 转化、客单 R$259.4 测算，约 884 单、R$22.9 万增量 GMV。"))
    a(("p", "**建议二：Hibernating 限期召回。** 21,669 名 Hibernating 贡献 37.15% 的 GMV；5% 召回率约 1,137 单、R$29.5 万，10% 召回率约 R$59.0 万。设置对照组，避免把自然回流算成活动效果。"))
    a(("p", "**建议三：延迟率从 8.11% 降到 5%。** 优先治理 RJ、BA、ES，预计少 3,002 单延迟、约 1,312 个低分；对卖家做时效分层，给保守 ETA 和承运商备选。"))
    a(("p", "**建议四：按 ABC 选品，守住基本盘。** A 类 18 个品类贡献 81.29%，优先保库存和卖家供给；对床品家纺、家具装饰、电脑配件等低评分 A 类做质量抽检；Boleto 用户增加票据到期提醒。"))
    a(("table", "表 5  商业建议的优先级与度量",
       ["建议", "目标群体", "核心动作", "度量指标", "预期效果/优先级"],
       [
           ["首购后 30 天二次转化", "44,211 名高价值一次客", "第 7/20/30 天分阶段触达", "30 天二次购买率", "2% 转化 ≈ R$22.9 万；P0"],
           ["高价值沉默召回", "21,669 名 Hibernating", "三档触达 + 对照组", "召回后 30 天下单率", "5% 召回 ≈ R$29.5 万；P0"],
           ["延迟治理", "RJ/BA/ES 卖家", "时效分层、保守 ETA", "延迟率、低分率", "8.11%→5%，少 3,002 单延迟；P1"],
           ["ABC 选品与支付", "A 类 18 个品类", "库存深度、质量抽检、Boleto 提醒", "A 类营收、评分", "守住 81.29% 营收；P1"],
       ],
       [3.8, 3.6, 4.4, 3.4, 3.8], "数据来源：作者根据模型结果整理；金额为情景测算，不是承诺。"))

    # 7 结论
    a(("h1", "7 结论与展望"))
    a(("h2", "7.1 研究结论"))
    a(("p", "用户键治理是 RFM 的前提：用 `customer_id` 会把 F 全部压成 1，用 `customer_unique_id` 才能看到 3.00% 的复购；支付/商品金额差异仅 0.0184%。Olist 的营收主体是高价值一次客，不是忠诚客：47.36% 的用户贡献 75.33% 的 GMV。复购在首月断崖：M1 0.47%，M3 0.25%，M6 0.26%；K-Means 的 k=2（轮廓系数 0.717）说明“复购/不复购”是第一主结构。预测要“基准+情景”：ARIMA(1,1,0) 滚动 MAPE 8.70%，黑五情景 11 月 1.35M R$（95% CI 1.02M—1.67M），基准约 1.00M。"))

    a(("h2", "7.2 局限性与展望"))
    a(("p", "本文的局限有四个：月度序列只有 20 个月，季节项不足两个周期；RFM 阈值敏感性 ARI 仅 0.215，个体归属不稳定；K-Means 的 k=2 过于粗放；缺少获客成本、毛利、退款字段，金额测算是情景假设。后续可用 BG/NBD、低分预警和活动模拟器继续。"))

    a(("h2", "7.3 AI 使用披露"))
    a(("p", "本文使用 DeepSeek 辅助论文结构梳理、文字润色，以及 Python 清洗、绘图、Streamlit 大屏和 python-docx 排版代码的编写与调试。关键提示词包括“Olist 的 customer_id 与 customer_unique_id 对 RFM 有什么影响”“如何用滚动起点回测选择 ARIMA 阶数”“如何用 python-docx 生成带页眉页脚的课程论文”。数据计算、图表和论文数字均由作者在本地运行代码后核对，AI 输出仅作参考。"))

    # 参考文献
    a(("h1", "参考文献"))
    refs = [
        "[1] Olist. Brazilian E-Commerce Public Dataset by Olist[DB/OL]. Kaggle, 2018. https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce.",
        "[2] 郭宏远. Excel数据可视化——从图表到数据大屏[M]. 北京: 清华大学出版社, 2023.",
        "[3] Hughes A M. Strategic Database Marketing[M]. Chicago: Probus Publishing, 1994.",
        "[4] Fader P S, Hardie B G S, Lee K L. RFM and CLV: Using iso-value curves for customer base analysis[J]. Journal of Marketing Research, 2005, 42(4): 415-430.",
        "[5] Hyndman R J, Athanasopoulos G. Forecasting: Principles and Practice[M]. 3rd ed. Melbourne: OTexts, 2021.",
        "[6] Box G E P, Jenkins G M, Reinsel G C, et al. Time Series Analysis: Forecasting and Control[M]. 5th ed. Hoboken: Wiley, 2015.",
        "[7] Wedel M, Kamakura W A. Market Segmentation: Conceptual and Methodological Foundations[M]. 2nd ed. Boston: Springer, 2000.",
        "[8] 李航. 统计学习方法[M]. 2版. 北京: 清华大学出版社, 2019.",
        "[9] McKinney W. Python for Data Analysis[M]. 3rd ed. Sebastopol: O'Reilly Media, 2022.",
        "[10] Hunter J D. Matplotlib: A 2D graphics environment[J]. Computing in Science & Engineering, 2007, 9(3): 90-95.",
        "[11] Seabold S, Perktold J. Statsmodels: Econometric and statistical modeling with Python[C]//Proceedings of the 9th Python in Science Conference. Austin, 2010: 92-96.",
        "[12] Streamlit. Streamlit Documentation[EB/OL]. https://docs.streamlit.io.",
    ]
    for ref in refs:
        a(("ref", ref))

    # 附录
    a(("h1", "附录"))
    a(("h2", "A 核心代码片段"))
    a(("code", "A.1 用户键聚合与金额校验（02_clean.py 节选）", """item_agg = (items.groupby("order_id")
            .agg(item_total=("price", "sum"),
                 freight_total=("freight_value", "sum"))
            .reset_index())
pay_agg = (payments.groupby("order_id")
           .agg(pay_total=("payment_value", "sum"))
           .reset_index())
fact = (orders.merge(customers[["customer_id", "customer_unique_id"]],
                     on="customer_id", validate="one_to_one")
              .merge(item_agg, on="order_id", validate="one_to_one")
              .merge(pay_agg, on="order_id", validate="one_to_one"))
base = fact["item_total"].fillna(0) + fact["freight_total"].fillna(0)
diff = (fact["gmv"] - base) / base
assert (diff.abs() <= 0.01).mean() > 0.99
"""))
    a(("code", "A.2 RFM 分箱与滚动回测（03_analysis.py 节选）", """r_med, m_med = user.recency.median(), user.monetary.median()
user["R"] = np.where(user.recency <= r_med, 2, 1)
user["F"] = user.frequency.apply(lambda x: 1 if x == 1 else (2 if x == 2 else 3))
user["M"] = np.where(user.monetary > m_med, 2, 1)

for order, seasonal in candidates:
    mapes = []
    for origin in pd.date_range("2017-12-01", "2018-04-01", freq="MS"):
        train = y.loc[:origin]
        test = y.loc[origin + pd.offsets.MonthBegin(1):].iloc[:4]
        res = SARIMAX(train, order=order, seasonal_order=seasonal,
                      enforce_stationarity=False).fit(disp=False)
        pred = res.get_forecast(steps=4).predicted_mean
        mapes.append(np.mean(np.abs((test.values - pred.values) / test.values)) * 100)
    print(order, np.mean(mapes))
"""))
    a(("h2", "B 仓库链接与目录结构"))
    a(("p", "仓库地址：https://github.com/x667s/shujukeshihua。"))
    a(("code", "目录结构", """scripts/00_download.py    # Kaggle 官方 API 下载
scripts/01_load.py        # 九表读取与类型转换
scripts/02_clean.py       # 多表对齐、金额校验、SQLite
scripts/03_analysis.py    # RFM/cohort/K-Means/SARIMAX/ABC
scripts/04_visuals.py     # 12 模板 + 8 业务 + 1 大屏
scripts/05_dashboard.py   # Streamlit 交互大屏
scripts/07_build_paper.py # 论文 DOCX
outputs/figures/          # fig01—fig21
outputs/tables/           # CSV/JSON/SQLite
"""))
    a(("h2", "C 图表索引"))
    a(("p", "正文只展开 10 张关键图，其余 11 张集中放在这里，保证模板复现 12 种、业务图 8 张、大屏 1 张的完整覆盖；表 C1 给出全部 21 张图的编号、文件名与对应章节。"))
    a(("figgrid", [
        ("fig03_stacked_payment_mix.png", "图 3  月度支付方式构成：层叠柱形图（2.1.5）"),
        ("fig04_labeled_bar_aov_state.png", "图 4  各州客单价：标注柱形图（2.1.4）"),
        ("fig05_butterfly_state_yoy.png", "图 5  2017 vs 2018 同期订单：蝴蝶图（2.1.6）"),
        ("fig06_percent_bar_state_share.png", "图 6  州营收占比与同比：数值百分比（2.1.8）"),
        ("fig09_donut_ontime.png", "图 9  准时交付率：单值圆环图（2.3.1）"),
        ("fig10_gauge_score.png", "图 10  平均评分：仪表盘图（2.3.9）"),
        ("fig11_bar_line_orders_aov.png", "图 11  订单量与客单价：柱形折线图（2.4.1）"),
        ("fig12_slope_category_rank.png", "图 12  品类营收排名迁移：滑珠图（2.4.7）"),
        ("fig13_rfm_scatter.png", "图 13  RFM 用户分布：高价值一次客构成营收主体"),
        ("fig18_funnel.png", "图 18  订单履约与好评漏斗"),
        ("fig19_kmeans_silhouette.png", "图 19  K-Means 轮廓系数与两簇画像"),
    ]))
    fig_rows = [
        ["1", "fig01_gradient_bar_states.png", "模板复现", "渐变柱形图（2.1.1）", "5.2"],
        ["2", "fig02_mean_bar_category_score.png", "模板复现", "带均值柱形图（2.1.2）", "5.2"],
        ["3", "fig03_stacked_payment_mix.png", "模板复现", "层叠柱形图（2.1.5）", "5.2"],
        ["4", "fig04_labeled_bar_aov_state.png", "模板复现", "标注柱形图（2.1.4）", "5.2"],
        ["5", "fig05_butterfly_state_yoy.png", "模板复现", "蝴蝶图（2.1.6）", "5.2"],
        ["6", "fig06_percent_bar_state_share.png", "模板复现", "数值百分比（2.1.8）", "5.2"],
        ["7", "fig07_smooth_line_gmv.png", "模板复现", "平滑折线图（2.2.1）", "5.2"],
        ["8", "fig08_compare_line_orders.png", "模板复现", "对比折线图（2.2.3）", "5.2"],
        ["9", "fig09_donut_ontime.png", "模板复现", "单值圆环图（2.3.1）", "5.2"],
        ["10", "fig10_gauge_score.png", "模板复现", "仪表盘图（2.3.9）", "5.2"],
        ["11", "fig11_bar_line_orders_aov.png", "模板复现", "柱形折线图（2.4.1）", "5.2"],
        ["12", "fig12_slope_category_rank.png", "模板复现", "滑珠图（2.4.7）", "5.2"],
        ["13", "fig13_rfm_scatter.png", "业务模型", "RFM 散点图", "5.3"],
        ["14", "fig14_rfm_share.png", "业务模型", "RFM 分层占比", "5.3"],
        ["15", "fig15_cohort_heatmap.png", "业务模型", "同期群热力图", "5.3"],
        ["16", "fig16_sarima_forecast.png", "业务模型", "SARIMAX 预测", "5.3"],
        ["17", "fig17_pareto_category.png", "业务模型", "帕累托/ABC", "5.3"],
        ["18", "fig18_funnel.png", "业务模型", "漏斗图", "5.3"],
        ["19", "fig19_kmeans_silhouette.png", "业务模型", "K-Means 稳健性", "5.3"],
        ["20", "fig20_late_review.png", "业务模型", "延迟与评分", "5.3"],
        ["21", "fig21_dashboard.png", "大屏", "Streamlit 静态预览", "5.4"],
    ]
    a(("table", "表 C1  图表索引（21 张）",
       ["#", "文件名", "类别", "对应模板/模型", "节"],
       fig_rows, [1.7, 6.4, 2.6, 5.0, 1.6], "说明：全部图表由 scripts/04_visuals.py 生成，200 dpi；金额均为巴西雷亚尔（R$）。", 7.8))

    return out
