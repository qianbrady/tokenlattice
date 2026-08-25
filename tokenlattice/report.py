"""聚合、终端仪表盘、Markdown 周报与预算告警。全部确定性输出。"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .store import cost_usd, iso_week_of


@dataclass
class Aggregate:
    total_cost: float = 0.0            # 已知定价模型的成本合计
    unpriced_calls: int = 0            # 未知模型调用次数（无法计价）
    unpriced_tokens: int = 0
    calls: int = 0
    by_model_cost: Dict[str, float] = field(default_factory=dict)
    by_day: Dict[str, float] = field(default_factory=dict)   # ISO 日 → 成本


def aggregate(records: List[dict], week: Optional[str] = None,
              pricing: Optional[dict] = None) -> Aggregate:
    agg = Aggregate()
    for r in records:
        if week and iso_week_of(str(r["ts"])) != week:
            continue
        agg.calls += 1
        c = cost_usd(r["model"], int(r["prompt_tokens"]),
                     int(r["completion_tokens"]), pricing)
        if c is None:
            agg.unpriced_calls += 1
            agg.unpriced_tokens += int(r["prompt_tokens"]) + int(r["completion_tokens"])
            continue
        agg.total_cost = round(agg.total_cost + c, 6)
        agg.by_model_cost[r["model"]] = round(
            agg.by_model_cost.get(r["model"], 0.0) + c, 6)
        day = str(r["ts"])[:10]
        agg.by_day[day] = round(agg.by_day.get(day, 0.0) + c, 6)
    return agg


def render_dashboard(agg: Aggregate) -> str:
    """文本条形仪表盘：按模型成本降序。"""
    lines = ["== TokenLattice 成本仪表盘 =="]
    if not agg.calls:
        return "\n".join(lines + ["（暂无记录）"])
    top = sorted(agg.by_model_cost.items(), key=lambda kv: -kv[1])
    maxv = max((v for _, v in top), default=0.0) or 1.0
    for model, cost in top:
        bars = max(1, round(cost / maxv * 20))
        share = cost / agg.total_cost * 100 if agg.total_cost else 0.0
        lines.append(f"{model:<18} {'█' * bars:>20}  ${cost:.4f} ({share:.1f}%)")
    lines.append("-" * 44)
    lines.append(f"合计 ${agg.total_cost:.4f} / {agg.calls} 次调用")
    if agg.unpriced_calls:
        lines.append(f"⚠ 未识别模型 {agg.unpriced_calls} 次"
                     f"（{agg.unpriced_tokens} tokens，未计入合计）")
    return "\n".join(lines)


def render_weekly_md(records: List[dict], week: str, agg: Aggregate) -> str:
    """周报 Markdown：总览 + 按模型表 + 按日明细。"""
    lines = [
        f"# LLM 成本周报 · {week}",
        "",
        f"> 共 **{agg.calls}** 次调用，估算支出 **${agg.total_cost:.4f}**。",
        "",
        "## 按模型",
        "",
        "| 模型 | 成本 (USD) |",
        "|---|---|",
    ]
    for model, cost in sorted(agg.by_model_cost.items(), key=lambda kv: -kv[1]):
        lines.append(f"| {model} | {cost:.4f} |")
    lines += ["", "## 按日", "", "| 日期 | 成本 (USD) |", "|---|---|"]
    for day in sorted(agg.by_day):
        lines.append(f"| {day} | {agg.by_day[day]:.4f} |")
    if agg.unpriced_calls:
        lines += ["", f"> ⚠ 有 {agg.unpriced_calls} 次未识别模型的调用未计价。"]
    return "\n".join(lines) + "\n"


def budget_status(total: float, budget_usd: Optional[float]) -> Optional[str]:
    """超预算返回告警文案，否则 None；未设预算也返回 None。"""
    if budget_usd is None or budget_usd <= 0:
        return None
    pct = total / budget_usd * 100
    if pct >= 100:
        return f"预算告警：已用 ${total:.2f}，达到预算 ${budget_usd:.2f} 的 {pct:.0f}%！"
    if pct >= 80:
        return f"预算预警：已用预算的 {pct:.0f}%（${total:.2f} / ${budget_usd:.2f}）。"
    return None
