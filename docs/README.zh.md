<div align="center">

# skillweight

**在你输入一个字之前，你的 Agent Skills 已经占用了多少上下文？称一称它们的重量。**

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-15803D)](LICENSE)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-555555)](skillweight.py)
[![Tests: 117](https://img.shields.io/badge/tests-117%20passing-15803D)](tests/test_skillweight.py)
[![GitHub stars](https://img.shields.io/github/stars/lsszz2100/skillweight?style=social)](https://github.com/lsszz2100/skillweight/stargazers)

[English](../README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh.md)

</div>

Agent Skills 是分阶段加载的。启动时，agent 只读取每个 skill 的 `name` 和 `description`；skill 被激活时
才读取 `SKILL.md` 全文，引用的文件则按需读取。第一阶段的开销是**为每一个已安装的 skill、在每一个会话中**
都要付出的。安装四十个 skill，你还没提问，那些描述就已经占据了上下文窗口；而描述相近的两个 skill
会在触发时互相竞争。

`skillweight` 扫描目录，找到每个 `SKILL.md`，对照 [Agent Skills 规范](https://agentskills.io) 检查
frontmatter，估算各阶段的上下文成本，并标记互相重叠的描述。只有一个无依赖的 Python 文件。

## 快速开始

```sh
pipx install git+https://github.com/lsszz2100/skillweight
skillweight ~/.claude/skills
```

无需安装——用自带的示例直接运行：

```sh
python3 skillweight.py examples/skills
```

```text
skillweight 0.3.0 · 3 skills · startup metadata ≈ 124 tokens (3.1% of budget 4,000 · 0.06% of window 200,000)

  #  Skill             Status  Meta  Body  Refs  Lines
  -  ----------------  ------  ----  ----  ----  -----
  1  changelog-writer  WARN    41    137   121   12
  2  release-notes     WARN    42    131   164   11
  3  weekly-report     PASS    41    145   176   12

Findings
  changelog-writer  WARNING W052  description overlaps release-notes by 67% — competing triggers
  release-notes     WARNING W052  description overlaps changelog-writer by 67% — competing triggers

1 pass · 2 warn · 0 error · body (on activation) ≈ 413 tokens across 3 skills · references (on demand) ≈ 461 tokens
```

供 CI 使用的机器可读报告：

```sh
skillweight skills --json > skillweight.json
skillweight skills --strict        # 警告也视为失败
skillweight skills --budget 2000   # 自定义启动元数据预算
skillweight skills --save-baseline skillweight-baseline.json   # 记录当前状态
skillweight skills --baseline skillweight-baseline.json --max-growth 50   # 增长超过 50 个 token 即失败
skillweight skills --sarif skillweight.sarif   # 用于 GitHub 代码扫描的 SARIF 2.1.0
```

## 在 CI 中追踪上下文增长

每个技能的描述在每次会话中都要付费，成本会随着技能增加一点点爬升。保存快照并提交，让 CI 的每次变更都与它比较：

```sh
skillweight ~/.claude/skills --save-baseline skillweight-baseline.json   # 记录当前状态
skillweight ~/.claude/skills --baseline skillweight-baseline.json --max-growth 25
```

比较结果会在文本报告末尾追加 `Baseline` 区块，并在 `--json` 中加入 `baseline` 对象：启动元数据、正文 token、技能数量、错误与警告的前后值，新增或删除的技能，各技能权重变化，以及新增或已解决的发现。`--max-growth N` 把增长变成关卡：启动元数据增长超过 N 个 token 时退出码为 1（`0` 表示任何增长都失败）；不指定 `--max-growth` 时只报告增长、不会失败。

`--baseline` 与 `--save-baseline` 可以指向同一个文件：先用旧快照比较，再用新快照覆盖——常见的 "接受新基线" 流程。

基线是带有 `"tool": "skillweight"` 和 `"baseline_format": 1` 的普通 JSON。文件不存在、读不出或不是 skillweight 基线时，不做部分比较并以退出码 `2` 结束。

## GitHub 代码扫描 (SARIF)

`--sarif FILE` 写出 [SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) 日志：每条发现对应一条结果，是 GitHub 代码扫描读取的格式。每条结果带有发现的 `ruleId`（`E010`、`W052` …）、级别（`error` 或 `warning`）、消息，以及所属 `SKILL.md` 的路径。规则列表只包含本次扫描出现的代码，每条附简短说明和上方检查表链接。

```yaml
- run: python skillweight.py skills --sarif skillweight.sarif
  continue-on-error: true
- uses: github/codeql-action/upload-sarif@v3
  with:
    sarif_file: skillweight.sarif
```

扫描的文件位于工作目录之下时，路径按工作目录相对路径写出，与 CI 中的仓库根目录一致。`--sarif -` 把日志打印到标准输出，代替文本报告（不能与 `--json` 同用）；`--json` 与 `--sarif FILE` 可以同用。不属于单个文件的扫描级发现（`W060` 预算警告）不带位置报告。退出码不变：SARIF 只是输出格式，要让步骤本身失败，请配合 `--strict` 或 `--max-growth`。

## 检查内容

### 规范检查（错误，退出码 1）

| 代码 | 规则 |
| --- | --- |
| `E001` / `E002` | `SKILL.md` 必须以 `---` frontmatter 开头并以 `---` 结束 |
| `E003` | frontmatter 语法（缺少 `key: value`、缩进错误） |
| `E010` | 必填 `name` |
| `E011` | `name` 不超过 64 个字符 |
| `E012` | `name` 只能用小写字母、数字和连字符 |
| `E013` / `E014` | `name` 不以 `-` 开头或结尾，不含 `--` |
| `E015` | `name` 与其目录名一致 |
| `E020` / `E021` | `description` 必填且不超过 1024 个字符 |
| `E022` | `compatibility` 不超过 500 个字符 |
| `E023` | `metadata` 是字符串键到字符串值的映射 |
| `E024` | `allowed-tools` 是空格分隔的字符串 |
| `E025` | `name` 和 `description` 必须是字符串 |

### 重量与质量（警告）

| 代码 | 规则 |
| --- | --- |
| `W030` | 描述少于 40 个字符——过于含糊，难以可靠触发 |
| `W031` | 描述中没有使用时机线索（"Use when the user …"） |
| `W040` | 正文超过 500 行——把细节移到 `references/` |
| `W041` | 正文超过约 5,000 token——把细节移到 `references/` |
| `W042` | 正文为空 |
| `W050` | `scripts/`、`references/` 或 `assets/` 下的路径不存在 |
| `W051` | 引用超过一层目录（如 `references/sub/file.md`） |
| `W052` | 两个 skill 的描述重叠达到 `--overlap`（默认 0.45，词集合 Jaccard） |
| `W053` | 不同文件夹中存在同名 skill |
| `W054` | 未知的 frontmatter 字段 |
| `W055` | 两个 skill 的正文词集合重叠达到 60% 以上（每篇正文至少 25 个不同单词）—— 重复的指令，请改用共享引用文件 |
| `W056` | 位于 `scripts/`、`references/` 或 `assets/` 下但正文从未提及的文件（`scripts/*.py` 这类通配符或单独提到 `scripts/` 目录也算引用） |
| `W060` | 启动元数据总量超过 `--budget` |

描述重叠之所以重要，是因为模型只能凭描述来选择 skill。大部分词汇相同的两个描述会争夺同一类请求；
解决办法是让各自的"何时使用"更鲜明，或者合并二者。这个检查比较词集合（英文单词和按空白切分的
CJK 片段），只是提示，不是结论。

`Refs` 列是 skill 引用的文件（第 3 层，按需读取）的估算 token：`scripts/`、`references/`、`assets/` 下被引用的文本文件之和，二进制文件会跳过。同样的数值在 `--json` 中以每个 skill 的 `reference_tokens` 和 `summary.reference_tokens` 给出。

`W055` 用与描述相同的词集合分数比较 `SKILL.md` 正文，任意一边正文的不同单词少于 25 个时不判定。`W056` 列出位于 `scripts/`、`references/`、`assets/` 下但正文从未提及的文件——`scripts/*.py` 这类通配符或单独提到 `scripts/` 目录都算引用。

## 选项

| 参数 | 默认值 | 含义 |
| --- | --- | --- |
| `PATH ...` | `.` | 要扫描的目录或 `SKILL.md` 文件（跳过 `node_modules`、`.venv`、`.git`、`dist`、`build`） |
| `--budget N` | `4000` | 启动元数据的 token 预算，`0` 表示关闭 |
| `--context-window N` | `200000` | 用于显示占比的上下文窗口大小，`0` 表示隐藏 |
| `--overlap FLOAT` | `0.45` | 相似度阈值 0–1，`0` 表示关闭重叠检查 |
| `--strict` | 关闭 | 警告也会使退出码为 1 |
| `--json` | 关闭 | 输出 JSON 报告而不是表格 |
| `--sarif FILE` | 关闭 | 写出 GitHub 代码扫描用的 SARIF 2.1.0 日志；`-` 时打印到标准输出代替报告 |
| `--ignore GLOB` | 关闭 | 跳过目录名或路径匹配 GLOB 的 skill（可重复指定） |
| `--baseline FILE` | 关闭 | 与保存的快照比较，并追加 `Baseline` 区块 |
| `--save-baseline FILE` | 关闭 | 保存本次扫描的快照（与 `--baseline` 同用时先比较再覆盖） |
| `--max-growth N` | 关闭 | 配合 `--baseline`：启动元数据增长超过 N 个 token 时退出码 1（`0` 表示任何增长都失败） |
| `--color auto\|always\|never` | `auto` | ANSI 颜色（也遵循 `NO_COLOR`） |
| `--version` | | 输出版本 |

**退出码：** `0` 没有错误（除非 `--strict`，警告可通过），`1` 至少有一个错误、未找到 `SKILL.md` 或触发 `--max-growth` 回归，
`2` 路径、选项、报告或基线文件无法使用。

## 数字如何估算

- **启动元数据** = 所有找到的 skill 的 `estimate_tokens(name + description)` 之和。规范提到每个 skill
  约 100 token 的元数据；本工具不假设，而是实测描述。
- **正文** = frontmatter 之后的 Markdown，按非空行计数。
- **引用文件** = 对存在的引用文本文件求和 `estimate_tokens`；含 NUL 字节的二进制文件会被跳过。
- **token 估算**：4 个拉丁字符 ≈ 1 token，1 个 CJK 字符 ≈ 1 token，其他非 ASCII ≈ 0.5。它只是用于
  比较文件、发现异常值的启发式方法，与具体模型的 tokenizer 相比约有 ±20% 的偏差。

YAML frontmatter 解析器只处理 SKILL.md 使用的子集：顶层 `key: value`、带引号的字符串、注释、
`|` 和 `>` 块标量、`metadata` 映射以及简单列表。它从不执行任何内容，也不导入 YAML 库。

## 它不是什么

- **不是 tokenizer。** 不调用模型，数据不会离开你的机器。
- **不是安全扫描器。** 不判断 skill 是否安全可安装，只看格式与预算。
- **重叠只是提示。** 换词改写的描述仍可能竞争；不同上下文中的相同措辞也可能无害。请阅读配对列表。
- **引用检查偏保守。** 只标记 `scripts/`、`references/`、`assets/` 下缺失的路径；只有文件名的路径
  被当作输入或输出。

## 仓库结构

```text
skillweight.py                     工具本体，仅用标准库
examples/skills/
  changelog-writer/SKILL.md        有效的 skill + scripts/collect_commits.py
  release-notes/SKILL.md           故意与 changelog-writer 重叠的 skill + references/style-guide.md
  weekly-report/SKILL.md           有效的 skill + scripts/summarize.py + references/metrics.md
tests/test_skillweight.py          117 个单元与端到端测试
docs/                              韩语 / 日语 / 中文 README
```

## 开发

```sh
python3 -m unittest discover -s tests -v
python3 skillweight.py examples/skills
python3 skillweight.py examples/skills --strict; echo "exit=$?"   # 1：示例中的重叠警告
```

没有运行时依赖，只要有 Python 就能运行。

⭐ 如果 skillweight 帮你减少了技能占用的上下文，欢迎给仓库点个 [Star](https://github.com/lsszz2100/skillweight/stargazers)，也欢迎 Issue 和建议。

[许可证](LICENSE) · [更新日志](CHANGELOG.md) · [安全](SECURITY.md)
