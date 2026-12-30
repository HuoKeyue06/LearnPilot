# TaskNest（拾序）技术栈与轻量架构设计

> 版本 v2.0 ｜ 2026-12-30 ｜ 对应 **PRD v1.3**（含学习伴侣 FR-27～FR-32）
> 开发者背景：目前只掌握基础 Python 语法（变量、循环、函数、字典、类基础）
> 项目目标：**本地一条命令跑起来 → 后期平滑上云 → 多用户开放前过安全与性能门禁**
> 核心原则：**选主流的、选成熟的、选合适的（不杀鸡用牛刀）；先自用跑通，架构不欠账**

---

## 1. 技术栈定稿（现在用什么、为什么、什么时候才换）

### 1.1 全栈选型总表

| 层 | 定稿选型 | 遵循「主流 / 成熟 / 合适」的理由 | 明确不选（及原因） | 升级触发条件 |
|---|---|---|---|---|
| 语言与版本 | **Python 3.11 / 3.12**（推荐 3.12） | 兼容所有下列成熟库，AI 生态最好 | Python 3.13 极新（个别 C 扩展滞后） | 不随大版本追新，稳定为主 |
| 后端框架 | **FastAPI + Uvicorn** | AI 后端事实标准；类型提示驱动；自带 Swagger 文档（`/docs`）方便调试 | Django（自带 admin/模板用不上、偏重）；Flask（类型与数据校验需手拼） | 不换框架，长期适用 |
| 数据模型与 ORM | **SQLModel（≥0.0.22，底层 SQLAlchemy 2.0）** | 一个 class 同时定义「数据库表 + 数据字段」，少写一半重复代码 | SQLAlchemy 原生 + Pydantic 两套类手写映射（初学者负担翻倍） | 复杂查询直接借用底层 SQLAlchemy `Session` 写法，无需换库 |
| 参数与配置 | **Pydantic v2 + python-dotenv** | 配置集中校验，`.env` 一行读取；LLM 结构化输出校验一把抓 | pydantic-settings 额外依赖（python-dotenv + 常量函数更直白） | 配置项超 30 个再换 pydantic-settings |
| 数据库 | **SQLite（WAL 模式）→ PostgreSQL** | 单人自用零运维、单文件易备份；WAL 模式读写互不阻塞 | 自用期直接上 PostgreSQL/MySQL（多养一个数据库进程，收益为 0） | **准备邀请外部用户注册（P3 门禁）时切 PostgreSQL** |
| 表结构迁移 | 自用期 **`SQLModel.metadata.create_all()` + 简单加列脚本** → **Alembic** | 起步不用背 Alembic 命令；新建表启动自动创建 | 手工连进 SQLite 乱改线上表 | 进入 P3 多用户 / 切 PostgreSQL 前引入 Alembic |
| 定时调度 | **APScheduler 3.11.x（注意锁 3.x，不用 4.x 预览版）+ `SQLAlchemyJobStore`** | 嵌进 Python 进程即可跑 cron，任务持久化到 SQLite，重启不丢 08:00 / 21:30 任务 | Celery Beat（需额外部署 Redis + worker）；Airflow（数据管道工具，严重超配） | 定时任务跨机器分片时再上独立调度器 |
| 飞书集成 | **企业自建应用 + 官方 SDK `lark-oapi`（长连接 WebSocket 模式）** | 官方维护；5 分钟接通卡片按钮回调与私聊消息；**免公网 IP、免域名、免内网穿透**，SDK 内置加密鉴权 | 群自定义 Webhook 机器人（**只能发消息，收不到按钮点击回调**） | 后端多实例水平扩展时改 HTTPS Webhook 回调 |
| LLM 接入 | **`openai` 官方 Python SDK（接 DeepSeek / 通义 Qwen 等兼容接口）+ Pydantic 校验** | 接口兼容已成国内主流，换模型只改 `base_url` / `api_key` / `model`；透明可控、易调试 | LangChain / LlamaIndex（黑盒封装多，出错难排查；本项目的 LLM 调用很聚焦，不需要） | P2 做复杂工具规划时手写几十行 **Tool Calling（Function Calling）循环** |
| 外部搜索 | **可插拔 `SearchProvider` + `httpx`**（如博查 / Tavily / Bing API，任选其一） | 官方 JSON API 稳定返回真实 URL，天然防幻觉；httpx 轻量好用 | 自写爬虫硬抓搜索引擎结果页（反爬严重、易封号、维护成本高） | 供应商涨价或限流时换实现类即可 |
| 网页正文提取 | **`httpx`（带 SSRF 防护）+ BeautifulSoup4（`beautifulsoup4`）** | 轻量纯 Python，提取网页正文文本够用 | Playwright / Selenium 无头浏览器抓文章（重、慢、吃内存） | 必须渲染 JS 才能读的页面直接放弃或给搜索词，不上浏览器 |
| 个人知识库检索 | **本地 Markdown 只读读取 + SQLite FTS5 全文检索**（Python 自带 sqlite3 支持） | 零额外服务、毫秒级响应、不花 Embedding 钱；兼容用户日后整理的笔记目录 | 一上来搭 Milvus/Qdrant 向量数据库 + 全文 Embedding | FTS5 召回不足时再叠加 `sqlite-vec` 或本地/在线 Embedding |
| 前端（P0–P2 自用） | **原生 HTML + CSS + JavaScript（Fetch API）**，由 FastAPI `StaticFiles` 直接托管 | **不用装 Node/npm、不用学 Vue 与打包链**，改完刷新浏览器即生效；3~5 个页面完全够用 | Vue/React + Vite 构建链（对只会基础 Python 的人起步劝退）；uni-app 小程序（订阅消息受限） | 页面交互复杂到原生 JS 难维护时（如 P3 后）再单开 Vue 3 + Element Plus 前端工程，后端接口不动 |
| 包管理与环境 | **标准库 `venv` + `pip` + `requirements.txt`** | Python 自带、无需额外装工具，Windows 上最不容易踩坑 | 强制 `uv` / Poetry（好用但初学者要多配一步；熟练后可随时换 uv） | 熟悉后可无痛迁移到 `uv` |
| 代码质量与测试 | **Ruff**（lint + format）+ **pytest** + **SQLite 临时内存库测试** | Astral 系主流标配，一条命令自动排版和查错 | 手工维护格式；追求 100% 覆盖率硬凑测试 | 长期坚持 |
| 本地/云端部署 | 本地：**`python run.py` 一键启动**（或局域网直连手机）<br>云端：**2C2G Linux 云服务器 + Caddy（自动 HTTPS）+ systemd（守护单进程）** | 一台轻量机跑全部；systemd 崩了自动拉起；Caddy 自动申请续期 SSL 证书 | Docker Compose 编排多服务（初期非必需；想练可后续补 Dockerfile） | 多用户规模化后再考虑容器化与多实例 |

