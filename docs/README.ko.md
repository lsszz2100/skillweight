<div align="center">

# skillweight

**에이전트 스킬은 한 글자도 입력하기 전에 얼마나 많은 컨텍스트를 쓰고 있을까요? 무게를 재 보세요.**

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-15803D)](LICENSE)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-555555)](skillweight.py)
[![Tests: 117](https://img.shields.io/badge/tests-117%20passing-15803D)](tests/test_skillweight.py)
[![GitHub stars](https://img.shields.io/github/stars/lsszz2100/skillweight?style=social)](https://github.com/lsszz2100/skillweight/stargazers)

[English](../README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh.md)

</div>

에이전트 스킬은 단계적으로 로드됩니다. 시작할 때 에이전트는 각 스킬의 `name`과 `description`만 읽고,
스킬이 활성화될 때 `SKILL.md` 본문 전체를 읽으며, 참조 파일은 필요할 때만 읽습니다.
그 첫 단계는 **설치된 모든 스킬을 위해, 모든 세션마다** 비용이 나갑니다.
스킬을 40개 설치하면 질문을 던지기도 전에 그 설명들이 이미 컨텍스트 창을 차지하고 있고,
설명이 비슷한 두 스킬은 트리거 순간에 서로 경쟁합니다.

`skillweight`는 폴더를 훑어 모든 `SKILL.md`를 찾고, 프런트매터를
[Agent Skills 규격](https://agentskills.io)에 맞는지 검사하고, 단계별 컨텍스트 비용을 추정하며,
겹치는 설명을 표시합니다. 의존성 없는 Python 파일 하나입니다.

## 빠른 시작

```sh
pipx install git+https://github.com/lsszz2100/skillweight
skillweight ~/.claude/skills
```

설치 없이 번들 예제로 바로 실행:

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

CI용 기계 판독 결과:

```sh
skillweight skills --json > skillweight.json
skillweight skills --strict        # 경고도 실패로 처리
skillweight skills --budget 2000   # 시작 메타데이터 예산 직접 지정
skillweight skills --save-baseline skillweight-baseline.json   # 현재 상태 기록
skillweight skills --baseline skillweight-baseline.json --max-growth 50   # 50토큰 넘게 늘면 실패
skillweight skills --sarif skillweight.sarif   # GitHub 코드 스캐닝용 SARIF 2.1.0
```

## CI에서 컨텍스트 증가 추적하기

스킬 설명은 새 스킬이 하나 늘 때마다 매 세션 비용으로 붙습니다. 지금 상태를 스냅샷으로 저장해 두고
CI에서 매 변경을 그 스냅샷과 비교하세요.

```sh
skillweight ~/.claude/skills --save-baseline skillweight-baseline.json   # 현재 상태 기록
skillweight ~/.claude/skills --baseline skillweight-baseline.json --max-growth 25
```

비교 결과는 텍스트 보고서 끝에 `Baseline` 블록으로, `--json`에는 `baseline` 객체로 붙습니다.
시작 메타데이터·본문 토큰·스킬 수·오류·경고의 전후 값, 추가·삭제된 스킬, 스킬별 무게 변화,
새로 생기거나 해소된 발견 사항을 보여 줍니다. `--max-growth N`은 증가를 게이트로 바꿉니다.
시작 메타데이터가 N토큰 넘게 늘면 종료 코드 1이고(`0`이면 조금이라도 늘면 실패), `--max-growth`가
없으면 증가는 보고만 하고 실패로 처리하지 않습니다.

`--baseline`과 `--save-baseline`에 같은 파일을 줘도 됩니다. 먼저 예전 스냅샷과 비교한 뒤 새
스냅샷으로 덮어쓰는, 흔히 쓰는 "새 기준선 받아들이기" 방식입니다.

기준선 파일은 `"tool": "skillweight"`, `"baseline_format": 1`이 든 평범한 JSON입니다. 파일이 없거나
읽을 수 없거나 skillweight 기준선이 아니면 부분 비교 없이 종료 코드 `2`로 끝납니다.

## GitHub 코드 스캐닝 (SARIF)

`--sarif FILE`은 [SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) 로그를 씁니다. 발견 사항 하나가 결과 하나이고, GitHub 코드 스캐닝이 읽는 형식입니다. 각 결과에는 발견 사항의 `ruleId`(`E010`, `W052` …), 등급(`error`·`warning`), 메시지, 해당 `SKILL.md` 경로가 들어갑니다. 규칙 목록에는 이번 스캔에서 나온 코드만 짧은 설명과 위 검사 항목 표로 가는 링크와 함께 실립니다.

```yaml
- run: python skillweight.py skills --sarif skillweight.sarif
  continue-on-error: true
- uses: github/codeql-action/upload-sarif@v3
  with:
    sarif_file: skillweight.sarif
```

스캔한 파일이 작업 디렉터리 아래 있으면 그 기준 상대 경로로 적으므로 CI의 저장소 루트와 맞습니다. `--sarif -`은 텍스트 보고서 대신 로그를 표준 출력으로 냅니다(`--json`과 함께 쓸 수 없음). `--json`과 `--sarif FILE`은 함께 쓸 수 있습니다. 파일 하나로 묶이지 않는 스캔 전체 발견 사항(`W060` 예산 경고)은 위치 없이 보고합니다. 종료 코드는 바뀌지 않습니다 — SARIF는 출력 형식이므로, 단계 자체를 실패시키려면 `--strict`나 `--max-growth`를 함께 쓰세요.

## 검사 항목

### 규격 준수 (오류, 종료 코드 1)

| 코드 | 규칙 |
| --- | --- |
| `E001` / `E002` | `SKILL.md`는 `---` 프런트매터로 시작해 `---`로 닫아야 함 |
| `E003` | 프런트매터 문법 오류 (`key: value`가 아닌 줄, 들여쓰기 오류) |
| `E010` | `name` 필수 |
| `E011` | `name` 최대 64자 |
| `E012` | `name`은 소문자·숫자·하이픈만 사용 |
| `E013` / `E014` | `name`은 `-`로 시작·끝나지 않고 `--`를 포함하지 않음 |
| `E015` | `name`이 디렉터리 이름과 일치 |
| `E020` / `E021` | `description` 필수, 최대 1024자 |
| `E022` | `compatibility` 최대 500자 |
| `E023` | `metadata`는 문자열 키→문자열 값 맵 |
| `E024` | `allowed-tools`는 공백으로 구분한 문자열 |
| `E025` | `name`·`description`은 문자열 |

### 무게와 품질 (경고)

| 코드 | 규칙 |
| --- | --- |
| `W030` | 설명이 40자 미만 — 트리거되기에 너무 모호함 |
| `W031` | 설명에 사용 시점 단서("Use when the user …")가 없음 |
| `W040` | 본문이 500줄 초과 — 세부 내용은 `references/`로 옮기기 |
| `W041` | 본문이 약 5,000토큰 초과 — 세부 내용은 `references/`로 옮기기 |
| `W042` | 본문이 비어 있음 |
| `W050` | `scripts/`·`references/`·`assets/` 아래 경로가 존재하지 않음 |
| `W051` | 참조가 한 단계보다 깊음 (예: `references/sub/file.md`) |
| `W052` | 두 스킬의 설명이 `--overlap`(기본 0.45, 단어 집합 Jaccard) 이상 겹침 |
| `W053` | 서로 다른 폴더에 같은 스킬 이름 |
| `W054` | 알 수 없는 프런트매터 필드 |
| `W055` | 두 스킬의 본문이 단어 집합의 60% 이상 겹침 (본문마다 서로 다른 단어 25개 이상일 때) — 중복 지침이므로 공통 참조 파일로 나누기 |
| `W056` | `scripts/`·`references/`·`assets/` 아래 있지만 본문에서 한 번도 언급하지 않는 파일 (`scripts/*.py` 같은 와일드카드나 `scripts/` 폴더 언급은 참조로 인정) |
| `W060` | 시작 메타데이터 합계가 `--budget` 초과 |

설명 겹침이 중요한 이유는 모델이 설명만 보고 스킬을 고르기 때문입니다. 단어를 대부분 공유하는
두 설명은 같은 요청에서 서로 경쟁합니다. 각자의 "사용 시점" 문장을 날카롭게 하거나 하나로
합치면 됩니다. 이 검사는 단어 집합(영문 단어, 공백으로 나뉜 CJK 덩어리)을 비교하는 참고 지표이지
판정은 아닙니다.

`Refs` 열은 스킬이 참조해 필요할 때 읽는 파일(3단계)의 추정 토큰입니다. `scripts/`·`references/`·`assets/` 아래 참조된 텍스트 파일의 합이며 바이너리 파일은 건너뜁니다. 같은 값이 `--json`에 스킬별 `reference_tokens`와 `summary.reference_tokens`로 들어갑니다.

`W055`는 설명과 같은 단어 집합 점수로 `SKILL.md` 본문을 비교하며, 어느 한쪽이라도 서로 다른 단어가 25개 미만이면 건너뜁니다. `W056`은 `scripts/`·`references/`·`assets/` 아래 있지만 본문에서 언급하지 않는 파일을 알려 줍니다. `scripts/*.py` 같은 와일드카드나 `scripts/` 폴더 언급은 참조로 봅니다.

## 옵션

| 플래그 | 기본값 | 의미 |
| --- | --- | --- |
| `PATH ...` | `.` | 훑을 디렉터리 또는 `SKILL.md` 파일 (`node_modules`, `.venv`, `.git`, `dist`, `build` 제외) |
| `--budget N` | `4000` | 시작 메타데이터 토큰 예산, `0`이면 끔 |
| `--context-window N` | `200000` | 비율 표시에 쓸 컨텍스트 창 크기, `0`이면 숨김 |
| `--overlap FLOAT` | `0.45` | 유사도 임계값 0–1, `0`이면 겹침 검사 끔 |
| `--strict` | 끔 | 경고도 종료 코드 1로 처리 |
| `--json` | 끔 | 표 대신 JSON 보고서 출력 |
| `--sarif FILE` | 끔 | GitHub 코드 스캐닝용 SARIF 2.1.0 로그 쓰기, `-`이면 보고서 대신 표준 출력 |
| `--ignore GLOB` | 끔 | 디렉터리 이름·경로가 GLOB와 맞는 스킬 건너뛰기, 여러 번 지정 가능 |
| `--baseline FILE` | 끔 | 저장한 스냅샷과 비교하고 `Baseline` 블록을 추가 |
| `--save-baseline FILE` | 끔 | 이 스캔의 스냅샷 저장 (`--baseline`과 함께 쓰면 비교 뒤 덮어씀) |
| `--max-growth N` | 끔 | `--baseline`과 함께: 시작 메타데이터가 N토큰 넘게 늘면 종료 코드 1 (`0`이면 조금이라도 늘면 실패) |
| `--color auto\|always\|never` | `auto` | ANSI 색상 (`NO_COLOR` 존중) |
| `--version` | | 버전 출력 |

**종료 코드:** `0` 오류 없음(`--strict`가 아니면 경고 허용), `1` 오류가 하나 이상이거나 `SKILL.md`를
찾지 못했거나 `--max-growth` 회귀가 있는 경우, `2` 경로·옵션·보고서·기준선 파일을 사용할 수 없음.

## 수치 추정 방식

- **시작 메타데이터** = 찾은 모든 스킬의 `estimate_tokens(name + description)` 합. 규격은 스킬당 약
  100토큰을 언급하지만, 이 도구는 가정 대신 실제 설명을 측정합니다.
- **본문** = 프런트매터 뒤의 마크다운, 비어 있지 않은 줄 수로 셈.
- **참조 파일** = 존재하는 참조 텍스트 파일의 `estimate_tokens` 합. NUL 바이트가 있는 바이너리 파일은 건너뜁니다.
- **토큰 추정**: 라틴 문자 4자 ≈ 1토큰, CJK 1자 ≈ 1토큰, 기타 비ASCII ≈ 0.5. 파일을 비교하고
  이상치를 잡기 위한 휴리스틱이며, 실제 모델 토크나이저와는 ±20% 정도 차이가 날 수 있습니다.

YAML 프런트매터 파서는 SKILL.md가 쓰는 부분 집합만 처리합니다. 최상위 `key: value`, 따옴표 문자열,
주석, `|`·`>` 블록 스칼라, `metadata` 맵, 단순 목록입니다. 아무것도 실행하지 않고 YAML 라이브러리도
불러오지 않습니다.

## 이 도구가 아닌 것

- **토크나이저가 아닙니다.** 모델을 호출하지 않으며 어떤 데이터도 밖으로 나가지 않습니다.
- **보안 스캐너가 아닙니다.** 스킬 설치의 안전성을 판단하지 않고, 형식과 예산만 봅니다.
- **겹침은 참고 지표입니다.** 다른 단어로 바꿔 쓴 설명도 경쟁할 수 있고, 문맥이 다른 같은 표현은
  해가 없을 수 있습니다. 쌍 목록을 직접 읽어 보세요.
- **참조 검사는 보수적입니다.** `scripts/`·`references/`·`assets/` 아래 경로만 누락을 표시하고,
  파일 이름만 있는 경로는 입력·출력물로 가정합니다.

## 저장소 구조

```text
skillweight.py                     도구 본체, 표준 라이브러리만 사용
examples/skills/
  changelog-writer/SKILL.md        유효한 스킬 + scripts/collect_commits.py
  release-notes/SKILL.md           일부러 changelog-writer와 겹치는 스킬 + references/style-guide.md
  weekly-report/SKILL.md           유효한 스킬 + scripts/summarize.py + references/metrics.md
tests/test_skillweight.py          단위·종단 테스트 117개
docs/                              한국어 / 일본어 / 중국어 README
```

## 개발

```sh
python3 -m unittest discover -s tests -v
python3 skillweight.py examples/skills
python3 skillweight.py examples/skills --strict; echo "exit=$?"   # 1: 예제의 겹침 경고 때문
```

런타임 의존성이 없어 Python이 설치된 곳이면 어디든 동작합니다.

⭐ skillweight가 스킬 컨텍스트를 줄이는 데 도움이 되었다면 저장소에 [Star](https://github.com/lsszz2100/skillweight/stargazers)를 눌러 주세요. 이슈와 아이디어는 언제나 환영합니다.

[라이선스](LICENSE) · [변경 이력](CHANGELOG.md) · [보안](SECURITY.md)
