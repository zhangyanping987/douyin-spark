# 架构与运行原理

## 模块分层

```
start.py                跨平台一键启动器（自动装依赖 + 配置向导 + 控制台）
start.bat / start.command / start.sh  三平台双击/命令行入口
run.py                  CLI 入口（参数解析、账号遍历、锁包装、退出码）
dspark/
  env.py                跨平台 venv / pip / 浏览器路径探测
  setup.py              零基础配置向导、飞书群机器人一键配置与环境体检
  mcp_server.py         内置 MCP server（stdio JSON-RPC，供 AI Agent 完成配置）
  schedule.py           跨平台内置每日定时调度
  service.py            三平台自启动服务（systemd / launchd / 任务计划程序）
  config.py             配置加载、校验、路径计算
  browser.py            Playwright 持久化浏览器会话（固定指纹）
  page.py               抖音聊天页 DOM 原语（选择器、JS 注入、选中校验、贴纸回执）
  identity.py           好友稳定身份（sec_uid）与改名解析
  send.py               主流程：打开页面 → 选人 → 发贴纸/文字 → 确认 → 截图 → 记账 → 通知
  verify.py             只读核对：看聊天记录，不发送
  login.py              扫码登录 + 登录失效自动恢复（本机浏览器 cookie → 二维码）
  cookies.py            通用浏览器 cookie 读取（任意浏览器 cookies.txt + Firefox）
  firefox.py            兼容层（旧接口委托至 cookies.py）
  notify.py             通知门面（按 notify_backend 分发，保留 feishu(text, timeout) 接口）
  notify_feishu.py      飞书后端（文本 + 二维码图片）
  notify_webhook.py     通用 Webhook 后端（文本）
  locks.py              账号级 flock 文件锁
  web.py                本地 Web 控制台服务（标准库 http.server）
  log.py                按账号分目录的日志写入
ui/                     控制台前端（index.html / app.css / app.js）
```

## 单账号数据流

```
config.json ──► Config ──► browser.Session(profile_dir)
                              │
                              ▼
                     page.open_chat / wait_ready
                              │
             ┌────────────────┼────────────────┐
             ▼                ▼                ▼
       identity.py       scan_streaks      notify / login
      (sec_uid 改名)     (火花状态判定)    (失效恢复)
             │                │
             └────────┬───────┘
                      ▼
               send / verify 判定
                      │
                      ▼
        .state/sent.json（今日账本） + logs/<日期>/<好友>-ok.png（取证）
```

## 目录与状态文件

单账号直接放项目根目录；多账号放 `accounts/<名字>/`：

| 路径 | 内容 |
|---|---|
| `config.json` | 名单 `targets`、话术 `messages`、开关 `options` |
| `profile/` | Playwright 持久化浏览器 profile（**含登录态，切勿提交**） |
| `.state/sent.json` | 今日已发账本 `{"date": "YYYY-MM-DD", "sent": [...]}` |
| `.state/identities.json` | 好友 `sec_uid` / `uid` / 上次昵称，用于改名跟随 |
| `.state/last-run.json` | 上次运行结果（发出/失败/跳过明细） |
| `.state/run.lock` | 账号级文件锁 |
| `logs/<日期>/` | 运行日志与发送截图 |

`logs/` 与 `accounts/me/logs/login-qr.png` 用于取证与扫码；`.gitignore` 已屏蔽全部登录态、账本、日志与截图。

## 并发与锁

- 同一账号的浏览器 profile 带独占锁，不可并发。
- `run.py` 所有账号级命令（`login` / `check` / `targets` / `plan` / `send` / `verify`）统一通过 `locks.account_lock(cfg.data_dir)` 获取非阻塞文件锁：Unix 用 `fcntl.flock`，Windows 用 `msvcrt.locking`。
- 拿不到锁时记一行日志并以退出码 5 结束；控制台内则直接返回 409。
- 多账号遍历时（`run.py send` 不带 `--account`），每个账号独立加锁，账号之间间隔 5 秒。

## 退出码

