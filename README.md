# sciscitor

基于 PySide6 + langchain 构建的 Windows 桌面 AI 客户端，单进程运行。

## 技术栈

| 模块 | 技术 |
| --- | --- |
| 界面 | PySide6（Qt Quick / QML） |
| 异步 | qasync（asyncio 与 Qt 事件循环共用） |
| 模型 | langchain-core + langchain-openai，任意 OpenAI 兼容端点 |
| 依赖管理 | uv（Python 解释器也由 uv 托管） |

## 环境要求

| 组件 | 版本 | 获取方式 |
| --- | --- | --- |
| Windows | 11 x64 | — |
| uv | 0.9 及以上 | `winget install Astral-sh.uv` |
| Python | 3.12 / 3.13 | 无需手工安装，`uv sync` 自动下载并托管 |
| 模型后端 | 任一 | 本地 Ollama（可选，见 [docs/ollama.md](docs/ollama.md)）或任意 OpenAI 兼容 API |

组件清单与常见问题见 [docs/environment.md](docs/environment.md)，多语言与译文维护见 [docs/i18n.md](docs/i18n.md)。

## 运行

```shell
uv sync
uv run sciscitor
```

首次启动会在用户配置目录生成 `kits.json`，其中只有一个名为 `Local Ollama` 的 kit，指向本机 Ollama；需要别的服务时改建这个 kit，或者新建一个。

窗口顶部是菜单栏。`Settings` → `Settings…` 打开配置界面，`Kits` 是其中的一页：左列是全部 kit，可以新增、复制、删除，右侧编辑名称、Base URL、API Key、模型和上下文窗口。点 OK 才写入配置文件，点 Cancel 不落盘；列表里选中的那一行同时也是之后请求所用的 kit。`Kit` 菜单列出全部 kit，当前使用的那一项带勾，点另一项即切换，末尾的 `Edit kits…` 直接打开配置界面的这一页。头部灰字显示当前 kit 和它使用的模型；切换只影响下一个请求，正在输出的回答不受影响。

问答按轮次保留在窗口里，每次提问都把整段对话一起发给模型，回答按 Markdown 渲染，可以选中复制。

从菜单 `Settings` → `Settings…` 打开的配置界面落在首项 `Common`，只有一项设置：界面语言，单选跟随系统 / English / 简体中文 / 日本語。默认跟随系统（按系统的首选语言列表，`zh*` 走简体、`ja*` 走日文、`en*` 走英文，一个都没有则英文），点 OK 后整窗立即换语言，不需要重启，Cancel 不改语言。选择记在用户配置目录下的 `settings.ini`，从未选过则不写任何键。

窗口顶部有两个页：`Chat` 是问答，`Extract` 把一段文本拆成知识点。`Extract` 页左边是输入（主题、粘贴的文本、`Extract` 按钮），右边是抽取出的条目，两栏各占满窗口高度。页顶选择用哪套指令（prompt）来抽取：内置的 `Knowledge points` 只读、随版本更新，旁边的 `Edit…` 打开配置界面的 `Prompts` 页，复制一份即可改成自己的；选择会记住，下一次抽取直接沿用。在左边粘入文本，点 `Extract` 后模型返回若干「问题 → 答案」对：问题是被定义的术语，答案是一句完整的定义，另附原文出处。结果先列在右边，可以逐条删除，改好主题后点 `Save` 才落盘，追加到用户配置目录下的 `data.db`，已存在的问题按「忽略大小写、空白和标点」判重并跳过，保存后提示新增与跳过的条数。

抽取是一次请求、整段返回（结构化输出，走端点的 tool calling），因此端点不支持工具调用时会直接报错；文本超出当前 kit 的上下文窗口的 80% 也会在请求前拒绝，并把估算值显示出来。等待期间只显示耗时，不显示输出文本。

知识点与自己写的 prompt 都存在同一目录下的 `data.db` 里（SQLite）：知识点在 `knowledge_point` 表，prompt 在 `prompt` 表，当前选用哪条 prompt 记在 `config` 表。数据库在第一次保存时才被创建，只读过就不会留下文件；`data.db` 损坏或不认识时窗口照常打开，`Extract`、`Review` 与设置页的 `Prompts` 会显示原因并拒绝保存，而不是把坏库当成空库——那会让下一次保存覆盖掉原有内容。

输入框内 Enter 发送、Shift+Enter 换行，输入法组词时回车只用于选词。发送期间按钮变为 Stop，点击即中断请求，已经输出的内容保留为一条消息。New chat 清空当前对话，之后的提问从空上下文重新开始。

每条回答下方一行显示这次回答的耗时、输出速度和输入/输出 token 数，流式输出期间实时累加。窗口底部显示整段对话的累计耗时、平均输出速度，以及最近一次回答占用的上下文比例（例如 `context 1,250 / 32,768 (3.8%)`）。端点随流回报真实 token 数时直接用该值，未回报时按字符估算；百分比的分母是当前 kit 的 Context window，需要与模型实际的上下文窗口一致，填 `0` 则隐藏百分比。注意上下文比例不是 token 总消耗：历史每轮都会重发，累计消耗按各条回复的 `in + out` 求和。

## 开发

```shell
uv run ruff check
uv run ruff format
uv run pytest
```
