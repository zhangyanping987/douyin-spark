# 使用详解与配置参考

README 只保留最短路径；这里是完整细节（CLI、配置字段、登录恢复、判定口径、通知规则、排错）。

---

## CLI 速查

```bash
python start.py                 # 一键：装依赖 + 配置向导 + 启动控制台（有桌面自动开浏览器）
python start.py --service       # 一键部署后台服务：登录自启动 Web 控制台
python start.py --no-open       # 启动控制台但不自动开浏览器
python start.py --port 8789     # 换端口
python run.py web               # 直接启动控制台（默认 127.0.0.1:8787）
python run.py setup             # 配置向导（问答生成 config.json）
python run.py setup-notify      # 飞书群机器人一键配置（只需 1 个链接）
python run.py doctor            # 环境体检
python run.py schedule          # 每日定时调度（三平台通用）
python run.py mcp               # 启动 MCP server（供 AI Agent 调用）
```

子命令（等价于控制台里的按钮）：

| 命令 | 作用 |
|---|---|
| `run.py login [--account 名字] [--no-cookie] [--show] [--no-push-qr]` | 扫码登录（先试本机 cookie 可选加速） |
| `run.py targets` | 只读：列出会话列表里的好友名 + 火花状态 |
| `run.py check` | 只读：检查登录态 |
| `run.py plan [--only 关键字]` | 只读：今天会发给谁、为什么 |
| `run.py send [--dry-run] [--only 关键字] [--limit N] [--force]` | 发送（`--dry-run` 演练不按发送） |
| `run.py verify [--only 关键字] [--fix-state]` | 只读核对今天到底发没发 |
| `run.py notify [文案]` | 推一条测试消息到通知后端 |

不带 `--account` 的遍历命令会跑 `accounts/` 下所有账号，账号之间隔 5 秒。

---

## 多账号

每个抖音号一个目录，登录态、名单、账本、日志、截图全部分开：

```
accounts/
  me/   profile/  config.json  .state/  logs/     # 主账号
  alt/  profile/  config.json  .state/  logs/     # 备用账号
```

每个账号的 `config.json` 里 `label` 字段用于通知区分：`🔥 抖音续火花 [主账号] 08:49`。
同一台机器同一公网 IP 跑多个号，风控概率高于单号，建议错开时间、减少名单。

---

## 配置（config.json）

| 字段 | 含义 |
|---|---|
| `targets` | 好友昵称或备注，页面显示什么就写什么；重名用备注区分。**只发名单里的人** |
| `options.mode` | `sticker`（默认）=官方续火花火焰贴纸；`text`=发 `messages` 里的文字 |
| `messages` | `mode=text` 时随机选一条；支持 `{greet}` `{date}` `{time}` `{weekday}` |
| `dry_run` | true = 全局演练模式 |
| `options.max_targets` | 单次最多发几个人（默认 20；模板写 5） |
| `options.delay_sec` | 好友之间的随机间隔 `[8, 20]` |
| `options.headless` | 默认 true；调试时可 false（需要图形界面） |
| `options.login_timeout` | 扫码等待秒数（默认 300） |
| `options.policy` | `at_risk`（默认，只发快断/重燃中）或 `all`（名单全发） |
| `options.expiring_days` | 「N 天后消失」且 N ≤ 该值才发，默认 99 等于全发 |
| `options.notify` | 跑完推不推通知（模板默认 `false`） |
| `options.notify_always` | true = 名单为空也推；默认有动作就推 |
| `options.notify_backend` | `auto` / `feishu` / `webhook` / `none` |
| `options.webhook_url` | Webhook 或飞书群机器人地址；留空读全局 `notify.json` / `FEISHU_WEBHOOK` |
| `options.auto_relogin` | 登录失效时自动恢复（本机浏览器 cookie → 二维码）；默认 true |
| `options.cookies_txt` | 任意浏览器导出的 Netscape `cookies.txt` 路径；空=自动找 |
| `options.firefox_profile` | 兼容旧字段：指定 Firefox profile 路径 |

---

## 登录（浏览器无关）与失效自动恢复

1. **本机浏览器 cookie 免扫码加速（可选）**：
   - **通用 `cookies.txt`**：Chrome / Edge / Safari / Firefox 用扩展（如「Get cookies.txt LOCALLY」）导出 Netscape 格式，放到项目根目录或账号目录，或 `options.cookies_txt` 指定；纯标准库解析、不解密；
   - **Firefox `cookies.sqlite`**：本机 Firefox 登着抖音时自动只读探测。
   - 仅本机内存使用，不改浏览器文件、不外传。
2. **二维码（通用兜底）**：cookie 拿不到时出二维码；过期自动刷新；等 `options.login_timeout` 秒。仅 `feishu` 后端能推图片，`webhook`/`none` 时二维码留在 `logs/login-qr.png` 与控制台任务卡片。
3. **文字告警兜底**：都失败才推文字提醒（带原因）。

排错：

