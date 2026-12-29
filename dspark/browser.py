"""无头 Chromium 的固定指纹与生命周期。

同一个账号天天换 UA / 时区 / 分辨率，在风控眼里就是"同一个人不停换设备"，
所以这里把指纹钉死在一个 profile 里，登录态也随 profile 持久化。
"""

from __future__ import annotations

import os
from pathlib import Path

from playwright.sync_api import BrowserContext, Page, Playwright, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / ".browsers"))

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36"
)

ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-dev-shm-usage",
    "--lang=zh-CN",
]

STEALTH = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh']});
"""


class Session:
    """with 打开一个持久化浏览器上下文；退出时必定收干净。"""

    def __init__(self, headless: bool = True, profile_dir: str | Path | None = None,
                 display: str | None = None):
        self.headless = headless
        self.display = display
        self.profile_dir = Path(profile_dir or (ROOT / ".profile"))
        self.pw: Playwright | None = None
        self.ctx: BrowserContext | None = None
        self.page: Page | None = None

    def __enter__(self) -> Page:
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        if self.display or (os.name == "nt" and not self.headless):
            # 有图形会话时开真窗口：人直接对着屏幕扫码（Windows 不需要 DISPLAY）
            if self.display and os.name != "nt":
                os.environ["DISPLAY"] = self.display
            self.headless = False
        self.pw = sync_playwright().start()
        self.ctx = self.pw.chromium.launch_persistent_context(
            user_data_dir=str(self.profile_dir),
            headless=self.headless,
            viewport={"width": 1280, "height": 860},
            device_scale_factor=2,
            locale="zh-CN",
            timezone_id="Asia/Shanghai",
            user_agent=UA,
            args=ARGS,
        )
        self.ctx.add_init_script(STEALTH)
        self.ctx.set_default_timeout(30_000)
        self.ctx.set_default_navigation_timeout(60_000)
        self.page = self.ctx.pages[0] if self.ctx.pages else self.ctx.new_page()
        return self.page

    def __exit__(self, *exc) -> None:
        try:
            if self.ctx:
                self.ctx.close()
        finally:
            if self.pw:
                self.pw.stop()
