"""抖音聊天页（www.douyin.com/chat）的页面原语。

选择器与注入脚本的口径来自实际页面结构：
会话项挂 data-e2e="conversation-item"，输入框是 Draft.js contenteditable。
Draft.js 每收到一次 beforeinput 都会重渲染 DOM，选区随之失效，
所以输入必须"逐行 + 每次重取节点 + 长度自校验"，不能一次塞多行。
"""

from __future__ import annotations

import time

CHAT_URL = "https://www.douyin.com/chat"

SEL_ITEM = '[data-e2e="conversation-item"]'
SEL_TITLE = ".conversationConversationItemtitle"
SEL_LIST = ".conversationConversationListwrapper"
SEL_CUR = ".conversationConversationItemcurConversation"
SEL_LOGIN_BOX = '[data-e2e="login-container"]'
SEL_AVATAR = '[data-e2e="user-avatar-card"]'
SEL_MSG_INPUT = '[data-e2e="msg-input"]'
SEL_MSG_ITEM = '[data-e2e="msg-item-content"]'
SEL_FROM_ME = ".MessageBoxContentisFromMe"
SEL_SEARCH = 'input[placeholder="搜索"]'
SEL_SEND_BTN = ".messageMsgInputpublishBtn"
SEL_SEND_BTN_READY = ".messageMsgInputpublishBtn.messageMsgInputpublishRedBtn"

JS_PICK_EDITOR = """const pick = () => document.querySelector('[data-e2e="msg-input"] .public-DraftEditor-content')
    || document.querySelector('.DraftEditor-root [contenteditable="true"]')
    || document.querySelector('[data-e2e="msg-input"] [contenteditable="true"]')
    || document.querySelector('.messageMsgInput [contenteditable="true"]')
    || document.querySelector('[contenteditable="true"]');"""

JS_STATE = """(() => {
  const q = (s) => document.querySelector(s);
  const items = [...document.querySelectorAll('[data-e2e="conversation-item"]')];
  const norm = (s) => (s || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim();
  const cur = q('.conversationConversationItemcurConversation');
  const curTitle = cur ? (cur.querySelector('.conversationConversationItemtitle') || {}).textContent : null;
  return {
    url: location.href,
    loginBox: !!q('[data-e2e="login-container"]'),
    qr: !!q('img[src^="data:image"]'),
    avatar: !!q('[data-e2e="user-avatar-card"]'),
    msgInput: !!q('[data-e2e="msg-input"]'),
    list: !!q('.conversationConversationListwrapper'),
    items: items.length,
    curTitle: curTitle ? norm(curTitle) : null,
    bodyText: norm(document.body.innerText).slice(0, 200),
  };
})()"""

JS_PROBE = """(() => {
  const wrap = document.querySelector('.conversationConversationListwrapper');
  if (!wrap) return {found: false};
  // 真正在滚的可能是 wrap 内部的某个 div，取可滚动面积最大的那个
  let el = wrap;
  const cands = [wrap, ...wrap.querySelectorAll('div,ul')];
  for (const c of cands) {
    if (c.scrollHeight - c.clientHeight > (el.scrollHeight - el.clientHeight)) el = c;
  }
  const items = [...wrap.querySelectorAll('[data-e2e="conversation-item"]')];
  const norm = (s) => (s || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim();
  return {
    found: true,
    scrollTop: Math.round(el.scrollTop),
    clientHeight: Math.round(el.clientHeight),
    scrollHeight: Math.round(el.scrollHeight),
    atBottom: el.clientHeight + el.scrollTop >= el.scrollHeight - 8,
    items: items.map((e, i) => {
      const t = e.querySelector('.conversationConversationItemtitle');
      return {i, title: t ? norm(t.textContent) : null};
    }),
  };
})()"""

JS_SCROLL_TO = """(top) => {
  const wrap = document.querySelector('.conversationConversationListwrapper');
  if (!wrap) return null;
  let el = wrap;
  const cands = [wrap, ...wrap.querySelectorAll('div,ul')];
  for (const c of cands) {
    if (c.scrollHeight - c.clientHeight > (el.scrollHeight - el.clientHeight)) el = c;
  }
  el.scrollTop = top;
  return Math.round(el.scrollTop);
}"""

JS_MSG_STATE = """(() => {
  const items = document.querySelectorAll('[data-e2e="msg-item-content"]');
  const last = items[items.length - 1];
  return {
    count: items.length,
    lastFromMe: last ? !!last.closest('.MessageBoxContentisFromMe') : null,
    lastText: last ? (last.textContent || '').replace(/\\s+/g, ' ').trim().slice(0, 120) : null,
  };
})()"""

JS_CLEAR = "(() => {" + JS_PICK_EDITOR + """
  const ed = pick();
  if (!ed) return false;
  ed.focus();
  const r = document.createRange();
  r.selectNodeContents(ed);
  const s = window.getSelection();
  s.removeAllRanges();
  s.addRange(r);
  document.execCommand('delete');
  return (ed.textContent || '').length === 0;
})()"""

