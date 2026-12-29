# 抖音续火花（本机无头浏览器版）

![抖音续火花 · 项目横幅](docs/assets/banner.png)

每天定时用无头 Chromium 打开 [抖音聊天网页版](https://www.douyin.com/chat)，给配置里的固定好友各发一条消息，维持聊天火花。
不用 root、不装系统包、不碰手机；登录态保存在本机浏览器 profile 里，二维码截图后手机扫一次即可。

> 选择器和输入方式参考了开源实现 [DouYinSparkFlow](https://github.com/2061360308/DouYinSparkFlow)（MIT）与 [douyin-spark](https://github.com/Xiaowu-0916/douyin-spark)，本仓库是自写的精简版（无 AI 陪聊，多账号靠 `accounts/` 目录）。

> 🟢 **零基础 / 三平台开箱即用？从这里开始**：[《零基础安装与使用手册》](docs/QUICKSTART.md) —— Windows 双击 `start.bat`、macOS 双击 `start.command`、Linux 跑 `bash start.sh`，自动装环境、问答生成配置、打开中文网页控制台，全程不用手写 JSON。

---

## ⚠️ 必读：风险与免责声明

1. **抖音用户协议不允许用程序模拟操作，账号有被限流/风控的可能。** 这是所有续火花方案的共同前提，本项目不保证零风险。
2. 降低风险的做法已写进默认值，请不要调激进：真人式逐行输入、发送前随机停顿、好友间随机间隔 8–20 秒、每天每人只发一次、单次人数上限（模板默认 5）、页面出现"滑块/验证码/操作频繁"立刻停手。
3. **只发给自己本来就天天聊的人**，不要群发陌生人，不要改成营销话术。这条比任何代码技巧都重要。
4. 出问题立刻停：控制台里停掉任务，或按 `Ctrl+C` 停止 `run.py schedule`；systemd 用户可 `systemctl --user disable --now douyin-spark.timer`。
5. 本项目按 MIT 协议"按现状"提供，作者不对账号处罚、数据丢失或任何间接损失负责。

---

## 功能特性

- **贴纸/文字两种模式**：默认发抖音官方「续火花」贴纸；可切文字模式自定义话术（支持 `{greet}` `{date}` `{time}` `{weekday}` 占位符）。
- **多账号隔离**：每个抖音号一个目录，登录态、名单、账本、日志完全分开。
- **登录浏览器无关**：默认扫码（任何浏览器/系统通用）；可选免扫码加速——读任意浏览器导出的 `cookies.txt` 或本机 Firefox cookie；失效时自动恢复，都失败才发文字告警。
- **可靠的发送回执**：贴纸模式按"最新时间组"判定，不用不可靠的节点计数，避免虚拟列表误报。
- **只读核对** `verify`：怀疑通知不准时，直接看聊天记录，不重发。
- **改名自动跟随**：记住好友的 `sec_uid`，对方改昵称不用改 `targets`。
- **通知可插拔**：`feishu`（文本 + 二维码图片）/ `webhook`（通用文本）/ `none`。
- **本地 Web 控制台**：Apple / macOS 风格 UI，看总览、改配置、跑任务、看实时输出与日志截图；纯标准库实现，只监听本机。
- **三平台开箱即用**：Windows / macOS / Linux 统一 `start` 入口，自动装依赖、问答配置；跨平台文件锁、`schedule` 内置每日定时，无需系统定时器（详见 [平台支持说明](docs/PLATFORMS.md)）。
- **飞书 1 链接配好 + 内置 MCP**：群机器人只需 1 个 Webhook 链接；也可让 AI Agent 通过内置 MCP server 一句话完成配置（详见 [MCP 接入](docs/MCP.md)）。

![核心特性一览](docs/assets/features.png)

![三平台开箱即用](docs/assets/platforms.png)

![每天自动走完 5 步](docs/assets/workflow.png)

---

## 快速开始

> 完全零基础请看 [《零基础安装与使用手册》](docs/QUICKSTART.md)；下面给熟悉命令行的人速览。

环境要求：**Windows / macOS / Linux** 本机 + Python ≥ 3.10。

```bash
# 最省事：一键启动（自动装依赖 + 配置向导 + 打开控制台）
python start.py            # Windows 可直接双击 start.bat；macOS 双击 start.command

# 或手动装依赖：
bash bootstrap.sh          # Unix：venv + playwright + 无头 Chromium（约 700MB，落在 .browsers/）
python start.py --install-only   # 三平台通用

# 配置：问答向导，不用手写 JSON
python run.py setup
```

三步跑通：

```bash
# 1) 登录：默认扫码（任何浏览器通用）；如需免扫码可放 cookies.txt 或装了 Firefox 会自动读
./.venv/bin/python run.py login

# 2) 看看好友在页面里到底叫什么（备注优先，填 config.json 的 targets）
./.venv/bin/python run.py targets

# 3) 只读：今天会发给谁、为什么（不做任何操作，最安全的第一步）
./.venv/bin/python run.py plan

# 4) 演练（真输入但不按发送），确认无误再真发
./.venv/bin/python run.py send --dry-run
./.venv/bin/python run.py send
```

> 无头模式下二维码会按 `notify_backend` 推送：`feishu` 支持图片，能看到手机扫码；`webhook`/`none` 只留在本地 `logs/login-qr.png`，需自行打开看，或 `run.py login --show` 开桌面窗口扫。

---

## 多账号

每个抖音号一个目录，登录态、名单、账本、日志、截图全部分开：

```
accounts/
  me/   profile/  config.json  .state/  logs/     # 主账号
  alt/  profile/  config.json  .state/  logs/     # 备用账号
```

| 命令 | 作用 |
|---|---|
| `run.py login --account alt` | 给某个号扫码登录（每个号扫一次） |
| `run.py targets --account alt` | 列出这个号的好友，用来填它的 `targets` |
| `run.py send --account alt` | 只发这个号 |
| `run.py send` | **不发 `--account` 就遍历所有号**，账号之间隔 5 秒 |
| `run.py verify [--fix-state]` | 只读核对今天到底发没发（见下节） |
| `run.py check` / `plan` | 同样支持遍历 |

每个账号的 `config.json` 里多一个 `label` 字段，通知里用它区分：`🔥 抖音续火花 [主账号] 11-16 08:49`。

> 同一台机器同一公网 IP 跑多个号，风控概率高于单号。建议错开时间、减少名单。

---

## 本地 Web 控制台（Apple 风格 UI）

![深浅色控制台展示](docs/assets/showcase.png)

```bash
./.venv/bin/python run.py web                        # http://127.0.0.1:8787
./.venv/bin/python run.py web --port 9000 --token xx # 启用访问令牌
```

- 界面采用 Apple / macOS 风格（毛玻璃侧栏、分组列表、iOS 开关、分段控件、跟随系统浅色/深色，可在「设置」切换）；纯标准库服务 + 原生 JS，**不新增依赖、不加载任何外部资源**，离线可用。
- 页面：**概览**（统计、账号卡片、最近任务）/ **账号**（名单增删、配置表单、7 个快捷操作、实时任务输出与登录二维码、今日账本与上次结果、日志截图）/ **任务**（历史任务与输出、停止运行中任务）/ **日志**（按账号浏览 `.log` 与 `.png`）/ **设置**（系统检查、通知状态、令牌、外观、风险提示）。
- 安全边界：默认只绑定 `127.0.0.1`；`--token` 或 `DSPARK_WEB_TOKEN` 后 `/api/*` 需 `Authorization: Bearer <token>`；`send` 必须 `confirm=true` 且界面二次确认；账号名与文件路径严格白名单（拒绝路径穿越）；配置写入走临时文件 + 原子替换；`/api/*` 拒绝跨源 `Origin` 与非 `application/json` 请求（挡表单 CSRF）。
- 串行约束：同一账号同一时刻只允许一个任务。控制台内按账号互斥（重复启动返回 409），且 `run.py` 每次执行都会拿 `accounts/<名字>/.state/run.lock` 文件锁——定时任务在跑时控制台会提示稍后重试，定时任务遇到控制台在跑则跳过并以退出码 5 结束。
- 登录二维码：`feishu` 后端会同时推到飞书；`webhook` / `none` 时任务卡片里直接显示 `logs/login-qr.png` 供扫码，过期自动刷新。
- 监听非回环地址（`--host 0.0.0.0`）会在终端告警——控制台能操作你的抖音账号，请勿暴露公网。

界面细节：

| 概览 | 账号详情 | 发送二次确认 | 浅色外观 |
|---|---|---|---|
| ![概览](docs/images/overview.png) | ![账号](docs/images/account.png) | ![确认](docs/images/confirm.png) | ![浅色](docs/images/overview-light.png) |

---

## 每天自动跑

**三平台通用、最省事**（纯 Python 内置调度，无需系统定时器）：

```bash
python run.py schedule                    # 每天 08:30 ± 25 分钟随机错峰
python run.py schedule --at 09:00         # 改时间
python run.py schedule --once --dry-run   # 立即演练一次
```

前台常驻，按 `Ctrl+C` 停止；与网页控制台共享账号锁，不会重复发。

**Linux systemd（可选，交给系统托管）**：

```bash
bash install.sh        # 装 systemd --user 定时器
systemctl --user list-timers douyin-spark.timer
journalctl --user -u douyin-spark -n 50 --no-pager
```

`install.sh` 会按当前项目路径渲染 `deploy/douyin-spark.service` 里的 `__APP_DIR__`，装完单元文件在 `~/.config/systemd/user/`。想让**锁屏/未登录状态也照常跑**，执行一次 `sudo loginctl enable-linger $USER`。改时间：编辑 `deploy/douyin-spark.timer` 的 `OnCalendar` 后重跑 `bash install.sh`。

**macOS / Windows 系统级托管**：见 [平台支持说明](docs/PLATFORMS.md)（launchd plist / 任务计划程序）。多种方式二选一即可。

---

## 登录（浏览器无关）与失效自动恢复

登录态会过期。`send` 一旦发现未登录，按顺序自动补救，**扫成功就在同一轮继续发当天剩下的人**：

1. **本机浏览器 cookie 免扫码加速（可选）**：不绑定任何浏览器，支持两种来源——
   - **通用 `cookies.txt`**（推荐，Chrome / Edge / Safari / Firefox 都能用）：用浏览器扩展（如「Get cookies.txt LOCALLY」）导出 Netscape 格式，放到项目根目录或账号目录的 `cookies.txt`（或用 `options.cookies_txt` 指定路径），纯标准库解析、不碰浏览器内部数据库、不解密；
   - **Firefox `cookies.sqlite`**：若本机 Firefox 登着抖音，自动只读复制 cookie 注入 Playwright，免扫码。
   - 全程只读、只在本机内存里用，不修改浏览器文件、不外传。
2. **推二维码（通用兜底，任何浏览器都行）**：cookie 拿不到时，把二维码截图推到飞书，码过期会自动刷新并重推新图；等 `options.login_timeout` 秒（默认 300）。手机：飞书打开 → 保存图片 → 抖音「扫一扫 → 相册」选最新一张。
   - 仅 `feishu` 后端支持图片；`webhook`/`none` 时二维码只留本地 `logs/login-qr.png`，控制台「扫码登录」任务卡片里也能直接看到。
3. **文字告警兜底**：全都失败才推文字提醒，并带上失败原因，不会静默漏发。

手动命令：

```bash
./.venv/bin/python run.py login --account me              # 先试本机 cookie（可选），再扫码
./.venv/bin/python run.py login --account me --no-cookie  # 跳过 cookie，直接扫码（--no-firefox 同义）
./.venv/bin/python run.py login --account me --no-push-qr # 不推通知，只看本地图
./.venv/bin/python run.py login --show                    # 在桌面开窗口扫码
```

开关（`config.json` 的 `options`）：

| 字段 | 含义 |
|---|---|
| `auto_relogin` | 默认 `true`；`false` = 登录失效时不自动恢复，只推文字告警 |
| `cookies_txt` | 指定任意浏览器导出的 Netscape `cookies.txt` 路径；留空 = 自动找项目/账号目录下的 `cookies.txt` |
| `firefox_profile` | 兼容旧字段：指定 Firefox profile 路径；留空 = 自动找含抖音登录态且最近访问的那个 |

排错：

- `没有可用的本机浏览器 cookie`：没有 `cookies.txt`、Firefox 里抖音没登录 / 登的是别的号 / cookie 已过期，走二维码路径。用 Chrome/Edge/Safari 的话推荐导出 `cookies.txt`，或直接扫码（最简单）。
- `cookie 恢复失败（服务端可能已失效）`：cookie 看着有效但服务端已踢掉，也走二维码路径。
- `cookie 恢复失败（服务端可能已失效）`：cookie 看着有效但服务端已踢掉，也走二维码路径。
- 登录等待中出现「滑块/安全验证/操作频繁」会**立即停手**，不会继续点。
- 二维码截图登录成功后自动删除（`logs/login-qr.png`）；需要留证据用 `--no-push-qr` 手动看。
- **判定未登录时会自动留证据**：日志里打一行 `🧪 页面状态：{...}`，并把整页截图存到
  `logs/<日期>/login-fail-<时分秒>.png`（恢复后列表仍没加载出来则存 `list-not-ready-*.png`）。
  `plan` 只读，不会截图。

---

## 配置（config.json）

| 字段 | 含义 |
|---|---|
| `targets` | 好友昵称或你给的备注，页面显示什么就写什么；重名用备注区分。**只发名单里的人**——名单外的人即使长出新火花也不会被自动续，新火花要手动加进来 |
| `options.mode` | `sticker`（默认）=发抖音官方「续火花」火焰贴纸；`text`=发 `messages` 里的文字 |
| `messages` | 只有 `mode=text` 时才用，随机选一条；支持 `{greet}` `{date}` `{time}` `{weekday}` |
| `dry_run` | true = 全局演练模式 |
| `options.max_targets` | 单次最多发几个人（默认 20；模板写 5；名单超过这个数，后面的不会被发） |
| `options.delay_sec` | 好友之间的随机间隔 `[8, 20]` |
| `options.headless` | 默认 true；调试时改 false 能看见窗口（需要图形界面） |
| `options.login_timeout` | 扫码等待秒数 |
| `options.policy` | `at_risk`（默认，只发给快断/重燃中的人）或 `all`（名单里全发） |
| `options.expiring_days` | 「N 天后消失」且 N ≤ 该值才发，默认 99 等于全发 |
| `options.notify` | 跑完推不推通知（模板默认 `false`） |
| `options.notify_always` | true = 名单为空也推；默认名单里有人被处理（发出/失败/跳过）就推 |
| `options.notify_backend` | `auto`（有飞书凭据走飞书，否则走 webhook；会自动识别飞书群机器人链接）/ `feishu` / `webhook` / `none` |
| `options.webhook_url` | `webhook` 后端的 POST 地址；飞书群机器人链接会自动用飞书格式，通用地址收到 `{"text": "..."}`；留空则读全局 `~/.config/douyin-spark/notify.json`或 `FEISHU_WEBHOOK` |
| `options.auto_relogin` | 登录失效时自动恢复（本机浏览器 cookie → 二维码）；默认 true |
| `options.cookies_txt` | 任意浏览器导出的 Netscape `cookies.txt` 路径；空=自动找项目/账号目录 |
| `options.firefox_profile` | 兼容旧字段：指定 Firefox profile 路径；空=自动找最近的 |

---

## 通知（飞书 / Webhook / MCP）

![飞书 1 链接与 MCP 配置](docs/assets/notify_mcp.png)

通知完全解耦，凭据只从环境变量或用户配置目录读取，仓库里没有任何 secret。

### 最简单：飞书群机器人（只需 1 个链接，约 1 分钟）

不用建自建应用、不用 `app_id`/`app_secret`/`chat_id`、不用申请权限：

1. 飞书群 → 右上角「设置」→「群机器人」→「添加机器人」→「自定义机器人」
2. 复制生成的 Webhook 地址（形如 `https://open.feishu.cn/open-apis/bot/v2/hook/xxxx`）
3. 跑一条命令，粘贴链接即可（自动保存并发测试消息，所有账号通用）：

```bash
python run.py setup-notify
```

也可以直接让支持 MCP 的 AI Agent 帮你配——见 [MCP 接入](docs/MCP.md)：说一句「帮我配飞书」即可。
链接也可放进 `~/.config/douyin-spark/notify.json` 的 `"webhook"` 字段，或环境变量 `FEISHU_WEBHOOK`。

> 群机器人只支持**文字通知**；登录二维码仍保留在本地 `logs/login-qr.png` 与控制台任务卡片。
> 想让二维码也直接推到飞书，用下面的「飞书自建应用」。

### 飞书自建应用（文本 + 二维码图片）

需要远程推送登录二维码图片时用这个：

```bash
export FEISHU_APP_ID=cli_xxx
export FEISHU_APP_SECRET=xxx
export FEISHU_CHAT_ID=oc_xxx        # 或写进配置文件
```

或写入 `~/.config/douyin-spark/notify.json`：

```json
{
  "feishu": {
    "app_id": "cli_xxx",
    "app_secret": "xxx",
    "chat_id": "oc_xxx"
  }
}
```

需要飞书自建应用有发消息与上传图片的权限（`im:message`、`im:resource`），并把机器人拉进目标会话。

**Webhook 后端**：配置 `notify_backend: "webhook"` 与 `webhook_url`；若链接是飞书群机器人（`open.feishu.cn/open-apis/bot/v2/hook/`）会自动用 `{"msg_type":"text","content":{"text":...}}` 格式，通用地址收到 `{"text": "..."}`。**不支持图片**（二维码仍留本地 `logs/login-qr.png`）。

自测：

```bash
./.venv/bin/python run.py notify          # 推一条测试消息
./.venv/bin/python run.py notify "自定义文案"
```

**没成功的一个不漏**：名单里今天没发出去的人（失败 + 跳过）逐条列出并写原因，分「❌ 失败」「⏭ 跳过」两段，不截断。

什么时候推：

| 情况 | 推不推 |
|---|---|
| 有人发出 / 有人失败 | ✅ 推，失败和跳过逐条列原因 |
| 全部跳过（0 发出、0 失败，如重跑时账本已记） | ❌ 不推（避免噪音）；`notify_always` 改 true 才推 |
| 名单为空（还没配 `targets`） | ❌ 不推；`notify_always` 改 true 才推 |
| 登录态失效（退出码 3） | ✅ 推，附重登命令 |
| `--dry-run` 演练 | ❌ 不推 |

样例：

```
🔥 抖音续火花 [主账号] 11-16 08:49
发出 12 · 失败 2 · 跳过 4

❌ 失败 2 人（试过了但没发出去）
· 好友A —— 聊天输入框没就绪
· 好友C —— 消息没确认发出（输入框未清空）

⏭ 跳过 4 人（今天按规则没发）
· 好友B —— 今天已点亮（232）
· 好友H —— 没有火花记录
· 好友D —— 风控暂停（操作频繁），今天没再尝试
· 好友E —— 今天已经发过（账本已记）
```

跳过原因只有四类：`今天已点亮` / `没有火花记录`（火花判定）· `今天已经发过（账本已记）`（重跑）·
`风控暂停（X），今天没再尝试`（页面出现风控词：当次那人记失败，后面的人记跳过）·
`不匹配本次 --only` / `超出单次上限（本次最多 N 人）`（名单范围）。

---

## 发的是什么

默认发**抖音官方的「续火花」贴纸**（聊天里那个带小火的橙色大火焰），不是文字表情。

实现口径：点输入框右侧的按钮 → 弹出表情面板，第一格就是「续火花」→ **点它直接发出**，不经过输入框。

**回执判据**：不能数聊天区里的表情消息条数——消息列表是 `column-reverse` 的**虚拟列表**，只渲染视口附近十几行，追加一条会卸载最旧一行，计数会净增 0 导致误报。
现在的判据是「**最新时间组**」：消息按 `MessageBoxTimetimeLayout`（刚刚 / 09:55 / 昨天 09:55）分组，列表第 0 个子节点就是最新组。**点之前**记下最新组的时间戳和内容，**点之后**要求它确实变了（时间戳变成今天，或组内行数/内容变了），且最新组里有我发的、贴纸资源 id 与面板里那一格一致的表情消息。点空/没发出去 → 最新组不变 → 不会误报成功。

想改回发文字：`"mode": "text"`。文字模式用「输入框是否被清空」判定（`wait_sent`）。
两种模式都遵守：判据未命中 → 记失败 + 截图 + 不起草重发（宁可漏报，不重复发）。

---

## 今天到底发没发：`verify`（只读）

怀疑报告不准、又不想重发打扰人时用它——**只看聊天记录，不发送任何东西**：

```bash
./.venv/bin/python run.py verify                  # 核对名单里所有人
./.venv/bin/python run.py verify --only 好友F     # 只核对名字里带关键字的
./.venv/bin/python run.py verify --fix-state      # 顺手把「实际已发但账本没记」补进 sent.json
```

判据：看消息列表最新 3 个「时间组」，要求**组时间戳是今天**（刚刚 / `HH:MM` / `N 分钟前` / `N 小时前`）
**且**组里有我发的、贴纸资源 id 和当前表情面板「续火花」那一格一致的表情消息。
「N 小时前」在跨零点时会误判，跑完立刻核对不会碰到。

输出逐人 `✓ 今天已发 / · 今天没发 / ? 不确定`，并会点出账本和聊天记录对不上的名字。
`--fix-state` 只补「实际已发但账本没记」的，不会把没发的记成已发。

---

## 名字怎么匹配（备注 / 昵称都能用）

会话列表只显示昵称，不显示你设的备注。所以找人分两步：

1. 先滚会话列表按标题找（昵称、或昵称的一部分，如写「张」也能命中「张三」）
2. 找不到 → 打开左上角搜索框 → 输入名字 → 回车 → 在「联系人」结果里点**发消息**

保命规则：搜索返回**多条**且没有一条名字对得上时，脚本直接放弃并打印候选，**不会赌一个点进去发消息**。
匹配时会抹掉所有空格和零宽字符（搜索结果标题常是「张 三」，会话头是「张三」）。

### 好友改名后自动跟随

`targets` 是固定名字，好友一改昵称就会「会话列表里没找到」。现在每个 target 会在第一次被选中后
把稳定身份记到 `accounts/<账号>/.state/identities.json`（`sec_uid` / `uid`；conversationId 形如 `0:1:<对方uid>:<我的uid>`，不是昵称）。之后每天发送前，脚本会拿着已存的 `sec_uid` 向页面要**当前昵称**，
改过名就打印 `改名检测：旧名 → 新名` 并用新名找人；`targets` 里的名字不用改。通知仍用名单名，避免账本对不上。

- `plan` 只读：会解析并打印改名，但**不写** `identities.json`；`--dry-run` 同样只在真发送前才记录。
- 记录时机：选中好友成功后；所以**新增好友第一次发送时会自动补录**，不用手动维护。
- 页面内部结构变了/取不到 `sec_uid`：自动退回按昵称匹配，不影响当天发送。
- 手动修正某个好友的身份：编辑 `identities.json`，填 `"sec_uid": "MS4wLjABAAAA..."` 即可；找不到就把该项删掉。

---

## 火花状态怎么读（`plan` 用的就是它）

会话列表每行标题后面那块标记，代码直接从 DOM 里读，靠**图标颜色**判定（不是文字）：

| 图标 | 文字 | 含义 | 发不发 |
|---|---|---|---|
| 灰色 | `60` | 火花还在，但**今天还没点亮** | **发** |
| 彩色 | `61` | 今天已点亮（发完会 +1） | 跳过 |
| 灰色 | `重燃中 1/3` | 断了在重燃，今天没点 | **发** |
| 彩色 | `重燃中 2/3` | 今天点过了 | 跳过 |
| 灰色 | `6 天后消失` | 快没了 | **发** |
| 无 | 无 | 从来没有火花 | 跳过 |

> 只看文字会把「灰火 + 60 天」误判成健康而跳过，那天火花就断了。

**发出 ≠ 点亮**：重燃中的人可能需要**对方回复**才推进；工具能保证「你这一侧每天发到」，不保证对方侧点亮。

> ⚠️ `at_risk` 的取舍：健康的人不发，省动作、更不像机器；但如果你某天完全没和对方互动，
> 它可能第二天变成「重燃中」。头几天建议每天看一眼 `plan` 的输出；想稳就改成 `"policy": "all"`。

---

## 目录结构

```
start.py               跨平台一键启动器（自动装依赖 + 配置向导 + 控制台）
start.bat / start.command / start.sh  三平台双击/命令行入口（都调用 start.py）
run.py                 CLI：login / targets / check / plan / send / verify / notify / web / setup / setup-notify / doctor / schedule / mcp
dspark/env.py          跨平台 venv / pip / 浏览器路径探测
dspark/setup.py        零基础配置向导、飞书群机器人一键配置、环境体检
dspark/mcp_server.py   内置 MCP server（stdio JSON-RPC，供 AI Agent 完成配置）
dspark/schedule.py     跨平台内置每日定时调度
dspark/page.py         页面原语（选择器 + JS 注入 + 选中校验 + 贴纸回执）
dspark/send.py         主流程（发送 → 确认 → 截图 → 记账）
dspark/verify.py       只读核对（run.py verify）
dspark/login.py        扫码登录 + 登录失效自动恢复
dspark/cookies.py      通用浏览器 cookie 读取（cookies.txt + Firefox）
dspark/firefox.py      兼容层（旧接口委托至 cookies.py）
dspark/identity.py     好友稳定身份（sec_uid）与改名解析
dspark/browser.py      固定指纹的持久化浏览器
dspark/notify.py       通知门面（按 notify_backend 分发）
dspark/notify_feishu.py 飞书后端（文本 + 图片）
dspark/notify_webhook.py 通用 Webhook 后端（文本）
dspark/locks.py        账号级文件锁（定时任务与控制台互斥）
dspark/web.py          本地 Web 控制台服务（标准库，127.0.0.1）
dspark/config.py       配置加载与校验
ui/                    控制台前端（index.html / app.css / app.js，Apple 风格）
deploy/                systemd / launchd / timer 定时模板
tests/                 9 个离线测试脚本（不联网、不启动浏览器）
docs/                  零基础手册 / 平台支持 / Web 控制台手册 / MCP 接入 / 架构说明 / 宣传图与界面截图
accounts/<名字>/       profile(登录态) · config.json(名单) · .state(账本) · logs(截图)
logs/<日期>/<好友>-ok.png   每次发送后的截图取证
```

---

## 文档

- [🟢 零基础安装与使用手册](docs/QUICKSTART.md)：Windows / macOS / Linux 三平台，从装 Python 到每天自动跑，全程复制粘贴或双击，不用手写 JSON。
- [🤖 MCP 接入：让 AI Agent 帮你配置](docs/MCP.md)：WorkBuddy / Claude / Cursor 配置示例与 9 个工具清单。
- [平台支持说明](docs/PLATFORMS.md)：三平台支持矩阵、路径与锁差异、定时方式选择与特别提示。
- [Web 控制台使用手册与 API 参考](docs/WEB_CONSOLE.md)：启动、页面、快捷操作、串行互斥、HTTP API、安全边界。
- [架构与运行原理](docs/ARCHITECTURE.md)：模块分层、数据流、状态文件、锁、退出码、回执判据、通知分发。

---

## 开发与测试

```bash
pip install -r requirements.txt      # 测试只 import playwright，不需要 playwright install
for f in tests/test_*.py; do python "$f"; done
```

9 个脚本均不联网、不启动浏览器、不推真实通知（`tests/test_webui.py` 仅在 `127.0.0.1` 临时端口起本地 HTTP 服务）；CI 在 Python 3.10 / 3.12 上跑同一组测试。提交前请通读 [CONTRIBUTING.md](CONTRIBUTING.md)。

---

## 排错

| 现象 | 原因 / 处理 |
|---|---|
| 退出码 3：未登录 | 登录态过期，重跑 `run.py login` 扫码 |
| `未找到好友「X」` | 列表和搜索都没命中。跑 `run.py targets` 看列表里到底叫什么，或确认这个备注确实存在 |
| `输入框内容与预期不一致` | 页面结构变了，看 `logs/` 里当次日志与截图 |
| 退出码 1 且日志有"风控提示" | 当天停手，隔 1–2 天再试，并减少人数 |
| 没收到通知 | 先 `run.py notify` 自测；看 `notify_backend` 与飞书凭据/`webhook_url` 是否配置 |
| `找不到会话列表容器` | 抖音前端改版，改 `dspark/page.py` 顶部的 `SEL_LIST` 等选择器 |
| `贴纸没确认发出…` | 先看同目录 `<好友>-failed.png`：截图里已经有火焰贴纸 → 可能是回执误判；再用 `run.py verify --only <好友>` 只读核对，别直接补发 |
| 报告说失败、但人收到了 | 跑 `run.py verify` 看聊天记录；确认误报后 `--fix-state` 补账本，避免手动重跑重发 |
| 退出码 5 / 控制台提示「已有任务在运行」 | 同一账号同一时刻只允许一个任务：等定时任务结束，或在「任务」页停止控制台里正在跑的任务 |
| 控制台打不开 / 端口占用 | 换端口 `run.py web --port 8789`；确认访问的是 `127.0.0.1` 而不是其它机器 |

---

## 回滚

```bash
bash install.sh --uninstall     # 停定时任务，代码和登录态都留着
rm -rf accounts/me/profile .profile   # 退出登录（下次要重新扫码）
rm -rf .venv .browsers          # 删掉依赖（约 850MB）
```

---

## 致谢与许可

- 选择器与发送流程参考：[DouYinSparkFlow](https://github.com/2061360308/DouYinSparkFlow)（MIT）、[douyin-spark](https://github.com/Xiaowu-0916/douyin-spark）。
- 本项目代码为自写精简版，以 [MIT License](LICENSE) 发布。
