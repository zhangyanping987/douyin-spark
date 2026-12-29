"""登录：扫码登录 + 登录态自动恢复。


1. 从本机浏览器搬抖音 cookie（通用 cookies.txt 或 Firefox）—— 免扫码加速；
2. 把二维码截图推到飞书，等人扫 —— 远程兜底，扫成功就在同一轮继续发。

都失败时由调用方推文字提醒（带失败原因），绝不静默漏发。
"""

from __future__ import annotations

import time
from pathlib import Path

from . import browser
from . import cookies as FF
from . import notify
from . import page as P

QR_PNG = "login-qr.png"

JS_QR_BOX = """() => {
  const img = [...document.querySelectorAll('img')]
    .find(i => (i.src || '').startsWith('data:image') && i.width >= 100);
  if (!img) return null;
  const r = img.getBoundingClientRect();
  return {x: r.x, y: r.y, w: r.width, h: r.height};
}"""

JS_REFRESH_QR = """() => {
  const img = [...document.querySelectorAll('img')]
    .find(i => (i.src || '').startsWith('data:image') && i.width >= 100);
  if (img) img.click();
}"""

JS_SMS = r"""() => {
  const inputs = [...document.querySelectorAll('input')];
  const code = inputs.find(i => (i.placeholder || '').indexOf('验证码') >= 0);
  const txt = (document.body.innerText || '').replace(/\s+/g, ' ');
  return {
    hasCode: !!code,
    hint: txt.indexOf('接收短信验证码') >= 0 || txt.indexOf('短信已发送') >= 0,
    body: txt.slice(0, 100),
  };
}"""


def _grab_qr(page, out_dir: Path) -> Path | None:
    """截二维码：按元素坐标外扩 12px 裁剪，保证边缘留白足够扫码。"""
    try:
        box = page.evaluate(JS_QR_BOX)
    except Exception:  # noqa: BLE001
        return None
    if not box or box["w"] < 100:
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / QR_PNG
    pad = 12
    try:
        page.screenshot(
            path=str(path),
            clip={
                "x": max(0, box["x"] - pad),
                "y": max(0, box["y"] - pad),
                "width": box["w"] + pad * 2,
                "height": box["h"] + pad * 2,
            },
        )
    except Exception:  # noqa: BLE001
        return None
    return path


def _take_code_file(path) -> str | None:
    """把验证码写进文件，脚本自己读走并删掉 —— 后台运行时的输入通道。"""
    try:
        if path.exists():
            code = path.read_text(encoding="utf-8").strip()
            path.unlink(missing_ok=True)
            return code or None
    except Exception:  # noqa: BLE001
        pass
    return None


def _sms_state(page) -> dict:
    try:
        return page.evaluate(JS_SMS)
    except Exception:  # noqa: BLE001
        return {"hasCode": False, "hint": False, "body": ""}


def _fill_sms(page, code: str, log) -> bool:
    try:
        page.locator('input[placeholder*="验证码"]').first.fill(code)
        time.sleep(0.4)
        page.get_by_text("验证", exact=True).first.click(timeout=5000)
        log("  已提交验证码")
        return True
    except Exception as exc:  # noqa: BLE001
        log(f"  ! 提交验证码失败：{type(exc).__name__}: {exc}")
        return False


def _qr_expired(page) -> bool:
    try:
        txt = page.evaluate("() => document.body.innerText || ''")
    except Exception:  # noqa: BLE001
        return False
    return any(w in txt for w in ("已失效", "已过期", "重新获取"))


def _has_session(ctx) -> bool:
    """扫码成功后 sessionid 一定在 cookie 里；页面跳到别处也不影响判定。"""
    try:
        names = {c.get("name") for c in ctx.cookies()}
    except Exception:  # noqa: BLE001
        return False
    return bool({"sessionid", "sessionid_ss", "sid_tt"} & names)


def _push_image(path: Path, log, push_image) -> bool:
    """把二维码/截图推飞书；推送失败只记日志，不影响继续等扫码。"""
    if push_image is None:
        return False
    try:
        ok, msg = push_image(path)
    except Exception as exc:  # noqa: BLE001  推送链路永不拖垮主流程
        ok, msg = False, f"{type(exc).__name__}: {exc}"
    log("📨 二维码已推飞书（手机飞书打开 → 保存图片 → 抖音扫一扫 → 相册）"
        if ok else f"📨 二维码推送失败：{msg}")
    return ok