JS_TYPE_LINE = "(p) => {" + JS_PICK_EDITOR + """
  const caretToEnd = (ed) => {
    ed.focus();
    try {
      const r = document.createRange();
      r.selectNodeContents(ed);
      r.collapse(false);
      const s = window.getSelection();
      s.removeAllRanges();
      s.addRange(r);
    } catch (e) {}
    return ed;
  };
  const softBreak = (ed) => {
    for (const t of ['keydown', 'keyup']) {
      ed.dispatchEvent(new KeyboardEvent(t, {
        key: 'Enter', code: 'Enter', keyCode: 13, which: 13,
        shiftKey: true, bubbles: true, cancelable: true,
      }));
    }
  };
  let ed = pick();
  if (!ed) return {err: 'no-editor'};
  const res = {ins: true, grew: 0, retry: false};
  if (p.text) {
    ed = caretToEnd(ed);
    const before = (ed.textContent || '').length;
    let ok = document.execCommand('insertText', false, p.text);
    let after = (ed.textContent || '').length;
    if (!ok || after <= before) {
      const e2 = caretToEnd(pick() || ed);
      ok = document.execCommand('insertText', false, p.text);
      after = (e2.textContent || '').length;
      res.retry = true;
    }
    res.ins = ok;
    res.grew = after - before;
  }
  if (p.enter) softBreak(pick() || ed);
  res.len = ((pick() || ed).textContent || '').length;
  return res;
}"""

JS_EDITOR_TEXT = "(() => {" + JS_PICK_EDITOR + """
  const ed = pick();
  return ed ? (ed.textContent || '').replace(/\\s+/g, ' ').trim() : null;
})()"""

JS_CLICK_SEND = """(() => {
  const b = document.querySelector('.messageMsgInputpublishBtn.messageMsgInputpublishRedBtn')
         || document.querySelector('[data-e2e="msg-send"]')
         || document.querySelector('.messageMsgInputpublishBtn');
  if (!b) return null;
  for (const t of ['mousedown', 'mouseup', 'click']) {
    b.dispatchEvent(new MouseEvent(t, {bubbles: true, cancelable: true, view: window}));
  }
  return 'js';
})()"""


_INVISIBLE = ("\u200b", "\u200c", "\u200d", "\ufeff")  # Draft.js 空段落里会塞零宽字符


# 页面出现这些词就立刻停手：继续点只会把账号往风控里推
RISK_WORDS = ("滑块", "安全验证", "验证码", "操作频繁", "请稍后再试", "系统繁忙")
# 登录等待时「验证码」是正常的短信验证流程，不算风控；其余照旧停手
LOGIN_RISK_WORDS = tuple(w for w in RISK_WORDS if w != "验证码")


def risk_word(page, words: tuple[str, ...] = RISK_WORDS) -> str | None:
    """页面正文里最先出现的风控词；没有就 None。"""
    try:
        txt = page.evaluate("() => document.body.innerText || ''")
    except Exception:  # noqa: BLE001  页面崩了不等于风控
        return None
    for w in words or RISK_WORDS:
        if w in txt:
            return w
    return None


def norm(s: str | None) -> str:
    t = s or ""
    for ch in _INVISIBLE:
        t = t.replace(ch, "")
    return " ".join(t.replace("\u00a0", " ").split())


EMPTY_STATE = {"url": "", "loginBox": False, "qr": False, "avatar": False,
               "msgInput": False, "list": False, "items": 0,
               "curTitle": None, "bodyText": ""}


def state(page) -> dict:
    """页面正在导航时 evaluate 会抛「Execution context was destroyed」，重试而不是崩。"""
    for _ in range(3):
        try:
            return page.evaluate(JS_STATE)
        except Exception:
            time.sleep(0.6)
    return dict(EMPTY_STATE)


def logged_in(page) -> bool:
    st = state(page)
    return bool(st["msgInput"] or st["items"] > 0 or st["avatar"])


def open_chat(page, timeout: int = 90) -> dict:
    page.goto(CHAT_URL, wait_until="domcontentloaded", timeout=timeout * 1000)
    # 首屏是 SSR + 客户端水合，给页面一点时间再判状态
    deadline = time.time() + 25
    while time.time() < deadline:
        st = state(page)
        if st["msgInput"] or st["items"] > 0 or st["loginBox"] or st["qr"]:
            return st
        time.sleep(1)
    return state(page)


