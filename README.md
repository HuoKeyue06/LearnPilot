# TaskNest（拾序）

> 不只是记录待办，而是替你把计划「排得开、推得动」，还给你备好当天学习资料、随时答疑的 **个人执行 + 学习伴侣 Agent**。

- **文档版本**：v1.0（对应 PRD v1.3）
- **当前状态**：**P0 第一批已完成**（任务 CRUD / 状态流转 / 今日聚合接口 + 口令鉴权 + SQLite WAL，单测与冒烟测试通过）；第二批（飞书推送、定时器、run.py）与网页前端待开发
- **运行形态**：前期 **本地运行 / 本人自用**（电脑或局域网手机网页 + 飞书机器人）；稳定自用 ≥4 周并通过安全/性能门禁后，再逐步开放多用户。

---

## 1. 为什么做 TaskNest

很多目标模糊、不会估时、启动困难、容易一崩就放弃计划的人（包括开发者本人），缺的不是又一个打卡清单，而是：

1. **计划失真时能自动纠偏**：晚开始、任务超时、计划装不下时，自动把「最小可完成版本」和「后移方案」算好给你确认，硬截止任务绝不乱动。
2. **温和稳定的外部提醒**：早 08:00 推送今日必做与资料，晚 21:30 推送清单让你勾选复盘；有频控、不唠叨、不指责。
3. **懂你的学习路线与知识积累**：学习卡住时结合后续 AI 学习路线给出「不增加学习负担」的融合建议；平时能按当日计划推真实可用的学习资料（平台网址、书籍章节、视频），不懂随时问它，还能连你自己的笔记知识库。

### 核心产品底线（永不妥协）
- **计划自主权**：涉及学习路线、任务合并/替换/顺延的改动，**任何授权等级下都只出提案，必须用户确认才执行**。
- **学习负担守恒**：卡点融合后净学习时长 ≤ 原计划；资料建议用时计入原任务预算，绝不私自加新学习任务。
- **真实可信**：推荐链接必须来自真实搜索/预置/收藏来源并做可达性校验，严禁大模型编造 URL；引用个人笔记必须标注出处。
- **通知节制**：每日推送上限（默认 8 条）、静默时段（默认 23:00–07:00）、`dedupe_key` 数据库级防重发。
- **隐私本地优先**：个人笔记本地只读挂载，发给云端大模型仅限命中片段；日历只读不写回。

---

## 2. 功能路线图（按阶段实现，不提前跳步）

| 阶段 | 功能范围 | 状态 |
|---|---|---|
| **P0 可用闭环** | 任务录入与管理（含一句话录入）、08:00 简报、21:30 飞书清单勾选（双端同步）、重要事项提前提醒、逾期提醒、频控与幂等去重、访问口令鉴权、数据库备份 | 待开发 |
| **P1 智能纠偏** | 动态时间轴与五步溢出消解（硬截止保护→最小版本替换→低优后移→重排 diff 确认）、计划版本可回溯、估时校准（预估 vs 实际）、系统日历**只读**接入（避开课程/会议） | 未开始 |
| **P2 学习闭环 + 学习伴侣** | 未完成原因与周复盘、**AI 应用学习路线模板 + 通用路线融合引擎**（卡点最小解锁包、替换/吸收/重排序，净时长不增）、**学习资料包**（平台网址/书籍章节/B站与中国大学MOOC视频）、**上下文答疑**（网页 + 飞书私聊，引导式 + 20 分钟时间守护）、**个人知识库**（本地 Markdown 目录 + 单文件/粘贴过渡导入 + SQLite FTS5 检索）、**外部搜索**与网页正文提取、晚间未解疑问回收 | 未开始 |
| **稳定观察期** | 本人持续自用 ≥ 4 周；通过重启不丢任务、备份恢复、越权测试、压测与 LLM 成本护栏等 Release Gate | 门禁制 |
| **P3 开放多用户** | 注册登录、PostgreSQL + Alembic、严格 `user_id` 隔离、路线模板扩展开放、在线笔记连接器（如飞书文档）、隐私导出与注销、限流配额 | 门禁通过后启动 |

---

## 3. 技术栈（遵循：主流、成熟、合适）