### 1.2 为初学者主动砍掉的复杂度（重要原则）

1. **以普通 `def`（同步函数）为主**：FastAPI 对 `def` 接口会自动放到线程池执行，定时任务、飞书回调也直接调普通函数。除特定 SDK 要求外，**不强行写 `async/await`**，避免被协程、事件循环和跨线程桥接卡住。
2. **不绕 Repository 抽象层**：P0–P2 在 `services/` 里直接用 SQLModel 的 `session.exec(select(...))` 查库；所有业务查询**必须带上 `user_id` 条件**（写成 `services/` 内部 3~4 个固定查询辅助函数）。P3 前再把公共查询收口到 `repositories.py`。
3. **P0 只建 5 张表**，P1/P2 的表等到对应阶段再写进 `models.py`（SQLModel `create_all` 对已有表不会重建，只会补建缺的新表）。
4. **外部回调与 Web 服务解耦（关键改进，彻底解决循环导入）**：
   - `app/integrations/feishu.py` **只管发消息/发卡片**，不 import 任何 service。
   - `app/feishu_bot.py`（独立入口，可被 `run.py` 在独立线程中启动）**负责收长连接事件**（卡片按钮回调、私聊消息），把事件翻译成对 `services/` 的调用。
   - 依赖箭头严格单向：`feishu_bot.py` → `services/` → `integrations/feishu.py`，**零循环导入**。

---

## 2. 整体架构与运行进程模型

### 2.1 逻辑架构（三条入口汇到一个业务大脑）

```mermaid
flowchart TD
  U[浏览器 / 手机 PWA 页面<br/>app/static/*.html+js] -->|HTTP /api/v1 + 访问口令| R[routers/ 接口层<br/>只收参、鉴权、调 service]
  F[飞书 App<br/>卡片按钮 / 私聊提问] <-->|lark-oapi 长连接 WebSocket| B[feishu_bot.py 接收端<br/>3秒内响应，调用 service]
  J[jobs.py 定时触发<br/>APScheduler 3.x + SQLite JobStore] --> S

  R --> S[services/ 业务层<br/>普通 Python 函数：任务 / 排程 / 简报 / 复盘 / 路线 / 资料 / 答疑]
  B --> S
  S --> D[(SQLite 数据库<br/>tasknest.db · WAL 模式)]
  S --> I[integrations/ 外部适配层]
  I --> FAPI[飞书开放平台<br/>发卡片与消息]
  I --> LLM[LLM OpenAI 兼容 API<br/>解析 / 答疑 / 解释]
  I --> SE[SearchProvider + 网页读取<br/>真实 URL + SSRF 防护]
  I --> KB[本地 Markdown 只读 + FTS5<br/>个人笔记片段检索]
  S --> CAL[integrations/calendar.py<br/>P1 系统日历只读]
```

**一条贯穿始终的黄金规则**：
> 网页点「完成」、飞书卡片点「完成」、定时器触发提醒，最终都调用 `services/task_service.py` 里的**同一个函数**。业务规则只写一遍，多端天然同步。

### 2.2 进程与线程怎么跑（初学者最容易踩坑的地方）

