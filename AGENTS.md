# AGENTS.md — TaskNest（拾序）AI 编码助手工作守则

> 本文件约束所有参与本项目的 AI 编码助手（包括 WorkBuddy、Cursor、Claude Code 等）以及人类协作者。
> 做任何代码改动前，先读本文，再按需读 `personal-agent-prd.md`（需求与验收）和 `tasknest-architecture.md`（技术栈与目录细节）。

## 0. 项目背景与开发者画像

- **产品名称**：TaskNest（拾序）——「动态计划管理 + 学习伴侣」个人 Agent。
- **当前定位**：**前期仅供开发者本人自用（单机/本地为主），跑通并稳定测试 ≥4 周过门禁后才开放多用户。**
- **开发者背景**：**只会基础 Python 语法**。生成的代码要直白、可读、好调试：
  - 优先写普通同步函数 `def`，非必要不写 `async def` / 复杂装饰器 / 元类 / 过度继承。
  - 优先标准库和简单显式的写法，少用嵌套三元表达式、花哨的一行流、难以追踪的隐式回调。
  - 对复杂逻辑加简短中文注释说明「为什么」并标注对应 FR 编号；一次改动聚焦当前任务，不顺手大规模重构无关文件。
- **阶段纪律（非常重要）**：**只实现当前所处阶段的任务。** 当前处于 P0 开发期时，绝不提前创建或实现 P1/P2 的重排五步、学习路线、资料包、知识库模块（只可在字段上预留 `node_id` 等可空字段），避免初学者一次面对几十个文件而放弃。进入下一阶段前先确认上一阶段验收通过。

---

## 1. 产品不可违背的硬约束（Business Invariants）

以下规则优先级高于「让代码看起来更智能/更自动」，任何 PR 若违反即为不合格：

1. **硬截止保护**：`hard_deadline is not None` 的任务，永不自动顺延、永不自动缩小范围。重排时必须先保证硬截止任务位置。
2. **计划改动提案制**：涉及学习路线、知识点状态、学习任务合并/替换/顺延的改动，以及 LLM 答疑后的补学建议，**一律只生成提案（proposal），必须用户明确确认（调用确认接口/按钮）后才写库执行**。与 `autonomy_level`（L0–L3）无关，L3 也不得私自改学习计划。
3. **最小改动 + 可解释 + 可撤销**：重排只改必须改的任务；每次计划变动返回人话 diff（改了什么、为什么），并写 `task_events` 和计划快照；两次自动重排间隔 ≥30 分钟（防抖），diff 为空不推送。
4. **学习负担守恒**：
   - 卡点融合后净学习时长 ≤ 原计划学习时长，补卡点不得作为独立新任务直接叠加；
   - 学习资料是任务的「输入」，主用资料 `suggested_min` 之和 **≤ 对应任务 `estimated_min`**，只挂载到任务（存 `task_id`），绝不自动创建「看完视频」等新任务。
5. **资料 URL 防幻觉**：推送或入库的 URL **只能**来自：① `SearchProvider` 当次真实返回结果；② 路线/知识包预置资源库；③ 用户收藏。**严禁直接采用 LLM 生成的 URL 字符串**。入库前经 `urlcheck` 可达性检查，失败或反爬拦截时降级为「可信平台首页/搜索页 URL + 精准搜索关键词」。
6. **答疑与笔记边界**：
   - 答疑默认引导式（提示→例子→原理→2 分钟自测），允许用户切「直接答案」；不确定时明确说不知道并检索，禁止编造事实或来源。
   - 时间守护：单会话连续答疑 ≥20 分钟或影响下一硬截止任务时，返回温和提醒与选项（只提醒，不强杀会话）。
   - 个人笔记：**原文件只读、绝不修改**；排除目录（如 `日记`、`私人`）不索引；发给云端 LLM 的笔记内容仅限检索命中的片段且设总字符上限（如 ≤3000 字），**禁止整篇大文件或整库塞入 Prompt**；引用笔记必须标注笔记标题来源。
   - 「答疑存成笔记」必须先生成预览草稿，用户确认后才写入 `data/kb_notes/`（专用目录，与原始笔记分离）。
7. **通知节制与幂等**：
   - 默认 08:00 简报、21:30 清单；静默时段默认 23:00–07:00 只入队不发送（非硬截止不补发）；
   - 每日推送默认上限 8 条（超额仅保留硬截止与晚间清单）；连续 2 次无交互自动降频；
   - **防重发必须依赖数据库 `notifications.dedupe_key` 唯一约束 + 捕获 `IntegrityError` 回滚跳过**，不能只靠「先查有没有发过」（并发不安全）。
   - 资料摘要合并进 08:00 简报、未解疑问合并进 21:30 清单，不额外制造推送。
