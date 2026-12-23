# AI 추천 1위가 밀리는 가격표 — 장바구니 가격 역전 계산기

> **AI가 1위로 미는 그거, 내 장바구니 가격으로 사면 2~5위가 이깁니다.**
> GenRank.com의 AI 추천 순위 1~5위 점수에 **내가 본 가격**을 붙여, 1위가 2~5위에게 역전되는 가격을 30초 만에 계산하는 정적 웹 서비스입니다.
>
> **라이브 배포:** https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/
> **저장소:** https://github.com/4673fjffkfhg68-cpu/ai-bubble-checker

GenRank 개발·영상 공모전 2027 · **개발 트랙** 출품작 (참가 번호 `0506`, 구 제목 「장바구니 AI 거품 판독기」를 「가격 역전 계산기」로 재포지셔닝)
측정 주 **2026-52 주** (`week_start 2026-12-20`) · 방법론 v7.2 · AI 6곳 답변 · **출처: GenRank.com**

![데스크톱 홈 — 30초 가격 역전 계산기](docs/screenshots/desktop-1280-home-calculator.png)

![모바일 390×844 — 가성비 역전 결과](docs/screenshots/mobile-390-reversal.png)

| 이번 주 발견 (스냅샷 자동 계산) | 카테고리별 1위가 밀리는 가격표 |
|---|---|
| ![이번 주 발견](docs/screenshots/desktop-1280-home-findings.png) | ![1위가 밀리는 가격표](docs/screenshots/desktop-1280-home-inversion-table.png) |
| **모바일 390×844 홈** | **내 판독 기록 · 다음 측정 주** |
| ![모바일 홈](docs/screenshots/mobile-390-home.png) | ![내 판독 기록](docs/screenshots/mobile-390-records.png) |

> 스크린샷 13장은 모두 `docs/screenshots/`에 실제 빌드(`dist/`)를 Playwright Chromium으로 조작해 찍은 것입니다. 폭 6종(320·360·390·430·768·1280px) 실측 기록은 [`docs/phone-check.md`](docs/phone-check.md), 배치 설계는 [`docs/phone-layout.md`](docs/phone-layout.md)에 있습니다.

---

## 1. 무엇을 하는 서비스인가

GenRank.com은 ChatGPT 계열 · 네이버 AI · Claude · Gemini · 구글 AI 개요 등 **AI 서비스 6곳에 매주 같은 질문을 하고, 답변에 나온 브랜드를 세어 순위를 만듭니다.**

가격 역전 계산기는 그 순위를 다시 그리는 대시보드가 아니라, **결제하기 전날 밤 장바구니에 담긴 두 가격을 붙여 보는 계산기**입니다.

> “AI 1위를 59,000원에 담았는데, 3위가 29,000원이면 어느 쪽이 점수당 더 싸지?”

**30초 가격 역전 계산기** (첫 화면, 카테고리 목록보다 위):

1. 카테고리 12개 중 하나를 고릅니다 (예: `01 장난감 — 1위 레고`).
2. 1위와 후보(2~5위)의 장바구니 가격을 넣습니다. 1위 가격만 넣어도 2~5위의 **손익분기 가격**(= 1위 가격 × 후보 점수 ÷ 1위 점수)이 바로 계산됩니다.
3. 후보 가격까지 넣으면 **점수 1점당 가격**(= 가격 ÷ GenRank.com 점수)으로 가성비 순위를 다시 매겨 **가성비 역전 / 1위 유지**를 판정합니다.
4. 판정 뒤 바로 이어서 할 일 3버튼 — ① **다른 후보 가격 비교**(포커스 이동) ② **내 판독 기록에 저장** ③ **판정 요약 복사**.

예시 그대로: `예시로 채우기` → 레고 59,000원 vs 피셔프라이스 29,000원 → **가성비 역전 — 피셔프라이스 쪽이 더 쌉니다 · 점수 1점당 330원 vs 491원 · 3위 손익분기 43,161원 이하**.

### 다시 찾아올 이유 (모두 브라우저 `localStorage`에만 저장)

- **내 판독 기록** — 저장한 판독 조합(카테고리·가격·판정)을 목록에서 **불러오기 / 삭제**.
- **찜한 카테고리** — 12개 카테고리를 찜해 두면 홈에 바로가기 칩이 남습니다 (카테고리 페이지의 `☆ 이 카테고리 찜하기` 버튼도 같은 목록).
- **다음 측정 주 변동 확인** — 다음 측정 주는 **2026-53 주 (2026-12-27 시작)**. `다음 측정 주에 다시 볼게요` 체크(켜 두면 그날 열었을 때 리마인더 안내) 또는 **캘린더에 추가 (.ics)** 버튼(브라우저에서 파일 생성, 종일 일정 + 알람 포함).

