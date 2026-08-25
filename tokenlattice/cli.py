"""TokenLattice CLI。

用法:
    TokenLattice record --model gpt-4o-mini --pt 1200 --ct 300 [--tag cs] [--ts ISO]
    TokenLattice import FILE.jsonl          # 批量导入（坏行跳过）
    TokenLattice dashboard                  # 终端条形仪表盘
    TokenLattice weekly [--week 2026-W35] [--budget 5.0]   # 周报 + 预算告警

退出码: weekly 超预算时 1；参数/数据错误 2。
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path
from typing import List, Optional

from .report import aggregate, budget_status, render_dashboard, render_weekly_md
from .store import (
    TokenlatticeError,
    append_usage,
    iso_week_of,
    read_usage,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="TokenLattice",
                                     description="本地 LLM 调用成本追踪（零侵入）")
    parser.add_argument("--root", default=".", help="账本所在项目根（默认当前目录）")
    sub = parser.add_subparsers(dest="command", required=True)

    p_r = sub.add_parser("record", help="记录一次调用")
    p_r.add_argument("--model", required=True)
    p_r.add_argument("--pt", type=int, required=True, help="prompt tokens")
    p_r.add_argument("--ct", type=int, required=True, help="completion tokens")
    p_r.add_argument("--tag", default="")
    p_r.add_argument("--ts", default=None, help="ISO 时间戳（缺省取现在）")

    p_i = sub.add_parser("import", help="从 JSONL 批量导入")
    p_i.add_argument("file")

    p_d = sub.add_parser("dashboard", help="终端条形仪表盘")

    p_w = sub.add_parser("weekly", help="Markdown 周报 + 预算告警")
    p_w.add_argument("--week", default=None, help="ISO 周（缺省为最近有记录的周）")
    p_w.add_argument("--budget", type=float, default=None, help="周预算 USD")
    p_w.add_argument("-o", "--output", default=None)
    return parser


def _force_utf8_stdio() -> None:
    """中文 Windows 控制台默认 GBK，周报中的 ⚠ 等符号会令 print 抛编码异常。"""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def main(argv: Optional[List[str]] = None) -> int:
    _force_utf8_stdio()
    args = build_parser().parse_args(argv)
    root = Path(args.root)
    try:
        if args.command == "record":
            ts = args.ts or _dt.datetime.now().isoformat(timespec="seconds")
            rec = append_usage(root, {"ts": ts, "model": args.model,
                                      "prompt_tokens": args.pt,
                                      "completion_tokens": args.ct,
                                      "tag": args.tag})
            print(f"已记录 {rec['id']} ({rec['model']}, "
                  f"{rec['prompt_tokens']}+{rec['completion_tokens']} tokens)")
            return 0

        if args.command == "import":
            path = Path(args.file)
            if not path.exists():
                print(f"TokenLattice: 错误: 文件不存在: {path}", file=sys.stderr)
                return 2
            ok = skipped = 0
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                    append_usage(root, rec)
                    ok += 1
                except (ValueError, KeyError, TypeError, TokenlatticeError):
                    skipped += 1
            print(f"导入 {ok} 条，跳过 {skipped} 条坏行。")
            return 0

        records = read_usage(root)

        if args.command == "dashboard":
            print(render_dashboard(aggregate(records)))
            return 0

        if args.command == "weekly":
            week = args.week
            if not week and records:
                week = max(iso_week_of(str(r["ts"])) for r in records)
            if not week:
                print("TokenLattice: 没有任何记录可出周报。")
                return 2
            agg = aggregate(records, week=week)
            md = render_weekly_md(records, week, agg)
            if args.output:
                out = Path(args.output)
                if not out.is_absolute():
                    out = root / out
                out.write_text(md, encoding="utf-8", newline="\n")
                print(f"周报已写入 {out}")
            else:
                print(md)
            alert = budget_status(agg.total_cost, args.budget)
            if alert:
                print(alert, file=sys.stderr)
                return 1
            return 0
    except TokenlatticeError as exc:
        print(f"TokenLattice: 错误: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
