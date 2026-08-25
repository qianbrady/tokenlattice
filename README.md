# TokenLattice · 本地 LLM 调用成本追踪

> TokenLattice — zero-intrusion local cost tracking for every LLM call, with a terminal dashboard and weekly Markdown report.
>
> TokenLattice —— 零侵入记录每次 LLM 调用的 token 与成本：终端仪表盘 + Markdown 周报 + 预算告警，全程本地离线。

![tests](https://img.shields.io/badge/tests-14%2F14-green) ![license](https://img.shields.io/badge/license-MIT-blue)

## 解决什么问题

月底一看账单吓一跳——但说不清钱花在哪个项目、哪个模型、哪一周。云厂商看板是给公司看的；TokenLattice 是**个人级、零侵入、混合模型**（云端+local: 本地模型统一记账）的成本账本。

## 30 秒上手

```bash
python -m TokenLattice record --model gpt-4o-mini --pt 1200 --ct 300 --tag eval
python -m TokenLattice dashboard          # 终端条形仪表盘（按模型成本占比）
python -m TokenLattice weekly --budget 5  # Markdown 周报；超预算 exit 1（CI/钩子友好）
```

批量导入已有日志：

```bash
python -m TokenLattice import usage.jsonl   # 每行 {"ts","model","prompt_tokens","completion_tokens","tag"}
```

## 定价与告警

- 内置参考价目（USD/1M tokens）：gpt-4o / gpt-4o-mini / deepseek-chat / claude-sonnet
- `local:` 前缀模型恒记 0 成本；**未知模型不计入合计但单独列示**——账本不说谎
- `--budget` 两级告警：≥80% 预警、≥100% 告警并退出码 1

## 设计取舍

- **确定性输出**：同账本恒定同报表，可安全 diff
- **坏行跳过**：导入/读取遇到脏数据跳过而非崩溃
- **纯标准库**：Python ≥3.10 即跑

## License

MIT
