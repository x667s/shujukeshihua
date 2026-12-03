# Olist 电商高价值一次客分层、留存与GMV预测

> 《商业数据分析》期末大作业 · 基于 Olist 巴西电商公开数据集的端到端分析项目  
> 数据获取 → 清洗治理 → RFM / 同期群 / SARIMAX / K-Means → 21 张 Python 图表 → Streamlit 交互大屏 → 论文与开源归档

---

## 1. 项目简介

本项目以 Olist 巴西电商 2016-09—2018-10 的 99,441 笔订单为对象，回答四个问题：

1. 用户价值如何分布？经典“少数高价值用户贡献多数营收”是否成立？
2. 首购后的留存如何衰减？是否存在可干预窗口？
3. 未来 4 个月 GMV 的合理区间是多少？黑五应如何做情景预算？
4. 延迟交付与低分评价是什么关系？体验治理的优先级如何排序？

核心结论（全部由本地代码实际计算）：

| 指标 | 结果 |
|---|---|
| 原始订单 / 有效签收订单 | 99,441 / 96,478（97.02%） |
| 有效用户（`customer_unique_id`） | 93,358 |
| GMV / 客单价 | R$ 15,422,605 / R$ 159.86 |
| 复购率（F≥2） | 3.00%（2,801 人） |
| 首购后第 1 个月平均留存 | 0.47% |
| 高价值一次客（Potential Loyalist + Hibernating） | 47.36% 用户，75.33% GMV |
| Champions + Loyal | 1.66% 用户，3.16% GMV |
| 延迟订单低分率 vs 准时订单 | 52.85% vs 9.14%（5.8 倍） |
| ARIMA(1,1,0) 滚动 MAPE / 基线 | 8.70% / 9.22% |
| 2018-11 黑五情景 GMV | R$ 1.346M（95% CI 1.024M—1.668M） |

> 关键反直觉发现：Olist 不是“忠诚客贡献多数营收”，而是“高客单的一次性购买”撑起大盘；运营重点应从泛化会员维护转向首购后 30 天二次转化与高价值沉默客召回。

---

## 2. 数据来源与合规声明

| 项目 | 内容 |
|---|---|
| 数据源 | Brazilian E-Commerce Public Dataset by Olist |
| URL | https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce |
| 获取方式 | Kaggle 官方 API 公开下载（`scripts/00_download.py`），**非爬虫** |
| 获取日期 | 2026-10-29 |
| 规模 | 9 个 CSV，约 155 万行，原始 ZIP 44.7 MB |
| 许可 | CC BY-NC-SA 4.0（署名—非商业性使用—相同方式共享） |
| 用途 | 课程学习与非商业研究 |
| 隐私 | 数据已匿名化；不尝试重识别、不展示可识别个人信息 |
| 再分发 | 原始 CSV 不进入公开仓库；仓库仅保留下载脚本、聚合结果与图表，数据由使用者自行获取并同样受 CC BY-NC-SA 4.0 约束 |

完整声明见 [`docs/数据来源合规声明.md`](docs/数据来源合规声明.md)。本项目未使用 Scrapy、Selenium、requests+网页解析或任何模拟登录抓取。

---

## 3. 快速开始

环境：Python 3.10+（开发环境 Python 3.12），Windows / macOS / Linux 均可。

```bash
git clone https://github.com/x667s/shujukeshihua.git
cd shujukeshihua/商业数据分析大作业
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
pip install -r requirements.txt

# 一键下载数据、清洗、建模、出图、生成论文
python run_all.py
```

如果已有 `data/raw/` 下九个 CSV，可跳过下载：

```bash
python run_all.py --skip-download
```

交互式大屏：

```bash
streamlit run scripts/05_dashboard.py
```

默认打开 `http://localhost:8501`。大屏包含 5 个 KPI 卡、日期/州/品类/分层/支付方式筛选器、GMV 趋势、RFM 结构、州排行、支付结构、分层下钻与明细表，共 10 个组件；筛选器同时驱动所有图表与明细。

### 在另一台电脑上浏览

**方案 A：同一局域网（推荐，最快）**

在运行大屏的电脑上：

```powershell
# 绑定 0.0.0.0，让局域网其他设备可访问
E:\111dsh_work\.venv\Scripts\streamlit.exe run scripts\05_dashboard.py --server.address 0.0.0.0 --server.port 8501
```

查看本机局域网 IP：

```powershell
ipconfig
# 或
Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.IPAddress -notlike '127.*'}
```

假设本机 IP 是 `192.168.1.20`，另一台电脑（同一 Wi-Fi/路由器）浏览器打开：

```text
http://192.168.1.20:8501
```

如果打不开，通常是 Windows 防火墙拦截。以管理员身份运行 PowerShell：

