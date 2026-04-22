# 🍺 BrewBack — 精酿酒吧 AI 用户召回系统

> 用 AI 找回久未露面的老顾客，像老朋友一样给他们发一条私信。

![Python](https://img.shields.io/badge/Python-3.11+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-red)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

## 项目背景

Hops & Echo 是一家虚构的精酿酒吧。本项目模拟了一套完整的 AI 增长工具链：

- 识别「流失风险」顾客（超过 14 天未到访）
- 根据消费画像自动分配触达策略
- 调用智谱 AI（GLM-4）生成个性化问候文案
- 通过可视化看板监控活动 ROI

---

## 技术栈

| 层级 | 技术 |
|---|---|
| 后端 API | FastAPI + SQLAlchemy + SQLite |
| AI 文案生成 | 智谱 AI GLM-4（`zhipuai` SDK） |
| 数据看板 | Streamlit + Plotly |
| 数据模拟 | 50 位 Mock 用户，2200+ 订单记录 |

---

## 项目结构

```
brewback/
├── app/
│   ├── database.py        # SQLAlchemy 引擎 + Session
│   ├── models.py          # User / Order / CampaignResult ORM 模型
│   ├── churn.py           # 流失检测 + 策略决策矩阵
│   ├── analytics.py       # 转化率 / ROI 计算
│   ├── outreach_agent.py  # 智谱 AI OutreachAgent（含 MockLLM 回退）
│   └── main.py            # FastAPI 路由
├── seed.py                # Mock 数据生成器
├── simulate_campaign.py   # 活动仿真（Bernoulli 模拟）
├── dashboard.py           # Streamlit 可视化看板
├── requirements.txt
└── .env                   # 本地环境变量（不上传）
```

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API Key

在项目根目录创建 `.env` 文件：

```
ZHIPUAI_API_KEY=你的智谱AI密钥
```

> 没有 Key 时系统自动回退到 MockLLM，所有功能正常运行，文案前会带 `[Mock]` 标记。

### 3. 初始化数据库并生成 Mock 数据

```bash
python seed.py
python simulate_campaign.py
```

### 4. 启动后端 API

```powershell
# PowerShell
$env:ZHIPUAI_API_KEY = "你的密钥"
uvicorn app.main:app --reload
```

API 文档：`http://localhost:8000/docs`

### 5. 启动看板

```bash
streamlit run dashboard.py
```

看板地址：`http://localhost:8501`

---

## 用户画像 & 策略矩阵

| 画像 | 主饮风格 | 触达策略 | 核心逻辑 |
|---|---|---|---|
| IPA Purist | IPA | 新品预警 | 靠风味吸引，不打折 |
| Barrel-Aged Whale | Stout | 尊享体验 | 珍稀酒款私享邀请，强调稀缺感 |
| Lager Loyalist | Lager | 频次奖励 | 买二赠一券，频次驱动 |
| Explorer | Sour | 探索优惠 | 推荐冷门风格 + 首次体验折扣 |

---

## API 端点一览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/users` | 所有用户列表 |
| GET | `/users/{id}` | 单个用户 + 订单历史 |
| GET | `/segments` | 各分群人数统计 |
| GET | `/churn/at-risk` | 流失风险用户 + 策略 |
| GET | `/churn/strategy-matrix` | 策略决策矩阵 |
| GET | `/campaigns/results` | 仿真活动原始数据 |
| GET | `/campaigns/analytics` | 转化率 / 核销率 / ROI |
| GET | `/campaigns/messages` | AI 生成的个性化文案（支持 `?limit=N`） |
| GET | `/campaigns/messages/{id}` | 单个用户文案预览 |

---

## 看板预览

**区块一 · 整体活动概览**
四张核心指标卡片：总触达用户数 / 整体转化率 / 优惠券核销率 / 7日回访率

**区块二 · 分策略 ROI 对比**
各策略转化率柱状图 + ROI 柱状图 + 明细数据表

**区块三 · Agent 触达消息预览**
每位流失用户的个性化文案卡片，含策略推理（可折叠），支持按画像类型筛选

---

## Roadmap

- [x] Step 1 — FastAPI 后端 + SQLite 数据层
- [x] Step 2 — 流失检测、策略矩阵、活动仿真
- [x] Step 3 — 智谱 AI GLM-4 个性化文案生成
- [x] Step 4 — Streamlit ROI 看板

### 计划中

- [ ] **一键发送短信** — 在看板区块三每张文案卡片后增加「发送」按钮，对接阿里云 / 腾讯云短信 API，后端记录发送状态防止重复触达，真实环境下可直接将 AI 生成文案推送至顾客手机。

---

## License

[MIT](LICENSE) © 2026 Zhiwei Wang