- **Web 服务（Uvicorn）**：处理浏览器请求，FastAPI 会把 `def` 接口放到线程池跑，每个请求独立拿一个数据库 `Session`。
- **定时调度器（APScheduler）**：在 Web 进程内以 `BackgroundScheduler` 启动，`SQLAlchemyJobStore` 把任务持久化到 SQLite；`uvicorn` **只能单进程运行（`workers=1`）**，开多个 worker 会导致 08:00 / 21:30 被每个 worker 各发一遍！
- **飞书长连接（`lark-oapi` WS Client）**：SDK 的 `client.start()` 是阻塞式长驻循环。统一由 `run.py` 放在**守护线程（daemon thread）**里随主程序启动；生产环境（或加 `--reload` 开发时）注意：
  - 飞书长连接是**集群分流模式（非广播）**：同一应用在多台机器、或一个机器开两个客户端同时挂着，回调会随机跑到其中一个！
  - **因此铁律**：正式使用时只有一台机器跑接收端；本地开发如果开 `--reload`（文件一变自动重启，会派生多个子进程），必须设环境变量 `FEISHU_WS_ENABLED=false` 把长连接关掉，单独用另一个终端跑 `python -m app.feishu_bot`。
- **长耗时任务（LLM 答疑、资料生成）不进卡片回调主线程干等**：飞书回调要求 **3 秒内返回**。按钮回调里只做「快速改状态 / 写入待处理记录」，立即返回；需要 LLM 生成答案的，直接 `threading.Thread(target=..., daemon=True).start()` 起一个普通后台线程异步算完后再发新消息（P2 量小用标准库 `threading` 就够，不必上 Celery/Redis）。

---

## 3. 完整项目目录结构（含 P0–P3 演进位置）

> 说明：带 `★` 的是 **P0 第一批就要写**的文件；标 `[P1]` / `[P2]` / `[P3]` 的**到对应阶段再新建**，不要提前建一堆空文件把自己看晕。

