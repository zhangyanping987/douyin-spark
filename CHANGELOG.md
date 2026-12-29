# Changelog

## 0.5.2 — 2026-12-29

Agent 提示词补齐国产软件与官网链接。

- `docs/AGENT_PROMPT.md` 软件列表补齐国内 AI Agent：豆包 / 豆包工作、WorkBuddy、通义灵码、CodeBuddy、文心快码、智谱清言 / CodeGeeX、Kimi、腾讯元宝、讯飞星火、扣子 Coze，并全部附官网直达链接；海外软件同样附链接。
- README「最傻瓜」章节同步补齐国内软件链接。

## 0.5.1 — 2026-12-29

最傻瓜的 Agent 提示词用法。

- 新增 `docs/AGENT_PROMPT.md`：可整段复制给 AI Agent（WorkBuddy / Claude Code / Cursor 等）的提示词——超短版、完整版、配飞书版与 MCP 接入版，Agent 自动完成安装、配置、登录自启动并启动控制台。
- README 最顶部新增「🤖 最傻瓜：复制一段提示词给 AI Agent」，优先于一键部署；手动一键部署与自启动保留在后。
- `run.py setup --yes` 支持无人值守生成默认配置；`start.py` 在非交互环境（Agent / 无终端）自动用默认配置，不阻塞问答。
- 新增 `tests/test_setup.py` 中 `test_noninteractive_setup` 用例；共 10 个测试脚本全通过。

## 0.5.0 — 2026-12-29

傻瓜式体验 + README 重构。

- `start.py` 真正一键傻瓜：有图形桌面时默认自动打开浏览器（`--no-open` 可关）；新增 `--service` 把 Web 控制台注册为登录自启动后台服务（Linux systemd --user / macOS launchd / Windows 任务计划程序），`--uninstall-service` 卸载。
- 新增 `dspark/service.py`：三平台服务定义模板与安装/卸载（纯标准库，纯函数模板便于测试）。
- README 重构：篇幅精简，把「一键部署 Web 控制台」「自启动」提到最前；CLI、配置字段、登录恢复、判定口径、通知规则与排错移到 `docs/USAGE.md` 详解，不再逐条罗列。
- 新增 `tests/test_service.py`（6 个离线用例）；共 10 个离线测试全通过。

## 0.4.1 — 2026-12-29

登录浏览器无关化 + README 宣传图扩充。

- 登录不再绑定 Firefox：默认扫码（任何浏览器/系统通用）；新增通用 Netscape `cookies.txt` 免扫码加速（Chrome / Edge / Safari / Firefox 均可导出，纯标准库解析、不解密、不碰浏览器数据库），支持项目/账号目录自动查找或 `options.cookies_txt` 指定。
- 新增 `dspark/cookies.py` 统一 cookie 读取；`dspark/firefox.py` 降为兼容层（旧接口委托）；`--no-cookie` 与 `--no-firefox` 同义；保留 Firefox 自动探测为可选加速。
- README 扩充为 6 张宣传图（横幅 / 特性 / 三平台 / 每日流程 / 深浅色展示 / 飞书+MCP）+ 4 张真实界面截图。
- 新增 `tests/test_cookies_txt.py`（4 个离线用例）；共 9 个离线测试全通过，风控默认不变。

## 0.4.0 — 2026-12-29

飞书配置大幅简化 + 内置 MCP server。

- 新增「飞书群机器人」一键配置：只需 1 个 Webhook 链接（`python run.py setup-notify`，或 `run.py setup` 第 6 步选 2），自动写入全局 `~/.config/douyin-spark/notify.json`，所有账号通用。无需自建应用、app_id/secret/chat_id 或权限审核。
- `notify_webhook.py` 自动识别飞书群机器人链接并改用飞书消息格式，支持全局 `webhook` 字段与 `FEISHU_WEBHOOK` / `DSPARK_WEBHOOK_URL` 环境变量；保留自建应用后端用于远程推二维码图片。
- 新增内置 MCP server（`dspark/mcp_server.py` + `run.py mcp`）：纯标准库 stdio JSON-RPC 2.0，暴露 9 个配置工具（get_status / get_feishu_bot_guide / setup_feishu_bot / configure_notify / test_notify / list_accounts / create_account / set_targets / configure_account），让 AI Agent 一句话完成配置；账号名白名单、https 校验、不暴露登录态与真实发送。
- 新增 `docs/MCP.md`（WorkBuddy / Claude / Cursor 接入示例与工具清单）；新增 `tests/test_notify_bot_mcp.py`（6 个离线用例）。
- 风控默认与原有 7 个测试保持不变。

## 0.3.0 — 2026-12-29

三平台开箱即用（Windows / macOS / Linux）。

