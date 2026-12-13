# 开发环境配置

单进程 Python 应用，运行入口统一在仓库根目录。

## 组件清单

| 组件 | 版本 | 获取方式 |
| --- | --- | --- |
| Windows | 11 x64 | — |
| uv | 0.9 及以上 | `winget install Astral-sh.uv` |
| Python | 3.12 / 3.13 | 由 uv 下载并托管，无需手工安装 |
| Ollama | 可选 | 仅需要本地模型时安装，见 [ollama.md](ollama.md) |

不需要 Visual Studio、CMake、Ninja 或 vcpkg。

## Python 版本

`pyproject.toml` 中声明 `requires-python = ">=3.12,<3.14"`。uv 会挑一个满足条件的解释器下载到自己管理的目录，与机器上其他 Python 安装互不影响，因此本机的 miniconda、系统 Python 都不会被使用。

需要固定解释器时可显式安装：

```shell
uv python install 3.13
```

`uv.lock` 入库，锁定全部依赖的精确版本；`uv sync` 依据它重建环境。

## 安装步骤

### 1. 安装 uv

```shell
winget install Astral-sh.uv
```

### 2. 安装依赖

```shell
uv sync
```

首次执行会下载托管解释器与全部依赖，并创建 `.venv`。

### 3. 配置端点

首次启动时已经有一个名为 `Local Ollama` 的 kit，指向本机 Ollama。需要其他服务时从菜单 `Settings` → `Settings…` 打开配置界面（`Kits` 是其中一页）修改或新建，详见下面的「Kit 配置」。抽取使用的指令同样在配置界面里改，见「Prompt 配置」。

## Kit 配置

一个 kit 是一组具名的端点设置，恰有一个处于激活状态。配置只存在一个文件里：

```text
%LOCALAPPDATA%\Sciscitor\kits.json
```

路径取自 Qt 的 `AppConfigLocation`，即 `C:\Users\<用户名>\AppData\Local\Sciscitor`。

| 字段 | 默认值 | 说明 |
| --- | --- | --- |
| Name | `Local Ollama` | kit 的名称，同一个文件内唯一 |
| Base URL | `http://127.0.0.1:11434/v1` | OpenAI 兼容端点，必须带 `/v1` 前缀 |
| API Key | `ollama` | 本地服务忽略该值，但客户端要求非空；留空时自动填占位符 |
| Model | `qwen3:14b` | 发送请求时使用的模型名 |
| Context window | `32768` | 模型的上下文窗口大小，只用于底部累计行的上下文百分比；填 `0` 隐藏百分比 |

运行期配置来自该文件。切换 kit 或保存编辑都会立即写回；文件缺失或损坏时回落成单个默认 kit，窗口照常启动。

## Prompt 配置

`Extract` 页用哪套指令抽取，由一条具名的 prompt 决定；选择器就在该页顶部，选中即写盘，下一次启动沿用。一条 prompt 只有名称和指令文本，`question` / `answer` / `source` 三个输出字段由程序固定，不可配置。

| 内容 | 来源 | 说明 |
| --- | --- | --- |
| 内置 prompt | 程序代码 | 目前一条 `Knowledge points`，只读、不随编辑改变，随版本更新；不会写入数据库 |
| 自定义 prompt | `data.db` 的 `prompt` 表 | 在配置界面 `Prompts` 页新建或复制而来，可改名、改文、删除，全部删光也不影响内置项 |

自定义 prompt 与知识点存在同一个数据文件里（与 kit 同目录）：

```text
%LOCALAPPDATA%\Sciscitor\data.db
```

`prompt` 表只有 `name`（主键）与 `instructions` 两列，顺序按写入先后；当前选用哪条 prompt 记在 `config` 表的一行 `prompt_active` 里，它不是外键——选中的可能是内置 prompt，而内置项在表里没有行。写列表与写选点在同一条事务里，所以选中的名字不会指向一个已被删掉的 prompt。表缺失、文件损坏或某行缺名称/缺指令时，该行被忽略，只剩内置项可用。名称在全部 prompt 内唯一（大小写不敏感），因此复制内置项会得到 `Knowledge points 2` 这样的名字；指令留空会在点 OK 时报错。

配置界面 `Prompts` 页的 `OK` 只保存列表，**不改变**当前使用的 prompt；切换只在 `Extract` 页的下拉框里发生，或由「当前项被删除」触发——此时回落到列表第一条，也就是内置项。`Extract` 页的 `Edit…` 打开配置界面并停在当前生效项；从菜单 `Settings` → `Settings…` 进来则停在 `Kits` 页，点左侧 `Prompts` 时选中第一条。

## 验证安装

```shell
uv run ruff check     # 静态检查
uv run pytest         # 对话与流式的冒烟测试
uv run sciscitor      # 启动窗口
```

## 已知问题

**启动时提示 `module "QtQuick.Controls" is not installed`**

`PySide6-Essentials` 应当包含该 QML 模块。若当前版本未提供，装完整包即可：

```shell
uv add pyside6
```

**发送后报连接失败**

端点不可达。确认 Ollama 正在运行，或当前 kit 的 Base URL 指向的服务可用；地址缺少 `/v1` 也会失败，因为客户端走 OpenAI 兼容协议。

**改了 kit 但没生效**

kit 只在配置界面点 `OK` 时落盘，点 `Cancel` 丢弃全部改动；另外列表里选中的那一行才是之后请求使用的 kit。菜单 `Kit` 里的勾表示下一请求所用的 kit。

**kits.json 里是明文 API key**

该文件按当前用户权限存放，不随仓库分发。共用机器时不要在里面填长期密钥。

**改了 prompt 但没生效**

配置界面 `Prompts` 页点 `OK` 只保存列表，不改变当前使用的 prompt。切换在 `Extract` 页的下拉框里，选中即写盘；`prompts.json` 的 `active` 字段记的就是它。当前项是按名字记录的，所以给它改名会让选择回落到内置项。

**内置 prompt 改不了**

内置项是程序代码里的常量，只读且随版本更新，所以不进 `prompts.json`。要改就用 `Duplicate` 复制一份，副本可以直接编辑。

**报 `Could not save the kits file`**

配置目录不可写。检查 `%LOCALAPPDATA%\Sciscitor` 的权限，或把它从同步盘/只读挂载中移出。
