# 零基础安装与使用手册（Windows / macOS / Linux）

这份文档写给**从没用过命令行、不懂 Python 也能照着做**的人。全程复制粘贴或双击，不用手写代码，也不用改 JSON 文件。

> 🤖 **连命令都不想敲？** 复制一段提示词给 AI Agent，它会自己装好：[AGENT_PROMPT.md](AGENT_PROMPT.md)。
>
> 三平台统一入口：**`start`**——双击 `start.bat`（Windows）/`start.command`（macOS），或运行 `bash start.sh`（Linux），它会自动装环境、引导配置、打开中文网页控制台。

---

## ⚠️ 开始前必读（30 秒）

1. 这个工具会**用程序模拟操作你的抖音账号**，抖音用户协议不允许这样做，账号有被限流/风控的风险，本项目不保证零风险。
2. **只发给自己本来就天天聊的人**，不要群发陌生人，不要改成营销话术。
3. 别把发送间隔调小、别一次发很多人——默认「随机间隔 8–20 秒、每天每人只发一次」就是为降低风险设的。
4. 出问题立刻停：控制台里停掉任务，或按 `Ctrl+C` 停止定时调度。

---

## 一、按你的系统选一条最短路径

### 🪟 Windows（原生支持，不用 WSL）

1. **装 Python 3.10+**：去 [python.org/downloads](https://www.python.org/downloads/)，下载安装，**勾选「Add Python to PATH」**，一路下一步。
   - 验证：打开「终端 / PowerShell」，输入 `py -3 --version`，显示 `Python 3.10` 以上即可。
2. **下载项目**：在 GitHub 页面点 `Code → Download ZIP`，解压到一个没有中文和空格的文件夹，例如 `D:\douyin-spark`。
3. **双击 `start.bat`** → 首次自动装依赖（约 3–5 分钟）、自动问 6 个问题生成配置，最后打开控制台。
4. 浏览器访问 **http://127.0.0.1:8787**，之后都在界面里点鼠标。

> 双击后终端窗口要**保持开着**控制台才运行；关掉窗口即停止。想后台每天自动跑见「第五节」。

### 🍎 macOS

1. **装 Python 3.10+**（二选一）：
   - 推荐：装 [Homebrew](https://brew.sh/) 后终端跑 `brew install python@3.12`
   - 或去 [python.org/downloads](https://www.python.org/downloads/) 下载安装包
   - 验证：终端输入 `python3 --version`，显示 3.10 以上即可。
2. **下载项目**：`git clone https://github.com/zhangyanping987/douyin-spark.git`（或下载 ZIP 解压）。
3. **双击 `start.command`**（若提示「无法打开，来自身份不明的开发者」：右键 → 打开 → 打开），首次自动装依赖并引导配置。
4. 浏览器访问 **http://127.0.0.1:8787**。

### 🐧 Linux（Ubuntu / Debian / 其他）

```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip git
git clone https://github.com/zhangyanping987/douyin-spark.git
cd douyin-spark
bash start.sh
```

浏览器访问 **http://127.0.0.1:8787**。

> 三个系统的 `start` 背后都是同一个 `start.py`，行为完全一致；命令行也可统一用 `python start.py`。

---

## 二、首次配置（不用手写 JSON）

`start` 首次运行会自动进入配置向导，问 6 个问题，**每个直接回车就用推荐默认值**：

| 步骤 | 问什么 | 新手建议 |
|---|---|---|
| 1 | 账号名（英文/数字） | 回车用 `me` |
| 2 | 中文备注名 | 回车用 `主账号` |
| 3 | 好友名单 | 可先留空，登录后用「列出好友」看真实名字再填 |
| 4 | 发贴纸还是文字 | 回车用 `1`（官方续火花贴纸，最稳） |
| 5 | 发给哪些人 | 回车用 `1`（只发快断的，省动作） |
| 6 | 要不要运行通知 | 回车用 `1`（先不开）；选 `2` 可一键配飞书群机器人（只需 1 个链接） |

生成的文件在 `accounts/me/config.json`，以后想改直接在网页控制台改，或重跑 `python run.py setup --force`。

> 💡 **想开通知又嫌配置麻烦？** 飞书群只需 1 个链接：`python run.py setup-notify`，粘贴即可，所有账号通用。
> 甚至可以让 AI Agent 代劳：把本项目的 [MCP](MCP.md) 接入后，说一句「帮我配飞书」就完成。

![控制台概览](images/overview.png)

---

## 三、正式开跑（先只读，再演练，最后才真发）

在控制台「账号」页，按这个顺序点 4 个按钮；前 3 个**都不会真的发出消息**：

1. **扫码登录**（每个号一次）：抖音 → 扫一扫 → 相册选最新二维码。Windows/macOS 也可点「扫码登录」后开可见窗口扫。
   - 扫码对任何浏览器/系统都通用；想免扫码可把任意浏览器（Chrome/Edge/Safari/Firefox）导出的 `cookies.txt` 放到项目目录，或本机 Firefox 登着同号时会自动搬 cookie。
2. **列出好友**：看页面里好友真实显示的名字，核对/补填名单。
3. **只读计划** `plan`：看今天会发给谁、为什么（不输入、不发送）。
4. **演练** `send --dry-run`：真打字但不按发送。

确认无误后再点「发送」（会弹二次确认）。

![账号详情](images/account.png)

![发送前二次确认](images/confirm.png)

> 喜欢用命令行的话，等价命令是：
> `run.py login` → `run.py targets` → `run.py plan` → `run.py send --dry-run` → `run.py send`
> （Windows 用 `py -3 run.py ...`，Mac/Linux 用 `python3 run.py ...`）

---

## 四、界面导览

| 页面 | 你能做什么 |
|---|---|
| **概览** | 看账号数、今日已发进度、最近任务 |
| **账号** | 新建账号、改名单、改配置、7 个快捷操作、实时输出与登录二维码、日志截图 |
| **任务** | 历史任务完整输出、停止正在跑的任务 |
| **日志** | 按账号翻运行日志和发送截图 |
| **设置** | 环境体检、切换浅色/深色、风险提示 |

界面跟随系统自动浅/深色，也可在「设置」手动切换：

![浅色外观](images/overview-light.png)

---

## 五、让它每天自动跑（三平台通用，推荐）

**最简单、跨平台**：开一个终端常驻运行：

```bash
python run.py schedule              # 每天 08:30 ± 25 分钟自动发（随机错峰降风控）
python run.py schedule --at 09:00   # 改时间
python run.py schedule --once --dry-run  # 立即演练一次，确认调度正常
```

- 纯 Python 实现，**Windows / macOS / Linux 都能用，不用装 systemd / 任务计划程序**。
- 窗口保持开着即可；按 `Ctrl+C` 停止。电脑重启后重新运行一次。
- 同一账号同一时刻只允许一个任务，与网页控制台并发时会自动跳过，不会重复发。

### 想让 Web 控制台开机/登录自启动（三平台一条命令）

```bash
python start.py --service            # 注册为登录自启动后台服务，并立即启动
python start.py --uninstall-service  # 卸载
```

会自动按系统注册：Linux `systemd --user`、macOS `launchd`、Windows 任务计划程序。

### 想让系统级后台常驻（可选）

| 系统 | 方式 |
|---|---|
| Linux | `bash install.sh` 装 systemd 用户定时器（每天 08:30 ± 25 分钟）；`bash install.sh --uninstall` 卸载。锁屏也跑需 `sudo loginctl enable-linger $USER` |
| macOS | 用 `launchd`：把 `deploy/douyin-spark.plist` 里的路径改成你的项目路径，复制到 `~/Library/LaunchAgents/` 后 `launchctl load ~/Library/LaunchAgents/douyin-spark.plist` |
| Windows | 「任务计划程序」→ 创建基本任务 → 触发器「每天」→ 操作「启动程序」：`py -3`，参数 `run.py schedule --once`，起始位置填项目目录 |

> 三种方式和 `schedule` 二选一即可，不要同时开，避免重复触发（虽有账号锁兜底）。

---

## 六、常见报错对照表

| 提示 / 现象 | 怎么办 |
|---|---|
| Windows 双击 `start.bat` 闪退 | 装 Python 时没勾「Add Python to PATH」；或路径含中文/空格。见「第一节」 |
| `'py' 不是内部或外部命令` | 重装 Python 勾选 Add to PATH，或改用 `python start.py` |
| `python3: command not found` / 版本太旧 | 回「第一节」装 Python 3.10+ |
| `No module named pip` / 创建 venv 失败 | Ubuntu 跑 `sudo apt install -y python3-venv python3-pip` |
| 依赖 / Chromium 下载卡住 | `start.py` 会自动切国内镜像；网络仍不通先配代理再重跑 |
| 提示「没有配置文件」 | 跑 `python run.py setup`，或打开控制台点「新建账号」 |
| `未找到好友「X」` | 跑 `run.py targets` 看页面里真实显示的名字，填那个名字或备注 |
| 退出码 `3` / 未登录 | 跑 `run.py login` 重新扫码 |
| 退出码 `5` / 「已有任务在运行」 | 同一账号同时只能跑一个任务，等当前任务结束或在「任务」页停掉 |
| 控制台打不开 / 端口占用 | 换端口 `python start.py --port 8789`，确认访问的是 `127.0.0.1` |
| 没收到通知 | 先跑 `python run.py setup-notify` 配飞书群机器人（1 个链接最省事）；或 `run.py doctor` 看环境（详见 [README](../README.md#通知飞书--webhook--mcp)） |
| 报告说失败、但人其实收到了 | 跑 `run.py verify` 只读核对；确认误报后加 `--fix-state` 补账本，别直接重发 |

任何时候不确定环境对不对，先跑：

```bash
python run.py doctor
```

---

## 七、名词小词典

| 词 | 意思 |
|---|---|
| **账号 `me` / `accounts/me`** | 每个抖音号一个文件夹，登录态、名单、日志互不干扰 |
| **`targets`** | 好友名单，写抖音里显示的名字或你设的备注 |
| **贴纸模式 / 文字模式** | 默认发抖音官方「续火花」火焰贴纸；也可改成自己写的话术 |
| **演练 `dry-run`** | 真打字但不按发送，用来安全检查 |
| **账本 `.state/sent.json`** | 记录今天给谁发过，防止重复发 |
| **`verify` 只读核对** | 直接翻聊天记录确认今天到底发没发，不发任何消息 |
| **`127.0.0.1`** | 本机地址，控制台只在你自己电脑上能打开，别人访问不到 |
| **`schedule`** | 内置的每日定时循环，跨平台，不用系统定时器 |

---

## 下一步

- 想了解全部功能与配置字段：[README.md](../README.md)
- 想看控制台的每个按钮与接口：[Web 控制台手册](WEB_CONSOLE.md)
- 让 AI Agent 帮你完成配置：[MCP 接入](MCP.md)
- 想了解各平台差异与部署细节：[平台支持说明](PLATFORMS.md)
- 想了解代码怎么组织：[架构说明](ARCHITECTURE.md)
- 参与改进：[贡献指南](../CONTRIBUTING.md)