```text
tasknest/
├── .env                        # ★ 密钥、访问口令（绝不提交 Git）
├── .env.example                # ★ 脱敏的配置模板（可以提交 Git，告诉别人要填什么）
├── .gitignore                  # ★ 忽略 .env、*.db、__pycache__/、.venv/
├── requirements.txt            # ★ 运行依赖清单（pip install -r requirements.txt）
├── requirements-dev.txt        # ★ 开发依赖（pytest、ruff）
├── pyproject.toml              # Ruff 的简单配置（可选，10 行）
├── README.md                   # ★ 给人看：项目介绍、环境搭建、怎么启动、常见问题
├── AGENTS.md                   # ★ 给 AI 编程助手看：架构红线、编码规范、验收命令
├── run.py                      # ★ 一键启动入口（启动 FastAPI + 定时器 + 飞书长连接守护线程）
├── app/
│   ├── __init__.py
│   ├── main.py                 # ★ FastAPI 组装、生命周期里启动调度器、挂载 static、注册路由与异常处理
│   ├── config.py               # ★ 集中读取 .env 并提供常量配置（任何地方不许散落 os.getenv）
│   ├── db.py                   # ★ engine（check_same_thread=False + WAL）、init_db、get_session
│   ├── models.py               # ★ 数据表定义（SQLModel）+ 状态字符串常量
│   ├── constants.py            # ★ 状态/优先级/事件类型常量（避免手写错字符串）
│   ├── deps.py                 # ★ get_current_user_id()（自用期返回 "local-user"）、verify_app_password()
│   ├── feishu_bot.py           # ★ 飞书长连接接收端：卡片按钮回调 + 私聊消息（只翻译事件、调 service，3秒内返回）
│   ├── scheduler.py            # ★ 配置 BackgroundScheduler + SQLAlchemyJobStore（只配置不写业务）
│   ├── jobs.py                 # ★ 定时任务薄封装：try/except 记日志 + 调 service（08:00/21:30/15分钟扫描）
│   │
│   ├── routers/                # 【接口层】HTTP 进 → 调 service → JSON 出，不写 SQL 和业务规则
│   │   ├── __init__.py
│   │   ├── tasks.py            # ★ /api/v1/tasks 增删改查、开始、完成、缩小版、顺延
│   │   ├── plans.py            # ★ /api/v1/plans/today 今日聚合简报、/recompute 重排（P1）
│   │   ├── settings.py         # ★ /api/v1/settings 偏好设置、测试飞书推送、备份触发
│   │   ├── reviews.py          # [P2] 晚间复盘与周统计接口
│   │   ├── calendar.py         # [P1] 日历只读授权与断开
│   │   ├── roadmaps.py         # [P2] 学习路线、卡点标记、融合提案确认入口
│   │   ├── learning.py         # [P2] 学习资料包、答疑会话与消息、存成笔记
│   │   └── kb.py               # [P2] 个人知识库文件导入/挂载、索引、测试检索
│   │
│   ├── services/               # 【业务层】纯业务大脑，禁止 import lark / openai SDK
│   │   ├── __init__.py
│   │   ├── task_service.py     # ★ 任务 CRUD、状态流转、写 task_events、调用排程评估
│   │   ├── planner.py          # ★ 排程与时间轴纯函数（不收 session、不改数据库！P1 扩展五步溢出）
│   │   ├── brief.py            # ★ 组装 08:00 简报 / 21:30 清单、频控与 dedupe_key 防重发、发飞书
│   │   ├── review_service.py   # [P2] 未完成原因、复盘统计、明日草案
│   │   ├── roadmap.py          # [P2] 路线依赖检查、卡点诊断编排、融合提案生成（强制用户确认）
│   │   ├── materials.py        # [P2] 资料包流水线：真实来源池 → URL 校验 → 预算裁剪（FR-27）
│   │   ├── tutor.py            # [P2] 答疑编排：上下文装配、调用 LLM/搜索/笔记、时间守护（FR-28）
│   │   └── kb_service.py       # [P2] 笔记导入/切块、FTS5 索引维护、检索片段截断（FR-29）
│   │
│   ├── integrations/           # 【外部适配层】第三方 SDK / 网络请求只允许出现在这里
│   │   ├── __init__.py
│   │   ├── feishu.py           # ★ 纯发送函数：send_card()、send_text()、update_card()（不调业务！）
│   │   ├── llm.py              # ★ call_llm_json()、call_llm_chat()：超时、重试、Pydantic 校验、规则兜底
│   │   ├── calendar.py         # [P1] 系统日历只读适配（ICS 订阅或飞书日历只读 API）
│   │   ├── search.py           # [P2] SearchProvider 接口 + 具体搜索 API 实现（博查/Tavily等）
│   │   ├── webfetch.py         # [P2] 公网网页抓取 + SSRF 拦截 + BeautifulSoup 正文纯文本提取
│   │   ├── urlcheck.py         # [P2] 资料 URL 可达性 HEAD/GET 检查与「平台链接+搜索词」降级生成
│   │   └── kb_reader.py        # [P2] 本地 Markdown 文件只读遍历、按标题切块（不写原文件）
│   │
│   └── static/                 # 【前端】原生 HTML/CSS/JS，FastAPI 托管
│       ├── index.html          # ★ 今日任务 + 快速录入 + 晚间勾选（顶部标签切换）
│       ├── style.css           # ★ 清爽卡片样式（手机宽度自适应，媒体查询即可）
│       └── app.js              # ★ fetch 封装（自动带口令头）、渲染任务列表、勾选/顺延/缩小交互
│                               # [P2] 前端变大时再拆 learning.html / kb.html / roadmap.html
│
├── scripts/                    # 运维小脚本（独立直接 python 运行）
│   ├── backup.py               # ★ SQLite 安全备份脚本（用 sqlite3 自带 .backup API，不是直接 cp 文件！）
│   └── add_column.py           # 自用期简单加列迁移辅助（可选，注释写清用法）
│
├── data/                       # 运行数据目录（.gitignore 忽略）
│   ├── tasknest.db             # SQLite 数据库文件
│   └── kb_notes/               # 答疑沉淀笔记默认写入目录（与原始笔记分离）；用户挂载目录在设置里配
│
└── tests/                      # pytest 测试（使用内存 SQLite，不碰真实 tasknest.db）
    ├── conftest.py             # 公共 fixture：内存库 session、测试用户
    ├── test_task_service.py     # ★ 状态流转、task_events、user_id 隔离
    ├── test_planner.py         # ★ 硬截止保护、时间窗不重叠、溢出梯度
    ├── test_notifications.py   # ★ 相同 dedupe_key 不重发、静默时段、每日上限
    ├── test_materials.py       # [P2] 资料预算守恒、拒绝非白名单来源的幻觉 URL
    ├── test_tutor.py           # [P2] 时间守护触发、笔记片段限长、未解疑问聚合
    └── test_webfetch_security.py # [P2] 127.0.0.1 / 内网 IP 抓取被拦截（SSRF 测试）
```

### P0 文件动手顺序（不要试图一天写完所有文件）
1. **第一批（第 1~3 天，跑通网页）**：`config.py`、`constants.py`、`models.py`、`db.py`、`deps.py`、`services/task_service.py`、`routers/tasks.py`、`routers/plans.py`、`main.py`、`static/` 三件。
2. **第二批（第 4~8 天，跑通飞书闭环）**：`integrations/feishu.py`、`feishu_bot.py`、`services/brief.py`、`scheduler.py`、`jobs.py`、`run.py`。
3. **第三批（第 2~4 周，补齐 P0 验收）**：`integrations/llm.py`（一句话录入）、`planner.py` 初版、`scripts/backup.py`、`tests/`、README 补实测截图。

---

## 3.1 为什么目录里没有 `agents` / `skills` / `workflows` / `tools` / `memory`？

做 Agent 教程里常见这些文件夹，但 TaskNest 采用**「按职责分层，而不是按 AI  buzzword 建空目录」**的策略。功能并没有丢，对应关系如下（**到触发条件再新建，平时不建空壳**）：

