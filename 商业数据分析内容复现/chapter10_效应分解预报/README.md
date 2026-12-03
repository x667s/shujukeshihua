# 第10章 使用效应分解方法做预报（Python 迁移）

把教材中 WPS / PowerBI 的时间序列预测案例迁移为可运行的 Python 实验，核心思想是
**效应分解**：把序列拆成 趋势(T) + 季节(S) + 节日(H) + 随机(I)，先解释并剔除可解释效应，再预报。

## 实验脚本

| 脚本 | 数据 | 内容 |
| --- | --- | --- |
| `exp01_时间序列分解.py` | `data/AirPassengers.csv` | 1949-1960 共 144 个月航空客流。日期解析为月度 PeriodIndex；画原始与对数序列；12 个月中心移动平均估计趋势；对数域加法分解（等价原域乘法分解）并用 `statsmodels.seasonal_decompose` 交叉验证；计算 12 月季节指数。 |
| `exp02_效应分解预测.py` | `data/信用卡消费额_含节日.xlsx`、`data/信用卡消费额_去除节日.xlsx` | 2013-03 共 31 天日消费额。对照剔除节日前后序列；留出法对比 naive / seasonal-naive(7) / SARIMA 的 MAE、RMSE；用 `SARIMAX` 在对数域拟合小阶数 (1,1,1)(0,0,1,7)，预测未来 14 天并给出 95% 置信区间。 |

## 数据来源

- `AirPassengers.csv`：字段 `DATE`(如 1/1/1949)、`AIR`(客流数)、`ln_AIR`。
- `信用卡消费额_含节日.xlsx`：sheet `pos`，`date`/`amount`（原始 POS 金额，含节日尖峰）。
- `信用卡消费额_去除节日.xlsx`：`日期`/`信用卡消费额`（已剔除节日效应的归一化序列）。

## 关键方法说明

- **乘法模型 vs 加法模型**：航空客流波动幅度随水平增大，属于乘法模型 `Y=T×S×I`；
  取对数后 `log Y = log T + log S + log I` 变成加法，方差稳定，便于线性建模。
- **SARIMA 数值稳定**：序列仅 31 天，采用小阶数 + 对数变换 + `enforce_stationarity/invertibility`，
  并内置候选阶数回退，全程无警告、秒级完成。
- 测试集上 seasonal-naive(周) 常优于 SARIMA，说明短序列中强周期性 Basline 很有竞争力。

## 输出（`outputs/`）

- 分解结果、季节指数、模型对比、未来预测等 CSV。
- 原始/对数序列、分解多面板、月份季节因子、节日效应对照、测试集预测对比、未来预测等 PNG。

运行：在任意目录执行 `python exp01_时间序列分解.py` / `python exp02_效应分解预测.py`（依赖位于仓库根目录 `common/`）。
