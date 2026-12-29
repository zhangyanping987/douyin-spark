# 本地 Web 控制台

Apple / macOS 风格的本地管理界面，零第三方依赖、零外部资源、离线可用。服务实现在 `dspark/web.py`，前端在 `ui/`。

## 启动

```bash
./.venv/bin/python run.py web                          # http://127.0.0.1:8787
./.venv/bin/python run.py web --port 9000              # 换端口
./.venv/bin/python run.py web --token mysecret         # 启用访问令牌
./.venv/bin/python run.py web --host 127.0.0.1         # 默认即回环地址
```

访问令牌也可通过环境变量 `DSPARK_WEB_TOKEN` 提供（优先级低于 `--token`）。启用后：

- 浏览器首次打开会弹令牌输入框，令牌保存在当前浏览器 `localStorage`，之后自动带上 `Authorization: Bearer <token>`。
- 用 curl 等调用时手动加 `-H "Authorization: Bearer <token>"`。

> ⚠️ 控制台可以直接操作你的抖音账号。默认只绑 `127.0.0.1`；若用 `--host 0.0.0.0` 监听非回环地址，终端会打印告警。**不要暴露到公网或不可信网络**。

## 页面

| 页面（Hash 路由） | 功能 |
|---|---|
| `#/overview` 概览 | 账号数 / 今日已发 / 运行中任务 / 名单总数统计；账号卡片（今日进度条、上次运行摘要）；最近任务 |
| `#/accounts` 账号 | 账号列表，新建账号 |
| `#/accounts/<名字>` 账号详情 | 今日状态；7 个快捷操作；实时任务输出与登录二维码；名单增删（自动保存）；完整配置表单；最近日志与截图 |
| `#/jobs` 任务 | 历史任务列表与完整输出、状态芯片、停止运行中任务 |
| `#/logs` / `#/logs/<名字>` 日志 | 按账号浏览 `.log` 与 `.png`，自动打开首个文件 |
| `#/settings` 设置 | Python / Playwright / Chromium 检查、通知配置状态、令牌说明、浅/深色外观切换、风险提示 |

外观默认跟随系统（`prefers-color-scheme`），可在「设置」手动切换浅色/深色，选择保存在 `localStorage` 的 `spark.theme`。

## 快捷操作

账号详情页提供 7 个操作，对应 CLI 同名子命令：

| 按钮 | 动作 | 是否修改账号状态 |
|---|---|---|
| 只读计划 | `plan` | 否（只读） |
| 演练 | `send --dry-run` | 否（真输入但不按发送） |
| 发送 | `send` | **是**，需填 `confirm=true` 且界面弹二次确认 |
| 只读核对 | `verify` | 否（可选 `--fix-state` 补账本） |
| 检查登录 | `check` | 否 |
| 列出好友 | `targets` | 否（写 `contacts.txt`） |
| 扫码登录 | `login` | 是（登录态） |

每个操作在后台以子进程执行 `run.py <动作> --account <名字>`，输出实时追加到任务卡片。登录二维码出现时会显示 `logs/login-qr.png`，过期自动刷新；`feishu` 后端同时推送到飞书。

## 串行与互斥

浏览器的 `user_data_dir` 带独占锁，同一账号同一时刻只能有一个任务：

- **控制台内**：同一账号重复启动返回 `409`。
- **跨进程**：`run.py` 的命令都会获取 `accounts/<名字>/.state/run.lock` 的 `flock` 文件锁。
  - 定时任务在跑时，控制台启动任务返回 `409` 并提示稍后重试。
  - 控制台或终端在跑时，定时任务检测到锁冲突会跳过并以**退出码 5** 结束（不算失败，不推告警）。
- 任务页可取消正在运行的控制台任务；取消会终止子进程。

## HTTP API 参考

所有 `/api/*` 返回 JSON（文件接口除外），错误形如 `{"error": "..."}`。启用令牌后需带 `Authorization: Bearer <token>`（也接受 `?token=`）。`/api/*` 拒绝跨源 `Origin` 与非 `application/json` 写请求，请求体上限 64KB。

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/api/overview` | 总览统计、账号列表、最近任务 |
| `GET` | `/api/system` | Python / Playwright / Chromium / 通知后端状态 |
| `GET` | `/api/accounts` | 账号摘要列表 |
| `POST` | `/api/accounts` | 新建账号，body `{"name": "alt", "label": "备用账号"}` |
| `GET` | `/api/accounts/<名字>` | 账号详情（今日账本、上次结果、名单、配置、日志、改名映射） |
| `PUT` | `/api/accounts/<名字>/config` | 更新配置，逐字段校验后原子写入；保留未知原有字段 |
| `POST` | `/api/accounts/<名字>/run` | 启动任务，body `{"action": "plan\|dry-run\|send\|verify\|check\|targets\|login", "confirm": true}`；`send` 必须 `confirm=true` |
| `GET` | `/api/accounts/<名字>/logs` | 日志文件列表 |
| `GET` | `/api/accounts/<名字>/file?path=<相对路径>` | 读取日志文本或截图（严格白名单，拒绝路径穿越） |
| `GET` | `/api/accounts/<名字>/qr` | 登录二维码 PNG；无二维码返回 404 |
| `GET` | `/api/jobs?account=<名字>` | 任务列表（可按账号过滤） |
| `GET` | `/api/jobs/<id>?tail=400` | 单个任务详情与输出尾部（1–2000 行） |
| `POST` | `/api/jobs/<id>/cancel` | 取消运行中的任务 |

常用状态码：`200` 成功、`201` 新建成功、`400` 参数错误、`401` 缺令牌、`403` 跨源、`404` 不存在、`409` 账号/任务忙、`405` 方法不允许、`413` 请求体过大。

## 安全边界

- 只监听本机回环地址；令牌可选但推荐开启。
- 账号名只允许 `[A-Za-z0-9_-]`，日志相对路径限制在账号 `logs/` 目录内，拒绝 `..` 与绝对路径。
- 只读取 `.log` / `.txt` / `.png` 等白名单后缀；日志读取上限 1MB，图片 12MB。
- 配置写入走同目录临时文件 + `os.replace` 原子替换，避免半截文件。
- 前端 CSP 禁止内联脚本与外部资源，所有静态文件从本机读取；无 CDN、无字体外链、无构建步骤。
- 坏掉的 `config.json` 只会把该账号标记为 `error`，不影响其他账号与整体列表。

## 常见问题

| 现象 | 处理 |
|---|---|
| 打不开 / 端口占用 | 换端口 `run.py web --port 8789`，确认访问的是 `127.0.0.1` |
| 提示「已有任务在运行」 | 等定时任务结束，或在「任务」页停止正在跑的任务 |
| 401 需要访问令牌 | 启动时带了 `--token` 或 `DSPARK_WEB_TOKEN`，在页面输入令牌 |
| 设置页显示 Chromium 未安装 | 在副本目录执行 `bash bootstrap.sh` 下载浏览器（仅预览 UI 不需要） |