| 常见名字 | 在 Agent 项目里通常装什么 | 我们为什么不提前建 | 功能现在放在哪 / 以后触发条件到了加在哪 |
|---|---|---|---|
| `myagents` / `agents` | 多个角色 Agent 定义（如「排程师 Agent」「导师 Agent」互相发消息） | P0–P2 是**单 Agent 助手**：只有一个对用户负责的人设「拾序」，内部按功能分模块即可；多 Agent 互相对话又慢又贵还容易改乱计划 | 角色设定文案放 `app/prompts/`（P2 建）；只有真拆出独立后台执行体（如 P3 多任务并发守护）才考虑 `app/agents/` |
| `tools` | 供大模型 Function Calling 调用的工具函数与 JSON Schema | 工具背后的业务逻辑就是 `services/` 和 `integrations/` 里的普通 Python 函数；P0/P1 靠网页按钮与定时器触发，根本不经大模型 | P2 做对话式「帮我改计划/查路线」时，新建 **`app/agent_tools.py`** 作**薄封装层**（定义工具 Schema + 把参数转成调用现有 service 函数），业务代码一行不重写 |
| `skills` | 领域技能包（说明文档 SKILL.md + 检查清单 + 模板） | 概念等价于 PRD 里的「**路线知识包 / 领域知识模板**」，起步直接存成结构化数据/JSON 就够，不必搞插件热加载系统 | P2 放 `app/knowledge_packs/`（如 `ai_app_roadmap.json` 存放阶段、书目、预置链接与讲解要点，代码只读加载）；注意区分 WorkBuddy 自身的 `.workbuddy/skills`（那是给编程助手用的，不属于 TaskNest 产品） |
| `workflows` | 多步骤编排流水线 / DAG（常用 YAML 或 LangGraph 声明） | 步骤少且确定，用**普通 Python 函数按顺序调用**最直观、断点最好调；引入工作流引擎对初学者是纯负担 | 流程直接写在 `services/` 函数里（如 `materials.py` 的「收集→校验→裁剪」、`brief.py` 的定时简报）；只有步骤分支超过 5 个、需要可视化编排时，再抽 `services/workflows.py`（仍是纯 Python） |
| `memory` | Agent 的短期对话记忆、长期用户偏好与事实记忆 | 记忆**不能靠散落文件存**，否则和 SQLite 双写不一致。我们的记忆就是数据库表 + 检索逻辑 | 短期对话 = `qa_sessions`/`qa_messages`；行为与偏好记忆 = `tasks`/`task_events`/`user_settings`（以后加 `user_memory` 表存「用户周五晚上容易崩」等提炼事实）；个人笔记记忆 = `kb_documents`/`kb_chunks`。P2 检索组装统一放 `services/memory.py`（纯代码模块，不建存数据文件的 `memory/` 文件夹） |

> 补充区分两个「memory/skills」层次：工作区根目录下的 `.workbuddy/memory/` 和 `.workbuddy/skills/`（如果以后有）是 **WorkBuddy 编程助手自己跨会话记忆和技能**用的，**不属于 TaskNest 产品代码**，也不提交进产品仓库。

---

## 4. 核心模块职责与分层红线

| 模块 | 负责（只干这个） | 坚决不干（红线） |
|---|---|---|
| `routers/` | 收参、校验访问口令（`Depends`）、调 service、返回 `{"ok": True, "data": ...}`；错误抛 `HTTPException` | 不写 `session.exec` 查库；不写复杂业务 if；不直接 import `lark`/`openai` |
| `deps.py` | `get_current_user_id()` 返回当前用户；`verify_app_password` 校验请求头 `X-App-Token`（或 Cookie） | 不把 `"local-user"` 写死在业务函数体里——业务函数一律收 `user_id: str` 参数 |
| `services/task_service.py` | 任务状态机流转、字段校验、写 `task_events`、触发重排评估 | 不关心来源是网页还是飞书；返回普通 dict 或可 JSON 化数据 |
| `services/planner.py` | 纯计算：输入任务字典列表、固定日程、当前时间、作息设置 → 输出排程结果与 diff | **禁止传 `session`、禁止读写数据库、禁止发网络请求**（纯函数才能放心写单元测试） |
| `services/brief.py` | 拼简报/清单文案与卡片结构、检查静默与上限、写 `notifications`、调发送函数 | 改任务状态一律调 `task_service`，不自己改 `task.status` |
| `feishu_bot.py` | 长连接收卡片回调与私聊文本；**3 秒内返回**；私聊提问起线程调 `tutor` 再调 `feishu.send_text` 回复 | 不写排程算法；不直接在回调主线程里等 30 秒的 LLM 返回 |
| `services/materials.py` `[P2]` | 按预算裁剪资料、挂载到 `task_id`、根据「换一批/太难」调偏好 | 不接收 `llm` 直接吐出的裸 URL 入库——URL 必须经来源池校验与 `urlcheck` |
| `services/tutor.py` `[P2]` | 组装上下文（任务+笔记片段+搜索摘要，按字符预算截断）、调 LLM、触发 20 分钟时间守护 | 不把整篇/整库笔记塞给 LLM；不直接改用户明日计划（只生成提案） |
| `integrations/*` | 封装外部 SDK 与 HTTP 调用，设超时、重试（最多 1~2 次）、异常转换 | 不含业务状态判断；不把第三方复杂对象抛给 service（转成 dict 或 dataclass） |

