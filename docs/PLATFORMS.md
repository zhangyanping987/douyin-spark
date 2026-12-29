# 平台支持说明

本项目核心逻辑（Python + 标准库 + Playwright）三平台一致，只有**启动入口、路径布局、定时任务**有差异，已全部收口到 `dspark/env.py`。

## 支持矩阵

| 能力 | Windows 10/11 | macOS 12+ | Linux |
|---|---|---|---|
| 一键启动 | 双击 `start.bat` | 双击 `start.command` | `bash start.sh` |
| 统一命令入口 | `python start.py` | `python3 start.py` | `python3 start.py` |
| venv 布局 | `.venv/Scripts/python.exe` | `.venv/bin/python` | `.venv/bin/python` |
| 账号锁 | `msvcrt.locking` | `fcntl.flock` | `fcntl.flock` |
| 扫码登录（默认，浏览器无关） | ✅ | ✅ | ✅ |
| 免扫码：通用 `cookies.txt` | ✅（任意浏览器导出） | ✅ | ✅ |
| 免扫码：Firefox cookie 自动读 | `%APPDATA%/Mozilla/Firefox/Profiles` | `~/Library/Application Support/Firefox/Profiles` | `~/.mozilla/firefox`、`~/snap/...` |
| 无头 Chromium | ✅ | ✅ | ✅ |
| 桌面可见窗口扫码 (`--show`) | ✅（无需 DISPLAY） | ✅ | 需图形会话/DISPLAY |
| 本地 Web 控制台 | ✅ | ✅ | ✅ |
| 每日定时 | `run.py schedule` 或任务计划程序 | `run.py schedule` 或 launchd | `run.py schedule` 或 `install.sh`(systemd) |

## 平台差异处理细节

1. **venv 路径**：`dspark/env.py` 的 `venv_python()` / `venv_pip()` / `venv_playwright()` 自动按 `sys.platform` 返回 `Scripts/` 或 `bin/` 布局；`start.py`、`setup.py` 与 `check_env` 全部复用，不再硬编码 `.venv/bin/python`。
2. **文件锁**：`dspark/locks.py` 在 Unix 用 `fcntl.flock`，Windows 用 `msvcrt.locking`，均是非阻塞独占锁；定时任务与控制台并发时同样互斥（退出码 5 / HTTP 409）。
3. **浏览器无关的登录**：默认扫码（任何浏览器/系统通用）；想免扫码可把任意浏览器导出的 Netscape `cookies.txt` 放到项目/账号目录或用 `options.cookies_txt` 指定（`dspark/cookies.py` 纯标准库解析）；本机 Firefox 登录态也会自动只读探测（`dspark/firefox.py` 为兼容层）。Chrome/Edge 的磁盘 cookie 是加密的，推荐导出 `cookies.txt` 或直接扫码。
4. **浏览器路径**：`dspark/browser.py` 用 `PLAYWRIGHT_BROWSERS_PATH` 固定到项目 `.browsers/`，三平台一致；Windows 下 `--show` 直接开窗口，不依赖 `DISPLAY`。
5. **控制台安全**：无论哪个平台，Web 控制台默认都只监听 `127.0.0.1`；_token_、路径白名单、CSRF 防护与账号锁三平台一致。

## 选哪种定时方式

- **想最省事、跨平台一致**：`python run.py schedule`，前台常驻，每天到点触发一次 `send`。
- **想交给系统托管**：
  - Linux：`bash install.sh`（systemd user timer）
  - macOS：`deploy/douyin-spark.plist`（launchd）
  - Windows：任务计划程序，启动 `py -3 run.py schedule --once`

> 多方式**二选一**，同时开虽不会重复发（账号锁兜底），但没必要。

## Windows 特别提示

- 安装 Python 时务必勾选 **Add Python to PATH**。
- 项目放在**无中文、无空格**的路径（如 `D:\douyin-spark`），避免个别工具路径解析问题。
- `start.bat` 里 `chcp 65001` 切到 UTF-8，中文日志正常显示。
- Windows Defender 若拦截 Chromium 首次运行，允许即可；或把项目目录加入白名单。
- 关闭终端窗口即停止控制台；要每天自动跑请用任务计划程序或 `schedule`。

## macOS 特别提示

- 双击 `start.command` 首次可能被 Gatekeeper 拦截：右键 → 打开 → 打开。
- 若 Homebrew 安装的 Python 与系统 Python 冲突，用 `brew install python@3.12` 后确认 `python3 --version >= 3.10`。
- 定时调度在 Mac 睡眠时不会触发；醒来后如需补发，手动跑一次 `run.py send` 即可（受账本保护不会重复发）。

## Linux 特别提示

- 服务器/无图形环境默认无头运行，无需额外配置。
- 想锁屏/未登录也跑：`sudo loginctl enable-linger $USER`。
- 缺少 `python3-venv` 时先 `sudo apt install -y python3-venv python3-pip`。
