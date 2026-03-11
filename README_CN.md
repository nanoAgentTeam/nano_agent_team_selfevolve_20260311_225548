# nano_agent_team_selfevolve

[English](README.md) | 中文文档（本页）

`nano_agent_team_selfevolve` 是基于 [`nano_agent_team`](https://github.com/zczc/nano_agent_team) 的二次开发分支，核心能力是**无人值守的自我演化工作流**，由多 Agent 团队协作完成自主改进。

完整框架文档（架构、TUI/CLI 细节、工具系统）请参考[上游 README](https://github.com/zczc/nano_agent_team)。

---

## 项目背景

自我演化工作流让代码库在无人干预的情况下跨轮次自主改进。每一轮遵循固定的流水线：

```
Phase 0（调研）→ 审计 → 架构师 → 开发者 → 测试 → 审阅 → 合并
```

每轮由多个专职 Agent 协作完成：

| Agent | 职责 |
|---|---|
| **Architect（架构师）** | 基于调研与审计结果决定本轮构建内容 |
| **Developer（开发者）** | 实现功能或完成集成 |
| **Tester（测试）** | 编写并运行测试，执行质量门控 |
| **Auditor（审计）** | 扫描代码库中的死代码、空白点和改进机会 |
| **Reviewer（审阅）** | 合并前进行最终代码审查并给出批准意见 |

支持的 LLM 提供商：Qwen、OpenAI、DeepSeek、Step、Moonshot 以及任何兼容 OpenAI 接口的服务商。

---

## 本次运行设置

| 参数 | 值 |
|---|---|
| **演化轮次** | 5 |
| **使用模型** | `ltcraft/claude-opus-4-6` |
| **运行时间戳** | `20260311_225548` |
| **运行脚本** | `evolve_session.sh` |

`evolve_session.sh` 编排了一个完整的自动化会话流程：

1. **清理** — 删除上次演化残留文件
2. **演化** — 通过 `evolve.sh` 运行 N 轮
3. **录屏** — 通过 ffmpeg 录制屏幕（macOS）
4. **调试** — 通过 Claude Code CLI 分析结果并测试新功能
5. **文档** — 写入/更新 `README.md` 和 `README_CN.md`
6. **推送** — 提交并推送到 GitHub

---

## 运行结果

本次会话 **5 轮全部通过（PASS）**。

| 轮次 | 时间戳 | 类型 | 功能 | 结果 |
|---|---|---|---|---|
| r1 | 2026-03-11 22:55 | FEATURE | DataAnalysisTool | PASS |
| r2 | 2026-03-12 00:40 | INTEGRATION | ArxivSearchTool 接入 | PASS |
| r3 | 2026-03-12 01:44 | FEATURE | CodeAnalysisTool | PASS |
| r4 | 2026-03-12 02:01 | FEATURE | MarkdownExportTool | PASS |
| r5 | 2026-03-12 02:55 | FEATURE | TokenUsageTracker | PASS |

### 新增能力

**r1 — DataAnalysisTool**（`backend/tools/data_analysis.py`）
结构化 CSV/JSON 数据分析工具，支持三种操作：`describe`、`query`、`aggregate`。零外部依赖（仅标准库）。38 个单元测试，全部通过。

**r2 — ArxivSearchTool 接入**（`backend/tools/arxiv_search.py`）
将已有但未注册的工具接入 `tool_registry.py`、`main.py`、`agent_bridge.py`，并重构为继承 `BaseTool`。11 个集成测试，全部通过。

**r3 — CodeAnalysisTool**（`backend/tools/code_analysis.py`）
基于标准库 `ast` 模块的 Python 代码结构分析工具，支持四种操作：`list_symbols`、`get_imports`、`get_structure`、`complexity_score`。15 个单元测试，全部通过。

**r4 — MarkdownExportTool**（`backend/tools/markdown_export.py`）
Agent 可调用的 Markdown 文件输出工具，支持自定义标题和章节结构。16 个单元测试，全部通过。

**r5 — TokenUsageTracker**（`backend/tools/token_usage_tracker.py`、`src/core/middlewares/token_tracking.py`）
Token/费用追踪器（单例）+ Agent 可调用的查询工具 + `StrategyMiddleware` 拦截 LLM 响应并按模型/会话累计使用量统计。4 个测试类共 21 个单元测试，全部通过。

### 各轮涉及的修改文件

- `backend/tools/` — 5 个新工具文件
- `src/core/middlewares/token_tracking.py` — 新增中间件
- `backend/llm/tool_registry.py` — 每轮更新
- `main.py` — 每轮更新
- `src/tui/agent_bridge.py` — 每轮更新
- `tests/` — 6 个新测试文件（共 101 个测试用例）
- `docs/system_design.md` — 每轮更新

---

## 调试结果

演化后分析（`evolve_session.sh` Phase 3）对每个新工具及其接入点进行了检查。

**发现的问题：**
- 所有 5 个工具已正确注册到 `tool_registry.py`，并接入两个入口点（`main.py` 和 `agent_bridge.py`）。
- 第 2 轮需要二次迭代：ArxivSearchTool 初始实现未通过 `BaseTool` 继承检查，同轮内由 Developer2 修复。
- 第 3 轮产生一个非阻塞性质量警告（CodeAnalysisTool 中的误报自匹配），无需处理。
- 各轮之间未检测到回归问题。

**当前功能可用性：**

| 工具 | CLI 可用 | TUI 可用 |
|---|---|---|
| DataAnalysisTool | 是 | 是 |
| ArxivSearchTool | 是 | 是 |
| CodeAnalysisTool | 是 | 是 |
| MarkdownExportTool | 是 | 是 |
| TokenUsageTracker | 是 | 是 |

---

## 快速开始

### 1. 安装

```bash
git clone https://github.com/<your-org>/nano_agent_team_selfevolve.git
cd nano_agent_team_selfevolve
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. 配置

编辑 `backend/llm_config.json` 选择服务商，并导出对应的 API 密钥：

```bash
export OPENAI_API_KEY="你的密钥"
export DASHSCOPE_API_KEY="你的密钥"
# 根据需要配置其他服务商密钥
```

也可传入密钥文件：

```bash
python main.py --keys /path/to/keys.json
```

### 3. 运行

普通 Agent 模式：

```bash
python main.py "你的任务指令"
```

可选 TUI 交互界面：

```bash
python tui.py
```

### 4. 自进化模式

```bash
# 运行 5 轮（默认模型）
bash evolve.sh 5

# 指定模型运行 10 轮
bash evolve.sh 10 qwen/qwen-plus

# 在当前轮结束后安全停止
touch .evolution_stop
```

---

## 项目结构

```
.
├── backend/
│   ├── llm/                   # 引擎、提供商、中间件链、工具注册表
│   └── tools/                 # 工具实现（DataAnalysis、CodeAnalysis 等）
├── docs/
│   └── system_design.md       # 架构参考文档
├── evolution_reports/         # 各轮次 Markdown 报告
├── src/
│   ├── core/
│   │   └── middlewares/       # StrategyMiddleware 实现
│   ├── prompts/               # Agent 提示词协议文件
│   └── tui/                   # 终端 UI 与 Agent Bridge
├── tests/                     # 单元测试与集成测试
├── evolve.sh                  # 轮次化演化循环脚本
├── evolve_session.sh          # 完整自动化会话脚本（录屏+调试+文档+推送）
├── evolution_history.jsonl    # 仅追加式轮次历史日志
├── evolution_state.json       # 当前演化状态快照
├── main.py                    # CLI 入口
└── tui.py                     # TUI 入口
```

---

## License

MIT — 详见 [LICENSE](LICENSE)。