| 层 | 选型 | 选它的原因 |
|---|---|---|
| 后端 | **Python 3.12 + FastAPI + Uvicorn** | 主流、类型提示友好、自带 `/docs` 接口调试页，AI 生态最完整 |
| 数据模型 | **SQLModel**（基于 SQLAlchemy 2.0 + Pydantic v2） | 一个类同时当数据表和接口结构，初学者少写一半重复代码 |
| 数据库 | **SQLite（WAL 模式）** → P3 切 PostgreSQL | 自用零运维、备份简单；ORM 抽象保证后期平迁 |
| 定时任务 | **APScheduler 3.x**（`SQLAlchemyJobStore` 持久化） | 进程内跑 cron、重启不丢任务，不需要 Redis/Celery |
| 飞书 | **企业自建应用 + 官方 `lark-oapi` 长连接（WebSocket）** | 官方 SDK、自带加密鉴权、**免公网 IP/域名/内网穿透**就能收卡片按钮回调与私聊消息 |
| 大模型 | **OpenAI Python SDK**（接 DeepSeek / Qwen 兼容接口）+ Pydantic 校验 | 国内直连稳定便宜，换模型只改 `.env`，不用 LangChain 黑盒 |
| 前端 | **原生 HTML + CSS + JavaScript**，由 FastAPI 托管 | 不用装 Node、不用学 Vue 打包，浏览器/手机直接打开即用 |
| 学习伴侣（P2） | **httpx + BeautifulSoup4**（搜索/网页读取）、**SQLite FTS5**（笔记检索） | 纯 Python 轻量方案，零额外服务 |
| 工具链 | **venv + pip**、**Ruff**（格式化/检查）、**pytest**（测试） | Python 自带环境管理 + 主流代码质量工具 |

> 更完整的技术选型理由、升级触发条件与目录演进说明，见 [`tasknest-architecture.md`](./tasknest-architecture.md)。

---

## 4. 架构速览

四层结构，所有入口（网页、飞书回调、定时器）都调同一批 `services/` 函数：

```text
网页 static/ ──HTTP──→ routers/ ──┐
飞书 App ←─长连接─→ feishu_bot.py ─┼──→ services/（任务/排程/简报/路线/资料/答疑）
定时器 scheduler ────────────────┘            │
                                      ┌──────┴───────┐
                                      ▼              ▼
                                SQLite 数据库    integrations/（飞书发送、LLM、搜索、网页、笔记读取）
```

分层红线：
- `routers/` 不写 SQL，只收参数和调 service；
- `services/` 不 import 飞书或大模型 SDK，只调 `integrations/` 里封装好的函数；
- `integrations/feishu.py` 只负责发消息、不 import service；飞书收事件统一由 `app/feishu_bot.py` 接收后再调 service，**永不循环导入**。

---

## 5. 快速开始（本地运行）

### 5.1 环境准备
- 安装 **Python 3.12**（3.11 也可）。
- 在项目根目录执行：

```bash
# Windows PowerShell（推荐）
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r requirements-dev.txt

# 如果使用 Git Bash，激活命令改为：source .venv/Scripts/activate
# macOS / Linux：python3 -m venv .venv && source .venv/bin/activate
```

### 5.2 飞书自建应用配置（约 10 分钟）
> 不要用「群自定义机器人 Webhook」（那种只能发消息，收不到按钮点击）。