def wait_ready(page, timeout: float = 60.0) -> bool:
    """等到会话列表真正可用（有会话项即可；输入框要选中会话后才存在）。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = state(page)
        if st["items"] > 0:
            return True
        if st["loginBox"]:
            return False
        time.sleep(1)
    return False


def probe(page) -> dict:
    return page.evaluate(JS_PROBE)


def scroll_to(page, top: int) -> int | None:
    return page.evaluate(JS_SCROLL_TO, top)


JS_CUR_TITLE = r"""() => {
  const el = document.querySelector('.conversationConversationItemcurConversation');
  if (!el) return null;
  const t = el.querySelector('.conversationConversationItemtitle');
  return t ? t.textContent.replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim() : null;
}"""


def current_titles(page) -> list[str]:
    """当前会话所有可见标题：左侧高亮项 + 右侧聊天头部。

    高亮项（curConversation）在切换会话后经常滞后，只认它会误判「进错会话」；
    右侧头部（RightPanelHeader）更新更及时。两边任意一个对上目标即算成功。
    """
    out: list[str] = []
    try:
        got = norm(page.evaluate(JS_CUR_TITLE))
    except Exception:  # noqa: BLE001
        got = ""
    if got:
        out.append(got)
    try:
        hdr = norm(header_title(page))
    except Exception:  # noqa: BLE001
        hdr = ""
    if hdr and hdr not in out:
        out.append(hdr)
    return out


def current_title(page) -> str | None:
    ts = current_titles(page)
    return ts[0] if ts else None


def _key(s: str | None) -> str:
    """匹配用的归一化：去掉所有空白和零宽字符。

    搜索结果的标题常带排版空格（「张 三」），会话头却是「张三」，
    不抹平就永远对不上。
    """
    t = s or ""
    for ch in _INVISIBLE:
        t = t.replace(ch, "")
    return "".join(t.split())


def _matches(title: str | None, target: str) -> bool:
    """先精确，再双向包含（昵称和备注经常只对上一边）。"""
    t, g = _key(title), _key(target)
    if not t or not g:
        return False
    if t == g:
        return True
    return g in t or t in g


# 索引必须和 JS_PROBE 用同一批节点（列表容器内的会话项），
# 否则页面上若有折叠组/陌生人组的同名挂点，就会点错人。
JS_ITEM_AT = """(i) => {
  const wrap = document.querySelector('.conversationConversationListwrapper');
  if (!wrap) return null;
  const e = wrap.querySelectorAll('[data-e2e="conversation-item"]')[i];
  if (!e) return null;
  const r = e.getBoundingClientRect();
  return {x: r.x + r.width / 2, y: r.y + r.height / 2, w: r.width, h: r.height};
}"""


def _click_item_alt(page, index: int) -> bool:
    """坐标点击没生效时的备用点击：Playwright locator → DOM 事件。

    刚进页面/窗口未聚焦时，鼠标坐标点击偶尔会被吞掉，不报错但会话不切换；
    这时换成元素级点击重试一次，比反复等待超时更可靠。
    """
    try:
        page.locator(SEL_LIST).locator(SEL_ITEM).nth(index).click(timeout=3000)
        return True
    except Exception:
        try:
            return bool(page.evaluate(
                """(i) => { const w = document.querySelector('.conversationConversationListwrapper');
                     const e = w && w.querySelectorAll('[data-e2e="conversation-item"]')[i];
                     if (!e) return false;
                     e.dispatchEvent(new MouseEvent('click', {bubbles: true})); return true; }""",
                index,
            ))
        except Exception:
            return False


def _click_item(page, index: int) -> bool:
    """点会话项：先按坐标真点（更像人），失败再退回 DOM click。"""
    try:
        box = page.evaluate(JS_ITEM_AT, index)
        if box and box["w"] >= 10 and box["h"] >= 10:
            page.mouse.click(box["x"], box["y"])
            return True
    except Exception:
        pass
    try:
        page.locator(SEL_LIST).locator(SEL_ITEM).nth(index).click(timeout=3000)
        return True
    except Exception:
        try:
            page.evaluate(
                """(i) => { const w = document.querySelector('.conversationConversationListwrapper');
                     const e = w && w.querySelectorAll('[data-e2e="conversation-item"]')[i];
                     if (!e) return false;
                     e.dispatchEvent(new MouseEvent('click', {bubbles: true})); return true; }""",
                index,
            )
            return True
        except Exception:
            return False


JS_SEARCH_ROWS = r"""() => [...document.querySelectorAll('.SearchPanelitembox')].map((e, i) => {
  const t = e.querySelector('.SearchPanelitemtitle');
  return {
    i: i,
    name: t ? t.innerText.replace(/\s+/g, ' ').trim() : null,
    text: (e.innerText || '').replace(/\s+/g, ' ').trim(),
  };
})"""


def clear_search(page) -> None:
    """清空搜索框，恢复完整会话列表。"""
    try:
        box = page.locator(SEL_SEARCH).first
        box.click(timeout=4000)
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        page.keyboard.press("Escape")
        time.sleep(0.8)
    except Exception:
        pass


def open_by_search(page, target: str, log=None,
                   aliases: list[str] | tuple[str, ...] | None = None) -> bool:
    """按名字搜联系人 → 点「发消息」。

    会话列表只显示昵称，用户自己设的备注只存在于搜索索引，所以按备注找人只能走这条路。
    结果行的「发消息」必须用真实鼠标点：JS .click() 打不动 React 的处理器（实测无效）。
    """
    say = log or (lambda *_: None)
    try:
        box = page.locator(SEL_SEARCH).first
        box.click(timeout=6000)
        box.fill("")
        page.keyboard.type(target, delay=80)
        time.sleep(1.0)
        page.keyboard.press("Enter")
        time.sleep(2.2)

        rows = page.evaluate(JS_SEARCH_ROWS) or []
        show = [str(r.get("name")) for r in rows[:4]]
        say(f"  🔍 搜索「{target}」→ {len(rows)} 条 {show}")

        pick = None
        for r in rows:
            if _matches(r.get("name"), target):
                pick = r
                break
        if pick is None and len(rows) == 1:
            pick = rows[0]                      # 唯一结果，基本就是本人
        if pick is None:
            say(f"  ! 搜索结果认不出是谁：{show}")
            clear_search(page)
            return False

        page.locator(".SearchPanelitembox").nth(pick["i"]) \
            .get_by_text("发消息", exact=True).first.click(timeout=6000)
        time.sleep(2.5)

        expected = pick.get("name") or ""
        if expected and not _verify_selected(page, expected, say,
                                             aliases=[target, *(aliases or [])]):
            return False
        say(f"  ✓ 已通过搜索进入「{expected}」")
        return True
    except Exception as exc:  # noqa: BLE001
        say(f"  ! 搜索找人失败：{type(exc).__name__}: {exc}")
        return False


def _name_aliases(target: str, aliases: list[str] | tuple[str, ...] | None) -> list[str]:
    """选人用的候选名：当前昵称 + 名单原名（备注名）都算。

    改名后若用户给好友设过备注，会话列表标题仍是备注，搜索/资料接口给的却是新昵称；
    只按新昵称找会漏人，所以两个都匹配。
    """
    out: list[str] = []
    for n in [target, *(aliases or [])]:
        if n and n not in out:
            out.append(n)
    return out


def select_target(page, target: str, max_steps: int = 60, log=None,
                  aliases: list[str] | tuple[str, ...] | None = None) -> bool:
    """先滚会话列表按标题找；找不到再走搜索（备注名只有搜得到）。"""
    say = log or (lambda *_: None)
    names = _name_aliases(target, aliases)
    if _scan_and_click(page, target, max_steps, say, names):
        return True

    say("  → 列表没命中，改用搜索")
    try:                                     # 重置页面，清掉上一轮残留的滚动/过滤状态
        page.goto(CHAT_URL, wait_until="domcontentloaded", timeout=60000)
        wait_ready(page, timeout=20)
    except Exception:
        pass
    for name in names:
        if open_by_search(page, name, log=say, aliases=names):
            return True
    say(f"  ! 未找到好友「{target}」（列表和搜索都没命中）")
    return False


def _scan_and_click(page, target: str, max_steps: int, say,
                    aliases: list[str] | None = None) -> bool:
    """滚会话列表按标题找人（标题是昵称，命中备注时用上面的搜索兜底）。"""
    names = _name_aliases(target, aliases)
    scroll_to(page, 0)
    time.sleep(0.6)

    seen: set[str] = set()
    steps = 0
    stagnant = 0
    last_top = -1
    while steps < max_steps:
        pr = probe(page)
        if not pr.get("found"):
            say("  ! 找不到会话列表容器")
            return False
        for it in pr["items"]:
            title = it.get("title")
            if title:
                seen.add(title)
            if any(_matches(title, n) for n in names):
                if not _click_item(page, it["i"]):
                    continue
                if _verify_selected(page, title, say, aliases=names,
                                    timeout=4.5, log_fail=False):
                    return True
                # 坐标点击可能被页面吞掉（刚加载/未聚焦）：换个点法重试一次
                if (_click_item_alt(page, it["i"])
                        and _verify_selected(page, title, say, aliases=names,
                                             timeout=6.0, log_fail=False)):
                    return True
                say(f"  ! 点击后当前会话不是「{title}」"
                    f"（实际：{' / '.join(current_titles(page)) or '未知'}）")
        if pr["atBottom"]:
            time.sleep(1.0)  # 跨过前端防抖，再确认高度没涨
            after = probe(page)
            if after.get("scrollHeight", 0) <= pr.get("scrollHeight", 0):
                break
        step = max(120, int(pr["clientHeight"] * 0.4))
        nxt = min(pr["scrollTop"] + step, max(0, pr["scrollHeight"] - pr["clientHeight"]))
        got = scroll_to(page, nxt)
        steps += 1
        time.sleep(0.45)
        if got == last_top:
            stagnant += 1
            if stagnant >= 3:
                break
        else:
            stagnant = 0
        last_top = got if got is not None else last_top

    say(f"  · 列表里没有「{target}」（扫了 {len(seen)} 个会话）")
    return False


def _verify_selected(page, title: str | None, say,
                     aliases: list[str] | tuple[str, ...] | None = None,
                     timeout: float = 8.0, log_fail: bool = True) -> bool:
    names = _name_aliases(title or "", aliases)
    deadline = time.time() + timeout
    seen: list[str] = []
    while time.time() < deadline:
        seen = current_titles(page)
        if any(_matches(t, n) for t in seen for n in names):
            return True
        time.sleep(0.4)
    if log_fail:
        shown = " / ".join(seen) if seen else "未知"
        say(f"  ! 点击后当前会话不是「{title}」（实际：{shown}）")
    return False


JS_STREAK = r"""() => {
  const wrap = document.querySelector('.conversationConversationListwrapper');
  if (!wrap) return [];
  return [...wrap.querySelectorAll('[data-e2e="conversation-item"]')].map(e => {
    const t = e.querySelector('.conversationConversationItemtitle');
    const box = e.querySelector('.commonStreakstreakContainer');
    let kind = 'none', text = null, days = null, lit = false;
    if (box) {
      const label = box.querySelector('.commonStreaknormalText');
      const icon = box.querySelector('img.commonStreakicon');
      text = label ? label.textContent.replace(/\s+/g, ' ').trim() : null;
      const gray = icon ? /gray/i.test(icon.src || '') : false;
      lit = !!icon && !gray;               // 彩色火焰=今天已点亮，灰色=今天还没点亮
      if (text && text.indexOf('重燃中') >= 0) kind = 'reignite';
      else if (text && text.indexOf('天后消失') >= 0) kind = 'expiring';
      else if (text && /^\d+$/.test(text)) kind = 'days';
      else kind = gray ? 'expiring' : (box ? 'days' : 'none');
      const m = text ? text.match(/(\d+)/) : null;
      days = m ? parseInt(m[1], 10) : null;
    }
    const te = e.querySelector('.ConversationItemTagNextToTitletimeStr');
    return {
      title: t ? t.textContent.replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim() : null,
      kind: kind, text: text, days: days, lit: lit,
      time: te ? te.textContent.replace(/\s+/g, ' ').trim() : null,
    };
  });
}"""


def scan_streaks(page, max_steps: int = 40, log=None) -> dict[str, dict]:
    """滚完整个会话列表，返回 {标题: 火花状态}。

    kind: reignite=重燃中 / expiring=N天后消失 / days=火花健康 / none=没有火花
    """
    say = log or (lambda *_: None)
    scroll_to(page, 0)
    time.sleep(0.6)
    # 等列表真的加载完：首屏只有十几个，扫早了会漏掉后面的人
    last = -1
    for _ in range(12):
        n = len(page.evaluate(JS_STREAK) or [])
        if n == last and n > 0:
            break
        last = n
        time.sleep(0.5)
    out: dict[str, dict] = {}
    steps = 0
    last_top = -1
    stagnant = 0
    while steps < max_steps:
        for it in page.evaluate(JS_STREAK) or []:
            title = it.get("title")
            if title and title not in out:
                out[title] = it
        pr = probe(page)
        if not pr.get("found"):
            break
        if pr["atBottom"]:
            # 会话列表是懒加载的：到底后新一批要等一会儿才渲染出来，
            # 只等 0.8 秒会误判「没有更多」——实测首屏 20 个、全量 57 个
            grown = False
            last_n = len(page.evaluate(JS_STREAK) or [])
            for _ in range(10):
                time.sleep(0.8)
                after = probe(page)
                cur_n = len(page.evaluate(JS_STREAK) or [])
                if after.get("scrollHeight", 0) > pr.get("scrollHeight", 0) or cur_n > last_n:
                    grown = True
                    break
                last_n = max(last_n, cur_n)
            if not grown:
                break
            scroll_to(page, max(0, after.get("scrollHeight", 0) - after.get("clientHeight", 0)))
            steps += 1
            time.sleep(0.5)
            continue
        nxt = min(pr["scrollTop"] + max(120, int(pr["clientHeight"] * 0.4)),
                  max(0, pr["scrollHeight"] - pr["clientHeight"]))
        got = scroll_to(page, nxt)
        steps += 1
        time.sleep(0.4)
        if got == last_top:
            stagnant += 1
            if stagnant >= 3:
                break
        else:
            stagnant = 0
        last_top = got if got is not None else last_top
    say(f"  扫到 {len(out)} 个会话的火花状态")
    return out


def find_streak(streaks: dict[str, dict], target: str) -> dict | None:
    for title, st in streaks.items():
        if _matches(title, target):
            return st
    return None


def find_streak_any(streaks: dict[str, dict], targets) -> dict | None:
    """按候选名依次找火花状态（改名+备注时列表标题和资料昵称可能不一致）。"""
    for target in targets:
        st = find_streak(streaks, target)
        if st is not None:
            return st
    return None


def needs_action(st: dict | None, expiring_days: int = 99) -> tuple[bool, str]:
    """要不要给这个人发。

    判定核心是图标颜色（lit）：灰色 = 今天还没点亮 = 必须发；彩色 = 今天已点亮 = 跳过。
    只看文字会漏掉「灰火 + 60 天」这种：火没灭，但今天的还没点。
    """
    if not st:
        return False, "会话列表里没找到"
    kind, days, lit = st.get("kind"), st.get("days"), st.get("lit")
    text = st.get("text") or ""
    if lit:
        return False, f"今天已点亮（{text}）"
    if kind == "reignite":
        return True, f"重燃中，今天还没点亮（{text}）"
    if kind == "expiring":
        if days is not None and days > expiring_days:
            return False, f"还有 {days} 天才消失，不急"
        return True, f"{text}，今天还没点亮"
    if kind == "days":
        return True, f"火花 {text} 天，今天还没点亮"
    return False, "没有火花记录"


SEL_EMOJI_BTN = ".messageMsgInputinputAction"      # 输入框右侧按钮，点它出表情面板
SEL_EMOJI_CELL = ".emojiEmojiItememojiItem"         # 面板里的单个表情格子

JS_EMOJI_CELLS = r"""() => [...document.querySelectorAll('.emojiEmojiItememojiItem')].map(e => {
  const r = e.getBoundingClientRect();
  const img = e.querySelector('img');
  const src = img ? (img.getAttribute('src') || img.src || '') : '';
  const m = src.match(/im-resource\/([^?]+)/) || [];
  return {
    label: (e.innerText || '').replace(/\s+/g, ' ').trim(),
    res: m[1] || null,                 // 贴纸资源 id，用来核对发出去的是不是同一张
    cx: Math.round(r.x + r.width / 2),
    cy: Math.round(r.y + r.height / 2),
  };
})"""

# 消息列表是 column-reverse 的虚拟列表（只渲染视口附近十几行，DOM 第 0 个是最新一条）。
# 所以「表情消息节点数增加」不能当回执：追加一条消息时窗口会把最旧的一行卸载，
# 若被卸载的行也是表情消息，计数净增 = 0 → 误报"没发出"（2026-10-30 实测踩坑）。
# 这个观察器只用于失败时输出「点完之后新增了哪几行」做诊断，不参与判定（判定见下面的时间组）。
JS_WATCH_MSGS = r"""() => {
  window.__dsparkAdded = [];
  if (window.__dsparkObs) { try { window.__dsparkObs.disconnect(); } catch (e) {} }
  const infos = (root) => {
    const out = [];
    const push = (r) => {
      const em = r.querySelector('[class*="MessageItemEmoji"]');
      const img = em ? em.querySelector('img') : null;
      const src = img ? (img.getAttribute('src') || img.src || '') : '';
      const m = src.match(/im-resource\/([^?]+)/) || [];
      out.push({
        fromMe: !!(r.closest('[class*="isFromMe"]') || r.querySelector('[class*="isFromMe"]')),
        hasEmoji: !!em,
        res: m[1] || null,
        txt: (r.innerText || '').replace(/\s+/g, ' ').slice(0, 40),
      });
    };
    if (!root || root.nodeType !== 1) return out;
    if (root.matches && root.matches('.MessageBoxContentrowBox')) push(root);
    if (root.querySelectorAll) for (const r of root.querySelectorAll('.MessageBoxContentrowBox')) push(r);
    return out;
  };
  window.__dsparkObs = new MutationObserver((muts) => {
    for (const m of muts) for (const n of m.addedNodes) for (const i of infos(n)) {
      i.t = Date.now();
      window.__dsparkAdded.push(i);
    }
  });
  window.__dsparkObs.observe(document.body, {childList: true, subtree: true});
  return true;
}"""

JS_TAKE_ADDED = "() => (window.__dsparkAdded || []).slice()"

# ---- 贴纸回执：比「最新时间组」变没变，而不是数消息节点 ----
# 虚拟列表只渲染视口附近十几行，追加消息会把最旧一行卸载 → 数节点会误报（2026-10-30 踩坑）。
# 消息按「时间组」渲染（每组 = 一个 .MessageBoxTimetimeLayout + 若干消息行），
# column-reverse，列表子节点第 0 个 = 最新组。发贴纸只会改最新组：
#   要么新建一组（时间戳变成"刚刚"/HH:MM），要么往最新组里加一行（行数/文本变）。
# 所以判据 = 最新组和点之前相比变了 + 最新组里有我发的、资源 id 对得上的贴纸。
JS_BASELINE_GROUP = r"""() => {
  const list = document.querySelector('.messageMessageListlist');
  const groups = list ? [...list.children].filter((e) => e.querySelector('.MessageBoxContentrowBox')) : [];
  const g = groups[0] || null;
  const tsEl = g ? g.querySelector('.MessageBoxTimetimeLayout') : null;
  window.__dsparkBaseSig = g ? ((g.innerText || '') + '|' + g.querySelectorAll('.MessageBoxContentrowBox').length) : null;
  window.__dsparkBaseTs = tsEl ? (tsEl.innerText || '').trim() : null;
  return {ts: window.__dsparkBaseTs, sig: window.__dsparkBaseSig};
}"""

_TS_TODAY_JS = r"^(刚刚|\d{1,2}:\d{2}|\d+分钟前|\d+小时前)$"

JS_RECEIPT = r"""(want) => {
  const today = (t) => !!t && new RegExp(%s).test(String(t).replace(/\s+/g, ''));
  const list = document.querySelector('.messageMessageListlist');
  const groups = list ? [...list.children].filter((e) => e.querySelector('.MessageBoxContentrowBox')) : [];
  const g = groups[0] || null;
  if (!g) return {changed: false, hasOwn: false, why: 'no-group'};
  const tsEl = g.querySelector('.MessageBoxTimetimeLayout');
  const ts = tsEl ? (tsEl.innerText || '').trim() : null;
  const rows = [...g.querySelectorAll('.MessageBoxContentrowBox')];
  const sig = (g.innerText || '') + '|' + rows.length;
  const baseSig = window.__dsparkBaseSig;
  const baseTs = window.__dsparkBaseTs;
  const baseReady = (typeof baseSig === 'string');
  // 基线没记上就不赌：宁可报未确认，也不能把旧消息当新发出的
  const changed = baseReady &&
                  ((sig !== baseSig) || (today(ts) && !today(baseTs)));
  const own = rows.filter((r) => {
    const em = r.querySelector('[class*="MessageItemEmoji"]');
    if (!em) return false;
    if (!(r.closest('[class*="isFromMe"]') || r.querySelector('[class*="isFromMe"]'))) return false;
    if (!want) return true;
    const img = em.querySelector('img');
    const src = img ? (img.getAttribute('src') || img.src || '') : '';
    const m = src.match(/im-resource\/([^?]+)/);
    return !!m && m[1] === want;
  }).length;
  return {changed: changed, hasOwn: own > 0, ownRows: own, ts: ts,
          baseTs: baseTs, baseReady: baseReady,
          sigDiff: baseReady ? (sig !== baseSig) : null, rowCount: rows.length};
}""" % repr(_TS_TODAY_JS)

JS_HEADER_TITLE = r"""() => {
  const t = document.querySelector('.RightPanelHeadertitle');
  return t ? t.innerText.replace(/\s+/g, ' ').trim() : null;
}"""

# 消息按「时间组」渲染：.messageMessageListlist 的每个子节点 = 一个时间戳 + 该时段的消息行。
# column-reverse，所以子节点数组第 0 个是最新的一组。verify 用它判断"今天发没发"。
JS_LATEST_GROUPS = r"""(n) => {
  const list = document.querySelector('.messageMessageListlist');
  if (!list) return [];
  const tsRe = /^(刚刚|昨天|前天|周[一二三四五六日]|\d{1,2}:\d{2}|\d+\s*(分钟|小时)前|\d{1,2}月\d{1,2}日)/;
  const groups = [...list.children]
    .filter((e) => e.querySelector('.MessageBoxContentrowBox')).slice(0, n);
  return groups.map((g) => {
    const lines = (g.innerText || '').split('\n').map((s) => s.trim()).filter(Boolean);
    const tsEl = g.querySelector('.MessageBoxTimetimeLayout');
    const ts = tsEl ? (tsEl.innerText || '').trim() : (lines.find((s) => tsRe.test(s)) || null);
    const rows = [...g.querySelectorAll('.MessageBoxContentrowBox')].map((r) => {
      const em = r.querySelector('[class*="MessageItemEmoji"]');
      const img = em ? em.querySelector('img') : null;
      const src = img ? (img.getAttribute('src') || img.src || '') : '';
      const m = src.match(/im-resource\/([^?]+)/) || [];
      return {
        fromMe: !!(r.closest('[class*="isFromMe"]') || r.querySelector('[class*="isFromMe"]')),
        hasEmoji: !!em,
        res: m[1] || null,
        txt: (r.innerText || '').replace(/\s+/g, ' ').slice(0, 30),
      };
    });
    return {ts: ts, rows: rows};
  });
}"""


def latest_groups(page, n: int = 3) -> list[dict]:
    """最新 n 个「时间组」：数组第 0 组最新，每组带时间戳和消息行。只读，不传不发。"""
    try:
        return page.evaluate(JS_LATEST_GROUPS, n) or []
    except Exception:
        return []


def spark_sticker_res(page) -> str | None:
    """打开表情面板读「续火花」那一格的贴纸资源 id 再关掉。只读（不点贴纸，不发送）。"""
    try:
        page.locator(SEL_EMOJI_BTN).first.click(timeout=6000)
        time.sleep(1.4)
        cells = page.evaluate(JS_EMOJI_CELLS) or []
        pick = next((c for c in cells if c.get("label") == "续火花"), None)
        return pick.get("res") if pick else None
    except Exception:
        return None
    finally:
        try:
            page.keyboard.press("Escape")
        except Exception:
            pass


def header_title(page) -> str | None:
    """右侧聊天面板顶部的当前会话名。比 curConversation class 稳，那个经常不挂。"""
    try:
        return page.evaluate(JS_HEADER_TITLE)
    except Exception:
        return None


def send_spark_sticker(page, label: str = "续火花", expect: str | None = None,
                       aliases: list[str] | tuple[str, ...] | None = None,
                       log=None, timeout: float = 15.0) -> tuple[bool, str]:
    """发抖音官方的「续火花」表情贴纸。

    实测：点输入框右侧按钮 → 面板第一格是「续火花」→ 点它**直接发出**（不进输入框）。
    回执：点之前记下「最新时间组」的样子，点之后要求它确实变了、且新组里有我发的同款贴纸。
    不能数表情消息节点总数——消息列表是虚拟窗口，追加消息会卸载最旧一行，计数不增反降，
    2026-10-30 因此把 3 个已发出的好友误报成失败。
    """
    say = log or (lambda *_: None)
    expect_names = _name_aliases(expect or "", aliases) if expect else []

    def still_on_target() -> bool:
        # 改名后若好友有备注，聊天页顶部/标题仍显示备注（旧名），别名也要认
        return any(_matches(header_title(page), n) for n in expect_names)

    try:
        # 发之前先确认真的在这个人的会话里：DOM 是当前会话的，进错会话会发给上一个人
        if expect and not still_on_target():
            return False, f"当前会话是「{header_title(page)}」，不是「{expect}」，不发"
        page.evaluate(JS_WATCH_MSGS)          # 只为失败时输出诊断，不参与判定
        page.locator(SEL_EMOJI_BTN).first.click(timeout=6000)
        time.sleep(1.6)

        cells = page.evaluate(JS_EMOJI_CELLS) or []
        if not cells:
            return False, "表情面板没打开"
        pick = next((c for c in cells if c.get("label") == label), None)
        if pick is None:
            names = [c.get("label") for c in cells[:6]]
            return False, f"面板里没有「{label}」，只看到 {names}"

        want = pick.get("res")                # 要发的贴纸资源 id
        base = page.evaluate(JS_BASELINE_GROUP) or {}   # 点之前的最新时间组
        page.mouse.click(pick["cx"], pick["cy"])
        deadline = time.time() + timeout
        state: dict = {}
        while time.time() < deadline:
            state = page.evaluate(JS_RECEIPT, want) or {}
            if state.get("changed") and state.get("hasOwn"):
                if expect and not still_on_target():
                    return False, f"贴纸落到了「{header_title(page)}」，不是「{expect}」"
                return True, "sticker"
            time.sleep(0.5)

        added = page.evaluate(JS_TAKE_ADDED) or []
        say(f"  ? 回执不详：最新组 ts={state.get('ts')}（点前 {base.get('ts')}），"
            f"组内容变化={state.get('sigDiff')}，含我发的同款贴纸={state.get('hasOwn')}，"
            f"新增消息行 {len(added)} 条")
        return False, "贴纸没确认发出（15 秒内没看到新的续火花消息）"
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {exc}"


def editor_text(page) -> str | None:
    return page.evaluate(JS_EDITOR_TEXT)


def clear_editor(page) -> bool:
    try:
        return bool(page.evaluate(JS_CLEAR))
    except Exception:
        return False


def type_text(page, text: str, log=None) -> str | None:
    """逐行注入文本，返回输入框里最终的内容（供上层校验）。"""
    say = log or (lambda *_: None)
    lines = text.split("\n")
    for i, line in enumerate(lines):
        res = page.evaluate(JS_TYPE_LINE, {"text": line, "enter": i < len(lines) - 1})
        if not res or res.get("err"):
            raise RuntimeError(f"输入失败：{res}")
        if res.get("grew", 0) <= 0 and line:
            say(f"  ! 第 {i + 1} 行没插进去（execCommand 空转），重试一次")
            res2 = page.evaluate(JS_TYPE_LINE, {"text": line, "enter": i < len(lines) - 1})
            if not res2 or res2.get("grew", 0) <= 0:
                raise RuntimeError("输入框插入无效（可能是页面结构变了）")
        time.sleep(0.12)
    return editor_text(page)


def msg_state(page) -> dict:
    return page.evaluate(JS_MSG_STATE)


def press_send(page) -> str:
    """先真人方式回车，失败再点发送按钮。"""
    try:
        page.keyboard.press("Enter")
        return "enter"
    except Exception:
        pass
    try:
        res = page.evaluate(JS_CLICK_SEND)
        return res or "none"
    except Exception:
        return "none"


def wait_sent(page, timeout: float = 10.0) -> bool:
    """发送成功的判据：输入框被清空。

    实测：抖音只有在消息真的发出去之后才会清空输入框；回车只换行/没发出去时
    文字会原样留着。这比数消息条数可靠——消息列表里混着表情包节点，
    [data-e2e="msg-item-content"] 的文本经常读成空串。
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        cur = editor_text(page)
        if cur is None or not norm(cur):
            return True
        time.sleep(0.4)
    return False


