"""兼容层：浏览器 cookie 读取已统一到 dspark/cookies.py（浏览器无关）。

历史接口（Source / load / read_cookies / profile_dirs / playwright_cookies）在此保留，
老代码与测试仍可 `from dspark import firefox as FF`。新代码请直接用 `dspark.cookies`。
"""

from __future__ import annotations

from . import cookies as _C

Source = _C.Source
PROFILE_ROOTS = _C.PROFILE_ROOTS
DOUYIN_HOSTS = _C.DOUYIN_HOSTS
SESSION_COOKIES = _C.SESSION_COOKIES
SAME_SITE = _C.SAME_SITE
_SELECT = _C._SELECT

read_cookies = _C.read_cookies
profile_dirs = _C.profile_dirs
playwright_cookies = _C.playwright_cookies


def load(extra=None, root=None):
    """委托给 cookies.load；若本模块 PROFILE_ROOTS 被覆盖（如测试桩），同步过去。"""
    if PROFILE_ROOTS is not _C.PROFILE_ROOTS:
        old = _C.PROFILE_ROOTS
        _C.PROFILE_ROOTS = PROFILE_ROOTS
        try:
            return _C.load(extra, root)
        finally:
            _C.PROFILE_ROOTS = old
    return _C.load(extra, root)