### 无环依赖规则（背下来就不会报错）
```
routers/  ──→  services/  ──→  integrations/  （如 feishu.py 发送、llm.py）
                    ↑                    ↑
feishu_bot.py  ────┘                    │
jobs.py        ─────────────────────────┘（jobs 调 services，services 调 feishu 发送）
```
- `integrations/` **永远不 import `services/`**；
- 需要「定时到点发消息」时：`jobs.py` 调 `brief.py`，`brief.py` 调 `integrations/feishu.send_card()`；
- 需要「飞书按钮点了之后改任务状态」时：`feishu_bot.py` 收到回调 → 调 `task_service.complete_task()` → 调 `integrations/feishu.update_card()` 更新按钮状态。这条链没有任何回环。

---

## 5. 数据模块设计（按版本分批建表）

### 5.1 分批建表计划
- **P0（先建这 5 张）**：`users`、`tasks`、`task_events`、`notifications`、`user_settings`
- **P1（重排与日历）**：`daily_plans`（计划快照 JSON + diff JSON + 确认状态）、`calendar_events`（外部日程缓存，只读来源）
- **P2（路线与学习伴侣）**：
  - 路线组：`learning_paths`、`knowledge_nodes`、`blockers`、`roadmap_proposals`
  - 学习伴侣组：`resource_items`（资料卡）、`qa_sessions` / `qa_messages`（答疑会话与消息，含 `unresolved_flag` 标记未懂）、`kb_documents` / `kb_chunks`（个人笔记文档与切块，配 **SQLite FTS5 虚拟表**加速全文检索）

### 5.2 全表通用约定（多用户扩展的地基）
- 主键 `id`：`str` UUID（`Field(default_factory=lambda: str(uuid4()), primary_key=True)`）。
- 每张业务表必有 **`user_id: str = Field(index=True)`**：自用期一律由 `deps.get_current_user_id()` 提供 `"local-user"`；所有查询必带 `Task.user_id == user_id` 条件（写单元测试验证「换 user_id 查不到」）。
- 时间统一 `datetime` + **`datetime.now()`**（全项目只用本地时间，禁止混用 `datetime.utcnow()`，否则排程差 8 小时）。
- 状态用常量，不散落魔法字符串：
  - 任务 `status`：`"todo" / "in_progress" / "done" / "deferred" / "cancelled"`；
  - `priority`：`"P0" / "P1" / "P2" / "P3"`（P0 最高）；`priority="P0"` 也可作为用户界面优先级标记，硬截止则由 `hard_deadline is not None` 决定（硬截止保护看 `hard_deadline`）。
- **逾期不是存库状态**：用 `status in ("todo", "in_progress") and scheduled_end is not None and scheduled_end < now` 实时算，避免字段和状态打架。

### 5.3 P0 表字段速查与 SQLModel 模板
| 表 | 关键字段 |
|---|---|
| `users` | `id`, `username`, `created_at` |
| `tasks` | `id, user_id, title, notes, task_type(study/work/chore...), estimated_min, actual_min, hard_deadline, soft_deadline, priority, status, scheduled_start, scheduled_end, is_shrunk, defer_count, node_id(P2用,可空), lead_time_min(重要事项提前提醒分钟数), source, created_at, completed_at` |
| `task_events` | `id, user_id, task_id, event_type(created/started/completed/deferred/shrunk/rescheduled...), detail_json(str), created_at` |
| `notifications` | `id, user_id, dedupe_key(唯一索引!), channel("feishu"), event_type, status(pending/sent/failed), error_msg, created_at` |
| `user_settings` | `user_id(主键), wake_time("07:30"), sleep_time("23:30"), morning_brief_time("08:00"), evening_review_time("21:30"), quiet_start("23:00"), quiet_end("07:00"), daily_notify_cap(8), autonomy_level("L1"), llm_enabled(True), feishu_open_id("")`（P2 再加 `materials_enabled`、`search_daily_cap` 等列） |

```python
# app/db.py 核心写法（三个必坑点：check_same_thread=False、WAL、外键/忙等超时）
from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy import event

engine = create_engine(
    "sqlite:///data/tasknest.db",
    connect_args={"check_same_thread": False, "timeout": 15},  # 多线程必加 + 写锁等待 15 秒
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")  # 读写不互锁
    cursor.execute("PRAGMA busy_timeout=15000")  # 多进程同时写时等待而非立刻报 database is locked
    cursor.close()


def init_db() -> None:
    SQLModel.metadata.create_all(engine)  # 已存在的表不会重建


def get_session():
    with Session(engine) as session:
        yield session
```

**会话使用纪律**：
- 路由里：`session: Session = Depends(get_session)`，传给 service；
- 定时任务 / 飞书回调线程里：自己写 `with Session(engine) as session:`；
- **在 `with` 块内把数据转成 dict（`task.model_dump()`）再返回**，避免 Session 关闭后再访问对象属性报 `DetachedInstanceError`；
- 处理 `notifications` 防重发：靠 `dedupe_key` 的 **UNIQUE 约束**，插入时捕获 `IntegrityError` → `session.rollback()` → 视为「已发送过，直接跳过」。这比先查后插更可靠（先查后插在并发下会撞车）。

