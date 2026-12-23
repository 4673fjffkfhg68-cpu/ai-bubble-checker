# AI 추천 1위가 밀리는 가격표 — 장바구니 가격 역전 계산기

> **AI가 1위로 미는 그거, 내 장바구니 가격으로 사면 2~5위가 이깁니다.**
> GenRank.com의 AI 추천 순위 1~5위 점수에 **내가 본 가격**을 붙여, 1위가 2~5위에게 역전되는 가격을 30초 만에 계산하는 정적 웹 서비스입니다.

**라이브** https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/ · **저장소** https://github.com/4673fjffkfhg68-cpu/ai-bubble-checker · **시연 영상** https://youtu.be/M6Uq_PuJXLo

GenRank 개발·영상 공모전 2027 · **개발 트랙** 참가 번호 `0506` (구 제목 「장바구니 AI 거품 판독기」를 「가격 역전 계산기」로 재포지셔닝) · 측정 주 **2026-52 주** (`week_start 2026-12-20`) · 방법론 v7.2 · AI 6곳 답변 · **출처: GenRank.com**

![데스크톱 첫 화면 — h1 바로 아래 1줄 즉시 계산기 + 결과 배너](docs/screenshots/desktop-1280-home-fastcalc.png)

## 한눈에 (심사용 요약)

| 항목 | 이 저장소에서 확인할 것 |
|---|---|
| **첫 화면에서 바로 쓰기** | h1 **바로 아래** `1줄 즉시 계산기`(카테고리 + 1위 가격 + 후보 가격 → 즉시 결과 배너). 긴 설명·측정표·카테고리 목록보다 **먼저** (`#fast-calc` → `#fc-verdict` → `.hero-lead` → `.ticket` 순서 실측) |
| **실제 가격 입력 결과** | 장난감 **레고 59,000원 vs 3위 피셔프라이스 29,000원 → 점수 1점당 491원 vs 330원 · 3위 손익분기 43,161원 이하 · 1위를 그대로 믿으면 잃는 돈 15,839원 · 가성비 역전** |
| **이번 주 발견 (자동 계산)** | 홈·카테고리 상단 카드 5장. 05번 **「AI 추천 1위를 그대로 믿으면 잃는 돈(원)」** 표 — 카테고리 12곳 × 1위/3위 점수 · 손익분기 % · 잃는 돈(원), 수치마다 GenRank.com 원본 링크(D절) |
| **다시 찾아올 이유** | `내 판독 기록`(저장/불러오기/삭제) · `찜한 카테고리` · `다음 측정 주 2026-53 주(2026-12-27)` 리마인더 체크 · 캘린더(.ics) — 모두 브라우저 `localStorage` |
| **디자인 실측(텍스트)** | 색 HEX · 글꼴 px/줄간격/자간 · 컨테이너 폭/여백/테두리 · 최소 터치 타깃 **44px** · 폭 6종 넘침 **0px** · 흔한 AI 디자인 미사용 체크리스트 (C절 + [`docs/design-evidence.md`](docs/design-evidence.md)) |
| **안정성** | API 키 `grk_` **0건**(빌드 타임 캐싱 정적 HTML) · 스냅샷 3초 timeout → 응답 늦음/요청 실패/빈 결과 배너 + `다시 시도` · `python3 scripts/build.py` (A절) |
| **검색 노출** | 158페이지 SSG · 159개 HTML 전부 canonical · og:url · og:image · twitter:card · JSON-LD(WebApplication/Dataset/BreadcrumbList) · sitemap 158 URL · robots.txt (B절 + [`docs/seo-check.md`](docs/seo-check.md)) |
| **GenRank.com 연결** | 데이터 행마다 원본 링크(`/c/…`·`/e/…`·`/q/…`) · 측정 주 표기 · `docs/refresh-genrank.workflow.yml`(5절 — 자동 실행 설정은 아직 저장소에 복사 전, 정직하게 기재) |

**GenRank.com API v2 경로(요약)**: `GET /api/v2/categories` · `/api/v2/runs` · `/api/v2/models` · `/api/v2/categories/{key}/rankings` · `/api/v2/categories/{key}/history` · `/api/v2/categories/{key}/questions` · `/api/v2/entities/{id}/overview` — 응답 필드·용도 표는 바로 아래 A절.

> 스크린샷 **17장**은 `docs/screenshots/`에 실제 빌드(`dist/`)를 Playwright Chromium으로 조작해 찍은 것입니다. 폭 6종(320·360·390·430·768·1280px) 실측은 [`docs/phone-check.md`](docs/phone-check.md), 배치 설계는 [`docs/phone-layout.md`](docs/phone-layout.md), 토큰 실측은 [`docs/design-evidence.md`](docs/design-evidence.md) (실제 CSS: [`static/styles.css`](static/styles.css) · [`static/app.js`](static/app.js)), 태그 점검은 [`docs/seo-check.md`](docs/seo-check.md).

