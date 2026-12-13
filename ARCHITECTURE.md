# ARCHITECTURE.md

这份文件是项目的**导航索引**：系统由哪些部分组成、彼此怎么依赖、改某类功能该从哪里进入。AI 的行为规范（风格、验证、文档维护）见 [AGENTS.md](AGENTS.md)。当本文与代码不一致时，以代码为准并修正本文。

## 项目概览

一个单进程的 Windows 桌面客户端，做三件事：与模型问答、把一段文本抽成知识点、按知识点复习。端点可以是任意 OpenAI 兼容 API。

| 方面 | 选择 |
| --- | --- |
| 界面 | PySide6 / Qt Quick（QML） |
| 异步 | qasync，asyncio 与 Qt 事件循环共用 |
| 模型接入 | langchain-core + langchain-openai |
| 存储 | 标准库 `sqlite3`（一个 `data.db`），配置另有 JSON 与 INI 文件 |
| 解释器与依赖 | uv 托管（Python 3.12 / 3.13） |

## 架构分层

```
 QML 视图 ─ Main.qml（菜单栏 + Kit 头部 + TabBar）
             ├─ ChatPage / ExtractPage / ReviewPage
             └─ settings/（SettingsDialog 及三页）
             只读属性 · 发信号 · 调 slot
                    │
 桥接层 ────────────▼────────────────────────────────
             app.py：Backend（QML 唯一入口）+ Language
                    │
 领域层 ────────────┼────────────────────────────────
             store ─ data.db 的唯一连接
             library / llm.prompts ─ 两类数据及其规则
             llm.client / knowledge / conversation / usage ─ 模型接入
             review / review_store ─ 复习阶梯、选点与每点状态
             settings / llm.kits ─ 配置文件
                    │
 外部 ───────────────┴───────────────────────────────
             OpenAI 兼容端点 · data.db · kits.json · settings.ini
```

依赖只向下，不反向：

- QML 不认识任何 Python 模块，只认识 `backend` 与 `language` 两个上下文属性。
- 领域层不认识 Qt（`app.py`、`settings.py` 是唯一两个例外），因此可以 headless 测试。
- `llm/client.py` 是唯一 import langchain 的地方，端点差异都在这里被吸收。

## 模块地图

| 区域 | 职责 | 入口 |
| --- | --- | --- |
| 视图 | 三个页面各守自己的状态；配置对话框只在点 OK 时写盘 | `qml/Main.qml`、`qml/settings/SettingsDialog.qml` |
| 桥接 | 把 QML 的请求转成领域调用，把领域状态转成可绑定属性；装配译文与语言切换 | `app.py` 的 `Backend`、`Language`、`main()` |
| 数据文件 | 一个连接、三种状态（未连接 / 已连接 / 坏文件）、统一的 `StoreError` | `store.py` |
| 知识点 | 点的新增、判重、顺序编号；整批事务写入；启动时读入内存 | `library.py` |
| 抽取指令 | 内置 prompt 是常量，读者自己的存表；当前选点存配置表 | `llm/prompts.py` |
| 模型接入 | 流式回答与思考片段、结构化输出、token 计数与估算 | `llm/client.py`、`llm/knowledge.py`、`llm/usage.py` |
| 会话 | 本轮对话的唯一事实来源，与 Qt 无关 | `llm/conversation.py` |
| 复习 | 间隔阶梯与评分规则（纯函数）；每个点站在哪一档、何时到期 | `review.py`、`review_store.py` |
| 配置文件 | 端点（含 API Key）与读者偏好 | `llm/kits.py`、`settings.py` |
| 译文 | `.ts` 入库、`.qm` 为产物；缺失或过期时启动期编译到缓存目录 | `i18n/__init__.py`、`i18n/build.py` |
| 测试与文档 | 一个模块一个测试文件；`docs/` 讲环境、译文与本地模型 | `tests/`、`docs/` |

## 核心数据流

**启动与退出**：`main()` 建 `Store` → 两个领域 store 各读一次 → `Backend` → `QQmlApplicationEngine` → `Language` 装译文 → 挂上下文属性 → 加载 QML → `qasync` 接管事件循环。退出时 `aboutToQuit` 同时停循环与关库；窗口必须先于上下文属性拆掉，否则绑定会因属性变 null 而报错。