---

## 2. 이번 주 발견 — 스냅샷에서 자동 계산 (이 서비스가 아니면 알기 어려운 사실)

홈 최상단과 **카테고리 페이지 상단**에 카드로 렌더합니다. 모든 카드는 `scripts/build.py`가 `data/genrank_snapshot.json`에서 빌드할 때마다 자동 계산하며, 카드마다 **계산식 · 측정 주(2026-52 주) · GenRank.com 원본 링크(`/c/…`, `/e/…`, `/q/…`)**를 붙였습니다. 코드에 적어 둔 숫자는 없습니다.

| # | 발견 (2026-52 주 스냅샷 자동 계산) | 계산식 |
|---|---|---|
| 01 | **지난주 2위 → 이번 주 1위로 올라온 카테고리 3곳** — 장난감(레고, 2위와 3.6% 차) · 보드게임 및 퍼즐(할리갈리, 2.2%) · 교육용 및 STEM 완구(마그네타일, 1.9%). 최근 4주(3번의 주 전환) 동안 12개 카테고리에서 1위는 총 **10번** 바뀌었고, 4주 내내 1위가 안 바뀐 곳은 5곳 | 1위 변동 = `previous_rank ≠ 1` · 격차 = (1위 점수 − 2위 점수) ÷ 1위 점수 × 100 |
| 02 | **1위와 2위가 같은 브랜드인 카테고리 2곳** — 커피머신 Breville Barista Express vs Breville Bambino Plus (**0.9% 차**), 신용카드 신한카드 Mr.Life vs 신한카드 Deep Oil(12.9% 차) | 같은 브랜드 = 1·2위 이름의 첫 단어 일치 |
| 03 | **2위보다 99.6% 앞선 압도적 1위는 딱 1곳** — 스터디카페 및 독서실 Jaksim Study Cafe(254.89점 vs 르하임스터디카페 127.68점, 4주 중 4주 1위). 나머지 11곳에서 가장 큰 2위 격차는 페이히어(POS)의 +46.9% | 압도 격차 = (1위 − 2위) ÷ 2위 × 100 |
| 04 | **‘가성비’ 질문에서 1위가 후보에게 평균 순위로 밀린 카테고리 3곳** (기록 있는 8곳 중) — 장난감: 레고 42.3%·평균 7.64위 vs 3위 피셔프라이스 30.8%·평균 3.50위 / 인형 및 피규어: Sanrio characters 23.1%·8.17위 vs 팝마트 15.4%·5.75위 / 보드게임 및 퍼즐: 할리갈리 23.1%·3.33위 vs 다빈치 코드 42.3%·2.82위. 또 커피머신·청소기 및 로봇청소기·교육용 및 STEM 완구 3곳은 **1위 브랜드가 그 질문의 4주 상위 10개 기록에 아예 없습니다** | 포함률 = 4주 답변 중 브랜드 언급 비율 · 평균 순위 = 언급된 답변에서의 평균 위치(낮을수록 앞) · 밀림 = 후보 평균 순위가 1위보다 0.5위 이상 낮음 |

### 카테고리별 1위가 밀리는 가격표

홈의 `#inversion` 섹션에 12개 카테고리 카드를 렌더합니다. 카드마다 **AI 1위 · 2~5위의 손익분기 배수**(예: 3위 피셔프라이스는 1위 가격의 73% 이하) · ‘가성비’ 질문 성적 · 카테고리 계산기 바로가기 · GenRank 원본 링크가 있습니다.

---

## 3. 오류 · 지연 · 빈 결과를 화면에서 알려 줍니다 (0/3 → 3/3)

