# TokenLattice · 本地 LLM 调用成本追踪

> TokenLattice — zero-intrusion local cost tracking for every LLM call, with a terminal dashboard and weekly Markdown report.
>
> TokenLattice —— 零侵入记录每次 LLM 调用的 token 与成本：终端仪表盘 + Markdown 周报 + 预算告警，全程本地离线。

![tests](https://github.com/qianbrady/tokenlattice/actions/workflows/ci.yml/badge.svg) ![license](https://img.shields.io/badge/license-MIT-blue)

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

## 与同类工具的差异

| 工具 | 模式 | TokenLattice 的不同 |
|---|---|---|
| Helicone / LiteLLM | API 网关/代理，看板在云端 | 本项目**零网关零账号**：账本是本地 JSONL，你自己的调用日志直接 import 即可 |
| 同名 tokentrail 类工具（GitHub 多个） | 多为 agent 上下文 token 决策/计量 SDK | 本项目不做拦截与计量 SDK，只做**事后记账→报表→预算门禁**，与任何调用方式解耦 |
| 云厂商账单 | 月底总额，无法按项目归因 | `--tag` 归因到项目/任务；`local:` 前缀模型统一入账 |

## License

MIT

## Install

```bash
pip install -e .
```

## Quickstart

1. `git clone https://github.com/qianbrady/tokenlattice`
2. `pip install -e .`
3. Run `python -m tokenlattice --help` - full usage on screen

## Usage

```text
$ python -m tokenlattice --help
usage: TokenLattice [-h] [--root ROOT] {record,import,dashboard,weekly} ...
本地 LLM 调用成本追踪（零侵入）
positional arguments:
  {record,import,dashboard,weekly}
    record              记录一次调用
    import              从 JSONL 批量导入
    dashboard           终端条形仪表盘
```

## Contributing

Issues and PRs welcome - run `pytest` locally before submitting.