**Chat**：`request()` 先追加用户行、预留助手行，`asyncio` 任务把整段历史交给 `client.stream_answer`；答案与思考分别写进那一行的 `text` / `reasoning` 并逐段通知视图。成本读数先用估算值，端点回报真实计数后覆盖。

**Extract**：`extract()` 先过长度守卫（文本 + 指令不超过当前 kit 窗口的 80%），再以 tool calling 要一个结构化结果，清洗成草稿放在内存里。点 Save 才 `library.add()`：判重、整批事务落盘，界面报告新增与跳过的条数。

**Review**：`startReview()` 取到期点里最逾期的那十张随机一张，答案先折叠；评分先落 `review` 表再出下一题（Remember 升一档、Unsure 降一档、Forgot 归零）。队列空了页面进等待态：下一张半小时内就倒计时并自动出题，更远则只报下次时间，另有“现在取一张”把最近到期的一张提前取出（提前复习也算一次复习）。

## 架构约束

- **一个连接**：所有 `data.db` 的读写都走 `store.py`，领域模块只拿连接，不自己开。
- **读不写盘**：文件不存在意味着"没有数据"，而不是"需要创建"；文件随第一次写出现。
- **写必须响**：坏文件不读成空库（那会让下一次保存覆盖原有内容），而是记原因、拒绝写，由界面显示 `backend.dataError`。
- **事务按业务单元**：一批知识点一条事务；prompt 的列表与选点同一条事务，避免选点指向已删除的行。
- **没有 schema 版本号**：结构靠"表在不在、列在不在"判断。第一次加列时必须用 `PRAGMA table_info` 探测，否则旧文件会在保存中途失败。
- **配置归属**：属于端点的进 kit，属于抽取行为的进 prompt，属于读者本人的进 `settings.ini`；`data.db` 只放读者产生的业务数据。
- **内置 prompt 不入库**：它是随版本更新的常量；当前选点因此是"名字"而非外键，可以指向库外。
- **错误分级**：读可以退化但要说原因，写必须抛异常。

`data.db` 里的四张表：`knowledge_point`（知识点，含判重用的规范化问题）、`prompt`（读者自己的指令）、`config`（单值配置，目前只放当前 prompt 名）、`review`（每点的档位与到期时刻，第一次评分才建表）。

## 功能定位索引

改某类功能时，按这张表找人少走的路：

| 要改什么 | 先看这些 |
| --- | --- |
| 问答的流式、思考、成本读数 | `llm/client.py`、`llm/usage.py`、`qml/ChatPage.qml`、`qml/MessageBubble.qml` |
| 抽取的提示词、长度守卫、结构化输出 | `llm/prompts.py`、`llm/knowledge.py`、`llm/client.py` |
| 知识点的保存、判重、编号 | `library.py`、`Backend.saveDrafts` |
| 复习的阶梯、评分与选点 | `review.py`、`review_store.py`、`Backend.startReview` / `rateReview` / `takeReviewNow`、`qml/ReviewPage.qml` |
| 数据文件、连接、错误降级 | `store.py`，以及各领域模块自己的建表语句 |
| 端点配置与切换 | `llm/kits.py`、`Backend.selectKit`、`qml/settings/KitSettings.qml` |
| 界面语言与译文 | `i18n/`、`app.py` 的 `Language`、`pyproject.toml` 的 `[tool.pyside6-project]` |
| 设置界面结构 | `qml/settings/`、`Backend.saveKits` / `savePrompts` |
| 启动顺序、退出清理 | `app.py` 的 `main()` |
| 依赖、打包、译文编译 | `pyproject.toml`、`hatch_build.py`、`docs/environment.md` |

## 已知边界

- 复习阶梯是 `review.py` 里的常量（13 档，1 分钟到 1 年），不通过配置暴露；只存每点的当前状态，没有复习历史表。
- `kits.json` 仍是独立文件（内含明文 API Key），不在 `data.db` 里。
- 会话只活在窗口生命周期内，不落盘。
- 抽取是一次请求整段返回，不支持流式；端点不支持 tool calling 时直接报错，不做降级。
- 没有 schema 版本号与迁移机制，加列需手工探测。