- 모든 페이지가 `data/genrank_snapshot.json`을 **3초 timeout**(AbortController)으로 한 번 확인합니다. 이 사이트는 정적 HTML이라 방문자 브라우저는 GenRank.com API를 직접 호출하지 않습니다.
- 화면 상단 배너로 ① 확인 중 ② **응답 늦음**(3초 초과) ③ **요청 실패**(네트워크 오류·HTTP 오류) ④ **빈 결과**(카테고리 0개)를 문구와 함께 안내하고 **`다시 시도` 버튼**을 제공합니다. 상태 줄에도 `스냅샷 연결됨 · 2026-52 주 · 12개 카테고리` / `스냅샷 확인 실패`가 표시됩니다.
- 가격을 넣지 않았을 때(빈 결과 문구) · 카테고리에 순위가 없을 때 · 복사가 막혔을 때도 화면 안내 문구가 나옵니다.
- **모든 페이지 상단·하단 상태 줄**: `마지막 수집: 2026-12-23 · 측정 주: 2026-52 주 · 방법론 v7.2`.
- 실제 화면: [`docs/screenshots/mobile-390-error-banner.png`](docs/screenshots/mobile-390-error-banner.png)

---

## 4. 모든 데이터 행에 GenRank.com 원본 링크

| 화면 | 원본 링크 |
|---|---|
| 순위표 브랜드 행 (5개) | 브랜드 이름 · `GenRank.com ↗` → `/e/{slug}` |
| 순위표 ‘가성비’ 질문 통계 셀 (행마다) | `질문 ↗` → `/q/{slug}` (표 머리에도 `원본 ↗`) |
| 3가지 체크 각 항목 | `근거 원본: 브랜드 개요 ↗ · 질문 원본 ↗ · 카테고리(4주 흐름) ↗` |
| 3~5위 대안 카드 | `GenRank.com 개요 ↗` → `/e/{slug}` |
| 가격 입력 행마다 | `원본 ↗` → `/e/{slug}` |
| 질문 페이지 표 (행마다) | 브랜드 `/e/` + `질문 원본 ↗` → `/q/{slug}` |
| 브랜드 페이지 질문 표 (행마다) | `GenRank ↗` → `/q/{slug}` |
| 이번 주 발견 카드 | `/e/…`, `/c/…`, `/q/…` 직접 연결 |
| 카테고리별 1위가 밀리는 가격표 카드 | `/c/…` + GenRank 원본 |

---

## 5. 자동 갱신 — GitHub Actions

워크플로 정의: **`docs/refresh-genrank.workflow.yml`** — 같은 내용을 저장소의 **`.github/workflows/refresh-genrank.yml`**로 복사해 커밋하면 **매주 자동**으로 새 측정 주를 읽어 다시 배포합니다.

- `schedule: cron: '0 15 * * 0'` — UTC 일요일 15:00 = **한국 시간 월요일 00:00**(측정 주는 일요일 00:00 KST에 시작하므로 새 주 데이터를 읽기에 충분한 시각) + `workflow_dispatch` 수동 실행 버튼.
- 단계: `pip install -r requirements.txt` → `python3 scripts/fetch_genrank.py --refresh` → `python3 scripts/build.py` → API 키 값 노출 검사 → `main` 커밋·푸시 → `peaceiris/actions-gh-pages@v4`로 `dist/`를 `gh-pages` 브랜치(GitHub Pages 배포 원본)에 배포.
- **필요한 설정**: 저장소 `Settings → Secrets and variables → Actions → New repository secret` 이름 `GENRANK_API_KEY`. 키는 워크플로의 `env:`로만 들어가며 **저장소 어디에도 파일로 저장하지 않습니다. 실제 API 키 값은 이 저장소에 커밋되지 않았습니다.**
- 수동으로 지금 갱신할 때: 같은 워크플로를 `workflow_dispatch`로 실행하거나, 로컬에서 `GENRANK_API_KEY=… python3 scripts/fetch_genrank.py --refresh && python3 scripts/build.py`.

---

## 6. 폴더 구조