---

## 6. 代码规范建议（初学者 12 条）

1. **类型标注写全，函数 ≤ 40 行**：超过 40 行就拆成 2 个小函数。类型标注让编辑器帮你提前发现一半 bug。
2. **常量集中放 `constants.py`**：`STATUS_DONE = "done"`，别处只引用常量。
3. **命名说人话**：`complete_task`、`uncompleted_tasks`；不写 `t`、`d1`、`tmp`。
4. **统一接口响应格式**：成功 `{"ok": True, "data": ...}`；业务错误 `raise HTTPException(status_code=400, detail="任务已完成，不能重复顺延")`，由全局异常处理保持 `{"ok": False, "detail": ...}` 或 FastAPI 标准 `detail` 格式（前后端约定一种写进 README 后别变）。
5. **所有外部调用包 `try...except` 并设超时**：
   - LLM：超时 30s，失败重试 1 次；JSON 解析失败用 Pydantic 报错信息让模型重试 1 次，再失败降级「规则解析 / 返回原文让用户手填」。
   - 飞书发送：超时 10s，失败重试 2 次（指数退避），失败写 `notifications.status = "failed"` 和 `error_msg`，**绝不让异常把定时器打死**。
   - 网页请求：`httpx.Client(timeout=5.0, follow_redirects=True)`，并限制最大读取字节。
6. **定时任务与回调入口必须有最外层兜底**：
   ```python
   import logging

   logger = logging.getLogger(__name__)


   def job_morning_brief() -> None:
       try:
           with Session(engine) as session:
               brief.send_morning_brief(session, user_id="local-user")
       except Exception:
           logger.exception("发送晨间简报失败")  # 打完整堆栈到日志，不 print
   ```
7. **用 `logging` 代替 `print`**：`main.py` / `run.py` 入口配置一次 `logging.basicConfig(...)`；日志里写 `task_id` / `dedupe_key`，**绝不打印 API Key、App Secret、访问口令和整篇笔记内容**。
8. **密钥只放 `.env` 与 `config.py`**：其他文件一律 `from .config import settings`（或 `from .config import FEISHU_APP_ID`），不在业务文件里散落 `os.getenv`。
9. **写注释解释「为什么」而不是复述代码**：尤其是重排五步、预算守恒、防重发这些规则，注释引用 PRD 编号（如 `# FR-23 预算守恒：主用资料建议用时不超过任务预估`），以后 AI 改代码也不容易改坏。
10. **安全默认值**：前端渲染任务标题用 `textContent` 或 `element.textContent = ...`，**不要用 `innerHTML` 拼用户输入**（防 XSS 最管用的一招）；外链统一 `target="_blank" rel="noopener noreferrer"`。
11. **格式化与检查交给 Ruff**：提交前跑 `ruff check .` 和 `ruff format .`；配置 `line-length = 100`。
12. **测试只抓要害**：用内存 SQLite `sqlite://`（每个测试函数新建独立 engine 建表），优先覆盖：
    - 硬截止不被顺延、溢出优先缩最小版本；
    - `dedupe_key` 重复插入被拦截；
    - 跨 `user_id` 查不到别人数据；
    - [P2] 非白名单来源 URL 被拒绝、预算超限主用资料被裁减、内网 URL 抓取被拦截。

---

## 7. 配置模板（`.env`）与安全底线

```dotenv
# ===== 应用基础 =====
APP_ENV=dev
APP_PASSWORD=请设置一个你自己记得住的访问口令
DATABASE_URL=sqlite:///data/tasknest.db

# ===== 飞书企业自建应用（长连接模式） =====
FEISHU_APP_ID=cli_xxxxxxxxxxxxxxxx
FEISHU_APP_SECRET=xxxxxxxxxxxxxxxxxxxxxxxx
FEISHU_WS_ENABLED=true          # 调试 --reload 或多开时设为 false

# ===== 大模型（OpenAI 兼容接口，如 DeepSeek） =====
LLM_API_KEY=sk-xxxxxxxxxxxxxxxx
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat

# ===== P2 学习伴侣（P0/P1 阶段留空也能正常启动） =====
SEARCH_PROVIDER=                # 如 bocha / tavily / bing
SEARCH_API_KEY=                 # 搜索 API 密钥
SEARCH_DAILY_LIMIT=30           # 每日外部搜索次数上限
KB_EXTRA_DIR=                   # 用户整理好的本地 Markdown 笔记目录（留空表示暂不挂载）
KB_EXCLUDE_DIRS=日记,私人       # 逗号分隔的排除目录名
```

**安全底线（自用期就执行）**：
- `.env`、`data/*.db` 必须出现在 `.gitignore`；提供不含真实密钥的 `.env.example`。
- 所有 `/api/v1/*` 接口（除 `/api/v1/health`）必须过 `verify_app_password`；页面首次打开输入口令存浏览器本地，之后请求自动带 `X-App-Token`。
- 飞书长连接本身不需要公网暴露回调端口，安全得多；上云后只对网页开放 HTTPS 443 端口，且同样受 `APP_PASSWORD` 保护。

