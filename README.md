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

组件清单与常见问题见 [docs/environment.md](docs/environment.md)。

## 运行

```shell
uv sync
uv run sciscitor
```

首次启动会在用户配置目录生成 `kits.json`，其中只有一个名为 `Local Ollama` 的 kit，指向本机 Ollama；需要别的服务时改建这个 kit，或者新建一个。

窗口顶部是菜单栏。`Settings` → `Settings…` 打开配置界面，`Kits` 是其中的一页：左列是全部 kit，可以新增、复制、删除，右侧编辑名称、Base URL、API Key、模型和上下文窗口。点 OK 才写入配置文件，点 Cancel 不落盘；列表里选中的那一行同时也是之后请求所用的 kit。`Kit` 菜单列出全部 kit，当前使用的那一项带勾，点另一项即切换，末尾的 `Edit kits…` 直接打开配置界面的这一页。头部灰字显示当前 kit 和它使用的模型；切换只影响下一个请求，正在输出的回答不受影响。

问答按轮次保留在窗口里，每次提问都把整段对话一起发给模型，回答按 Markdown 渲染，可以选中复制。

输入框内 Enter 发送、Shift+Enter 换行，输入法组词时回车只用于选词。发送期间按钮变为 Stop，点击即中断请求，已经输出的内容保留为一条消息。New chat 清空当前对话，之后的提问从空上下文重新开始。

每条回答下方一行显示这次回答的耗时、输出速度和输入/输出 token 数，流式输出期间实时累加。窗口底部显示整段对话的累计耗时、平均输出速度，以及最近一次回答占用的上下文比例（例如 `context 1,250 / 32,768 (3.8%)`）。端点随流回报真实 token 数时直接用该值，未回报时按字符估算；百分比的分母是当前 kit 的 Context window，需要与模型实际的上下文窗口一致，填 `0` 则隐藏百分比。注意上下文比例不是 token 总消耗：历史每轮都会重发，累计消耗按各条回复的 `in + out` 求和。

## 开发

```shell
uv run ruff check
uv run ruff format
uv run pytest
```