```
projects/ai-bubble-checker/
├─ README.md
├─ requirements.txt
├─ .gitignore
├─ docs/refresh-genrank.workflow.yml       # 자동 갱신 워크플로 정의 (.github/workflows/refresh-genrank.yml 로 복사해 활성화)
├─ scripts/
│  ├─ fetch_genrank.py      # GenRank.com API v2 수집 → data/genrank_snapshot.json
│  ├─ build.py              # 정적 사이트(SSG) + 이번 주 발견 자동 계산 + OG + sitemap
│  ├─ layout_check.py       # 폭 6종 × 7페이지 + 상태별 실측 → docs/phone-check.md
│  ├─ make_shots.py         # docs/screenshots/*.png 증빙 스크린샷
│  └─ screenshot.py         # (선택) 로컬 Playwright 검증 스크린샷
├─ static/                  # styles.css · app.js (빌드 시 dist/assets/ 로 복사)
├─ assets/                  # 폰트(Pretendard) · favicon.svg · og-image.png · og/{c,e,q}/*.png
├─ data/genrank_snapshot.json   # 화면에 쓰는 API 실측 스냅샷 (789 KB)
├─ raw_api/                 # API 원문 응답 캐시 (재빌드·검증용)
├─ docs/
│  ├─ refresh-genrank.workflow.yml   # 매주 자동 갱신 워크플로 정의
│  ├─ phone-check.md        # 폭 6종 실측 결과 (42칸 + 상태별 8칸, 전부 0px)
│  ├─ phone-layout.md       # 배치·브레이크포인트·접근성 설계 기록
│  └─ screenshots/          # README에 삽입한 공개 스크린샷 13장
└─ dist/                    # 빌드 결과 (gh-pages 브랜치로 배포)
   ├─ index.html · c/{key}/ × 12 · e/{slug}/ × 58 · q/{slug}/ × 86 · about/ · 404.html
   ├─ sitemap.xml · robots.txt · data/genrank_snapshot.json
   └─ assets/ (styles.css · app.js · fonts · og 이미지)
```

---

## 7. 로컬 실행 · 빌드

요구 사항: Python 3.10+ (3.12에서 테스트). `requests`와 (OG 이미지 재생성 시) `Pillow`만 있으면 됩니다.

```bash
cd projects/ai-bubble-checker
pip install -r requirements.txt

# 1) 이미 빌드된 정적 사이트를 바로 열기
python3 -m http.server 8000 --directory dist
# → http://localhost:8000

# 2) 소스에서 다시 빌드 (스냅샷만 있으면 API 호출 없이 동작)
python3 scripts/build.py

# 배포 주소를 지정해 빌드 (canonical · og:image · sitemap 절대 URL)
SITE_URL=https://your-domain.example python3 scripts/build.py
```

### 새 측정 주가 나왔을 때 데이터 갱신

```bash
export GENRANK_API_KEY=...              # 셸 환경변수로만. 파일·저장소에 저장 금지
python3 scripts/fetch_genrank.py --refresh   # API에서 다시 읽어 raw_api/ 캐시 + 스냅샷 갱신
python3 scripts/build.py                     # 정적 HTML · 이번 주 발견 · OG · sitemap 다시 생성
```

`fetch_genrank.py`는 분당 27건 이하로 호출하고 429/5xx는 `Retry-After`만큼 기다려 재시도합니다. `--refresh` 없이 실행하면 캐시(`raw_api/`)를 그대로 읽어 스냅샷만 다시 만듭니다. 한국어 지수는 매주 일요일 00:00(KST)에 시작하는 측정 주 단위로 갱신되며, `/runs?language=ko`에서 최신 `completed` 측정 주를 확인합니다. 평소에는 `docs/refresh-genrank.workflow.yml`을 `.github/workflows/refresh-genrank.yml`로 복사해 둔 워크플로가 일요일 밤(UTC)에 이 과정을 대신합니다.

### 폭 6종 실측 · 증빙 스크린샷 재현

```bash
pip install playwright && python3 -m playwright install chromium
# 이 작업 환경의 Chromium은 시스템 라이브러리가 없어 아래 LD_LIBRARY_PATH가 필요했습니다
export LD_LIBRARY_PATH=/workspace/scratch/pw_libs/usr/lib/x86_64-linux-gnu:/workspace/scratch/pw_libs/lib/x86_64-linux-gnu:/workspace/scratch/pw_libs/lib
python3 scripts/layout_check.py   # 320·360·390·430·768·1280px × 7페이지 + 상태별 → docs/phone-check.md
python3 scripts/make_shots.py     # docs/screenshots/*.png 13장
```

---

## 8. 사용한 GenRank.com API v2 경로

모든 요청은 `Authorization: Bearer $GENRANK_API_KEY` + `language=ko`이며, **빌드 전 서버 쪽에서 `scripts/fetch_genrank.py`가 한 번만** 호출합니다. (개발 트랙 한도: 분당 30 · 하루 1,000 · 월 10,000건 → 이번 수집은 총 95회)

