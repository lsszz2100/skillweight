<div align="center">

# skillweight

**エージェントスキルは、一文字も入力する前にどれだけのコンテキストを使っているのでしょう。重さを量りましょう。**

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-15803D)](LICENSE)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-555555)](skillweight.py)
[![Tests: 117](https://img.shields.io/badge/tests-117%20passing-15803D)](tests/test_skillweight.py)
[![GitHub stars](https://img.shields.io/github/stars/lsszz2100/skillweight?style=social)](https://github.com/lsszz2100/skillweight/stargazers)

[English](../README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh.md)

</div>

エージェントスキルは段階的に読み込まれます。起動時にはエージェントが各スキルの `name` と
`description` だけを読み、スキルが有効になったときに `SKILL.md` の本文全体を読み、参照ファイルは
必要なときだけ読みます。その最初の段階は、**インストールされたすべてのスキルのために、毎回のセッションで**
支払われます。スキルを 40 個入れれば、何か尋ねる前から説明がコンテキストを占めていますし、
説明が似た 2 つのスキルはトリガーの瞬間に競い合います。

`skillweight` はフォルダを走査してすべての `SKILL.md` を見つけ、フロントマターを
[Agent Skills 仕様](https://agentskills.io)に照らして検証し、各段階のコンテキストコストを見積もり、
重なる説明に印を付けます。依存関係のない Python ファイル 1 つです。

## クイックスタート

```sh
pipx install git+https://github.com/lsszz2100/skillweight
skillweight ~/.claude/skills
```

インストール不要 — 同梱の例で試せます:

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

CI 用の機械可読レポート:

```sh
skillweight skills --json > skillweight.json
skillweight skills --strict        # 警告も失敗として扱う
skillweight skills --budget 2000   # 起動メタデータの予算を指定
skillweight skills --save-baseline skillweight-baseline.json   # 現在の状態を記録
skillweight skills --baseline skillweight-baseline.json --max-growth 50   # 50 トークン超の増加で失敗
skillweight skills --sarif skillweight.sarif   # GitHub コードスキャン用の SARIF 2.1.0
```

## CI でコンテキスト増加を追跡する

スキルの説明は、スキルが一つ増えるたびに毎セッションのコストになります。現在の状態をスナップショットに保存し、CI で変更ごとに比較しましょう。

```sh
skillweight ~/.claude/skills --save-baseline skillweight-baseline.json   # 現在の状態を記録
skillweight ~/.claude/skills --baseline skillweight-baseline.json --max-growth 25
```

比較結果はテキストレポートの末尾に `Baseline` ブロックとして、`--json` には `baseline` オブジェクトとして追加されます。開始メタデータ・本文トークン・スキル数・エラー・警告の前後、追加・削除されたスキル、スキルごとの重さの変化、新しく発生・解消した指摘を表示します。`--max-growth N` は増加をゲートにします。開始メタデータが N トークンを超えて増えると終了コード 1 になり（`0` は少しでも増えたら失敗）、`--max-growth` がなければ増加は報告のみで失敗にはなりません。

`--baseline` と `--save-baseline` に同じファイルを渡すこともできます。古いスナップショットと比較してから新しいスナップショットで上書きする、"新しい基準を受け入れる" 操作です。

ベースラインは `"tool": "skillweight"` と `"baseline_format": 1` を持つ普通の JSON です。ファイルがない・読めない・skillweight のベースラインでない場合は、部分的な比較をせず終了コード `2` で終わります。

## GitHub コードスキャン (SARIF)

`--sarif FILE` は [SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) ログを書き出します。指摘 1 件が結果 1 件で、GitHub のコードスキャンが読む形式です。各結果には指摘の `ruleId`（`E010`、`W052` …）、レベル（`error`・`warning`）、メッセージ、対象の `SKILL.md` のパスが入ります。ルール一覧にはこの走査で見つかったコードだけが、短い説明と上の検証内容の表へのリンク付きで載ります。

```yaml
- run: python skillweight.py skills --sarif skillweight.sarif
  continue-on-error: true
- uses: github/codeql-action/upload-sarif@v3
  with:
    sarif_file: skillweight.sarif
```

走査したファイルが作業ディレクトリの下にあればそこからの相対パスで書くので、CI のリポジトリルートと一致します。`--sarif -` はテキストレポートの代わりにログを標準出力へ出します（`--json` とは併用不可）。`--json` と `--sarif FILE` は併用できます。ファイル 1 つに対応しない走査全体の指摘（`W060` 予算警告）は場所なしで報告します。終了コードは変わりません。SARIF は出力形式なので、ステップ自体を失敗させたいときは `--strict` や `--max-growth` を併用してください。

## 検証内容

### 仕様準拠 (エラー、終了コード 1)

| コード | ルール |
| --- | --- |
| `E001` / `E002` | `SKILL.md` は `---` のフロントマターで始まり `---` で閉じる |
| `E003` | フロントマターの構文 (key: value でない行、壊れたインデント) |
| `E010` | `name` は必須 |
| `E011` | `name` は 64 文字以内 |
| `E012` | `name` は小文字・数字・ハイフンのみ |
| `E013` / `E014` | `name` は `-` で始まらない・終わらない、`--` を含まない |
| `E015` | `name` がディレクトリ名と一致する |
| `E020` / `E021` | `description` は必須、1024 文字以内 |
| `E022` | `compatibility` は 500 文字以内 |
| `E023` | `metadata` は文字列キー→文字列値のマップ |
| `E024` | `allowed-tools` は空白区切りの文字列 |
| `E025` | `name` と `description` は文字列 |

### 重さと品質 (警告)

| コード | ルール |
| --- | --- |
| `W030` | 説明が 40 文字未満 — 信頼してトリガーされるには曖昧すぎる |
| `W031` | 説明に使用タイミングの手がかりがない ("Use when the user …") |
| `W040` | 本文が 500 行超 — 詳細は `references/` へ |
| `W041` | 本文が約 5,000 トークン超 — 詳細は `references/` へ |
| `W042` | 本文が空 |
| `W050` | `scripts/`・`references/`・`assets/` 下のパスが存在しない |
| `W051` | 参照が 1 階層より深い (例: `references/sub/file.md`) |
| `W052` | 2 つのスキルの説明が `--overlap` (既定 0.45、単語集合の Jaccard) 以上重なる |
| `W053` | 別フォルダに同名のスキルがある |
| `W054` | 未知のフロントマターフィールド |
| `W055` | 2 つのスキルの本文が単語集合の 60% 以上重なる（各本文に 25 語以上の異なる単語がある場合） — 重複した手順は共通の参照ファイルへ |
| `W056` | `scripts/`・`references/`・`assets/` 下にあるが本文から一度も言及されないファイル（`scripts/*.py` のようなワイルドカードや `scripts/` のフォルダ言及は参照とみなす） |
| `W060` | 起動メタデータの合計が `--budget` を超える |

説明の重なりが問題になるのは、モデルが説明だけを見てスキルを選ぶからです。単語の大半を共有する
2 つの説明は同じプロンプトを取り合います。それぞれの「使うとき」の一文を鋭くするか、1 つに
まとめます。このチェックは単語集合 (英単語と空白区切りの CJK 断片) を比べる目安であり、
判定ではありません。

`Refs` 列は、スキルが参照して必要時に読むファイル（レベル 3）の推定トークン数です。`scripts/`・`references/`・`assets/` 下の参照テキストファイルの合計で、バイナリファイルは除外します。同じ値は `--json` のスキルごとの `reference_tokens` と `summary.reference_tokens` に入ります。

`W055` は説明と同じ単語集合スコアで `SKILL.md` の本文を比較し、どちらかの本文に異なる単語が 25 語未満なら判定しません。`W056` は `scripts/`・`references/`・`assets/` 下にあるのに本文から言及されないファイルを警告します。`scripts/*.py` のようなワイルドカードや `scripts/` のフォルダ言及は参照とみなします。

## オプション

| フラグ | 既定値 | 意味 |
| --- | --- | --- |
| `PATH ...` | `.` | 走査するディレクトリまたは `SKILL.md` (`node_modules`, `.venv`, `.git`, `dist`, `build` は除外) |
| `--budget N` | `4000` | 起動メタデータのトークン予算、`0` で無効 |
| `--context-window N` | `200000` | 割合表示に使うコンテキストウィンドウの大きさ、`0` で非表示 |
| `--overlap FLOAT` | `0.45` | 類似度のしきい値 0–1、`0` で重なりチェックを無効化 |
| `--strict` | オフ | 警告も終了コード 1 にする |
| `--json` | オフ | 表の代わりに JSON レポートを出力 |
| `--sarif FILE` | オフ | GitHub コードスキャン用の SARIF 2.1.0 ログを書き出す。`-` ならレポートの代わりに標準出力へ |
| `--ignore GLOB` | オフ | ディレクトリ名・パスが GLOB に一致するスキルを除外（繰り返し指定可） |
| `--baseline FILE` | オフ | 保存したスナップショットと比較し、`Baseline` ブロックを追加 |
| `--save-baseline FILE` | オフ | この走査のスナップショットを保存（`--baseline` と併用時は比較後に上書き） |
| `--max-growth N` | オフ | `--baseline` と併用: 起動メタデータが N トークン超増えたら終了コード 1 (`0` は少しでも増えたら失敗) |
| `--color auto\|always\|never` | `auto` | ANSI カラー (`NO_COLOR` に従う) |
| `--version` | | バージョンを表示 |

**終了コード:** `0` エラーなし (`--strict` でなければ警告は許容)、`1` エラーが 1 つ以上か `SKILL.md` が
見つからないか `--max-growth` の回帰がある、`2` パス・オプション・レポート・ベースラインファイルを使えない。

## 数値の見積もり方

- **起動メタデータ** = 見つけたすべてのスキルの `estimate_tokens(name + description)` の合計。仕様には
  スキルあたり約 100 トークンとありますが、このツールは仮定せず実際の説明を測ります。
- **本文** = フロントマターの後の Markdown、空でない行数で数える。
- **参照ファイル** = 存在する参照テキストファイルの `estimate_tokens` の合計。NUL バイトを含むバイナリファイルは除外します。
- **トークン推定**: ラテン文字 4 文字 ≈ 1 トークン、CJK 1 文字 ≈ 1 トークン、その他の非 ASCII ≈ 0.5。
  ファイルを比べて外れ値を見つけるための目安で、実際のモデルのトークナイザーとは ±20% ほど
  ずれることがあります。

YAML フロントマターパーサーは SKILL.md が使う部分集合だけを扱います。トップレベルの `key: value`、
引用符付き文字列、コメント、`|`・`>` ブロックスカラー、`metadata` マップ、単純なリストです。
何も実行せず、YAML ライブラリも読み込みません。

## これは何ではないか

- **トークナイザーではありません。** モデルを呼ばず、データも外へ出ません。
- **セキュリティスキャナーではありません。** スキルを入れて安全かは判断せず、形式と予算だけを見ます。
- **重なりは目安です。** 言い換えた説明も競合し得ますし、文脈が違う同じ表現は無害なこともあります。
  ペアの一覧を読んでください。
- **参照チェックは控えめです。** `scripts/`・`references/`・`assets/` 下のパスだけ欠落を示し、
  ファイル名だけのパスは入力・出力物とみなします。

## リポジトリ構成

```text
skillweight.py                     本体、標準ライブラリのみ
examples/skills/
  changelog-writer/SKILL.md        有効なスキル + scripts/collect_commits.py
  release-notes/SKILL.md           changelog-writer と意図的に重なるスキル + references/style-guide.md
  weekly-report/SKILL.md           有効なスキル + scripts/summarize.py + references/metrics.md
tests/test_skillweight.py          ユニット・E2E テスト 117 件
docs/                              韓国語 / 日本語 / 中国語 README
```

## 開発

```sh
python3 -m unittest discover -s tests -v
python3 skillweight.py examples/skills
python3 skillweight.py examples/skills --strict; echo "exit=$?"   # 1: 例の重なり警告のため
```

ランタイム依存がないので、Python があるところならどこでも動きます。

⭐ skillweight がスキルのコンテキスト消費を減らす助けになったら、リポジトリに [Star](https://github.com/lsszz2100/skillweight/stargazers) をお願いします。Issue やアイデアも歓迎です。

[ライセンス](LICENSE) · [変更履歴](CHANGELOG.md) · [セキュリティ](SECURITY.md)