8. **日历只读**：任何系统日历/ICS/飞书日历接入只做读取，绝不调用写入/修改/删除日历事件的接口。

---

## 2. 技术栈定稿与禁用清单

### 2.1 必须使用
- **语言/运行时**：Python 3.11 或 3.12（推荐 3.12），标准虚拟环境 `.venv` + `pip` + `requirements.txt`（开发依赖 `requirements-dev.txt`）。
- **Web**：FastAPI + Uvicorn（单进程运行，`workers=1`）。
- **ORM/Schema**：SQLModel（≥0.0.22，基于 SQLAlchemy 2.0 / Pydantic v2）。会话用 `Session(engine)`，SQLite 连接必须 `connect_args={"check_same_thread": False, "timeout": 15}`，并开启 `PRAGMA journal_mode=WAL` 与 `busy_timeout=15000`。
- **定时调度**：APScheduler **3.x（`<4.0`，锁版本范围）+ `SQLAlchemyJobStore`**（持久化到 SQLite）。
- **飞书**：`lark-oapi` 官方 SDK，**企业自建应用 + 长连接（WebSocket）模式**接收 `card.action.trigger` 新版卡片回调（和 P2 的 `im.message.receive_v1` 消息事件）。发送用 `integrations/feishu.py` 调 SDK 或官方接口。
- **LLM**：`openai` 官方 SDK 通过 `base_url` 配置接 DeepSeek/Qwen 等 OpenAI 兼容接口；JSON 输出用 Pydantic 模型校验，失败重试最多 1 次后规则兜底，所有调用设超时（默认 30s）。
- **HTTP 客户端 / 网页解析（P2）**：`httpx` + `beautifulsoup4`。
- **前端（P0–P2）**：原生 HTML + CSS + JavaScript（Fetch API），放 `app/static/` 由 FastAPI `StaticFiles` 托管。
- **质量工具**：Ruff（`line-length = 100`）+ pytest。

### 2.2 目录反空壳约定（不照搬教程建文件夹）
- **严禁**为了「看起来像 Agent 项目」创建空的 `agents/`（或 `myagents/`）、`skills/`、`workflows/`、`memory/` 目录，也不要把记忆同时写进零散 JSON/MD 文件和数据库造成双写不一致。
- 对应功能按以下约定落位（不到对应阶段不新建）：
  - **Tool Calling 工具（P2 对话改计划时）**：新建薄封装文件 `app/agent_tools.py`（只定义工具 Schema 并调用现有 `services/` 函数，不写重复业务逻辑）。
  - **领域技能/路线模板（P2）**：作为知识包放 `app/knowledge_packs/*.json`（或 `.md`）数据文件，由代码只读加载，不做插件系统。
  - **工作流编排**：直接写在 `services/` 函数里按步骤顺序调用；复杂分支超过 5 步时才抽 `services/workflows.py`（纯 Python）。
  - **Agent 记忆**：短期对话查 `qa_messages`，用户长期偏好/事实放数据库表，检索与上下文组装逻辑放 `services/memory.py`（P2 需要时再建），**不建存数据的 `memory/` 文件夹**。
  - 工作区根目录的 `.workbuddy/` 是编程助手自身的配置与记忆目录，不属于产品代码，不得修改或提交进产品 Git 仓库。

### 2.3 禁止擅自引入（除非用户明确要求）
- ❌ LangChain / LangGraph / LlamaIndex / AutoGen 等 Agent 编排框架（先用原生 `openai` SDK + Pydantic，必要时手写简单 Tool Calling 循环）。
- ❌ Celery / Redis / RabbitMQ / Airflow（后台 LLM 任务用标准库 `threading.Thread(daemon=True)` + `services/` 函数即可）。
- ❌ PostgreSQL / MySQL 强制依赖（自用期默认 SQLite；保留 `DATABASE_URL` 配置以便后期切换）。
- ❌ Node / npm / Vue / React / Vite 构建链、uni-app / Flutter 原生壳。
- ❌ 重型向量数据库（Milvus / Qdrant / Chroma）或重型无头浏览器（Playwright / Selenium）。笔记检索先用 SQLite FTS5。
- ❌ Alembic 强制前置（自用期 `SQLModel.metadata.create_all(engine)` 建表；P3 前再引入 Alembic）。

---

## 3. 目录结构与分层红线