1. 打开 [飞书开发者后台](https://open.feishu.cn/app) → **创建企业自建应用** → 在「应用能力」中启用 **机器人**。
2. **权限管理**开通：`im:message`（获取与发送单聊、群组消息）、`im:message:send_as_bot`（以应用身份发消息）。P2 做私聊答疑确保开启接收消息能力（订阅事件时会提示补权限）。
3. **事件与回调** → **订阅方式**：选择 **「使用长连接接收事件」**（无需公网地址！）。
   - 添加卡片回调：**`card.action.trigger`（卡片回传交互）**——必须使用**新版卡片按钮**（按钮配置 `behaviors: [{"type": "callback", "value": {...}}]`）。
   - 添加事件（P0 建议一并加上，用来自动获取你的 `open_id`）：**`im.message.receive_v1`（接收消息）**。
4. **凭证与基础信息**：复制 `App ID` 和 `App Secret` 备用。
5. **版本管理与发布**：创建版本并发布（企业自建应用管理员审批后生效；个人版飞书按页面指引发布）。
6. **绑定你自己的飞书账号**：启动服务后，在飞书搜索你的机器人并私聊发送一句「绑定」——机器人会自动把你的 `open_id` 存入设置，之后 08:00 / 21:30 就能准确私聊推给你。

### 5.3 配置 `.env`
复制 `.env.example` 为 `.env` 并填写。**当前第一批只读取以下 3 项**（飞书 / LLM 等配置项在后续批次启用）：

```dotenv
APP_ENV=dev
APP_PASSWORD=设置一个访问网页用的口令
DATABASE_URL=sqlite:///data/tasknest.db
```

后续批次将启用（现在填了也不会被读取）：

```dotenv
FEISHU_APP_ID=cli_xxxxxxxxxxxxxxxx
FEISHU_APP_SECRET=xxxxxxxxxxxxxxxxxxxxxxxx
FEISHU_WS_ENABLED=true

LLM_API_KEY=sk-xxxxxxxxxxxxxxxx
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat

# P2 学习伴侣（前期留空即可启动）
SEARCH_PROVIDER=
SEARCH_API_KEY=
KB_EXTRA_DIR=
```

> ⚠️ `.env` 包含密钥，已在 `.gitignore` 中忽略，**永远不要提交到 GitHub**。

### 5.4 启动与使用

```bash
# 当前第一批：只启动 Web 接口服务（run.py 一键启动在第二批实现）
.venv/Scripts/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# 开发调试可加 --reload（第二批接入飞书长连接后，reload 时须设 FEISHU_WS_ENABLED=false）
```

- **接口文档**：打开 `http://127.0.0.1:8000/docs`（Swagger 页面可直接试调）。
- **鉴权**：除 `/api/v1/health` 外，所有接口必须带请求头 `X-App-Token: <你的APP_PASSWORD>`。在 Swagger 里点右上角 Authorize 无法直接填自定义头，可用 curl 或后续网页前端自动携带。
- **手机访问**：手机与电脑连同一个 Wi-Fi，浏览器打开 `http://<电脑局域网IP>:8000/docs`（Windows 首次启动若弹防火墙提示，允许「专用网络」访问）。
- 网页前端（`app/static/`）在第一批后续任务中补齐，届时浏览器打开根路径即可使用。

### 5.5 测试、格式化与备份

```bash
.venv/Scripts/python -m pytest -q   # 跑单元测试（使用内存 SQLite，不影响真实数据）
.venv/Scripts/python -m ruff check .   # 代码问题检查
.venv/Scripts/python -m ruff format .  # 自动格式化代码
# python scripts/backup.py  安全备份（第三批实现）
```

---

## 6. 安全与运维注意事项（自用期就要遵守）

1. **公网安全**：自用期用局域网或飞书长连接最省心。上云后通过 Caddy 提供 HTTPS，安全组只开放 80/443，且网页/API 必须过 `APP_PASSWORD` 鉴权，绝不裸奔。
2. **严禁多开定时器与长连接**：`uvicorn` 只跑 1 个 worker（别开 `--workers 4`，否则定时任务会重复推送）；飞书长连接同时只在一台机器上跑（上云后停掉本地 `run.py` 或把本地 `FEISHU_WS_ENABLED` 设为 `false`）。
3. **飞书 3 秒超时**：卡片按钮回调只处理快速操作（改状态、更新卡片）；需要 LLM 生成的回答放到后台线程执行完再发新消息。
4. **数据库备份**：不要直接复制正在运行中的 `tasknest.db` 文件，用 `scripts/backup.py`（调用 SQLite 原生 backup API，保证数据一致性）。
5. **LLM 隐私**：任务敏感备注默认不外发；个人笔记在 P2 采用本地 FTS5 检索 + 命中片段限长注入，支持一键关闭。

---

## 7. 项目文档索引

| 文档 | 内容 | 适合什么时候看 |
|---|---|---|
| [`personal-agent-prd.md`](./personal-agent-prd.md) | **产品需求文档 PRD v1.3**：FR-01～FR-32、验收标准、业务规则、安全/性能需求、Release Gate | 不确定「该做什么功能、怎么算做完」时 |
| [`tasknest-architecture.md`](./tasknest-architecture.md) | **技术栈与轻量架构 v2.0**：选型理由、目录结构、模块分工、数据模型、代码规范 | 准备写新模块或调整结构前 |
| [`personal-agent-product-design.md`](./personal-agent-product-design.md) | 产品与技术详细设计：排程算法、路线融合算法、完整数据表、状态机与 API 概念设计 | 做 P1 重排、P2 路线融合算法细节时 |
| [`AGENTS.md`](./AGENTS.md) | **AI 编码助手工作守则**：产品硬约束、分层红线、命令、Definition of Done | 每次让 AI（含 WorkBuddy/Cursor 等）帮你写代码时 |

---

## 8. 后续规划与 Build in Public 记录点

本项目同时作为开发者的个人作品（目标：AI Agent / 后端实习）与 Build in Public 素材：
- 每个里程碑在 GitHub 持续提交（commit 信息写清实现了哪条 FR，附单测结果）。
- 可记录内容：「从只会基础 Python 到写出会动态重排的 Agent」「如何用 FTS5 + 大模型做低成本的私人学习伴侣」「为什么我不让大模型直接改我的计划」。
- 面试可讲的真实工程点：确定性排程引擎与 LLM 边界、持久化调度与幂等去重、长连接免公网回调、SSRF 防护、RAG 隐私最小化、多用户 `user_id` 隔离与 Release Gate。
