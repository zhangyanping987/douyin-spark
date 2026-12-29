# 贡献指南

感谢愿意改进这个项目。请先读完下面三条红线再提交。

## 红线（PR 会被直接拒绝）

1. **不要提交任何登录态或运行截图**：`accounts/`、`profiles`、`cookies.sqlite`、`logs/`、`*.png`、`config.json` 一律不得进入 git（`.gitignore` 已屏蔽，也请勿用 `git add -f` 绕过；文档配图例外，只放 `docs/images/` 且不得含真实昵称或聊天内容）。
2. **不要写入任何真实好友昵称、备注、`sec_uid` 或对话截图**：测试数据请用 `好友A`、`张三` 之类的占位符。
3. **不要提交任何凭据**：飞书 app secret、webhook 地址里的 token、手机号等只走环境变量或 `~/.config/douyin-spark/notify.json`。

## 开发约定

- Python ≥ 3.10；仅标准库 + `playwright`，**Windows / macOS / Linux 三平台保持可用**。
- 平台差异统一收口到 `dspark/env.py`；不要硬编码 `.venv/bin/python`、`/home/`、`DISPLAY` 等 Unix 路径。
- 不引入新的重依赖（不换框架、不加数据库、不加 GUI 框架），保持"一条命令能跑"。
- 涉及发送流程的改动，必须保留现有的限速与安全默认值（好友间隔 8–20 秒、遇风控词停手、只发名单内好友、宁可漏报不重发）。
- 通知、解析等非主流程逻辑失败时不许抛异常拖垮发送流程。
- 自启动服务（`dspark/service.py`）保持零外部依赖；模板是纯函数，改动需同步 `tests/test_service.py`。
- Web 控制台（`dspark/web.py` + `ui/`）保持零外部依赖：不引 CDN、字体、前端框架或构建步骤；新增接口必须同步 `tests/test_webui.py`。
- 只允许本机监听（默认 `127.0.0.1`）；不要放宽路径白名单、账号名校验或 `send` 的确认要求。

## 提交前自检

```bash
pip install -r requirements.txt
python -m py_compile run.py dspark/*.py tests/*.py
for f in tests/test_*.py; do python "$f" || exit 1; done
bash -n install.sh bootstrap.sh start.sh start.command
python -m py_compile start.py
```

- 新增行为请补离线测试（不联网、不启动浏览器、不推真实通知），放在 `tests/` 并在文件末尾以 `sys.exit(main())` 方式可直接运行。
- 提交信息用一句话说明改了什么、为什么（中文即可）。