---

## A. 사용한 GenRank.com API v2 경로 (실제 호출)

모든 요청은 `GET https://www.genrank.com/api/v2…?language=ko` + `Authorization: Bearer $GENRANK_API_KEY`, **빌드 전에 서버 쪽에서 `scripts/fetch_genrank.py`가 한 번만** 호출합니다(이번 수집 총 95회 · 개발 트랙 한도 분당 30 · 하루 1,000 · 월 10,000건).

| # | 경로 | 응답 필드(쓰는 값) | 용도 |
|---:|---|---|---|
| 1 | `/api/v2/categories?language=ko` | `total`, `categories[].key/name_ko/brands/questions/leaders[]` | 622개 중 12개 카테고리 선택 |
| 2 | `/api/v2/runs?language=ko&weeks=4` | `runs[].week_start/status/methodology_version` | 최신 완료 측정 주 확인(2026-12-20 · 방법론 v7.2) |
| 3 | `/api/v2/models?language=ko` | `models[].model_id/name/provider/weight` | AI 답변 패널 6곳과 가중치 |
| 4 | `/api/v2/categories/{key}/rankings?language=ko&limit=10` | `rankings[].rank/name/slug/score/previous_rank/delta/url`, `week_start`, `previous_week` | 카테고리 1~5위 점수 · 전주 순위 |
| 5 | `/api/v2/categories/{key}/history?language=ko&weeks=4&top=10` | `weeks[]`, `series[].name/points[].rank` | 최근 4주 1위 변동 (발견 01 · 03) |
| 6 | `/api/v2/categories/{key}/questions?language=ko&limit=50` | `questions[].slug/text/status` | 카테고리 활성 질문 · ‘가성비’ 질문 선택 |
| 7 | `/api/v2/entities/{id}/overview?language=ko` | `entity.score_summary`, `categories[].questions[].inclusion_rate_4w/mean_rank/models[]`, `co_mentions`, `sources`, `trend` | 상위 5개 브랜드의 질문별 포함률 · 평균 순위 (발견 04) |

```bash
cd projects/ai-bubble-checker
pip install -r requirements.txt
python3 scripts/build.py          # 스냅샷만으로 dist/ 158페이지 · sitemap · OG 재생성 (API 호출 없음)
python3 scripts/seo_check.py      # 태그 · JSON-LD · sitemap · 링크 · API 키 패턴 점검 → docs/seo-check.md
```

### API 키 비노출(빌드 타임 캐싱) · 3초 타임아웃 오류 UI

- **키 비노출**: 키는 셸 환경변수 `GENRANK_API_KEY`로만 읽고 어떤 파일에도 쓰지 않습니다. 사이트는 **빌드 타임 캐싱한 정적 HTML/JSON**이라 방문자 브라우저는 GenRank.com API를 부르지 않고 키가 들어갈 자리도 없습니다. `.gitignore`가 `.env` · `*.key` · `secrets*`를 막고, 저장소 전체 `grk_…` 패턴 검색 **0건**.
- **3초 타임아웃 오류 UI**: 모든 페이지의 `app.js`가 `data/genrank_snapshot.json`을 `AbortController` 3초 제한으로 한 번 확인 → ① 확인 중 ② **응답 늦음**(3초 초과) ③ **요청 실패**(네트워크 · HTTP 오류) ④ **빈 결과**(카테고리 0개)를 상단 배너 + **`다시 시도` 버튼**으로 안내합니다. 실동작 검증: 요청 차단 → `요청 실패` 배너([`docs/screenshots/mobile-390-error-banner.png`](docs/screenshots/mobile-390-error-banner.png)), 3초 지연 → `응답 늦음`, 빈 스냅샷 → `빈 결과` → `다시 시도` → `스냅샷 연결됨` 복귀.

---

## B. 검색 노출 — URL 4종의 실제 메타 값 (실측)