# ---- 稳定身份（好友改名后仍能找到） -------------------------------------
# 会话项 DOM 只有昵称；用户 ID/sec_uid 在页面内部 store 里。这里只读，不改页面。
JS_CURRENT_IDENTITY = """() => {
  try {
    const c = window.conversationStore;
    const u = window.userInfoStore;
    if (!c || !u) return null;
    const selfUid = u.curLoginUserInfo && u.curLoginUserInfo.uid;
    const cid = c.curConversationId;
    if (!cid) return null;
    const parts = String(cid).split(':');
    let peer = null;
    if (parts.length === 4 && parts[1] === '1' && selfUid) {
      const a = parts[2], b = parts[3];
      peer = a === String(selfUid) ? b : (b === String(selfUid) ? a : null);
    }
    if (!peer) return null;
    let sec = null;
    try {
      const m = c.conversationMap;
      const v = m && m.get ? m.get(cid) : (m && m[cid]);
      sec = (v && (v.toParticipantSecUserId || v._toParticipantSecUserId)) || null;
    } catch (e) {}
    const t = document.querySelector(
      '.conversationConversationItemcurConversation .conversationConversationItemtitle');
    const title = t ? (t.textContent || '').trim() : (document.title || '').trim();
    return {conversation_id: String(cid), uid: String(peer), sec_uid: sec || null, title: title};
  } catch (e) { return null; }
}"""

JS_RESOLVE_USER = """async (sec) => {
  try {
    const u = window.userInfoStore;
    if (!u || !sec || !u.getUserBySecUidAsync) return null;
    const info = await u.getUserBySecUidAsync(sec);
    if (!info) return null;
    return {
      nickname: info.nickname || info.nick_name || '',
      uid: info.uid ? String(info.uid) : '',
      sec_uid: info.sec_uid || sec,
    };
  } catch (e) { return null; }
}"""


def current_identity(page) -> dict | None:
    """当前选中会话的稳定身份：conversation_id / uid / sec_uid / title。读不到返回 None。"""
    try:
        data = page.evaluate(JS_CURRENT_IDENTITY)
    except Exception:  # noqa: BLE001  页面内部结构变了就回退按昵称匹配
        return None
    return data if isinstance(data, dict) and data.get("uid") else None


def resolve_name_by_sec(page, sec_uid: str | None) -> str | None:
    """按 sec_uid 取当前昵称；接口不可用/失败返回 None。"""
    if not sec_uid:
        return None
    try:
        data = page.evaluate(JS_RESOLVE_USER, sec_uid)
    except Exception:  # noqa: BLE001
        return None
    return (data or {}).get("nickname") or None