```powershell
New-NetFirewallRule -DisplayName "Streamlit 8501" -Direction Inbound -Protocol TCP -LocalPort 8501 -Action Allow -Profile Private,Public
```

> 注意：大屏没有登录鉴权，只适合在可信的教室/实验室局域网内临时演示，不要直接暴露到公网。

**方案 B：公网访问 / Streamlit Community Cloud**

仓库已包含压缩后的演示数据 `orders_fact.csv.gz`、`user_rfm.csv.gz`，可直接用于 Streamlit Cloud：

1. 把仓库 push 到 GitHub，并确认是 **Public**。
2. 打开 https://share.streamlit.io ，用 GitHub 登录。
3. New app → 选择仓库 `x667s/shujukeshihua` → Main file path 填 `scripts/05_dashboard.py` → Deploy。
4. 部署完成后会得到一个 `https://xxx.streamlit.app` 的公网地址，任何电脑都能打开。

如果不想用 Cloud，也可以在本机用 Cloudflare Tunnel / ngrok 临时映射：

```powershell
# 以 cloudflared 为例（需先安装）
cloudflared tunnel --url http://localhost:8501
```

终端会输出一个临时公网 URL；演示结束关闭进程即可。

---

## 4. 目录结构

```text
商业数据分析大作业/
├── data/
│   ├── raw/                     # 原始 CSV（.gitignore；由 00_download.py 获取）+ README.md
│   └── clean/                   # 清洗中间件 pickle（.gitignore）+ schema说明.md
├── scripts/
│   ├── 00_download.py           # Kaggle 官方 API 下载 + 解压
│   ├── 01_load.py               # 九表读取、类型转换、质量审计
│   ├── 02_clean.py              # 多表对齐、金额校验、RFM 基表、SQLite
│   ├── 03_analysis.py           # RFM / cohort / K-Means / SARIMAX / ABC / 漏斗
│   ├── 04_visuals.py            # 12 模板复现 + 8 业务图 + 1 大屏预览
│   ├── 05_dashboard.py          # Streamlit 交互大屏
│   ├── 07_build_paper.py        # python-docx 论文排版
│   └── paper_content.py         # 论文正文结构化内容
├── outputs/
│   ├── figures/                 # fig01—fig21.png + index.md
│   └── tables/                  # 结果 CSV / JSON / SQLite（含轻量 sample db）
├── docs/
│   ├── Olist电商高价值一次客分层、留存与GMV预测.docx
│   ├── Olist电商高价值一次客分层、留存与GMV预测.pdf
│   ├── 数据来源合规声明.md
│   ├── 图表索引.md
│   ├── 提交清单.md
│   └── template/5、《商业数据分析》 - 期末大作业模板.docx  # 07_build_paper.py 排版模板
├── .streamlit/config.toml       # 暗色大屏主题
├── requirements.txt
├── run_all.py
└── README.md
```

> 公开仓库不包含 44.7 MB 原始 CSV、38 MB 订单事实表和 50 MB 全量 SQLite（受 GitHub 单文件大小限制与数据许可约束）；运行 `python run_all.py` 会先通过 `scripts/00_download.py` 从 Kaggle 官方端点下载原始数据，再完成清洗、建模、出图与论文生成，实现完整复现。为支持 Streamlit Cloud 部署与免下载预览，仓库保留 `orders_fact.csv.gz` 与 `user_rfm.csv.gz`（大屏无全量 CSV 时自动读这两份压缩表）；`outputs/tables/olist_clean_sample.db` 保留 5,000 行订单样本、5,000 行用户样本及全部聚合表，便于快速查看 schema。若已自行下载原始 CSV，可用 `python run_all.py --skip-download` 跳过下载。

---

## 5. 方法与实现

### 5.1 数据治理

- **用户键**：`customer_id` 是订单级标识，`customer_unique_id` 才是跨订单用户键。用前者做 Frequency 会让 F=1 占比 100%，用后者 F=1 占比 96.88%、F≥2 占 3.12%。
- **金额防膨胀**：订单项、支付分别按 `order_id` 聚合后再与订单表一对一连接；支付金额与“商品金额+运费”差异仅 **0.0184%**，99.74% 的订单差异 ≤1%。
- **清洗**：签收日期缺失 2,965 条（不插补，仅 delivered 做营收/留存）；品类缺失 610 条标记 unknown；地理表 100 万行但仅 19,015 个 zip 前缀，主模型用客户州字段，避免行放大。
- **导出**：CSV + JSON 指标 + SQLite（`olist_clean.db` 全量；`olist_clean_sample.db` 轻量样本）。

### 5.2 模型