| 경로 | 쓰임 |
|---|---|
| `GET /api/v2/categories?language=ko` | 전체 622개 카테고리 목록에서 12개 선택 |
| `GET /api/v2/runs?language=ko&weeks=4` | 최신 완료 측정 주 확인 (`2026-12-20`, 방법론 v7.2) |
| `GET /api/v2/models?language=ko` | AI 답변 패널 6곳과 가중치 |
| `GET /api/v2/categories/{key}/rankings?language=ko&limit=10` | 카테고리 순위 · 점수 · 전주 순위 |
| `GET /api/v2/categories/{key}/history?language=ko&weeks=4&top=10` | 최근 4주 순위 흐름 (이번 주 발견 01·03·‘1위 변동 횟수’) |
| `GET /api/v2/categories/{key}/questions?language=ko&limit=50` | 카테고리 활성 질문 목록 |
| `GET /api/v2/entities/{id}/overview?language=ko` | 상위 5개 브랜드의 질문별 포함률 · 평균 순위 · 함께 언급 · 인용 출처 · 4주 추세 (이번 주 발견 04) |

참고한 GenRank.com 원본 페이지 형태:

- 카테고리: `https://www.genrank.com/ko-kr/c/{key}`
- 브랜드: `https://www.genrank.com/ko-kr/e/{slug}`
- 질문: `https://www.genrank.com/ko-kr/q/{slug}`

---

## 9. API 키 비노출 구조

1. **키는 셸 환경변수 `GENRANK_API_KEY`로만 읽습니다.** `fetch_genrank.py`는 `os.environ`에서만 읽고, 어떤 파일에도 쓰지 않습니다. 오류 메시지에는 키를 넣지 않으며 응답 본문을 출력하지 않습니다.
2. **사이트는 정적 HTML입니다.** 방문자 브라우저는 GenRank.com API를 호출하지 않고, 키가 들어갈 자리도 없습니다. `dist/`·`data/`·`raw_api/`·HTML·JS·JSON·README·워크플로 어디에도 API 키 값이 없습니다.
3. **`.gitignore`** 가 `.env`, `.env.*`, `*.key`, `secrets*`, `*.pem` 을 막습니다.
4. **자동 갱신 워크플로**도 키를 GitHub 시크릿(`secrets.GENRANK_API_KEY`)에서 `env:`로만 넘기고, 빌드 뒤 `grep -rIlF "$GENRANK_API_KEY"`로 **키 값이 파일에 남았는지 검사해 있으면 커밋을 중단**합니다.
5. **빌드 후 검증**: 저장소 전체에서 API 키 패턴 0건을 확인했습니다(아래 11절).

---

## 10. 판정 기준 (숫자는 모두 화면에 그대로 드러납니다)

| 체크 | 통과 조건 | 근거 데이터 |
|---|---|---|
| 01 점수 근거의 넓이 | 2위와의 점수 차 **≥ 15%** 이고, 1위가 카테고리 활성 질문의 **절반 이상**에서 점수를 받음 | `rankings.score`, `entity.overview.categories[].questions` |
| 02 ‘가성비’ 질문 성적 | ‘가성비·저렴·싸·이하·예산·비용·무료·합리’ 질문에서 1위의 4주 포함률 **≥ 50%**, 평균 순위 **≤ 2.5위**, 3~5위 후보가 더 앞서지 않음. 해당 질문이 없는 카테고리는 가장 약한 카테고리 질문으로 대체 | `entity.overview.questions[].inclusion_rate_4w / mean_rank` |
| 03 1위 자리 변동 | 지난주에도 1위이고 최근 4주 중 3주 이상 1위 | `rankings.previous_rank`, `categories/{key}/history` |

- 3개 모두 통과 → **근거 있음** / 1개 걸림 → **한 가지 확인** / 2개 이상 걸림 → **거품 주의**
- 가격 대조: **점수 1점당 가격 = 가격 ÷ 점수**, **손익분기 가격 = 1위 가격 × (후보 점수 ÷ 1위 점수)** (원 미만 버림). 입력 가격은 브라우저 `localStorage`와 주소창 쿼리(`?p1=…`)에만 남습니다.
- 이 판정은 **제품 품질을 평가한 것이 아니라** AI 답변 순위의 근거 빈틈을 표시한 것입니다. 그 점을 화면과 `/about/` 페이지에 명시했습니다.

---

## 11. 검증 결과 (2026-12-23 빌드)