| 码 | 含义 |
|---|---|
| 0 | 成功 |
| 1 | 运行出错 / 触发风控，当天停手 |
| 2 | 参数错误（如 `login` 指定了多个账号） |
| 3 | 未登录 / 登录态失效（触发自动恢复后仍失败） |
| 4 | 会话列表未就绪 |
| 5 | 账号被占用（定时任务或控制台正在跑） |

## 发送与回执判据

- **贴纸模式（默认）**：点输入框右侧按钮 → 表情面板第一格「续火花」→ 直接发出。判据是「最新时间组」：消息列表为 `column-reverse` 虚拟列表，只能按第 0 个时间组的内容/时间戳变化判断，不能数消息条数。
- **文字模式**：`mode=text`，用输入框是否被清空判定（`wait_sent`）。
- 判据未命中一律记失败并截图，不起草重发（宁可漏报，不重复打扰）。

## 火花状态判定

会话列表每行标题后的标记按**图标颜色**判定（不是文字）：灰色=今天还没点亮→发；彩色=今天已点亮→跳过；无火花→跳过。详见 [README.md](../README.md#火花状态怎么读plan-用的就是它)。

## 通知

`notify.py` 提供统一门面 `feishu(text, timeout=20)` 与 `send_image(path)`，由 `configure(cfg)` 按 `notify_backend` 分发：

| 后端 | 文本 | 图片（二维码） | 凭据 |
|---|---|---|---|
| `auto` | 有飞书自建应用凭据走飞书，否则走 webhook（含飞书群机器人） | 同选中后端 | 见下 |
| `feishu`（自建应用） | ✅ | ✅ | 环境变量 `FEISHU_APP_ID` / `FEISHU_APP_SECRET` / `FEISHU_CHAT_ID`，或 `~/.config/douyin-spark/notify.json` 的 `feishu` |
| `webhook`（含飞书群机器人） | ✅（飞书链接自动用 `{"msg_type":"text","content":{"text":...}}`，通用用 `{"text":...}`） | ❌（留本地图） | `options.webhook_url`、环境变量 `FEISHU_WEBHOOK`，或全局 `notify.json` 的 `webhook` |
| `none` | ❌ | ❌ | 无 |

飞书群机器人只需 1 个 Webhook 链接（`python run.py setup-notify`，或用 MCP 工具 `setup_feishu_bot`），无需自建应用与权限；但只支持文本，二维码留在本地与控制台。

非主流程的通知失败不会抛异常拖垮发送流程。

## 测试

10 个离线测试脚本，均不联网、不启动浏览器、不推真实通知：

| 脚本 | 覆盖 |
|---|---|
| `tests/test_identity.py` | 改名解析、身份匹配 |
| `tests/test_select.py` | 选中校验、名字归一化 |
| `tests/test_report.py` | 通知报告拼装、跳过原因 |
| `tests/test_relogin.py` | 登录失效恢复两条路径 |
| `tests/test_webui.py` | Web 控制台 API、账号 CRUD、配置校验、动作白名单与 confirm、并发取消、文件锁、路径穿越、令牌、坏配置、CSRF |
| `tests/test_setup.py` | 名单解析、配置生成与校验、原子写入与不覆盖、交互向导端到端、环境体检 |
| `tests/test_cross_platform.py` | 跨平台 venv 路径、文件锁、定时计算、启动器入口、平台差异 |
| `tests/test_notify_bot_mcp.py` | 飞书群机器人识别与一键配置、全局 webhook、MCP 协议与配置工具 |
| `tests/test_cookies_txt.py` | 任意浏览器导出的通用 cookies.txt 解析与加载 |
| `tests/test_service.py` | 自启动服务模板（systemd / launchd / Windows 任务）与启动器辅助 |

```bash
pip install -r requirements.txt      # 测试只 import playwright，无需 playwright install
for f in tests/test_*.py; do python "$f"; done
```

CI（`.github/workflows/ci.yml`）在 Python 3.10 / 3.12 上跑同一组测试。
