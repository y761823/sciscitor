# AGENTS.md

这份文件规定**AI 应该怎么工作**。项目如何组织、代码在哪里，见 [ARCHITECTURE.md](ARCHITECTURE.md)——两者分工不重叠：这里管行为，那里管认知。

## 开始任务前

1. 先读 [ARCHITECTURE.md](ARCHITECTURE.md) 的「功能定位索引」，找到任务涉及的区域。
2. 再读那几处源码验证——文档是索引，代码是事实。
3. 只有当索引与代码都对不上时，才扩大搜索范围。
4. 任务触及存储、界面文案、依赖、模块边界时，先对照下面的硬约束再动手。

## 硬约束

**语言**
代码、注释、docstring、提交信息、界面源字符串一律英文；中文只出现在 Markdown 文档。

**风格**
以 `ruff` 的配置为准（`pyproject.toml`），不手工争论格式。改完必须跑检查与格式化。

**分层**
Qt 只允许出现在 `app.py` 与 `settings.py`；`store`、`library`、`llm/`、`review`、`i18n/` 一律不 import Qt。QML 只通过 `backend` / `language` 两个上下文属性访问 Python，不认识任何领域模块。

**存储三条契约**（改存储时必须同时满足）
- 读不产生副作用：从未写过的库不留下文件；
- 坏文件不静默降级：记下原因、拒绝写入，界面显示 `backend.dataError`；
- 一次 `add()` / `replace_all()` 一条事务，失败全回滚。

**数据库无 schema 版本号**
结构靠"表/列在不在"判断。第一次给已有表加列时，必须在打开时用 `PRAGMA table_info` 探测并拒绝过旧的表；只写 `CREATE TABLE IF NOT EXISTS` 会让旧文件在保存中途失败。

**界面文案必须可译**
QML 用 `qsTr()`，QObject 内用 `self.tr()`。新增 QML 文件或新增带 `tr()` 的模块时，必须把文件加进 `pyproject.toml` 的 `[tool.pyside6-project] files`，否则抽出时会被静默漏掉。

**依赖**
不新增运行时依赖，除非标准库与已装依赖确实做不到。

**抽取指令属于数据**
内置 prompt 是常量，改它的措辞等于改所有读者的抽取结果，要当成一次有意的行为变更。输出结构由代码固定，不通过配置暴露。

## 工具链

```shell
uv sync                 # 依赖
uv run sciscitor        # 运行窗口
uv run ruff check       # 静态检查
uv run ruff format      # 格式化
uv run pytest           # 全部测试
uv run pyside6-project lupdate .   # 抽出可译字符串到 .ts
uv run pyside6-project build .     # 编译 .ts 成 .qm
```

用法与配置细节以 [README.md](README.md) 与 [docs/](docs/) 为准，这里只记入口。

## 完成后验证

- 任何改动：`uv run ruff check && uv run ruff format --check && uv run pytest` 全绿。
- 改了窗口、绑定或新页面：另有离屏窗口测试覆盖，别跳过。
- 改了界面文案：`lupdate` → 填 zh/ja 译文、删 `type="vanished"` 旧条目 → `build`。
- 改了库结构：确认"读过不建文件""坏文件报错"两条仍然成立。
- 无法验证的部分要如实说明，不要用"应该可以"替代实测。

## 文档维护

- 只有**模块职责、依赖方向、关键入口、核心数据流**变化时才更新 [ARCHITECTURE.md](ARCHITECTURE.md)。
- 普通 bug 修复、局部实现调整、重构函数内部，不更新架构文档。
- 发现文档与代码不一致时：以代码为准，并顺手修正文档。
- 不要把实现细节、函数清单、代码片段写进架构文档——那里是导航索引，不是代码的替代品。

## 禁止

- 在 QML 里访问领域模块或 `sqlite3`。
- 在领域模块里自己 `sqlite3.connect`——连接归 `store.py`，每个进程一个。
- 在测试里连真实端点、读用户配置目录（一律用 `tmp_path`）。
- 替用户删除他磁盘上的数据文件。
- 未经明确要求执行 `git commit` / `git push`。