| URL | `<title>` | `<meta name="description">` | `<meta property="og:image">` |
|---|---|---|---|
| 홈 `/` | AI 추천 1위가 밀리는 가격표 · 장바구니 가격 역전 계산기 (GenRank.com 2026-52 주) | AI 추천 1위가 밀리는 가격표 · 장바구니 가격 역전 계산기. GenRank.com AI 순위 1~5위의 점수에 내 장바구니 가격을 붙여 손익분기 가격과 가성비 역전을 30초 만에 계산합니다. 이번 주 발견·카테고리 12곳 가격표·내 판독 기록. 측정 주 2026-52 주, 출처: GenRank.com. | `…/assets/og-image.png` |
| 카테고리 `/c/products-baby-toys/` | 장난감 AI 추천 1위 레고가 밀리는 가격 — 가격 역전 계산기 (GenRank.com 2026-52 주) | 장난감 GenRank.com AI 추천 1위 레고의 판독 결과: 2위와의 점수 차 3.6%, 거품 주의(체크 3개 중 3개 걸림). 1위 가격을 넣으면 2~5위의 손익분기 가격과 가성비 역전이 바로 계산됩니다. 측정 주 2026-52 주 · 출처: GenRank.com. | `…/assets/og/c/products-baby-toys.png` |
| 브랜드 `/e/레고/` | 레고 — 장난감 AI 추천 1위 (GenRank.com 2026-52 주) \| 가격 역전 계산기 | GenRank.com 장난감 AI 추천에서 2026-52 주 1위에 오른 레고의 기록. 점수 120.17, 지난주 2위. 4주 포함률 24.2%, 점수를 받은 질문 4개. AI가 어떤 질문에서 이 브랜드를 뽑았는지 봅니다. | `…/assets/og/e/01.png` |
| 질문 `/q/budget-friendly-toy-brands-ko/` | ‘가성비 좋은 장난감 브랜드는?’ — GenRank.com AI 답변에서 장난감 상위 5개 브랜드는? \| 가격 역전 계산기 | GenRank.com이 AI 6곳에 묻는 장난감 질문 ‘가성비 좋은 장난감 브랜드는?’. 4주 답변에서 각 브랜드가 언급된 비율과 평균 순위를 GenRank.com 브랜드 개요에서 옮겼습니다. 측정 주 2026-52 주, 출처: GenRank.com. | `…/assets/og/q/06.png` |

(og:image의 `…`는 `https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker` — 전체 값은 [`docs/seo-check.md`](docs/seo-check.md) 5절.)

- **159개 HTML(158페이지 + 404) 전부**: `<title>` · `meta description` · `canonical` · `og:url == canonical` · `og:title` · `og:description` · `og:image`(1200×630) · `og:image:alt` · `twitter:card=summary_large_image` · `robots`(404만 noindex) · JSON-LD `@graph` · 첫 HTML 본문(SSG) — **통과** ([`docs/seo-check.md`](docs/seo-check.md))
- **JSON-LD**: `WebApplication` 159 · `BreadcrumbList` 157 · `Dataset` 13 (홈 + 카테고리 12) · `WebSite` 1 · `AboutPage` 1
- **sitemap.xml 158 URL** (canonical 대조 누락 0 · 불필요 0) · **robots.txt** `Allow: /` + `Sitemap: …/sitemap.xml` · 내부 링크 3,084개 깨짐 **0** · `noindex`는 404만

---

## C. 디자인 실측 표 (텍스트 증빙 — 색 · 글꼴 · 여백 · 터치 타깃 · 넘침)

### C-1. 색 (HEX)

| 토큰 | HEX | 쓰는 곳 |
|---|---|---|
| 바탕 | `#F6F4EE` | 오프화이트 종이 + 옅은 SVG 종이 결 (실측 `html` background) |
| 패널 | `#FCFAF4` | 티켓 · 계산기 상자 · 발견 카드 · 1줄 계산기 |
| 강조면 | `#EFE9D8` | 표 머리 · 1위 행 |
| 먹색 | `#1B1B18` | 본문 · 제목 · 1px 보더 |
| 보조 / 흐린 글자 | `#56534A` / `#837E70` | 라벨 / 각주 |
| 점선 | `#D5CFC0` / `#BDB6A5` | 구분선 · placeholder |
| 세일 레드 | `#C83E2B` | 역전 판정 · 거품 주의 도장 · 링크 밑줄 · h1 강조 · 결과 배너 좌측 띠 |
| 검증 그린 | `#1D6B45` | 근거 있음 · 1위 유지 · 결과 배너 좌측 띠 |
| 틴트 | `#F4E0DA` / `#DCE8DE` | 레드 / 그린 강조 배경 |
| 입력칸 | `#FFFDF8` | `.field` input 배경 |

### C-2. 글꼴 (px · 줄간격 · 자간)

