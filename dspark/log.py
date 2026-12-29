"""日志：同时打到终端和文件，方便 systemd 里排错。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path


class Log:
    def __init__(self, log_dir: Path, name: str = "run"):
        log_dir.mkdir(parents=True, exist_ok=True)
        self.path = log_dir / f"{name}-{datetime.now():%Y%m%d-%H%M%S}.log"
        self._f = self.path.open("a", encoding="utf-8")

    def __call__(self, msg: str) -> None:
        line = f"[{datetime.now():%H:%M:%S}] {msg}"
        print(line, flush=True)
        self._f.write(line + "\n")
        self._f.flush()

    def close(self) -> None:
        try:
            self._f.close()
        except Exception:
            pass
