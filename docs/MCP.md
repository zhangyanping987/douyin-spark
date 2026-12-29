# MCP 接入：让 AI Agent 帮你完成配置

项目内置了一个纯标准库实现的 [MCP](https://modelcontextprotocol.io/) server（stdio JSON-RPC 2.0），
把「配置飞书、通知、账号、名单」等工具暴露给 AI Agent。你只要对 Agent 说一句「帮我配飞书」，
它就能调用工具把配置写好并发测试消息，**不用手动填 JSON、不用记命令**。

零外部依赖，随项目一起启动：`python run.py mcp`。

## 快速接入

在项目目录下把下面内容加到对应客户端的 MCP 配置里，把 `__APP_DIR__` 和 `__PYTHON__` 换成实际路径
（`__PYTHON__` 用 `.venv` 的 python：Windows `.venv\Scripts\python.exe`，Unix `.venv/bin/python`）：

```json
{
  "mcpServers": {
    "douyin-spark": {
      "command": "__PYTHON__",
      "args": ["__APP_DIR__/run.py", "mcp"]
    }
  }
}
```

| 客户端 | 配置文件位置 |
|---|---|
| WorkBuddy | `~/.workbuddy/mcp.json`（在「自定义连接器」里点「信任」启用） |
| Claude Desktop | macOS `~/Library/Application Support/Claude/claude_desktop_config.json`；Windows `%APPDATA%\Claude\claude_desktop_config.json` |
| Cursor | 项目 `.cursor/mcp.json` 或全局 `~/.cursor/mcp.json` |
| 其它 MCP 客户端 | 按各自的 stdio server 配置方式填上面的 command/args |

> 国产 AI Agent（豆包、通义灵码、CodeBuddy、文心快码等）只要支持 MCP stdio 配置，同样填上面的 command/args 即可；选软件与下载见 [AGENT_PROMPT.md](AGENT_PROMPT.md)。

> 没装依赖时先跑 `python start.py --install-only`；仅做配置不需要 Chromium 也能用 MCP 工具，但环境体检会提示依赖未装。

## 能做什么（工具清单）

| 工具 | 作用 |
|---|---|
| `get_feishu_bot_guide` | 返回飞书群机器人 3 步配置指引（去哪点、怎么拿链接） |
| `setup_feishu_bot` | 传入 Webhook 链接，一键写入全局配置并发测试消息；所有账号通用 |
| `configure_notify` | 配置通知后端（`none` / `auto` / `feishu_bot` / `feishu` / `webhook`），可作用于单个账号或全局 |
| `test_notify` | 发一条测试消息验证是否接通 |
| `get_status` | 环境体检 + 通知状态 + 下一步建议 |
| `list_accounts` | 列出账号、名单人数、通知开关 |
| `create_account` | 新建账号（名字/中文名/名单/模式/策略） |
| `set_targets` | 设置某账号的好友名单 |
| `configure_account` | 修改模式、策略、通知开关、单次上限、间隔等安全项 |

**不会做的事**（安全边界）：不暴露任意文件读写、不导出登录态、不发送真实续火花消息、不上传任何凭据。
账号名白名单 `[A-Za-z0-9_-]`，Webhook 链接必须 `https://`，所有 stdout 只输出 JSON-RPC。

## 对 Agent 说的话（示例）

- 「帮我配飞书通知」→ Agent 先调 `get_feishu_bot_guide` 给你 3 步指引，拿到链接后调 `setup_feishu_bot`。
- 「这是飞书机器人链接 https://open.feishu.cn/open-apis/bot/v2/hook/xxx，配一下并发条测试」→ 调 `setup_feishu_bot`。
- 「把账号 me 的好友名单改成 张三、李四」→ 调 `set_targets`。
- 「新建一个备用账号 alt」→ 调 `create_account`。
- 「检查一下环境还缺什么」→ 调 `get_status`。

## 手动配置（不用 MCP 也行）

不想要 Agent 的话，一条命令同样简单：

```bash
python run.py setup-notify    # 粘贴飞书群机器人链接，自动保存并发测试消息
```

详见 [README 的通知章节](../README.md#通知飞书--webhook--mcp)。