def _qr_flow(page, cfg, log, push_image=None, deadline: float | int | None = None,
             ask_code: bool = False, abort_on_push_fail: bool = False) -> tuple[int, str]:
    """页面停在登录框：截码 →（可选推飞书）→ 等扫码。

    返回 (0 成功 / 2 超时 / 3 风控或页面异常, 一句人话说明)。
    登录成功后删掉二维码截图，不留档。
    """
    qr_path = _grab_qr(page, cfg.log_dir)
    if qr_path:
        log(f"📷 二维码已保存：{qr_path}")
        pushed = _push_image(qr_path, log, push_image)
        if push_image is not None and not pushed and abort_on_push_fail:
            return 3, "二维码推送失败（远程扫不到码，转文字告警）"
        log("   手机扫一扫（首页左上角 → 相册选最新一张）；码会过期，始终以最新一张为准")
    else:
        shot = cfg.log_dir / "login-page.png"
        try:
            page.screenshot(path=str(shot))
        except Exception:  # noqa: BLE001
            pass
        log(f"⚠️ 没截到二维码，已保存整页截图：{shot}")
        pushed = _push_image(shot, log, push_image)
        if push_image is not None and not pushed and abort_on_push_fail:
            return 3, "二维码截图推送失败（远程扫不到码，转文字告警）"

    end = time.time() + (float(deadline) if deadline is not None else float(cfg.login_timeout))
    last_refresh = time.time()
    asked = False
    code_file = Path(cfg.base) / "code.txt"

    while time.time() < end:
        risk = P.risk_word(page, P.LOGIN_RISK_WORDS)
        if risk:
            log(f"⛔ 登录等待出现「{risk}」，立即停手，不再点击")
            return 3, f"登录等待出现风控提示：{risk}"

        if not P.logged_in(page):
            sms = _sms_state(page)
            if sms.get("hasCode") and sms.get("hint"):
                if not asked:
                    asked = True
                    log("📱 抖音要求短信验证")
                    log(f"   把收到的验证码写进 {code_file} 里，脚本会自动提交")
                code = _take_code_file(code_file) or ""
                if not code and ask_code:
                    try:
                        code = input("验证码> ").strip()
                    except (EOFError, OSError):
                        code = ""
                if code:
                    if _fill_sms(page, code, log):
                        continue

        if not P.logged_in(page) and _has_session(page.context):
            log("检测到 sessionid，回聊天页确认…")
            P.open_chat(page, cfg.nav_timeout)
            time.sleep(2)

        if P.logged_in(page):
            log("✅ 登录成功")
            try:
                page.screenshot(path=str(cfg.log_dir / "login-ok.png"))
            except Exception:  # noqa: BLE001
                pass
            _cleanup(qr_path)
            return 0, "扫码登录成功"

        if _qr_expired(page):
            log("二维码已过期，刷新中…")
            try:
                page.evaluate(JS_REFRESH_QR)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(1.5)
            qr_path = _grab_qr(page, cfg.log_dir)
            if qr_path:
                log(f"📷 新二维码：{qr_path}")
                pushed = _push_image(qr_path, log, push_image)
                if push_image is not None and not pushed and abort_on_push_fail:
                    return 3, "新二维码推送失败（远程扫不到码，转文字告警）"
                log("   旧图作废，以最新一张为准")
            last_refresh = time.time()
        elif time.time() - last_refresh > 120:
            # 只重新截同一张，绝不刷新页面 —— 页面一刷新，手上那张码就作废了
            qr_path = _grab_qr(page, cfg.log_dir)
            last_refresh = time.time()
            if qr_path:
                log("📷 二维码已重新截取（同一张，可再扫一次）")
        time.sleep(2)

    log("❌ 登录超时，没等到扫码结果")
    return 2, "登录超时"


def _cleanup(path: Path | None) -> None:
    """二维码/登录页截图用后即删，不长期留档。"""
    if not path:
        return
    try:
        Path(path).unlink(missing_ok=True)
    except Exception:  # noqa: BLE001
        pass