| 요소 | 글꼴 크기 (1280 / 390) | 줄간격 | 자간 | 굵기 |
|---|---:|---|---|---:|
| 본문 `body` | 16px / 16px | 1.62 | −0.011em | 400 |
| `h1` 히어로 | 66.4px / 36.7px | 1.04 | −0.045em | 800 |
| `.hero-lead` 설명 | 17.3px / 16px | 1.68 | −0.011em | 400 |
| 1줄 계산 입력 `#fc-p1` | 20px / 17px | normal | −0.02em | 800 |
| 카테고리 선택 `#fc-cat` | 15px / 14px | 1.62 | −0.02em | 800 |
| 결과 배너 `#fc-verdict` | 18.9px / 15.5px | 1.42 | −0.03em | 800 |
| 섹션 `h2` | 41.6px / 26.4px | 1.16 | −0.04em | 800 |
| 발견 제목 `.finding-title` | 19.5px / 16.8px | 1.36 | −0.03em | 800 |
| 발견 숫자 `.finding-figure b` | 49.6px / 35.2px | 1.00 | −0.05em | 800 |

글꼴은 **Pretendard**(woff2 400·500·600·800) 자체 호스팅(`assets/fonts/`), 숫자는 `tabular-nums`.

### C-3. 컨테이너 · 여백 · 테두리 · 터치 타깃 (실측)

| 항목 | 값 |
|---|---|
| 컨테이너 `.wrap` | 1280px: **1160px** · 390px: **356px** · 320px: 286px (`min(1160px, 100% − 48px)`, ≤430px `100% − 34px`) |
| 1줄 계산 상자 `.fast-calc` | max-width **980px** · padding `14px 16px 16px` · 1px 먹 보더 · 섀도 `6px 6px 0 rgba(27,27,24,.08)` · radius **0px** |
| 결과 배너 `.fc-verdict` | padding `12px 14px` · 1px 먹 보더 · 배지(`.fc-tag`) 배경색으로 판정 구분(한쪽 색 띠 없음) |
| 입력칸 `.fc-field` | 높이 46px (input 자체 44px) · 390px: 48px (input 46px) · 1px 먹 보더 · radius 0 |
| 측정표 티켓 `.ticket` | padding `22px 22px 18px` · 섀도 `8px 8px 0 rgba(27,27,24,.1)` |
| 발견 칼럼 `.finding` / 가격표 카드 `.inv-card` | `.finding`: 상단 **2px 먹 선** + dotted 구분선의 인쇄물 칼럼(상자·섀도 없음) · padding `14px 0 0` / `.inv-card`: 1px 먹 보더 · padding `14px 14px 12px` · radius 0 |
| 히어로 2열 | `grid-template-columns: 1.18fr 0.82fr; gap: 48px` (≤980px 1열 · gap 30px) |
| **최소 터치 타깃** | **44px** (390px 실측: 입력칸 46px · select 48px · 버튼 44px · 칩 44px; 문장 안 인라인 밑줄 링크만 24~30px) |

### C-4. 폭 6종 가로 넘침 실측 — 전부 0px

| 폭 | 홈 | 카테고리 | 브랜드 | 질문 | 소개 | 최대 넘침 |
|---:|---:|---:|---:|---:|---:|---:|
| 320px | 0px | 0px | 0px | 0px | 0px | **0px** |
| 360px | 0px | 0px | 0px | 0px | 0px | **0px** |
| 390px | 0px | 0px | 0px | 0px | 0px | **0px** |
| 430px | 0px | 0px | 0px | 0px | 0px | **0px** |
| 768px | 0px | 0px | 0px | 0px | 0px | **0px** |
| 1280px | 0px | 0px | 0px | 0px | 0px | **0px** |

7페이지 × 6폭 = **42칸 모두 0px** · 화면 밖 요소 0개 · 콘솔 오류 0건. 1줄 계산기 예시 입력 상태도 6폭 0px이며 모든 폭에서 `h1 → 1줄 계산 → 결과 배너 → 설명 → 측정표` 순서입니다(390px 실측 y: 362 → 460 → 655 → 862 → 1232). 전체 표: [`docs/phone-check.md`](docs/phone-check.md).

### C-5. 흔한 AI 디자인 미사용 체크리스트 (실측)

| 흔한 AI 디자인 | 이 사이트 |
|---|---|
| 보라/파란 그라데이션 | **없음** — `styles.css`에 `gradient(` **0건**, 단색 `#F6F4EE` + SVG 종이 결 |
| 이모지 아이콘 | **없음** — 159개 HTML의 컬러 이모지 **0개** (₩ ↗ ▾ ★ ☆ ✓ ① 텍스트 문자만) |
| 둥근 글래스모피즘 | **없음** — `backdrop` 0건 · 0이 아닌 `border-radius` **0건**(전부 0px) |
| 빛나는 글로우 섀도 | **없음** — Offset 하드 섀도만 (`6~8px 0 rgba(27,27,24,.08~.1)`) |
| 색 띠 카드 · 똑같은 카드 격자 | **대신 인쇄물 문법** — 1px 먹 보더, 점선 구분선 `#D5CFC0`, 영수증 티켓·도장(`rotate(-1.2deg)`), 세일 레드 1색 |

