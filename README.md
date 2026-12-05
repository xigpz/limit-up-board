# 🔥 A股涨停板复盘助手

一个**零依赖、免 key、一条命令跑起来**的本地小工具：收盘后（盘中也行）打开网页，
当天涨停梯队、炸板、跌停、行业分布一屏看完。

![Python](https://img.shields.io/badge/Python-3.8+-blue) ![License](https://img.shields.io/badge/License-MIT-green) ![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)

## 功能

- **情绪温度**：涨停 / 跌停 / 炸板家数、炸板率、最高连板，五个数看懂今天市场情绪
- **连板梯队**：按连板数分组展示，龙头梯队一目了然
- **涨停明细**：现价、涨幅、首封时间、封单资金、成交额、换手率、炸板次数、所属行业
- **炸板明细**：冲板失败的股票单独成表，复盘亏钱效应必备
- **行业分布**：涨停股按行业计数 Top10，看资金今天抱团哪个方向
- **历史日期切换**：任意交易日都能回看
- **三大指数**：上证 / 深成 / 创业板当日涨跌幅

## 实测数据（2026-12-04 收盘，真实接口拉取）

| 指标 | 数值 |
|---|---|
| 涨停家数 | 37 |
| 炸板家数 | 27 |
| 跌停家数 | 57 |
| 炸板率 | 42.2% |
| 最高连板 | 3（华映科技、大唐电信、格尔软件） |

## 快速开始

```bash
git clone https://github.com/xigpz/limit-up-board.git
cd limit-up-board
python3 app.py
```

浏览器打开 http://127.0.0.1:8765 即可。就这么简单——**不需要 pip install 任何东西**，只用 Python 标准库。

可选参数：`python3 app.py --port 9000` 换端口。

## 数据来源

| 数据 | 来源 |
|---|---|
| 涨停池 / 炸板池 / 跌停池 | 东方财富公开接口 |
| 指数行情 | 东方财富 / 新浪 / 腾讯（多源兜底） |

均为公开接口，免注册、免 key。当日数据缓存 60 秒，避免频繁请求。

## 项目结构

```
limit-up-board/
├── app.py            # 后端：数据拉取 + 接口 + 静态服务（仅标准库）
├── static/
│   └── index.html    # 前端单页（原生 JS，无框架）
├── LICENSE
└── README.md
```

## 同系列

- [dragon-tiger-board](https://github.com/xigpz/dragon-tiger-board) — A股龙虎榜复盘
- [market-temperature](https://github.com/xigpz/market-temperature) — A股市场温度计
- [sector-radar](https://github.com/xigpz/sector-radar) — A股板块轮动雷达
- [ashare-screener](https://github.com/xigpz/ashare-screener) — A股简易选股器

## 路线图

- [ ] 昨日涨停今日表现（晋级率 / 昨日连板溢价）
- [ ] 情绪温度历史曲线（近 20 个交易日）
- [ ] 龙虎榜数据接入
- [ ] Docker 一键部署

有想要的功能欢迎提 Issue，也欢迎 PR。

## 免责声明

本工具仅作盘后复盘与数据整理，数据来自第三方公开接口，不保证实时性与准确性，
**不构成任何投资建议**。股市有风险，入市需谨慎。

## License

MIT
