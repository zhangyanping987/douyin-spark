# 最傻瓜用法：把提示词复制给 AI Agent

不需要懂命令行。装一个能执行终端命令的 AI Agent，把下面任意一段提示词**整段复制**发给它，剩下的它来做。

## 支持的 AI Agent 软件（点击跳转官网下载）

**国内软件都可以用**（选能执行本地终端命令 / 操作电脑的桌面端或工作模式）：

| 软件 | 出品方 | 官网 |
|---|---|---|
| **豆包 / 豆包工作** | 字节跳动 | https://www.doubao.com/download/ |
| **WorkBuddy** | 腾讯 | https://www.workbuddy.cn |
| 通义灵码 / 通义 | 阿里 | https://lingma.aliyun.com/ |
| CodeBuddy | 腾讯云 | https://www.codebuddy.ai/ |
| 文心快码 Comate | 百度 | https://comate.baidu.com/ |
| 智谱清言 / CodeGeeX | 智谱 | https://chatglm.cn/ · https://codegeex.cn/ |
| Kimi | 月之暗面 | https://www.kimi.com/ |
| 腾讯元宝 | 腾讯 | https://yuanbao.tencent.com/ |
| 讯飞星火 | 科大讯飞 | https://xinghuo.xfyun.cn/ |
| 扣子 Coze | 字节跳动 | https://www.coze.cn/ |

**海外软件**：Claude Code（https://claude.ai/code）、Cursor（https://www.cursor.com/）、
Codex（https://openai.com/codex/）、Windsurf（https://windsurf.com/）、Cline（https://cline.bot/）、
Aider（https://aider.chat/）、Gemini CLI（https://github.com/google-gemini/gemini-cli）。

> 关键条件：Agent 需要能**执行终端命令**（或提供“电脑操作/终端”能力）。
> 只用纯网页聊天版时，可以让它生成操作步骤、或把命令发给你复制执行，效果不如桌面端一键代劳。
> 无论哪个软件，提示词内容完全通用，不需要改。

## 一、超短版（推荐）

```text
请帮我在这台电脑上部署并启动开源项目「抖音续火花」：
1. 克隆仓库：git clone https://github.com/zhangyanping987/douyin-spark.git
2. 进入目录执行：python3 start.py --service
   （Windows 用 py -3 start.py --service；它会自动装依赖、用默认值生成配置、注册登录自启动并启动控制台）
3. 完成后用 curl http://127.0.0.1:8787/api/system 确认已启动，把地址发给我，并提醒我在网页里扫码登录抖音。
注意：只监听 127.0.0.1；不要修改默认风控参数；不要上传登录态或任何凭据。
```

## 二、完整版（含检查与回退）

```text
请帮我在本机部署「抖音续火花」（开源仓库 https://github.com/zhangyanping987/douyin-spark），
目标：装好依赖、生成默认配置、注册登录自启动的本地 Web 控制台并启动它。

执行步骤：
1) 检查系统已有 Python 3.10+；没有就先安装。
2) mkdir -p ~/douyin-spark && cd ~/douyin-spark
   git clone https://github.com/zhangyanping987/douyin-spark.git .
   （若目录已存在则直接进入）
3) 运行：python3 start.py --service    （Windows 用 py -3）
   - 自动创建 .venv、安装 playwright 与 Chromium（失败自动切国内镜像）
   - 自动用推荐默认值生成 accounts/me/config.json（好友名单暂时为空，之后在网页里填）
   - 注册登录自启动服务（Linux systemd --user / macOS launchd / Windows 任务计划程序）并立即启动
4) 如果服务注册失败，改为前台运行 python3 start.py --no-open，并告诉我原因。
5) 用 curl -s http://127.0.0.1:8787/api/system 验证返回包含 "version"，把地址告诉我。
6) 提醒我在网页里的操作顺序：新建或选择账号 → 扫码登录 → 列出好友 → 只读计划 → 演练 → 发送。

约束：只监听 127.0.0.1；不要修改风控默认值（间隔 8–20 秒、daily 每人一次、at_risk、贴纸模式）；
不要上传任何 cookie、登录态或凭据到公网。
```

## 三、想顺便配通知（飞书 1 个链接）

Agent 执行完部署后，再发这句：

```text
请帮我配置飞书群机器人通知：先运行 python3 run.py setup-notify 看指引，
我把 Webhook 链接发给你后，帮我保存并发一条测试消息。
```

也可以让 Agent 接入本项目的 MCP server，直接用工具配置（见下节）。

## 四、接入 MCP 后一句话配置

把下面配置加入 Agent 的 MCP 配置（`~/.workbuddy/mcp.json` / Claude / Cursor，详见 [MCP.md](MCP.md)）：

```json
{
  "mcpServers": {
    "douyin-spark": {
      "command": "python3",
      "args": ["~/douyin-spark/run.py", "mcp"]
    }
  }
}
```

之后对 Agent 说「帮我配飞书」「把好友设成 张三、李四」「看看环境缺什么」即可
（`setup_feishu_bot` / `set_targets` / `get_status` 等 9 个工具）。

## 提示词为什么安全

- 只监听 `127.0.0.1`，不对公网暴露；
- `start.py --service` 只装依赖、用默认值建配置、注册本机自启动，不发送任何消息；
- 不会修改风控默认值；不会上传登录态或凭据；
- 提示词本身不含任何密钥；飞书 Webhook 由你自己粘给 Agent。

## 如果不成功

让 Agent 执行 `python3 run.py doctor` 看缺什么，或把报错发给它；也可以回退到手动步骤：[README](../README.md)。