---

## D. 이번 주 발견 05 — 「AI 추천 1위를 그대로 믿으면 잃는 돈(원)」 실측 표

`scripts/build.py`가 `data/genrank_snapshot.json`에서 빌드마다 자동 계산합니다(코드에 적어 둔 숫자 없음). 기준 가격 **59,000원**은 장난감 예시 장바구니(레고 59,000원)와 같은 값이며, **잃는 돈 = 1위 가격 − 3위 손익분기**(= ⌊1위 가격 × 3위 점수 ÷ 1위 점수⌋)입니다. 예: 장난감 레고 59,000원 vs 3위 피셔프라이스 29,000원 → 점수 1점당 **491원 vs 330원**, 3위 손익분기 **43,161원 이하**, 잃는 돈 **15,839원**(59,000 − 43,161).

| 카테고리 | AI 1위 (점수) | 3위 (점수) | 3위 손익분기 (1위 가격의 %) | 1위 가격 59,000원 기준 손익분기 | 잃는 돈 | GenRank.com 원본 |
|---|---:|---:|---:|---:|---:|---|
| 장난감 | 레고 120.17 | 피셔프라이스 87.91 | **73.2%** | 43,161원 | **15,839원** | [1위](https://www.genrank.com/ko-kr/e/%EB%A0%88%EA%B3%A0) · [3위](https://www.genrank.com/ko-kr/e/%ED%94%BC%EC%85%94%ED%94%84%EB%9D%BC%EC%9D%B4%EC%8A%A4) · [카테고리](https://www.genrank.com/ko-kr/c/products-baby-toys) |
| 보드게임 및 퍼즐 | 할리갈리 247.19 | 다빈치 코드 124.44 | **50.3%** | 29,701원 | **29,299원** | [1위](https://www.genrank.com/ko-kr/e/%ED%95%A0%EB%A6%AC%EA%B0%88%EB%A6%AC) · [3위](https://www.genrank.com/ko-kr/e/%EB%8B%A4%EB%B9%88%EC%B9%98-%EC%BD%94%EB%93%9C) · [카테고리](https://www.genrank.com/ko-kr/c/products-baby-boardgames) |
| 교육용 및 STEM 완구 | 마그네타일 (Magna-Tiles) 77.05 | 봇리 2.0 (Botley 2.0) 65.17 | **84.6%** | 49,902원 | **9,098원** | [1위](https://www.genrank.com/ko-kr/e/%EB%A7%88%EA%B7%B8%EB%84%A4%ED%83%80%EC%9D%BC-magna-tiles) · [3위](https://www.genrank.com/ko-kr/e/%EB%B4%87%EB%A6%AC-2-0-botley-2-0) · [카테고리](https://www.genrank.com/ko-kr/c/products-baby-educational-toys) |
| 인형 및 피규어 | Sanrio characters 95.34 | 팝마트 84.61 | **88.7%** | 52,360원 | **6,640원** | [1위](https://www.genrank.com/ko-kr/e/sanrio-characters) · [3위](https://www.genrank.com/ko-kr/e/%ED%8C%9D%EB%A7%88%ED%8A%B8) · [카테고리](https://www.genrank.com/ko-kr/c/products-baby-dolls) |
| 커피머신 | Breville Barista Express 109.39 | 필립스 1200 시리즈 95.57 | **87.4%** | 51,541원 | **7,459원** | [1위](https://www.genrank.com/ko-kr/e/breville-barista-express) · [3위](https://www.genrank.com/ko-kr/e/%ED%95%84%EB%A6%BD%EC%8A%A4-1200-%EC%8B%9C%EB%A6%AC%EC%A6%88) · [카테고리](https://www.genrank.com/ko-kr/c/products-home-coffee-machines) |
| 청소기 및 로봇청소기 | 로보락 S10 MaxV Ultra 66.92 | Dyson 57.09 | **85.3%** | 50,332원 | **8,668원** | [1위](https://www.genrank.com/ko-kr/e/%EB%A1%9C%EB%B3%B4%EB%9D%BD-s10-maxv-ultra) · [3위](https://www.genrank.com/ko-kr/e/dyson-2) · [카테고리](https://www.genrank.com/ko-kr/c/products-home-vacuums) |
| 외식 프랜차이즈 | 맘스터치 111.05 | 버거킹 92.45 | **83.2%** | 49,117원 | **9,883원** | [1위](https://www.genrank.com/ko-kr/e/%EB%A7%98%EC%8A%A4%ED%84%B0%EC%B9%98) · [3위](https://www.genrank.com/ko-kr/e/%EB%B2%84%EA%B1%B0%ED%82%B9) · [카테고리](https://www.genrank.com/ko-kr/c/services-restaurant-brands) |
| 스터디카페 및 독서실 | Jaksim Study Cafe 254.89 | TOZ Study Cafe 113.25 | **44.4%** | 26,214원 | **32,786원** | [1위](https://www.genrank.com/ko-kr/e/jaksim-study-cafe) · [3위](https://www.genrank.com/ko-kr/e/toz-study-cafe) · [카테고리](https://www.genrank.com/ko-kr/c/places-study-cafes) |
| 신용카드 | 신한카드 Mr.Life 165.88 | 삼성카드 & MILEAGE PLATINUM (스카이패스) 99.79 | **60.2%** | 35,492원 | **23,508원** | [1위](https://www.genrank.com/ko-kr/e/%EC%8B%A0%ED%95%9C%EC%B9%B4%EB%93%9C-mr-life) · [3위](https://www.genrank.com/ko-kr/e/%EC%82%BC%EC%84%B1%EC%B9%B4%EB%93%9C-mileage-platinum-%EC%8A%A4%EC%B9%B4%EC%9D%B4%ED%8C%A8%EC%8A%A4) · [카테고리](https://www.genrank.com/ko-kr/c/services-financial-creditcards) |
| POS 및 리테일 소프트웨어 | 페이히어 197.05 | 토스플레이스 116.98 | **59.4%** | 35,026원 | **23,974원** | [1위](https://www.genrank.com/ko-kr/e/%ED%8E%98%EC%9D%B4%ED%9E%88%EC%96%B4) · [3위](https://www.genrank.com/ko-kr/e/%ED%86%A0%EC%8A%A4%ED%94%8C%EB%A0%88%EC%9D%B4%EC%8A%A4) · [카테고리](https://www.genrank.com/ko-kr/c/software-ecommerce-pos) |
| 이커머스 플랫폼 | 스마트스토어 316.26 | Shopify 212.20 | **67.1%** | 39,587원 | **19,413원** | [1위](https://www.genrank.com/ko-kr/e/%EC%8A%A4%EB%A7%88%ED%8A%B8%EC%8A%A4%ED%86%A0%EC%96%B4) · [3위](https://www.genrank.com/ko-kr/e/shopify-2) · [카테고리](https://www.genrank.com/ko-kr/c/software-ecommerce-platforms) |
| 웹사이트 빌더 | Wix 302.89 | Framer 188.58 | **62.3%** | 36,733원 | **22,267원** | [1위](https://www.genrank.com/ko-kr/e/wix-2) · [3위](https://www.genrank.com/ko-kr/e/framer-2) · [카테고리](https://www.genrank.com/ko-kr/c/software-ecommerce-sitebuilders) |

- 12개 카테고리 전부에서 3위는 1위 가격의 **44.4~88.7%** 이하이면 이깁니다. 6곳은 70% 이하, 1곳은 50% 이하(스터디카페 44.4%). 1위를 그대로 믿으면 카테고리마다 평균 **17,403원**을 더 내는 셈입니다.
- 같은 표가 홈 「이번 주 발견」 05번 카드로 렌더되고([`docs/screenshots/desktop-1280-home-loss-table.png`](docs/screenshots/desktop-1280-home-loss-table.png)), 1줄 계산기에 가격을 넣으면 그 카테고리의 잃는 돈이 결과 배너에 바로 표시됩니다.

---

## 1. 무엇을 하는 서비스인가

GenRank.com은 ChatGPT 계열 · 네이버 AI · Claude · Gemini · 구글 AI 개요 등 **AI 서비스 6곳에 매주 같은 질문을 하고, 답변에 나온 브랜드를 세어 순위를 만듭니다.**

가격 역전 계산기는 그 순위를 다시 그리는 대시보드가 아니라, **결제하기 전날 밤 장바구니에 담긴 두 가격을 붙여 보는 계산기**입니다.

> “AI 1위를 59,000원에 담았는데, 3위가 29,000원이면 어느 쪽이 점수당 더 싸지?”

**1줄 즉시 가격 역전 계산기** (히어로 h1 바로 아래 — 긴 설명·측정표·카테고리 목록보다 먼저):

1. 카테고리 12개 중 하나를 고릅니다 (예: `01 장난감 — 1위 레고`).
2. **1위 가격**과 **후보(3위) 가격**을 넣습니다 → 바로 아래 **결과 배너**가 즉시 바뀝니다: `가성비 역전` / `1위 유지` / `1위 단독 입력` — 손익분기 가격 · 점수 1점당 가격 · **1위를 그대로 믿으면 잃는 돈(원)**.
3. 예: 레고 59,000원 vs 3위 피셔프라이스 29,000원 → **가성비 역전 — 점수 1점당 330원 vs 491원 · 3위 손익분기 43,161원 이하 · 잃는 돈 15,839원**.

**30초 가격 역전 계산기** (1줄 계산기 바로 아래, 같은 값을 공유 — 2~5위 5개 가격을 모두 비교):

1. 카테고리 12개 중 하나를 고릅니다.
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
| 05 | **AI 추천 1위를 그대로 믿으면 잃는 돈 — 12개 카테고리 전부, 3위는 1위 가격의 44.4~88.7% 이하이면 이긴다** — 1위 가격 59,000원 기준 3위 손익분기 26,214~52,360원, 잃는 돈 평균 **17,403원** (장난감 15,839 · 보드게임 29,299 · 스터디카페 32,786 …). 6곳은 70% 이하, 1곳은 50% 이하 | 잃는 돈 = 1위 가격 − 3위 손익분기(⌊1위 가격 × 3위 점수 ÷ 1위 점수⌋) · 기준 가격 59,000원은 장난감 예시와 같은 값 (전체 표: 위 D절) |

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
| 이번 주 발견 05 — 잃는 돈 표 (행마다) | 1위·3위 브랜드 이름 → `/e/{slug}` · 손익분기 % → `/c/{key}` · `1위 ↗ · 3위 ↗ · 카테고리 ↗` |
| 카테고리별 1위가 밀리는 가격표 카드 | `/c/…` + GenRank 원본 |

---

## 5. 자동 갱신 — GitHub Actions

워크플로 정의: **`docs/refresh-genrank.workflow.yml`** — 같은 내용을 저장소의 **`.github/workflows/refresh-genrank.yml`**로 복사해 커밋해야 활성화되며, 활성화되면 **매주 자동**으로 새 측정 주를 읽어 다시 배포합니다.

> **현재 상태(정직 고지)**: 이 저장소에는 아직 `.github/workflows/refresh-genrank.yml` 파일이 커밋되어 있지 않아 **자동 실행은 아직 켜져 있지 않습니다.** GitHub 웹에서 `Add file → Create new file` → 이름 `.github/workflows/refresh-genrank.yml` → `docs/refresh-genrank.workflow.yml` 내용을 붙여넣고 Commit 하면 켜집니다. (그 전까지는 아래 수동 갱신 명령을 씁니다.)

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
│  ├─ build.py              # 정적 사이트(SSG) + 이번 주 발견(01~05) 자동 계산 + JSON-LD + OG + sitemap
│  ├─ seo_check.py          # 159개 HTML 태그·JSON-LD·sitemap·링크·키 점검 → docs/seo-check.md
│  ├─ layout_check.py       # 폭 6종 × 7페이지 + 1줄 계산 상태 실측 → docs/phone-check.md
│  ├─ style_probe.py        # 색 HEX·글꼴 px·여백·터치 타깃 실측 → docs/design-evidence.md
│  ├─ make_shots.py         # docs/screenshots/*.png 17장
│  └─ screenshot.py         # (선택) 로컬 Playwright 검증 스크린샷
├─ static/                  # styles.css · app.js (빌드 시 dist/assets/ 로 복사)
├─ assets/                  # 폰트(Pretendard) · favicon.svg · og-image.png · og/{c,e,q}/*.png
├─ data/genrank_snapshot.json   # 화면에 쓰는 API 실측 스냅샷 (789 KB)
├─ raw_api/                 # API 원문 응답 캐시 (재빌드·검증용)
├─ docs/
│  ├─ refresh-genrank.workflow.yml   # 매주 자동 갱신 워크플로 정의 (.github/workflows/ 로 복사 전 — 5절)
│  ├─ phone-check.md        # 폭 6종 실측 결과 (42칸 + 상태별 8칸 + 1줄 계산 6칸, 전부 0px)
│  ├─ phone-layout.md       # 배치·브레이크포인트·디자인 토큰·접근성 설계 기록
│  ├─ design-evidence.md    # 색 HEX·글꼴 px·여백·터치 타깃 실측 표 (style_probe.py 자동 생성)
│  ├─ seo-check.md          # 태그·JSON-LD·sitemap·내부 링크·API 키 자동 점검 결과
│  └─ screenshots/          # README에 삽입한 공개 스크린샷 17장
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

### 폭 6종 실측 · 디자인 토큰 · 증빙 스크린샷 재현

```bash
pip install playwright && python3 -m playwright install chromium
# 이 작업 환경의 Chromium은 시스템 라이브러리가 없어 아래 LD_LIBRARY_PATH가 필요했습니다
export LD_LIBRARY_PATH=/workspace/scratch/pw_libs/usr/lib/x86_64-linux-gnu:/workspace/scratch/pw_libs/lib/x86_64-linux-gnu:/workspace/scratch/pw_libs/lib
python3 scripts/seo_check.py      # 159개 HTML 태그·JSON-LD·sitemap·링크·키 → docs/seo-check.md
python3 scripts/layout_check.py   # 320·360·390·430·768·1280px × 7페이지 + 1줄 계산 상태 → docs/phone-check.md
python3 scripts/style_probe.py    # 색 HEX·글꼴 px·여백·터치 타깃 실측 → docs/design-evidence.md
python3 scripts/make_shots.py     # docs/screenshots/*.png 17장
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
| 정적 생성 | **158페이지** (홈 1 · 카테고리 12 · 브랜드 58 · 질문 86 · 소개 1) + 404 · sitemap 158 URL · OG 이미지 158장 | `scripts/build.py` 출력 |
| 태그·구조화 데이터 | **159개 HTML 전부** `title`·`description`·`canonical`·`og:url`·`og:title`·`og:description`·`og:image`·`og:image:alt`·`twitter:card`·`robots`·JSON-LD 통과 · 내부 링크 3,084개 깨짐 0 | [`docs/seo-check.md`](docs/seo-check.md) |
| 가로 넘침 | **폭 6종(320·360·390·430·768·1280px) × 7페이지 = 42칸 모두 0px** · 상태별 8칸 0px · **1줄 즉시 계산 6폭 0px** | [`docs/phone-check.md`](docs/phone-check.md) |
| 콘솔 오류 · 실패 요청 | 0건 | `docs/phone-check.md` |
| 디자인 토큰 실측 | 색 HEX · 글꼴 px/줄간격/자간 · 여백/테두리 · **최소 터치 타깃 44px** · 흔한 AI 디자인 미사용(그라데이션 0·이모지 0·radius 0) | [`docs/design-evidence.md`](docs/design-evidence.md) |
| 1줄 즉시 계산기 | h1 아래 `#fast-calc`에서 레고 59,000 / 피셔프라이스 29,000 입력 → 즉시 `가성비 역전` 배너 · 아래 30초 계산기와 같은 값 공유 | [`docs/screenshots/mobile-390-fastcalc.png`](docs/screenshots/mobile-390-fastcalc.png) |
| 오류·지연·빈 결과 UI | 요청 실패 / 3초 초과 / 빈 결과 배너 + `다시 시도` 동작 확인 | [`docs/screenshots/mobile-390-error-banner.png`](docs/screenshots/mobile-390-error-banner.png) |
| 가성비 역전 계산 | 레고 59,000원 vs 피셔프라이스 29,000원 → 3위 손익분기 43,161원 이하, 점수당 330원 vs 491원, **잃는 돈 15,839원**, `가성비 역전` | [`docs/screenshots/mobile-390-reversal.png`](docs/screenshots/mobile-390-reversal.png) |
| 잃는 돈 표 (발견 05) | 12개 카테고리 전부 계산 · 평균 17,403원(59,000원 기준) · 44.4~88.7% 이하 | [`docs/screenshots/desktop-1280-home-loss-table.png`](docs/screenshots/desktop-1280-home-loss-table.png) |
| 내 판독 기록 · 찜 · 리마인더 · .ics | 저장/불러오기/삭제, 찜 칩, `2026-53 주 (2026-12-27)` 체크, .ics 다운로드 동작 확인 | [`docs/screenshots/desktop-1280-home-records.png`](docs/screenshots/desktop-1280-home-records.png) |
| API 키 노출 | 저장소 전체 키 패턴 `grk_` **0건** | 아래 명령 · [`docs/seo-check.md`](docs/seo-check.md) |
| 검색 노출(SSG) | 첫 HTML에 본문·제목·`meta description`·Open Graph(`og:image` 1200×630)·`canonical`·JSON-LD `@graph`(WebApplication·Dataset·BreadcrumbList) 포함, `noindex`는 404만 | `dist/**/index.html` |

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
