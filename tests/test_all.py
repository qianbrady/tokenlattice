"""store / report / CLI 全链路测试。"""
from __future__ import annotations

import contextlib
import io
import json
import unittest

from tokenlattice.cli import main
from tokenlattice.report import aggregate, budget_status, render_dashboard, render_weekly_md
from tokenlattice.store import TokenlatticeError, append_usage, cost_usd, iso_week_of, read_usage

from helpers import SAMPLE_RECORDS, TmpDir


class CostTests(unittest.TestCase):
    def test_known_model_math(self) -> None:
        # gpt-4o-mini: $0.15/M in → 1M in = $0.15；$0.60/M out → 1M out = $0.60
        self.assertAlmostEqual(cost_usd("gpt-4o-mini", 1_000_000, 0), 0.15)
        self.assertAlmostEqual(cost_usd("gpt-4o-mini", 0, 1_000_000), 0.60)

    def test_local_prefix_is_free_and_unknown_is_none(self) -> None:
        self.assertEqual(cost_usd("local:qwen", 100, 100), 0.0)
        self.assertIsNone(cost_usd("mystery-model", 100, 100))

    def test_iso_week(self) -> None:
        self.assertEqual(iso_week_of("2026-08-25T10:00:00"), "2026-W35")


class StoreTests(unittest.TestCase):
    def test_roundtrip_and_bad_lines_skipped(self) -> None:
        with TmpDir("store") as tmp:
            for r in SAMPLE_RECORDS:
                append_usage(tmp.root, r)
            with (tmp.root / ".TokenLattice" / "usage.jsonl").open("a", encoding="utf-8") as f:
                f.write("这不是JSON\n\n")
            recs = read_usage(tmp.root)
            self.assertEqual(len(recs), len(SAMPLE_RECORDS))
            self.assertTrue(all("id" in r for r in recs))

    def test_invalid_record_raises(self) -> None:
        with TmpDir("bad") as tmp:
            with self.assertRaises(TokenlatticeError):
                append_usage(tmp.root, {"ts": "t", "model": "x"})  # 缺 token 字段


class ReportTests(unittest.TestCase):
    def test_aggregate_math_with_unpriced(self) -> None:
        agg = aggregate(SAMPLE_RECORDS)
        # gpt-4o-mini: 0.15 + 0.60 = 0.75; deepseek: 0.5*0.14 + 0.25*0.28 = 0.14
        self.assertAlmostEqual(agg.total_cost, 0.89, places=3)
        self.assertEqual(agg.unpriced_calls, 1)
        self.assertEqual(agg.calls, 4)

    def test_week_filter(self) -> None:
        agg = aggregate(SAMPLE_RECORDS, week="2026-W34")
        # W34 只有 08-24 那条（1M in = $0.15）
        self.assertAlmostEqual(agg.total_cost, 0.15, places=6)

    def test_dashboard_deterministic_content(self) -> None:
        d1 = render_dashboard(aggregate(SAMPLE_RECORDS))
        d2 = render_dashboard(aggregate(list(reversed(SAMPLE_RECORDS))))
        self.assertEqual(d1, d2)
        self.assertIn("未识别模型", d1)
        self.assertIn("合计 $0.8900", d1)

    def test_weekly_md_sections(self) -> None:
        md = render_weekly_md(SAMPLE_RECORDS, "2026-W35", aggregate(SAMPLE_RECORDS))
        self.assertIn("# LLM 成本周报 · 2026-W35", md)
        self.assertIn("## 按模型", md)
        self.assertIn("## 按日", md)
        self.assertIn("deepseek-chat", md)

    def test_budget_thresholds(self) -> None:
        self.assertIsNone(budget_status(1.0, None))
        self.assertIsNone(budget_status(0.5, 1.0))
        self.assertIn("预警", budget_status(0.85, 1.0))
        self.assertIn("告警", budget_status(1.2, 1.0))


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TmpDir("cli")
        self.args = ["--root", str(self.tmp.root)]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _seed(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            for r in SAMPLE_RECORDS:
                main(self.args + ["record", "--model", r["model"], "--pt",
                                  str(r["prompt_tokens"]), "--ct",
                                  str(r["completion_tokens"]), "--tag", r["tag"],
                                  "--ts", r["ts"]])
        return buf.getvalue()

    def test_record_and_dashboard(self) -> None:
        self._seed()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(self.args + ["dashboard"])
        self.assertEqual(code, 0)
        self.assertIn("成本仪表盘", out.getvalue())

    def test_weekly_budget_over_exit_1(self) -> None:
        self._seed()
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = main(self.args + ["weekly", "--budget", "0.01"])
        self.assertEqual(code, 1)
        self.assertIn("告警", err.getvalue())

    def test_import_skips_bad_lines(self) -> None:
        src = self.tmp.root / "in.jsonl"
        lines = [json.dumps(r) for r in SAMPLE_RECORDS] + ["garbage", ""]
        src.write_text("\n".join(lines), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(self.args + ["import", str(src)])
        self.assertEqual(code, 0)
        self.assertIn("导入 4 条，跳过 1 条", out.getvalue())

    def test_empty_weekly_exit_2(self) -> None:
        code = main(self.args + ["weekly"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
