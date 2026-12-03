# Excel 数据可视化 —— Python 实现

将《Excel数据可视化——从图表到数据大屏》（清华·郭宏远）**第 3 章「动态图表」**与
**第 4 章「可视化看板」**的全部案例，从 Excel（控件 + 公式 + 悬浮图表）迁移为
**Python 数据驱动绘图**的独立实验仓库。

> 本仓库由 `E:/workBy/商业数据分析实现` 中的对应章节整理而来，自包含，可独立运行与上传。

---

## 一、目录结构

```
数据可视化实现/
├── README.md                          # 本文件
├── requirements.txt                   # Python 依赖
├── run_all.py                         # 一键运行全部实验（9 个）
├── common/
│   ├── __init__.py
│   ├── utils.py                       # 通用工具（字体/读数据/保存）
│   └── viz_style.py                   # 深色大屏样式 + 环形图/渐变/GIF 合成
├── excel_visualization_ch03_动态图表/ # 第 3 章：7 个动态图表
│   ├── data/                          # 源数据（第三章 动态图表.xlsm）
│   ├── outputs/                       # PNG + 动态 GIF
│   ├── exp01~exp07_*.py
│   ├── viz_data.py                    # 数据访问层
│   ├── run_all.py
│   └── README.md
└── excel_visualization_ch04_看板/     # 第 4 章：2 个数据大屏
    ├── data/                          # 源数据（HR 看板 + 销售看板 xlsx）
    ├── outputs/                       # 大屏 PNG + 指标 CSV + 月份切换 GIF
    ├── exp01, exp02_*.py
    ├── viz_data.py                    # 聚合/指标计算层
    ├── run_all.py
    └── README.md
```

## 二、实验清单（9 个）

### 第 3 章 · 动态图表（7 个）

| 脚本 | 图表 | Excel 控件 / 公式 → Python 迁移 |
|---|---|---|
| exp01_动态柱形图.py | 动态柱形图 | J3 调节钮 / INDEX+VLOOKUP → `render(k)` |
| exp02_动态跑道图.py | 动态跑道图 | 组合框 / VLOOKUP+MATCH+占位 → 同心半环 |
| exp03_动态南丁格尔圆环图.py | 玫瑰圆环图 | I3 选周期 / HLOOKUP → 6 层同心玫瑰环 |
| exp04_动态组合图.py | 柱形+折线组合图 | 3 个复选框 / IF 隐藏系列 → flags 开关 |
| exp05_透视表切片器.py | 切片器联动图 | 部门切片器 / 平均透视 → 筛选+groupby |
| exp06_VBA动态玉玦图.py | 动态玉玦图 | VBA 改 H3 / VLOOKUP+占位 → 同心玉玦 |
| exp07_动态滑珠图.py | 滑珠/哑铃图 | 选项+组合框 / IF 双分支 → 双视角滑动 |

### 第 4 章 · 可视化看板（2 个）

| 脚本 | 看板 | 内容 |
|---|---|---|
| exp01_人力资源可视化看板.py | HR 看板 | 1470 人明细 → 6 图（年龄/婚姻/性别/学历/部门/入转调）+ KPI 卡 |
| exp02_销售数据大屏.py | 销售大屏 | 8564 行销售 + 48 行成本 → 11 图 + 月份控件联动 |

## 三、数据核对结论

- 第 3 章实验 5：切片器=市场拓展时各学历平均月收入与 Excel 缓存误差 **< 0.0005**。
- 第 4 章销售大屏：9 月 5 项 KPI（成本 929.25 / 销量 751 / 销售额 134.29 万 /
  利润额 16.37 万 / 利润率 12.19%）与 Excel 缓存 **误差为 0**。
- 第 4 章 HR 看板：发现并修正源文件一处公式笔误（K24/K25 交叉引用导致
  “专科以下/专科”标反），Python 按明细聚合给出正确值（170 / 282），详见章节 README。

## 四、运行环境与复现

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 一键运行全部 9 个实验（在仓库根目录）
python run_all.py

# 或分章运行
cd excel_visualization_ch03_动态图表 && python run_all.py
cd excel_visualization_ch04_看板 && python run_all.py
```

- Python 3.10+（开发环境 3.13）
- 依赖：pandas / numpy / matplotlib / openpyxl / Pillow
- 中文字体：自动使用微软雅黑 / 黑体
- 源数据已随仓库提供（在各自 `data/` 目录），克隆后无需额外下载即可运行
- 所有图表输出到各自章节的 `outputs/`，含静态 PNG 与还原 Excel 动态效果的 GIF

## 五、上传说明

实验内容已完成并经本地验证，等待确认后上传至 GitHub / Gitee 个人开源仓库。上传前请确认：

1. 9 个脚本均可运行、数据核对无误（已验证 9/9 通过）；
2. Git 用户信息已配置（`git config user.name` / `user.email`）；
3. 远程仓库地址与访问凭证（HTTPS token 或 SSH key）已就绪。
