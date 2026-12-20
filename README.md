# MacroDash · ETF 宏观风控仪表盘

给长期持有 QQQ / SPY 等宽基指数 ETF 的投资者用的风险仪表盘。它每天从 FRED 拉取 7 个宏观指标，按 6 个维度打分，综合判定为三种状态，并给出对应的仓位纪律：

| 状态 | 含义 | 规则（默认） |
|---|---|---|
| 🟢 绿灯 · 常态期 | 宏观压力有限 | 无红色维度，且黄色维度不超过 1 个 |
| 🟡 黄灯 · 警示期 | 单个或多个压力苗头 | ≥2 个维度黄色及以上，或有 1 个维度红色 |
| 🔴 红灯 · 防御/共振期 | 多项跨维度指标共振恶化 | ≥2 个维度红色；或 ≥4 个维度黄色及以上，且信用或就业为红色 |

状态变差立即生效；变好需要连续 2 次刷新都确认，以防信号来回跳。

> 本工具只是风险纪律的辅助，**不构成投资建议**，也不用于短期择时。

## 指标

| 维度 | 指标（FRED） | 🟡 | 🔴 |
|---|---|---|---|
| 信用 | 高收益债利差 `BAMLH0A0HYM2` | ≥4.5%，或 3 个月走阔 ≥100bp | ≥6.0%，或 3 个月走阔 ≥200bp |
| 收益率曲线 | 10年-3个月 `T10Y3M` | 倒挂中，或近 24 个月倒挂后转正 | 倒挂后转正，且较 6 个月低点回升 ≥75bp |
| 就业 | 萨姆规则 `SAHMREALTIME` | ≥0.30 | ≥0.50 |
| 就业 | 初请失业金 `ICSA`（4 周均值较 52 周低点） | ≥+15% | ≥+30% |
| 实际利率 | 10年期 TIPS `DFII10`（6 个月变化） | ≥+75bp | ≥+125bp |
| 通胀 | 核心 PCE 同比 `PCEPILFE` | ≥2.75% | >3.5% |
| 金融条件 | `NFCI` | ≥−0.20，或 3 个月上升 ≥0.25 | >0 |

每个维度取它所含指标中最差的分数。数据过期或获取失败的指标不参与判定，页面上会标注出来。

ISM PMI、EPS 修正、CAPE 没有免费 API，MVP 暂不纳入。

## 本地运行

```bash
pip install -e ".[dev]"
pytest -q

# 离线演示（使用合成的 fixtures 数据，结果为黄灯场景）
python -m macrodash.refresh --fixtures tests/fixtures

# 实时数据（需要 FRED_API_KEY；不设置时会尝试 FRED 公开的 CSV 下载，但它经常对脚本返回 403）
export FRED_API_KEY=xxxx
python -m macrodash.refresh

# 查看页面
python -m http.server -d site 8000   # 打开 http://localhost:8000
```

## 部署到 GitHub Pages

1. 把本仓库推送到 GitHub。
2. 进入仓库 **Settings → Pages**，把 **Source** 设为 **GitHub Actions**。
3. 在 [fred.stlouisfed.org](https://fred.stlouisfed.org/docs/api/api_key.html) 免费申请一个 API Key，然后在 **Settings → Secrets and variables → Actions** 里添加 `FRED_API_KEY`。
4. 在 **Actions → Refresh dashboard** 里点 **Run workflow**，手动跑一次。

之后每个工作日 22:00 UTC 会自动刷新。每次运行会读取上一次发布的 `snapshot.json`，接续状态历史，用于防跳变和回补计数。

如果某个序列获取失败，只有这一项会被标记为过期，其余照常判定。如果所有序列都失败，本次运行会报错，并且不会发布，页面继续显示上一次的结果。

## 调整参数

所有阈值、综合规则、过期天数、目标配置（默认 70/30，防御下限 55%）和操作文案都在 [`config.yaml`](config.yaml) 里。改完提交即可，push 会触发重新发布，不需要改代码。

## 结构

```
config.yaml            阈值 / 规则 / 文案
macrodash/fred.py      FRED 数据获取（API 或 CSV）
macrodash/indicators.py  衍生计算（变化值、同比、52 周低点、倒挂标记）
macrodash/scoring.py   单项评分
macrodash/composite.py 综合判定、防跳变、回补进度
macrodash/refresh.py   命令行入口，输出 site/snapshot.json
site/                  静态页面（纯 HTML/JS，只负责展示）
```
