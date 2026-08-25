"""TokenLattice —— 本地 LLM 调用成本追踪。

零侵入：你只需要把每次调用的 token 数以一行 JSON 记进账本（或用 `record` 子命令），
剩下的聚合、定价、周报、预算告警全是本地离线计算。
"""

__version__ = "0.1.0"

import hashlib
import json
from pathlib import Path
from typing import List, Optional

import datetime as _dt

STORE_DIR = ".TokenLattice"
USAGE_FILE = "usage.jsonl"

# 参考价：USD / 1M tokens (输入, 输出)。仅作估算，随官方价目浮动；
# "local:" 前缀视为零成本本地模型；未知模型返回 None 并在报表中单列。
PRICING = {
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
    "deepseek-chat": (0.14, 0.28),
    "claude-sonnet": (3.00, 15.00),
}


class TokenlatticeError(Exception):
    """业务错误：友好消息 + 非零退出码。"""


def store_path(root: Path) -> Path:
    d = root / STORE_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d / USAGE_FILE


def append_usage(root: Path, record: dict) -> dict:
    """规范化并追加一条用量记录；返回带 id 的规范记录。"""
    try:
        rec = {
            "id": hashlib.sha256(
                f"{record.get('ts')}{record.get('model')}{record.get('prompt_tokens')}"
                f"{record.get('completion_tokens')}{record.get('tag', '')}".encode()
            ).hexdigest()[:16],
            "ts": str(record["ts"]),
            "model": str(record["model"]),
            "prompt_tokens": int(record["prompt_tokens"]),
            "completion_tokens": int(record["completion_tokens"]),
            "tag": str(record.get("tag", "")),
        }
    except (KeyError, ValueError) as exc:
        raise TokenlatticeError(f"记录字段不合法: {exc}") from exc
    with store_path(root).open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    return rec


def read_usage(root: Path) -> List[dict]:
    path = store_path(root)
    if not path.exists():
        return []
    out = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
            if isinstance(rec, dict) and "model" in rec:
                out.append(rec)
        except ValueError:
            continue  # 坏行跳过，不让一条脏数据毁掉整个报表
    return out


def cost_usd(model: str, prompt_tokens: int, completion_tokens: int,
             pricing: Optional[dict] = None) -> Optional[float]:
    """估算单次成本；未知模型返回 None。local: 前缀恒为 0。"""
    if model.startswith("local:"):
        return 0.0
    table = pricing if pricing is not None else PRICING
    price = table.get(model)
    if price is None:
        return None
    pin, pout = price
    return round(prompt_tokens / 1e6 * pin + completion_tokens / 1e6 * pout, 6)


def iso_week_of(ts: str) -> str:
    """'2026-08-25T...' → '2026-W35'。"""
    d = _dt.date.fromisoformat(ts[:10])
    iy, iw, _ = d.isocalendar()
    return f"{iy}-W{iw:02d}"