---

## 8. 本地运行 → 上云部署 → 多用户扩展

### 8.1 本地运行（Windows 适用）
- 环境准备：`python -m venv .venv` → 激活虚拟环境 → `pip install -r requirements.txt`。
- 一键启动：`python run.py`（内部启动 Uvicorn 监听 `0.0.0.0:8000`、启动调度器、启动飞书长连接守护线程）。
- 电脑访问：`http://127.0.0.1:8000`；手机连同一 Wi-Fi 访问 `http://<电脑局域网IP>:8000`（Windows 防火墙弹窗允许 Python 专用网络通信）。

### 8.2 后期上云（代码不用改）
- 服务器：2C2G Ubuntu 22.04 / 24.04 + Python 3.12；传代码建独立 `.venv` 和 `.env`。
- 运行：`systemd` 托管 `python run.py`（`FEISHU_WS_ENABLED=true`，**重启自动拉起，不丢 SQLite JobStore 任务**）；关闭 `--reload`。
- HTTPS 与安全：域名解析到服务器，Caddy 反向代理 `127.0.0.1:8000` 自动配 HTTPS；**阿里云/腾讯云安全组只放行 22、80、443 端口**，8000 端口不对公网开放（只走 Caddy 本地转发）。
- **防双开冲突**：服务器跑起来后，把本地电脑的 `run.py` 停掉（或本地 `.env` 设 `FEISHU_WS_ENABLED=false` 并停掉本地定时器），避免两台机器抢飞书长连接、重复推提醒。
- 备份：把 `scripts/backup.py` 加进服务器 cron 每日执行，保留最近 14 天 `.db` 快照。

### 8.3 向多用户与复杂能力扩展（不推翻架构）
| 扩展方向 | 改哪里 | 为什么改动小 |
|---|---|---|
| 多用户注册登录 | 改 `deps.py` 的 `get_current_user_id()` 从 Cookie/Token 解析用户；引入 Alembic；切 PostgreSQL | 业务表和查询早就带 `user_id`；`services/` 签名本来就收 `user_id` |
| 知识库升级语义检索 | 在 `kb_service.py` 增加向量列/向量表，`kb_reader` 切块不变 | FTS5 和向量检索对外暴露同一个 `search_kb(user_id, query, limit)` 接口 |
| 在线笔记连接器（飞书文档等） | 新增 `integrations/kb_connector_xxx.py` 实现统一接口，写进 `kb_documents`（`source_type` 区分） | 切块、索引、权限、引用全复用 `kb_service` |
| 前端换 Vue 3 | 新建 `web/` 前端工程调同一批 `/api/v1` 接口 | 后端 API 与 `services/` 完全不用动 |
| 多实例部署 | `feishu` 长连接改为官方 HTTPS Webhook 回调；APScheduler 改独立单进程运行 | `jobs.py` 只调 `services/`，抽出来单独跑即可 |

---

## 9. 分阶段实施路线（与 PRD v1.3 对齐）

| 阶段 | 本阶段做什么 | 明确不提前做 | 验收门槛 |
|---|---|---|---|
| **P0 可用闭环**（约 3~4 周） | 5 张表、任务 CRUD 与网页、飞书自建应用+长连接卡片、08:00 简报 / 21:30 勾选、重要事项提前提醒与逾期提醒、频控与 `dedupe_key`、口令鉴权、备份脚本 | 重排五步、日历、AI 路线、资料包、知识库 | 连续 7 天自用无漏推/重推，晚间勾选双端同步；重启不丢任务 |
| **P1 智能纠偏** | `planner.py` 完整五步溢出、diff 确认卡片与版本快照、估时校准、`daily_plans`、系统日历只读（ICS/飞书日历） | 学习路线融合、学习伴侣 | 人为晚开始/超量任务 1 分钟内出正确 diff，不碰硬截止和日历固定日程 |
| **P2 学习闭环与学习伴侣** | 复盘原因与周统计、AI 应用路线模板 + 通用融合引擎（FR-21～24）、资料包（FR-27）、答疑+飞书私聊+时间守护（FR-28）、本地 Markdown 知识库 FTS5（FR-29，含单文件/粘贴过渡导入）、外部搜索与网页读取（FR-30）、计划跟随与晚间疑问回收（FR-31/32） | 向量数据库重型基建、在线笔记 OAuth 连接器 | 资料链接无编造且主用预算 ≤ 任务时长；融合与补学未经确认零改动；笔记引用标出处 |
| **稳定观察期** | 本人持续自用 **≥ 4 周**，过 Release Gate（安全、越权测试、备份恢复、重启、20 用户压测、LLM 限额） | 邀请任何外部用户 | 全部门禁指标打勾通过 |
| **P3 开放多人与扩展** | 注册登录、PostgreSQL + Alembic、严格 `user_id` 隔离与越权测试、知识库用户隔离、路线模板开放、在线笔记连接器、限流配额、隐私政策与导出注销 | 微服务化、多语言重写 | 3–5 位熟人内测一周零串数据 |