def _from_firefox(page, cfg, log) -> tuple[int, str]:
    """从本机浏览器 cookie（cookies.txt 或 Firefox）注入抖音登录态并验证。"""
    try:
        src = FF.load(cfg.cookies_txt or cfg.firefox_profile or None)
    except Exception as exc:  # noqa: BLE001
        return 3, f"读本机浏览器 cookie 出错：{type(exc).__name__}: {exc}"
    if not src.cookies:
        log(f"⚠️ 没有可用的本机浏览器抖音 cookie：{src.note}")
        return 3, f"没有可用的本机浏览器 cookie（{src.note}）"

    try:
        page.context.add_cookies(src.cookies)
    except Exception as exc:  # noqa: BLE001
        return 3, f"注入 cookie 失败：{type(exc).__name__}: {exc}"

    log(f"🔄 已从本机浏览器注入 {len(src.cookies)} 条 cookie（{src.note}）")
    P.open_chat(page, cfg.nav_timeout)
    if P.logged_in(page):
        log("✅ cookie 恢复成功（免扫码）")
        return 0, "cookie 恢复成功（本机浏览器）"
    log("⚠️ cookie 恢复失败（服务端可能已失效）")
    return 3, "cookie 注入后仍判未登录"


def restore(page, cfg, log, push_image="auto") -> tuple[int, str]:
    """send 跑到一半发现未登录：按 cookie → 二维码 逐级恢复。

    返回 (0 成功 / 3 放弃, 原因)。成功时调用方可以在同一轮继续发。
    """
    if not cfg.auto_relogin:
        return 3, "自动恢复已关闭（config.options.auto_relogin=false）"

    code, why = _from_firefox(page, cfg, log)
    if code == 0:
        return 0, why

    if not cfg.notify:
        log("（未开启通知推送，无法远程推二维码）")
        return 3, why + "；未开启通知推送，无法远程推码"

    notify.configure(cfg)
    if push_image == "auto":
        push_image = notify.send_image

    log(f"📨 推登录二维码（最多等 {cfg.login_timeout}s）")
    ok, msg = notify.feishu(
        f"⚠️ 抖音续火花：登录态失效，已尝试自动恢复（{why}）。\n"
        "二维码马上推送，请用抖音 App「扫一扫 → 相册」选最新一张（几分钟内有效）。"
    )
    log("📨 已推文字说明" if ok else f"📨 文字推送失败：{msg}")

    code, why = _qr_flow(page, cfg, log, push_image=push_image,
                         deadline=cfg.login_timeout, ask_code=False,
                         abort_on_push_fail=True)
    if code == 0:
        return 0, "扫码恢复成功"
    return 3, why


def login(cfg, log, display: str | None = None, ask_code: bool | None = None,
          from_firefox: bool = True, push_qr: bool | None = None) -> int:
    """交互式登录：先试本机浏览器 cookie（可选加速），再扫码；扫码是浏览器无关的通用方式。"""
    if ask_code is None:
        ask_code = display is None
    if push_qr is None:
        push_qr = bool(cfg.notify and display is None)
    notify.configure(cfg)
    push_image = notify.send_image if push_qr else None

    with browser.Session(headless=cfg.headless, display=display,
                         profile_dir=cfg.profile_dir) as page:
        log(f"打开抖音聊天页…（{'桌面窗口 DISPLAY=' + display if display else '无头模式'}）")
        st = P.open_chat(page, cfg.nav_timeout)
        log(f"页面状态：登录框={st['loginBox']} 会话项={st['items']} 输入框={st['msgInput']}")

        if P.logged_in(page):
            log("✅ 已经是登录状态，无需扫码")
            return 0

        if from_firefox:
            code, why = _from_firefox(page, cfg, log)
            if code == 0:
                log(f"✅ {why}")
                return 0
            log(f"⚠️ {why}")

        if push_image is not None:
            ok, msg = notify.feishu(
                "⚠️ 抖音续火花登录：二维码随后推送。\n"
                "手机飞书打开 → 保存图片 → 抖音「扫一扫 → 相册」选最新一张（几分钟内有效）。"
            )
            log("📨 已推扫码说明" if ok else f"📨 扫码说明推送失败：{msg}")

        code, why = _qr_flow(page, cfg, log, push_image=push_image, ask_code=ask_code)
        if code != 0:
            log(f"❌ {why}")
        return code