```text
app/
├── main.py            # FastAPI 装配、生命周期启动调度器、静态目录挂载、全局异常处理
├── config.py          # 唯一读取 .env 的地方（python-dotenv），导出配置常量
├── constants.py       # 任务状态、优先级、事件类型字符串常量
├── db.py              # engine（WAL、timeout）、init_db、get_session 依赖
├── models.py          # SQLModel 表模型（P0 仅 5 张：User/Task/TaskEvent/Notification/UserSettings）
├── deps.py            # get_current_user_id() -> "local-user"（自用期）、verify_app_password()
├── feishu_bot.py      # 长连接客户端与回调处理（收事件 → 调 service），独立 daemon 线程运行
├── scheduler.py       # APScheduler 配置（SQLAlchemyJobStore），不写业务
├── jobs.py            # 定时任务薄封装：try/except 日志兜底 + 调 services，持久化防漏跑
├── routers/           # tasks.py / plans.py / settings.py（接口层）
├── services/          # task_service.py / planner.py / brief.py（业务层）
├── integrations/      # feishu.py（只发不收）/ llm.py（外部适配层）
└── static/            # index.html / style.css / app.js
scripts/backup.py      # 数据库备份脚本
tests/                 # pytest 测试（内存 SQLite）
run.py                 # 一键启动入口
```

**必须遵守的分层红线**：
1. `routers/` 内**禁止**出现 `session.exec(...)` 或直接构造 SQL；只做参数接收、调用 service、组装响应。所有路由前缀统一 `/api/v1`。
2. `services/` 内**禁止** import `lark_oapi`、`openai` 或第三方 HTTP 客户端直接调外部服务；外部能力一律通过 `integrations/` 封装函数调用。`integrations/` 返回普通 `dict` / 基础类型，不把第三方复杂对象泄漏给业务层。
3. **`integrations/feishu.py` 只放发送函数**（`send_card`、`send_text`、`update_card`），**严禁 import `services/`**；`feishu_bot.py` 和 `jobs.py` 负责调 `services/`。依赖方向严格单向：`feishu_bot.py / jobs.py → services/ → integrations/`，消除循环导入。
4. `services/planner.py` 必须是**纯函数**：不接收 `session`、不读写数据库、不调用 LLM/网络；输入普通字典/列表与 `now: datetime`，输出排程结果与 diff 列表。
5. **业务入口收敛**：网页勾选、飞书卡片按钮勾选、晚间清单勾选都必须调用同一个 `task_service.complete_task(...)`。飞书按钮 value 携带 `action` / `task_id`，不要携带 `user_id` 直接信任，服务端校验归属。

---

## 4. 编码与数据规范

- **函数与类型**：单函数 ≤ 40 行（超出拆分）；参数与返回值写类型标注；新文件首行可保留简洁 docstring 说明模块职责。
- **命名**：`snake_case` 变量/函数、动词开头函数名（`create_task`、`build_morning_brief`），常量 `UPPER_SNAKE_CASE`（如 `STATUS_TODO = "todo"`）。禁止魔法字符串散落在代码里。
- **ID 与用户隔离**：
  - 主键 `id` 为 `str` UUID（`default_factory=lambda: str(uuid4())`）。
  - **所有业务表必须有 `user_id: str = Field(index=True)`**；业务函数必须接收 `user_id: str` 参数，所有数据库查询条件必须带 `Model.user_id == user_id`。不得把 `"local-user"` 硬编码在 `services/` 内部查询里（由 `deps.get_current_user_id()` 或任务启动参数传入）。
- **时间**：统一使用 `datetime.now()`（本地无时区时间），严禁混用 `datetime.utcnow()`；设置中的时间点用 `"HH:MM"` 字符串。
- **任务状态**：只用 `constants.py` 中的 `"todo" / "in_progress" / "done" / "deferred" / "cancelled"`；`overdue` 是计算属性（未完成且 `scheduled_end < now`），不存库。
- **Session 生命周期**：
  - 路由用 `session: Session = Depends(get_session)`；
  - 定时任务/后台线程用 `with Session(engine) as session:`；
  - **离开 `with` 块前把要返回的对象转成 `dict`（如 `obj.model_dump()`）**，防止 `DetachedInstanceError`；
  - 捕获唯一约束冲突后先 `session.rollback()` 再做后续操作。
- **返回值格式**：业务接口成功返回 `{"ok": True, "data": ...}`；失败 `raise HTTPException(status_code=..., detail="可读中文原因")`（前端按 `detail` 或 `ok` 统一处理）。404 用「资源不存在」，403/401 用「未授权或口令错误」。
- **日志与异常**：使用 `logging.getLogger(__name__)`，不用 `print` 调试留在提交代码里；定时任务 `jobs.py` 和飞书回调入口最外层必须包 `try...except Exception: logger.exception(...)`，防止后台线程悄悄死掉；日志中**禁止打印**密钥、Token、`APP_PASSWORD` 和完整笔记正文。
- **前端安全**：渲染用户输入用 `textContent`，禁止拼进 `innerHTML`；外链 `<a>` 带 `rel="noopener noreferrer"`；所有 `/api/v1/*`（除 `/health`）必须校验 `X-App-Token` 请求头（或登录 Cookie）。

