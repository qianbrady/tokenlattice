"""测试夹具（.build-tmp 下，沙箱铁律）。"""
from __future__ import annotations

import shutil
import stat
import uuid
from pathlib import Path

_BASE = Path(__file__).resolve().parents[2] / ".build-tmp"

SAMPLE_RECORDS = [
    {"ts": "2026-08-20T09:00:00", "model": "gpt-4o-mini",
     "prompt_tokens": 1_000_000, "completion_tokens": 0, "tag": "eval"},  # W34
    {"ts": "2026-08-25T10:00:00", "model": "gpt-4o-mini",
     "prompt_tokens": 0, "completion_tokens": 1_000_000, "tag": "eval"},
    {"ts": "2026-08-25T11:00:00", "model": "deepseek-chat",
     "prompt_tokens": 500_000, "completion_tokens": 250_000, "tag": "draft"},
    {"ts": "2026-08-25T12:00:00", "model": "mystery-model",
     "prompt_tokens": 10_000, "completion_tokens": 5_000, "tag": "?"},
]


def base_tmp() -> Path:
    _BASE.mkdir(parents=True, exist_ok=True)
    return _BASE


class TmpDir:
    def __init__(self, name: str) -> None:
        self.root = base_tmp() / f"TokenLattice-{name}-{uuid.uuid4().hex[:8]}"
        self.root.mkdir(parents=True, exist_ok=True)

    def __enter__(self) -> "TmpDir":
        return self

    def __exit__(self, *_exc) -> None:
        self.cleanup()

    def cleanup(self) -> None:
        def _onerror(func, p, _exc):
            try:
                import os
                os.chmod(p, stat.S_IWRITE)
                func(p)
            except OSError:
                pass
        if self.root.exists():
            shutil.rmtree(self.root, onerror=_onerror)
