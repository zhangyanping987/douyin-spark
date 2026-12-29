# 抖音续火花（零基础开箱即用）

![抖音续火花 · 项目横幅](docs/assets/banner.png)

每天定时用无头 Chromium 打开 [抖音聊天网页版](https://www.douyin.com/chat)，给固定好友各发一条「续火花」贴纸（或自定义文字），维持聊天火花。三平台开箱即用，自带 Apple 风格本地 Web 控制台；纯标准库 + Playwright，**不引入任何 Web 依赖**。

> 选择器与发送流程参考了 [DouYinSparkFlow](https://github.com/2061360308/DouYinSparkFlow)（MIT）与 [douyin-spark](https://github.com/Xiaowu-0916/douyin-spark)；本仓库为自写精简版，多账号靠 `accounts/` 目录。

---

## ⚠️ 必读：风险与免责声明

1. **抖音用户协议不允许程序模拟操作，账号有被限流/风控可能**，本项目不保证零风险。
2. 默认值已按降风险调好，**请勿调激进**：随机间隔 8–20 秒、真人式逐行输入、每天每人只发一次、出现滑块/验证码/操作频繁立刻停手。
3. **只发给自己本来就天天聊的人**，不要群发陌生人，不要改成营销话术。
4. 按 MIT 协议「按现状」提供，作者不对账号处罚、数据丢失或任何间接损失负责。

---

## 🤖 最傻瓜：复制一段提示词给 AI Agent

电脑上装一个能执行命令的 AI Agent，把下面整段复制发给它，它会自己完成部署、配置、自启动并打开控制台：

**国内**：[豆包 / 豆包工作](https://www.doubao.com/download/) · [WorkBuddy](https://www.workbuddy.cn) · [通义灵码](https://lingma.aliyun.com/) · [CodeBuddy](https://www.codebuddy.ai/) · [文心快码](https://comate.baidu.com/) · [智谱清言](https://chatglm.cn/) · [Kimi](https://www.kimi.com/) · [腾讯元宝](https://yuanbao.tencent.com/) · [讯飞星火](https://xinghuo.xfyun.cn/) · [扣子 Coze](https://www.coze.cn/)
**海外**：[Claude Code](https://claude.ai/code) · [Cursor](https://www.cursor.com/) · [Codex](https://openai.com/codex/)

```text
请帮我在这台电脑上部署并启动开源项目「抖音续火花」：
1. 克隆仓库：git clone https://github.com/zhangyanping987/douyin-spark.git
2. 进入目录执行：python3 start.py --service
   （Windows 用 py -3 start.py --service；它会自动装依赖、用默认值生成配置、注册登录自启动并启动控制台）
3. 完成后用 curl http://127.0.0.1:8787/api/system 确认已启动，把地址发给我，并提醒我在网页里扫码登录抖音。
注意：只监听 127.0.0.1；不要修改默认风控参数；不要上传登录态或任何凭据。
```

装好后用浏览器打开 **http://127.0.0.1:8787** 即可使用（首次在网页里扫码登录）。
更多提示词（完整版 / 配飞书 / 接入 MCP）：[docs/AGENT_PROMPT.md](docs/AGENT_PROMPT.md)。

---

## 🚀 手动一键部署 Web 控制台

在项目目录执行（Windows 双击 `start.bat`、macOS 双击 `start.command`、Linux `bash start.sh` 等价）：

```bash
python start.py
```

**一条命令自动完成三件事**：
1. 创建 `.venv`、安装 playwright 与无头 Chromium（下载失败自动切国内镜像）
2. 首次使用进入问答配置（6 个问题，**直接回车用推荐值，不用写 JSON**）
3. 启动本地控制台 **http://127.0.0.1:8787**，有图形桌面时自动打开浏览器

> 只想装依赖或手动启动：`python start.py --install-only` 或 `python run.py web`。

![深浅色控制台展示](docs/assets/showcase.png)

---

## ⚙️ 自启动（后台常驻 / 每天自动）

**① 登录自启动 Web 服务**（三平台同一条命令）：

```bash
python start.py --service
```

按系统注册为原生服务——Linux `systemd --user`、macOS `launchd`、Windows 任务计划程序；登录后自动在后台常驻控制台，崩溃自动重启。

```bash
python start.py --uninstall-service   # 卸载（不动项目文件和登录态）
```

**② 每天定时自动续火花**：

```bash
python run.py schedule            # 每天 08:30 ± 25 分钟随机错峰
python run.py schedule --at 09:00 # 改时间
```

三平台通用，无需系统定时器；Linux 也可用 `bash install.sh` 装 systemd timer（详见 [平台支持](docs/PLATFORMS.md)）。

---

## 🖥 在网页控制台里完成一切

不用记命令：新建账号 → 扫码登录 → 列出好友 → 只读计划 → 演练 → 发送；实时输出、登录二维码、今日账本、历史任务、日志截图全在界面里。

| 概览 | 账号详情 | 发送二次确认 | 浅色外观 |
|---|---|---|---|
| ![概览](docs/images/overview.png) | ![账号](docs/images/account.png) | ![确认](docs/images/confirm.png) | ![浅色](docs/images/overview-light.png) |

![每天自动走完 5 步](docs/assets/workflow.png)

安全默认：只监听 `127.0.0.1`、`--token` 可加访问令牌、发送需二次确认、同一账号同一时刻只允许一个任务、配置原子写入与路径白名单。

---

## ✨ 特性

- **官方续火花贴纸** / 自定义文字两种模式
- **多账号隔离**：每个抖音号一个 `accounts/<名字>/` 目录，登录态、名单、账本、日志完全分开
- **登录浏览器无关**：默认扫码；可选任意浏览器导出的 `cookies.txt` 或本机 Firefox cookie 免扫码；失效自动恢复
- **可靠回执**：按「最新时间组」判定，避免虚拟列表误报；`verify` 只读核对、不重发
- **改名自动跟随**：记住 `sec_uid`，好友改昵称不用改名单
- **通知与 MCP**：飞书群机器人 `python run.py setup-notify` 一个链接搞定；或接入内置 MCP 让 AI Agent 一句话配置
- **三平台开箱即用**：Windows / macOS / Linux 统一 `start.py` 入口与跨平台文件锁
- **Apple 风格本地控制台**：深浅色、毛玻璃、零外部资源，离线可用

![核心特性一览](docs/assets/features.png)

---

## 📚 文档

| 文档 | 内容 |
|---|---|
| [🤖 复制提示词给 AI Agent](docs/AGENT_PROMPT.md) | 最傻瓜用法：超短版 / 完整版 / 配飞书 / MCP 提示词 |
| [🟢 零基础安装与使用手册](docs/QUICKSTART.md) | 从装 Python 讲起，三平台图文步骤、常见报错 |
| [使用详解与配置参考](docs/USAGE.md) | CLI、配置字段、登录恢复、判定口径、通知规则、排错 |
| [Web 控制台手册与 API](docs/WEB_CONSOLE.md) | 页面、快捷操作、串行互斥、HTTP API、安全边界 |
| [🤖 MCP 接入](docs/MCP.md) | WorkBuddy / Claude / Cursor 配置与 9 个工具 |
| [平台支持说明](docs/PLATFORMS.md) | 三平台支持矩阵、路径与锁差异、定时方式 |
| [架构与运行原理](docs/ARCHITECTURE.md) | 模块分层、数据流、状态文件、退出码 |
| [CHANGELOG](CHANGELOG.md) · [贡献指南](CONTRIBUTING.md) | 版本记录与提交约定 |

---

## 开发与测试

```bash
pip install -r requirements.txt      # 测试只 import playwright，不需要 playwright install
for f in tests/test_*.py; do python "$f"; done
```

10 个离线测试脚本均不联网、不启动浏览器、不推真实通知；CI 在 Python 3.10 / 3.12 上跑同一组测试。

---

## 致谢与许可

- 参考实现：[DouYinSparkFlow](https://github.com/2061360308/DouYinSparkFlow)（MIT）、[douyin-spark](https://github.com/Xiaowu-0916/douyin-spark）。
- 本项目以 [MIT License](LICENSE) 发布。