| 模型 | 作用 | 关键参数/结果 |
|---|---|---|
| RFM 八分类 | 用户价值分层 | R/M 中位数（219 天 / R$107.78），F=1/2/3+；阈值敏感性 ARI=0.215 |
| 同期群留存 | 首购后衰减 | 14 个 cohort × M1—M6；M1=0.47%，M3=0.25%，M6=0.26% |
| SARIMAX | GMV 预测 | 5 个滚动起点、4 步向前；ARIMA(1,1,0)，滚动 MAPE 8.70%；黑五虚拟变量系数 R$356,358（p=0.0117） |
| K-Means | 分层稳健性 | log1p + 标准化；k=2 轮廓系数 0.717；与 RFM 的 ARI=0.037 |
| ABC/Pareto | 品类结构 | A 类 18 个品类贡献 81.29% 营收 |
| 漏斗/延迟 | 体验瓶颈 | 五星转化 59.17%；延迟低分率 52.85% vs 9.14% |

### 5.3 图表

- **12 张模板复现**：渐变柱形图、带均值柱形图、层叠柱形图、标注柱形图、蝴蝶图、数值百分比、平滑折线图、对比折线图、单值圆环图、仪表盘图、柱形折线图、滑珠图。
- **8 张业务模型图**：RFM 散点、RFM 占比、同期群热力图、SARIMAX 预测、帕累托/ABC、漏斗、K-Means 稳健性、延迟与评分。
- **1 张交互大屏静态预览**：与 Streamlit 页面同源数据，深色主题、5 KPI + 4 图 + 明细表。

全部图表 200 dpi、统一色板与中文字体，文件命名 `figNN_slug.png`，索引见 [`outputs/figures/index.md`](outputs/figures/index.md)。

---

## 6. 复现说明

- 全量数据，未抽样；K-Means 轮廓系数在 10,000 个随机样本上计算，`random_state=42`。
- 分析窗口 2017-01—2018-08（20 个完整月）；2016 年为冷启动期，2018-09/10 为截断月，均不进入月度模型。
- 预测训练集 2017-01—2018-04（16 个月），测试集 2018-05—2018-08（4 个月）；滚动起点 2017-12—2018-04。
- 所有随机过程固定 `random_state=42`；所有金额为巴西雷亚尔（R$）。
- 论文由 `scripts/07_build_paper.py` 自动生成，图表、表格、数字均来自 `outputs/tables/*.json|csv`。

---

## 7. 论文与交付物

| 交付物 | 路径 |
|---|---|
| 期末论文（Word） | [`docs/Olist电商高价值一次客分层、留存与GMV预测.docx`](docs/Olist电商高价值一次客分层、留存与GMV预测.docx) |
| 期末论文（PDF） | [`docs/Olist电商高价值一次客分层、留存与GMV预测.pdf`](docs/Olist电商高价值一次客分层、留存与GMV预测.pdf) |
| 数据合规声明 | [`docs/数据来源合规声明.md`](docs/数据来源合规声明.md) |
| 图表索引 | [`outputs/figures/index.md`](outputs/figures/index.md) |
| 交互大屏 | `streamlit run scripts/05_dashboard.py` |
| 一键复现 | `python run_all.py` |

论文正文约 3,900 字（含图表、表格与附录约 5,100 字），包含摘要、关键词、7 章正文、12 条参考文献、3 个附录；正文只展开 10 张关键图，其余 11 张集中在附录 C，合计 21 张图、5 张正文表。

---

## 8. AI 使用披露

本项目在代码实现、图表样式、论文结构梳理与文字润色过程中使用了 **DeepSeek（AI 编程与写作助手）**。关键提示词包括：

- “Olist 的 `customer_id` 与 `customer_unique_id` 对 RFM 分析有什么影响？”
- “如何用 5 个滚动起点、4 步向前回测选择 ARIMA 阶数？”
- “为商业数据分析论文设计 12 张模板复现图的版式与配色。”
- “如何用 python-docx 生成带页眉页脚、表题在上图题在下的课程论文？”

所有数据计算、图表生成、模型回测和论文数字均由作者在本地运行代码后核对；AI 输出仅作为参考，未直接伪造数据或结论。详细披露见论文 6.3 节。

---

## 9. 分工说明

本项目为个人独立完成（如为 1—2 人小组，请在此补充组员姓名与分工）：

- 数据获取与清洗：本人
- 模型与指标：本人
- 可视化与大屏：本人
- 论文撰写与排版：本人
- 仓库整理与复现：本人

---

## 10. 许可

- **代码**：MIT License（见 [`LICENSE`](LICENSE)）。
- **数据**：CC BY-NC-SA 4.0，版权归 Olist / Kaggle 原作者；本项目仅用于课程学习与非商业研究，原始 CSV 与本仓库一并公开仅供课程复核，禁止商业使用。
- **论文与图表**：作者保留署名权；引用请注明本仓库与数据源。