- `没有可用的本机浏览器 cookie`：没有 `cookies.txt`、Firefox 没登录或 cookie 过期，走二维码即可。
- 登录等待中出现「滑块/安全验证/操作频繁」会立即停手。
- 登录成功后二维码截图自动删除；判定未登录会自动留证据 `logs/<日期>/login-fail-*.png`。

---

## 通知规则

**飞书群机器人（最简单）**：群里添加自定义机器人 → 复制 Webhook → `python run.py setup-notify`，写入全局 `~/.config/douyin-spark/notify.json`，所有账号通用；仅支持文字。

**飞书自建应用（支持推二维码图片）**：设 `FEISHU_APP_ID` / `FEISHU_APP_SECRET` / `FEISHU_CHAT_ID`，或写入 `~/.config/douyin-spark/notify.json` 的 `feishu` 字段；需要 `im:message`、`im:resource` 权限。

**Webhook**：`notify_backend: "webhook"` + `webhook_url`；飞书群机器人链接自动用飞书格式，通用地址收到 `{"text": "..."}`。

什么时候推：

| 情况 | 推不推 |
|---|---|
| 有人发出 / 有人失败 | ✅ 推，失败和跳过逐条列原因 |
| 全部跳过（如重跑时账本已记） | ❌ 不推；`notify_always=true` 才推 |
| 名单为空 | ❌ 不推；`notify_always=true` 才推 |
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

---

## 发的是什么与回执判据

默认发抖音官方「续火花」贴纸：点输入框右侧按钮 → 表情面板第一格就是「续火花」→ 点它直接发出。

**回执判据**：按「最新时间组」（`MessageBoxTimetimeLayout`）变化判定，不数消息条数（虚拟列表会卸载旧行导致误报）。点之前记下最新组时间戳与内容，点之后要求它确实变了且含同款贴纸资源 id 的表情消息；判据未命中 → 记失败 + 截图，不重发。

文字模式用「输入框是否被清空」判定。

---

## verify（只读核对）

```bash
./.venv/bin/python run.py verify                 # 核对名单里所有人
./.venv/bin/python run.py verify --only 好友F    # 只核对名字带关键字的
./.venv/bin/python run.py verify --fix-state     # 把「实际已发但账本没记」补进 sent.json
```

看最新 3 个时间组，要求组时间戳是今天且组内有同款贴纸；逐人输出 `✓ 今天已发 / · 今天没发 / ? 不确定`。

---

## 名字匹配与改名跟随

1. 先滚会话列表按标题找（昵称或其中一部分）；2. 找不到用搜索框；搜索多条且对不上时直接放弃不赌。
3. 好友改名：第一次选中后把 `sec_uid` 记到 `accounts/<账号>/.state/identities.json`，之后自动用新名找人，`targets` 不用改。`plan` 只读不写；手动修正可编辑 `identities.json`。

---

## 火花状态怎么读

| 图标 | 文字 | 含义 | 发不发 |
|---|---|---|---|
| 灰色 | `60` | 火花还在，今天未点亮 | **发** |
| 彩色 | `61` | 今天已点亮 | 跳过 |
| 灰色 | `重燃中 1/3` | 断了重燃，今天没点 | **发** |
| 彩色 | `重燃中 2/3` | 今天点过了 | 跳过 |
| 灰色 | `6 天后消失` | 快没了 | **发** |
| 无 | 无 | 从无火花 | 跳过 |

> 只看文字会把「灰火 + 60 天」误判成健康。发出 ≠ 点亮：对方不回复可能不推进。

---

## 排错

| 现象 | 原因 / 处理 |
|---|---|
| 退出码 3：未登录 | 登录态过期，重跑 `run.py login` 扫码 |
| `未找到好友「X」` | `run.py targets` 看列表里真实名字 |
| `输入框内容与预期不一致` | 页面结构变了，看 `logs/` 日志与截图 |
| 退出码 1 且日志有风控提示 | 当天停手，隔 1–2 天再试并减少人数 |
| 没收到通知 | `run.py notify` 自测；检查 `notify_backend` / 凭据 / `webhook_url` |
| `找不到会话列表容器` | 抖音改版，改 `dspark/page.py` 顶部 `SEL_LIST` 等选择器 |
| `贴纸没确认发出…` | 看 `<好友>-failed.png`；用 `run.py verify --only <好友>` 只读核对，别直接补发 |
| 报告失败但人收到了 | `run.py verify`；误报用 `--fix-state` 补账本 |
| 退出码 5 / 「已有任务在运行」 | 同账号同时只允许一个任务，等结束或停掉任务 |
| 控制台打不开 / 端口占用 | 换端口 `start.py --port 8789`；确认访问 `127.0.0.1` |

---

## 回滚

```bash
python start.py --uninstall-service   # 停自启动 Web 服务
bash install.sh --uninstall           # Unix：停 systemd 定时任务
rm -rf accounts/me/profile            # 退出登录
rm -rf .venv .browsers                # 删依赖（约 850MB）
```