---

## 5. 外部集成与安全细节

### 5.1 飞书长连接（P0 必做正确）
- 按钮卡片必须是新版交互：按钮内配置 `"behaviors": [{"type": "callback", "value": {"action": "complete", "task_id": "..."}}]`，回调事件类型 `card.action.trigger`。
- **回调必须 3 秒内返回**：按钮回调里只做状态写库/更新卡片，立即 return；涉及 LLM 的异步处理后另发新消息或后台线程更新卡片。
- 用户首次与机器人交互（私聊发「绑定」或任意消息）时，从事件 `sender.sender_id.open_id` 提取并保存到 `user_settings.feishu_open_id`（或 `users` 表），定时私聊推送给该 `open_id`。
- `run.py` 中启动长连接前检查 `settings.FEISHU_WS_ENABLED`；开启 `--reload` 或只调试网页时设为 `false`，防止 reloader 派生多个长连接进程互相抢回调。
- **长连接是集群分流**：同一时刻只允许多开中的一台实例真正接收回调，上线/切换环境时提醒用户停掉旧机器。

### 5.2 外部搜索与网页抓取（P2 安全硬要求）
- 网页抓取函数（`integrations/webfetch.py`）必须做 **SSRF 防护**：仅允许 `http` / `https`；解析域名得到 IP（`socket.getaddrinfo` / `ipaddress`），拒绝回环（`127.0.0.0/8`）、私网（`10/8`、`172.16/12`、`192.168/16`）、链路本地（`169.254/16`，尤其云服务器元数据 `169.254.169.254`）等一切非公网地址；跳转重定向后的目标地址也要检查。
- 设置超时 `timeout=5.0~10.0`、流式读取最大 `1MB`、BeautifulSoup 提取纯文本（不返回原始 HTML 给前端渲染）。
- 遵守 `SEARCH_DAILY_LIMIT`（默认 30 次/天）和查询缓存（TTL 24h），达到上限降级返回「平台搜索词」。

### 5.3 个人知识库 FTS5（P2）
- 检索 SQL 统一写在 `services/kb_service.py`（使用 SQLAlchemy `text()` 参数绑定，禁止 f-string 拼接用户 query 到 SQL）。
- FTS5 虚拟表检索时必须 JOIN 回 `kb_chunks` / `kb_documents` 并强制带 `user_id = :user_id` 和 `excluded = 0` 条件；返回片段前按字符预算截断。

---

## 6. 常用命令（Windows / Git Bash 环境）

```bash
# 安装依赖（首次或 requirements.txt 变更后）
.venv/Scripts/python -m pip install -r requirements.txt -r requirements-dev.txt

# 一键启动（Web + 定时器 + 飞书长连接，端口 8000）
.venv/Scripts/python run.py
# 或直接 bash 下已激活 venv：
python run.py

# 测试与代码检查（每次提交前必须跑）
pytest -q
ruff check .
ruff format --check .      # 检查是否已格式化（需要自动修复时运行 ruff format .）

# 数据库备份
python scripts/backup.py
```

> Windows 下 `.venv/Scripts/python` 与 `.venv/Scripts/pytest.exe` 可直接调用；Linux/macOS 对应 `.venv/bin/python`。

---

## 7. Definition of Done（每次交付前自检清单）

在汇报任务完成前，确认以下全部满足（不满足则说明原因，不得谎称已完成）：

- [ ] 只实现了当前阶段与当前用户要求的功能，没有顺手加未要求的框架或提前实现未来阶段大模块。
- [ ] 所有新增业务表含 `user_id` 且所有查询带 `user_id` 过滤；没有破坏第 1 节的产品硬约束。
- [ ] 遵守分层红线（`routers` 无 SQL、`services` 无第三方 SDK、`integrations/feishu.py` 不反向 import service、`planner.py` 纯函数）。
- [ ] 外部调用有超时和 `try...except` 日志兜底；定时/推送写库带 `dedupe_key` 幂等保护。
- [ ] 已运行 `pytest -q` 且通过（新写的 service / planner / 预算裁剪 / 安全拦截逻辑有对应单测）。
- [ ] 已运行 `ruff check .`（无报错）与 `ruff format .`。
- [ ] 新增配置项已同步写入 `.env.example`（不含真实密钥）和 `README.md` 的配置说明；没有泄露 `.env` 内容到任何文件。
- [ ] 若改了数据库表结构、目录结构或 API，同步更新 `README.md` / `tasknest-architecture.md` 中对应的描述，保持文档与代码一致。
