# alrimi 알리미

청약 · 채용 · 정부지원사업 공고를 매일 모아서, **내 조건에 맞는 것만** 골라 텔레그램으로 보내주는 개인용 에이전트입니다.
[Claude Agent SDK](https://github.com/anthropics/claude-agent-sdk-python) 기반.

```
수집 (공공 API, 코드) → 중복 제거 (SQLite) → 1차 필터 (rules.yaml, 비용 0)
   → 에이전트 판단 (Claude, profile.yaml + prompts/judge.md) → 알림 (텔레그램)
```

## 빠른 시작

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env                                   # API 키 입력
cp config/profile.example.yaml config/profile.yaml     # 내 조건 입력

python -m alrimi.main --dry-run      # 수집+필터만 (Claude 호출 없음) → 먼저 이걸로 확인
python -m alrimi.main                # 전체 실행
pytest                               # 테스트
```

### 필요한 키
| 키 | 발급처 | 용도 |
|---|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | `claude setup-token` (Pro/Max 구독) | 에이전트 판단, 구독 사용량에서 차감 |
| (대신) `ANTHROPIC_API_KEY` | console.anthropic.com | 종량제로 돌릴 때 |
| `DATA_GO_KR_KEY` | data.go.kr → "청약홈 분양정보 조회 서비스" 활용신청 | 청약 |
| `BIZINFO_KEY` | bizinfo.go.kr 지원사업 API | 지원사업 |
| `WORK24_KEY` | 고용24 OpenAPI | 채용 |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | 텔레그램 @BotFather | 알림 |

### 구독 사용량으로 돌리기
```bash
npm install -g @anthropic-ai/claude-code
claude setup-token        # 브라우저 로그인 → sk-ant-oat01-... 토큰 출력
```
이 토큰을 `.env` 의 `CLAUDE_CODE_OAUTH_TOKEN` (Actions 에서는 같은 이름의 Secret)에 넣으면 됩니다.
`ANTHROPIC_API_KEY` 가 함께 설정돼 있으면 그쪽이 우선되어 종량제로 과금되니 비워 두세요.
구독 사용량은 평소 Claude/Claude Code 사용과 한도를 나눠 쓰므로, `config/agent.yaml` 의 `model: haiku` 로 낮추면 더 아낄 수 있습니다.

## 조건이 바뀌었을 때 — 어디를 고치나

| 바꾸고 싶은 것 | 파일 |
|---|---|
| 내 나이·지역·소득·통장·희망직무 등 | `config/profile.yaml` |
| 지역/키워드/제외어 필터 | `config/rules.yaml` |
| 판단 기준, 점수 매기는 방식 | `prompts/judge.md` |
| 수집 출처 켜기/끄기, 청약 유형 | `config/sources.yaml` |
| 알림 최소 점수, 최대 건수, 채널 | `config/notify.yaml` |
| 모델, 비용 상한, 상세페이지 읽기 | `config/agent.yaml` |

조건을 바꾼 뒤 이미 수집된 공고도 새 기준으로 다시 보고 싶으면:
```bash
python -m alrimi.main --rejudge
```
판단 결과는 프롬프트 버전(해시)과 함께 `judgments` 테이블에 쌓이므로, 프롬프트 수정 전후 비교가 가능합니다.

## 새 출처 추가하기 (예: 장학금, LH 공공임대)

1. `alrimi/sources/새이름.py` 생성
   ```python
   from .base import Source, register
   from ..models import Notice

   @register("scholarship")
   class Scholarship(Source):
       category = "scholarship"
       def fetch(self) -> list[Notice]:
           ...  # API 호출 → Notice 목록 반환
   ```
2. `alrimi/sources/__init__.py` 의 import 에 추가
3. `config/sources.yaml` 에 `scholarship: {enabled: true}`
4. (선택) `rules.yaml` 에 `scholarship:` 규칙, `notify.py` 의 `CATEGORY_LABEL` 에 라벨

필터 · 에이전트 · 알림 코드는 수정할 필요 없습니다.

## 새 알림 채널 추가하기
`alrimi/notify.py` 의 `CHANNELS` 에 `(text, cfg) -> None` 함수를 추가하고 `notify.yaml` 의 `channels` 에 이름을 넣으면 됩니다.

## GitHub Actions 로 매일 자동 실행

`.github/workflows/daily.yml` 이 매일 오전 8시 17분(KST)에 실행됩니다. **비공개(private) 레포**로 올리세요.

Settings → Secrets and variables → Actions 에 등록:
- `.env` 의 각 키
- `ALRIMI_PROFILE` : `config/profile.yaml` 파일 내용 전체를 붙여넣기

이미 본 공고 DB 는 Actions 캐시로 이어집니다 (7일 이상 실행이 없으면 캐시가 사라져 처음부터 다시 수집).
Actions 탭 → daily-alrimi → Run workflow 에서 `--dry-run` 을 넣어 수동 테스트할 수 있습니다.

## 구조

```
alrimi/
  models.py      표준 Notice / Judgment 형식
  sources/       수집기 (출처당 파일 하나, @register 로 자동 등록)
  store.py       SQLite: 공고 원본, 판단 이력, 알림 여부
  prefilter.py   rules.yaml 규칙 필터
  agent.py       Claude Agent SDK 판단 (JSON 스키마 출력, 커스텀 툴 get_notice_raw)
  notify.py      알림 채널
  main.py        실행 진입점
config/          ← 조건은 전부 여기
prompts/         ← 판단 기준 문구
```

## 주의
- 공공 API 응답 필드명은 기관 사정으로 바뀔 수 있습니다. 각 수집기 상단의 `FIELD_MAP`/`TAGS` 만 고치면 됩니다.
  특히 **고용24는 통합 이후 엔드포인트가 바뀌었을 수 있으니** 발급받은 명세를 확인해 `sources.yaml` 에 넣으세요.
- 청약 자격은 세부 요건이 복잡합니다. 이 도구는 "볼 만한 공고"를 알려주는 용도이고, 최종 자격은 청약홈에서 확인하세요.