- 新增跨平台一键启动器 `start.py` 与 `start.bat`：自动检测/创建 `.venv`、安装依赖与 Chromium（失败自动切国内镜像）、首次引导配置、打开控制台；`start.sh` / `start.command` 统一复用。
- 新增 `dspark/env.py`：按平台统一 `venv` 的 python/pip/playwright 与浏览器路径（`Scripts/` vs `bin/`），`setup.py` 与 `start.py` 全部复用。
- 跨平台文件锁：`dspark/locks.py` 在 Windows 改用 `msvcrt.locking` 非阻塞独占锁（此前 Windows 降级为不加锁），控制台与定时任务互斥三平台一致。
- 跨平台免扫码：`dspark/firefox.py` 补 Windows (`%APPDATA%/Mozilla/Firefox/Profiles`) 与 macOS (`~/Library/Application Support/Firefox/Profiles`) profile 路径；`--show` 在 Windows 无需 DISPLAY。
- 新增 `run.py schedule`（`dspark/schedule.py`）：纯 Python 内置每日定时循环，支持 `--at HH:MM`、`--jitter`、`--once`，三平台通用，无需 systemd / 任务计划程序。
- 新增 `deploy/douyin-spark.plist`（macOS launchd 模板）与 `docs/PLATFORMS.md`（支持矩阵与平台差异）。
- 重写 `docs/QUICKSTART.md` 为三平台零基础手册；新增 `tests/test_cross_platform.py`。
- 保留全部风控默认（间隔 8–20 秒、at_risk、贴纸模式、单次上限）不变。

## 0.2.1 — 2026-12-29

零基础安装与配置体验。

- 新增 `docs/QUICKSTART.md`：从「怎么装 Python」讲起的零基础安装使用手册，覆盖 macOS / Linux / Windows(WSL)、图文界面导览、常见报错对照表与名词小词典。
- 新增 `run.py setup` 交互式配置向导（`dspark/setup.py`）：6 步问答生成 `accounts/<名字>/config.json`，不用手写 JSON；名单支持换行/逗号/顿号、去重；默认不覆盖已有配置。
- 新增 `run.py doctor` 环境体检：一眼看清 Python / .venv / playwright / Chromium / 账号是否就绪，并给出下一步建议。
- 新增 `start.sh` 与 `start.command`：一键启动本地控制台（Mac 可双击 `start.command`），首次运行自动执行 `bootstrap.sh`，默认不弹浏览器窗口避免抢焦点（可选 `--open`）。
- 增强 `bootstrap.sh`：Python ≥3.10 版本检查、更清晰的中文提示与镜像回退、成功后直接给出 setup / web / doctor 命令。
- 新增 `tests/test_setup.py`（7 个离线用例）；界面截图归档到 `docs/images/`。

## 0.2.0 — 2026-12-29

本地 Web 控制台（Apple / macOS 风格 UI）与鲁棒性增强，零新增依赖。

- 新增 `run.py web`：标准库 HTTP 服务，默认只绑 `127.0.0.1:8787`，可选 `--token` / `DSPARK_WEB_TOKEN`。
- 新增 Apple 风格前端 `ui/`：概览 / 账号 / 任务 / 日志 / 设置五个页面，跟随系统浅/深色并可手动切换；毛玻璃侧栏、分组列表、iOS 开关、分段控件、确认弹层、Toast。
- 控制台能力：新建账号、名单增删（自动保存）、配置表单校验、快捷操作（plan / dry-run / send / verify / check / targets / login）实时输出、停止任务、登录二维码展示、日志与截图查看。
- 账号级文件锁 `dspark/locks.py`：同一账号同一时刻只允许一个任务；控制台与定时任务/终端互斥（新增退出码 5 = 账号被占用）。
- 健壮性：配置原子写入、SSRF/CSRF 防护（拒绝跨源 `Origin` 与非 JSON 请求）、严格字段与范围校验、路径穿越防护、请求体大小与日志读取上限、坏配置账号不拖垮列表。
- 新增 `tests/test_webui.py`（10 个离线用例）；`tests/test_select.py` 等 4 个原有测试保持全绿。

## 0.1.0 — 2026-12-29

首个开源版本（从个人工作区迁出并脱敏）。

- 登录失效自动恢复：只读搬本机 Firefox cookie（免扫码）→ 推送二维码（支持飞书）→ 文字告警兜底；恢复成功同轮继续发送。
- 贴纸回执判据改为「最新时间组」变化 + 同款贴纸资源 id 校验，避免虚拟列表计数误报。
- 会话列表懒加载扫描修复：等待新一批出现而不是固定超时；`plan`/`targets` 能看到全部会话。
- 好友改名自动跟随：记录 `sec_uid` 稳定身份，发送前解析当前昵称。
- 新增只读核对 `run.py verify`（可 `--fix-state` 补账本，不重发）。
- 通知解耦：`feishu` / `webhook` / `none` 三种后端；凭据只走环境变量或 `~/.config/douyin-spark/notify.json`。
- 多账号：`accounts/<名字>/` 隔离登录态、名单、账本与日志。
- 4 个离线测试脚本 + GitHub Actions（Python 3.10 / 3.12）。