| 항목 | 결과 | 근거 |
|---|---|---|
| 정적 생성 | **158페이지** (홈 1 · 카테고리 12 · 브랜드 58 · 질문 86 · 소개 1) · sitemap 158 URL · OG 이미지 158장 | `scripts/build.py` 출력 |
| 가로 넘침 | **폭 6종(320·360·390·430·768·1280px) × 7페이지 = 42칸 모두 0px** · 상태별(예시 입력·저장·찜·리마인더·역전 결과) 8칸도 0px | `docs/phone-check.md` |
| 콘솔 오류 · 실패 요청 | 0건 | `docs/phone-check.md` |
| 오류·지연·빈 결과 UI | 요청 실패 / 3초 초과 / 빈 결과 배너 + `다시 시도` 동작 확인 | `docs/screenshots/mobile-390-error-banner.png` |
| 가성비 역전 계산 | 레고 59,000원 vs 피셔프라이스 29,000원 → 3위 손익분기 43,161원 이하, 점수당 330원 vs 491원, `가성비 역전` | `docs/screenshots/mobile-390-reversal.png` |
| 내 판독 기록 · 찜 · 리마인더 · .ics | 저장/불러오기/삭제, 찜 칩, `2026-53 주 (2026-12-27)` 체크, .ics 다운로드 동작 확인 | `docs/screenshots/desktop-1280-home-records.png` |
| API 키 노출 | 저장소 전체 키 패턴 0건 | 아래 명령 |
| 검색 노출(SSG) | 첫 HTML에 본문·제목·`meta description`·Open Graph(`og:image` 1200×630)·`canonical`·JSON-LD 포함, `noindex` 없음 | `dist/**/index.html` |

```bash
# API 키 패턴 검사 (0건이어야 함)
grep -rInE 'grk_[A-Za-z0-9]{10,}' --exclude-dir=.git --exclude-dir=demo . || echo "0건"
```

---

## 12. AI 도구 사용 범위 (공모전 제출용 명시)

- **기획 · 아이디어 · 요구사항 · 검수**: 참가자 서주환
- **GenRank.com API v2 데이터 수집 스크립트, 정적 사이트 빌드 코드, 화면 문구와 디자인 구현**: AI 코딩 도구(Claude)의 도움을 받아 작성
- **데이터**: 순위·점수·전주 순위·질문 통계는 모두 GenRank.com API v2 응답 그대로. 가격 데이터는 방문자가 직접 입력하며 GenRank.com 데이터가 아닙니다. ‘이번 주 발견’의 숫자도 같은 스냅샷에서 빌드 때마다 계산합니다.
- 외부 오픈마켓 가격을 긁어오거나 임의의 가격을 지어내지 않았습니다.

---

## 13. 제한 사항 · 데이터 이용

- AI 순위는 AI 6곳이 **같은 질문에 답한 결과의 반복·가중치**에서 나온 지표이며, 제품의 품질·안전성·가성비를 직접 평가한 값이 아닙니다.
- ‘가성비’ 질문은 카테고리 질문 텍스트에서 ‘가성비·저렴·싸·이하·예산·비용·무료·합리’를 찾아 자동 선택합니다. 질문이 없는 카테고리는 가장 약한 질문으로 대체하며, 화면에 그 사실을 적습니다.
- 브랜드 개요의 ‘질문별 포함률·평균 순위’는 4주 포함률 상위 10개 질문까지만 제공되므로, 목록에 없는 질문은 “기록 없음(상위 10개 질문 밖)”으로 표시합니다(0%로 단정하지 않음).
- 가격은 방문자 입력값이며 실제 판매가·배송비·옵션은 구매처에서 확인해야 합니다.
- 내 판독 기록 · 찜한 카테고리 · 리마인더 체크는 브라우저 `localStorage`에만 저장되며 서버로 전송되지 않습니다.
- GenRank.com 상호 및 데이터의 권리는 GenRank.com 운영사에 있습니다. 이 서비스는 출처를 표시해 인용하며 GenRank.com의 보증을 받지 않습니다.

---

## 14. 배포 메모

- 기본 `SITE_URL`은 GitHub Pages 배포 주소 `https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker` 입니다. 다른 주소로 옮기면 `SITE_URL=... python3 scripts/build.py`로 다시 빌드해 canonical · og:image · sitemap URL을 맞춰 주세요.
- GitHub Pages는 **`gh-pages` 브랜치 루트**를 서빙합니다. `main`의 `dist/`를 빌드한 뒤 `gh-pages`에도 같은 내용을 올려야 배포에 반영됩니다. (자동 갱신 워크플로를 활성화하면 이 배포를 대신합니다.)
- `dist/`에는 `noindex`가 없고 모든 링크가 상대 경로여서 하위 경로 배포(GitHub Pages 프로젝트 사이트)에서도 동작합니다.
- GitHub 공개 저장소에는 **API 키가 없는 상태**로 커밋합니다. (`.gitignore` 확인 → API 키 패턴 검색 0건 확인 후)
