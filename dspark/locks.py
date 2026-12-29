"""账号级运行锁：同一账号同一时刻只允许一个任务打开浏览器。

Playwright 的持久化 profile（user_data_dir）是独占的；定时任务与控制台同时跑会互相踩登录态。
用 ``.state/run.lock`` 上的非阻塞文件锁做互斥：
- Unix：``fcntl.flock``
- Windows：``msvcrt.locking``
拿不到锁立刻抛 LockBusy，由调用方决定跳过还是返回 409。
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

try:
    import msvcrt
except ImportError:  # Unix
    msvcrt = None


def _lock(fh) -> bool:
    """非阻塞加独占锁；成功 True，被占用 False。"""
    if fcntl is not None:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False
    if msvcrt is not None:
        try:
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False
    return True  # 极少数无文件锁能力的平台：降级为不锁


def _unlock(fh) -> None:
    if fcntl is not None:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
    elif msvcrt is not None:
        try:
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass


class LockBusy(RuntimeError):
    """该账号已有任务在运行。"""


@contextmanager
def account_lock(data_dir: Path):
    """非阻塞获取账号锁；拿不到立刻抛 LockBusy。"""
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / "run.lock"
    fh = open(path, "a+b")
    try:
        if not _lock(fh):
            raise LockBusy(f"账号数据目录正被占用：{path}")
        try:
            fh.seek(0)
            fh.truncate()
            fh.write(f"{os.getpid()}\n".encode("ascii"))
            fh.flush()
            yield
        finally:
            _unlock(fh)
    finally:
        fh.close()


def is_locked(data_dir: Path) -> bool:
    """只探不占：当前是否有别的进程持有该账号的锁。"""
    path = Path(data_dir) / "run.lock"
    if not path.exists():
        return False
    try:
        fh = open(path, "a+b")
    except OSError:
        return False
    try:
        if not _lock(fh):
            return True
        _unlock(fh)
        return False
    finally:
        fh.close()
