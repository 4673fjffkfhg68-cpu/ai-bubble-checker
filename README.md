# 장바구니 AI 거품 판독기

> **AI가 1위로 미는 그거, 정말 제일 살 만할까?**
> GenRank.com의 AI 추천 순위와 내 장바구니 가격을 맞대어, 사기 전에 확인할 세 가지를 짚어 주는 정적 웹 서비스입니다.
>
> **라이브 배포:** https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/

GenRank 개발·영상 공모전 2027 · **개발 트랙** 출품작 (참가 번호 `0506`)
측정 주 **2026-52 주** (`week_start 2026-12-20`) · 방법론 v7.2 · AI 6곳 답변 · **출처: GenRank.com**

![첫 화면 미리보기](assets/preview.png)

---

## 1. 무엇을 하는 서비스인가

GenRank.com은 ChatGPT 계열 · 네이버 AI · Claude · Gemini · 구글 AI 개요 등 **AI 서비스 6곳에 매주 같은 질문을 하고, 답변에 나온 브랜드를 세어 순위를 만듭니다.**

장바구니 AI 거품 판독기는 그 순위를 다시 그리는 대시보드가 아니라, **장바구니에 넣기 직전의 질문**에 답하는 도구입니다.

> “AI가 1위로 미는 그 브랜드, 내 지갑에서도 1위일까?”

카테고리를 고르면 바로:

1. **3가지 체크** — ① 1위 점수가 몇 개 질문에서 왔는지(2위와의 점수 차 포함) ② ‘가성비’ 질문에서 1위가 몇 위였는지 ③ 지난주에도 1위였는지(최근 4주 흐름)를 따져 **거품 주의 / 한 가지 확인 / 근거 있음**으로 판정합니다.
2. **가격 대조** — 1위 가격을 넣으면 2~5위의 **손익분기 가격**(“이 가격 이하면 1위보다 점수당 저렴”)이 바로 계산됩니다. 후보 가격까지 넣으면 **점수 1점당 가격**으로 가성비 순위를 다시 매겨 **가성비 역전**을 알려 줍니다.
3. **3~5위 숨은 대안** — 손익분기 비율, ‘가성비’ 질문 성적, 4주 흐름으로 **3~5위가 1위보다 유리해지는 순간**을 문장으로 보여 줍니다.
4. **모든 숫자의 원본 연결** — 카테고리·브랜드·질문마다 GenRank.com 원본 페이지 링크와 측정 주, `출처: GenRank.com`을 붙였습니다.

### 이번 스냅샷 (2026-52 주 · week_start 2026-12-20 · 이전 주 2026-12-13)

| 항목 | 값 |
|---|---|
| 카테고리 | 12개 (장난감, 보드게임 및 퍼즐, 교육용 및 STEM 완구, 인형 및 피규어, 커피머신, 청소기 및 로봇청소기, 외식 프랜차이즈, 스터디카페 및 독서실, 신용카드, POS 및 리테일 소프트웨어, 이커머스 플랫폼, 웹사이트 빌더) — GenRank.com 전체 622개 중 |
| 브랜드 개요 | 상위 5위 58개 브랜드 (`/entities/{id}/overview`) |
| 질문 | 86개 (카테고리별 활성 질문) |
| AI 답변 패널 | GPT-6 Luna 25% · Naver AI Briefing 23% · Claude Haiku 5.5 19% · Gemini 3.5 Flash-Lite 16% · Google AI Overviews 9% · Naver AI Tab 8% |
| 판정 분포 | 거품 주의 7 · 한 가지 확인 3 · 근거 있음 2 |

### 이번 주 판독 한 줄 요약 (예시)

- **장난감** — 1위 레고. 2위 스마트베어와 점수 차 **3.6%**. ‘가성비 좋은 장난감 브랜드는?’ 질문에서 레고는 포함률 **42.3% · 평균 7.64위**로, 피셔프라이스(30.8% · 3.50위)보다 뒤입니다 → **거품 주의 (3개 중 3개 걸림)**
- **스터디카페 및 독서실** — 1위 Jaksim Study Cafe. 2위와 점수 차 **49.9%**, 4주 연속 1위. 다만 ‘이용권 저렴한 스터디카페 어디야?’ 질문에서 포함률 **19.2% · 평균 3위**로 르하임스터디카페(19.2% · 2.60위)에게 앞섬 → **한 가지 확인**
- **POS 및 리테일 소프트웨어** — 1위 페이히어. 2위와 차이 31.9%, 활성 질문 6/6에서 점수, ‘가성비 좋은 POS 시스템은?’ 65.4% · 2.29위, 4주 연속 1위 → **근거 있음**

---

## 2. 왜 ‘또 하나의 순위표’가 아닌가

- **순위를 보여 주는 화면이 아니라 결정을 돕는 화면**입니다. 첫 화면에서 카테고리를 고르면 바로 판정과 3가지 체크가 나오고, 1위 가격을 넣으면 손익분기가 계산됩니다.
- **GenRank.com 데이터에 없던 것을 계산합니다.**
  - 카테고리 질문별 **‘가성비’ 질문 성적**(4주 포함률 · 평균 순위) 대조
  - 점수 비율에서 나오는 **손익분기 가격 배수** (`1위 가격 × 후보 점수 ÷ 1위 점수`)
  - 사용자가 넣은 가격 기준 **점수 1점당 가격**과 **가성비 순위 역전**
  - 전주 순위 · 4주 흐름에서 나오는 **약한 1위 신호**
- **데이터·통계는 100% GenRank.com API v2 응답 실측**입니다. 순위·점수·전주 순위·포함률·평균 순위를 코드에 적어 두거나 임의로 만들지 않았고, 가격만 방문자가 직접 입력합니다(방문자 입력값임을 화면에 명시).
- **모바일 390px까지 완성도** — 에디토리얼 라이트 디자인(오프화이트 `#F6F4EE` · 먹색 `#1B1B18` · 세일 레드 `#C83E2B` · 검증 그린 `#1D6B45`, Pretendard, 1px 먹 보더, 도장·영수증·가격표 모티프). 보라/파란 그라데이션·이모지 아이콘·유리 상자·같은 카드 격자를 쓰지 않았습니다.

---

## 3. 폴더 구조

```
projects/ai-bubble-checker/
├─ README.md
├─ requirements.txt
├─ .gitignore
├─ scripts/
│  ├─ fetch_genrank.py      # GenRank.com API v2 수집 → data/genrank_snapshot.json
│  ├─ build.py              # 정적 사이트(SSG) + OG 이미지 + sitemap.xml/robots.txt
│  └─ screenshot.py         # (선택) 로컬 Playwright 검증 스크린샷
├─ static/                  # styles.css · app.js (빌드 시 dist/assets/ 로 복사)
├─ assets/                  # 폰트(Pretendard woff2/otf) · favicon.svg · og-image.png · og/{c,e,q}/*.png
├─ data/
│  └─ genrank_snapshot.json # 화면에 쓰는 API 실측 스냅샷 (789 KB)
├─ raw_api/                 # API 원문 응답 캐시 (재빌드·검증용)
└─ dist/                    # 빌드 결과 (그대로 정적 호스팅 가능)
   ├─ index.html
   ├─ c/{category-key}/index.html        × 12  (카테고리 판독 페이지)
   ├─ e/{brand-slug}/index.html          × 58  (브랜드 개요 페이지)
   ├─ q/{question-slug}/index.html       × 86  (질문 페이지)
   ├─ about/index.html
   ├─ 404.html · sitemap.xml · robots.txt
   ├─ data/genrank_snapshot.json
   └─ assets/ (styles.css · app.js · fonts · og 이미지)
```

---

## 4. 로컬 실행 · 빌드

요구 사항: Python 3.10+ (3.12에서 테스트). `requests`와 (OG 이미지 재생성 시) `Pillow`만 있으면 됩니다.

```bash
cd projects/ai-bubble-checker
pip install -r requirements.txt

# 1) 이미 빌드된 정적 사이트를 바로 열기
python3 -m http.server 8000 --directory dist
# → http://localhost:8000

# 2) 소스에서 다시 빌드 (스냅샷만 있으면 API 호출 없이 동작)
python3 scripts/build.py

# 배포 주소를 지정해 빌드 (canonical · og:image · sitemap 절대 URL에 사용)
SITE_URL=https://your-domain.example python3 scripts/build.py
```

### 새 측정 주가 나왔을 때 데이터 갱신

```bash
export GENRANK_API_KEY=...              # 셸 환경변수로만. 파일·저장소에 저장 금지
python3 scripts/fetch_genrank.py --refresh   # API에서 다시 읽어 raw_api/ 캐시 + 스냅샷 갱신
python3 scripts/build.py                     # 158개 정적 HTML · OG · sitemap 다시 생성
```

`fetch_genrank.py`는 분당 27건 이하로 호출하고 429/5xx는 `Retry-After`만큼 기다려 재시도합니다. `--refresh` 없이 실행하면 캐시(`raw_api/`)를 그대로 읽어 스냅샷만 다시 만듭니다. 한국어 지수는 매주 일요일 00:00(KST)에 시작하는 측정 주 단위로 갱신되며, `/runs?language=ko`에서 최신 `completed` 측정 주를 확인합니다.

### (선택) 스크린샷 검증

```bash
pip install playwright && python3 -m playwright install chromium
python3 -m http.server 8765 --bind 127.0.0.1 --directory dist &
python3 scripts/screenshot.py     # screenshots/ 에 데스크톱(1280×800) · 모바일(390×844) 캡처
```

---

## 5. 사용한 GenRank.com API v2 경로

모든 요청은 `Authorization: Bearer $GENRANK_API_KEY` + `language=ko`이며, **빌드 전 서버 쪽에서 `scripts/fetch_genrank.py`가 한 번만** 호출합니다. (개발 트랙 한도: 분당 30 · 하루 1,000 · 월 10,000건 → 이번 수집은 총 95회)

| 경로 | 쓰임 |
|---|---|
| `GET /api/v2/categories?language=ko` | 전체 622개 카테고리 목록(이름·질문 수·브랜드 수)에서 12개 선택 |
| `GET /api/v2/runs?language=ko&weeks=4` | 최신 완료 측정 주 확인 (`2026-12-20`, 방법론 v7.2) |
| `GET /api/v2/models?language=ko` | AI 답변 패널 6곳과 가중치 |
| `GET /api/v2/categories/{key}/rankings?language=ko&limit=10` | 카테고리 순위 · 점수 · 전주 순위 |
| `GET /api/v2/categories/{key}/history?language=ko&weeks=4&top=10` | 최근 4주 순위 흐름 |
| `GET /api/v2/categories/{key}/questions?language=ko&limit=50` | 카테고리 활성 질문 목록 |
| `GET /api/v2/entities/{id}/overview?language=ko` | 상위 5개 브랜드의 질문별 포함률 · 평균 순위 · 함께 언급 · 인용 출처 · 4주 추세 |

참고한 GenRank.com 원본 페이지 형태:

- 카테고리: `https://www.genrank.com/ko-kr/c/{key}`
- 브랜드: `https://www.genrank.com/ko-kr/e/{slug}`
- 질문: `https://www.genrank.com/ko-kr/q/{slug}`

---

## 6. API 키 비노출 구조

1. **키는 셸 환경변수 `GENRANK_API_KEY`로만 읽습니다.** `fetch_genrank.py`는 `os.environ`에서만 읽고, 어떤 파일에도 쓰지 않습니다. 오류 메시지에는 키를 넣지 않으며 응답 본문을 출력하지 않습니다.
2. **사이트는 정적 HTML입니다.** 방문자 브라우저는 GenRank.com API를 호출하지 않고, 키가 들어갈 자리도 없습니다. `dist/`·`data/`·`raw_api/`·HTML·JS·JSON·README 어디에도 GenRank.com API 키 문자열이 없습니다.
3. **`.gitignore`** 가 `.env`, `.env.*`, `*.key`, `secrets*`, `*.pem` 을 막습니다.
4. **빌드 후 검증**: 저장소 전체에서 API 키 접두사(비밀 키 패턴) 0건을 확인했습니다(아래 8절 참고). `raw_api/`에는 API 응답 JSON만 있고 요청 헤더·키는 저장되지 않습니다.

---

## 7. 판정 기준 (숫자는 모두 화면에 그대로 드러납니다)

| 체크 | 통과 조건 | 근거 데이터 |
|---|---|---|
| 01 점수 근거의 넓이 | 2위와의 점수 차 **≥ 15%** 이고, 1위가 카테고리 활성 질문의 **절반 이상**에서 점수를 받음 | `rankings.score`, `entity.overview.categories[].questions` |
| 02 ‘가성비’ 질문 성적 | ‘가성비·저렴·이하·비용’ 질문에서 1위의 4주 포함률 **≥ 50%**, 평균 순위 **≤ 2.5위**, 3~5위 후보가 더 앞서지 않음. 해당 질문이 없는 카테고리는 가장 약한 카테고리 질문으로 대체 | `entity.overview.questions[].inclusion_rate_4w / mean_rank` |
| 03 1위 자리 변동 | 지난주에도 1위이고 최근 4주 중 3주 이상 1위 | `rankings.previous_rank`, `categories/{key}/history` |

- 3개 모두 통과 → **근거 있음** / 1개 걸림 → **한 가지 확인** / 2개 이상 걸림 → **거품 주의**
- 가격 대조: **점수 1점당 가격 = 가격 ÷ 점수**, **손익분기 가격 = 1위 가격 × (후보 점수 ÷ 1위 점수)** (원 미만 버림). 입력 가격은 브라우저 `localStorage`와 주소창 쿼리(`?p1=…`)에만 남습니다.
- 이 판정은 **제품 품질을 평가한 것이 아니라** AI 답변 순위의 근거 빈틈을 표시한 것입니다. 그 점을 화면과 `/about/` 페이지에 명시했습니다.

---

## 8. 검색 노출(SSG) · 검증

- **정적 생성 158페이지**: 첫 HTML에 모든 콘텐츠·제목·`meta description`·Open Graph(`og:title`, `og:description`, `og:image` 1200×630)·`canonical`·JSON-LD(Breadcrumb/WebSite) 포함. 클라이언트 렌더링 의존 없음(가격 계산만 JS).
- **개별 주소**: 카테고리 `/c/{key}/` 12개, 브랜드 `/e/{slug}/` 58개, 질문 `/q/{slug}/` 86개, 소개 `/about/`. 모든 페이지에 **그 내용에 맞는 제목 · 설명 · OG 이미지**를 따로 생성했습니다(`assets/og/c|e|q/*.png`).
- **`sitemap.xml`** (158 URL) · **`robots.txt`** (`Allow: /`, sitemap 연결) · `404.html`.
- **출처 표기**: 상단 티커, 판독 티켓, 순위 표 캡션·푸터, 원본 연결 섹션, 계산 방법 섹션, 모든 페이지 푸터에 `출처: GenRank.com`과 측정 주(`2026-52 주`, `week_start 2026-12-20`) 표기.
- **검증 기록**: 저장소 전체 API 키 접두사 검색 0건 · 콘솔 오류 0 · 실패 요청 0 · 데스크톱(1280×800)·모바일(390×844) 가로 넘침 0px · 가격 입력 시 가성비 역전 계산 확인 (아래 참고).

---

## 9. AI 도구 사용 범위 (공모전 제출용 명시)

- **기획 · 아이디어 · 요구사항 · 검수**: 참가자 서주환
- **GenRank.com API v2 데이터 수집 스크립트, 정적 사이트 빌드 코드, 화면 문구와 디자인 구현**: AI 코딩 도구(Claude)의 도움을 받아 작성
- **데이터**: 순위·점수·전주 순위·질문 통계는 모두 GenRank.com API v2 응답 그대로. 가격 데이터는 방문자가 직접 입력하며 GenRank.com 데이터가 아닙니다.
- 외부 오픈마켓 가격을 긁어오거나 임의의 가격을 지어내지 않았습니다.

---

## 10. 제한 사항 · 데이터 이용

- AI 순위는 AI 6곳이 **같은 질문에 답한 결과의 반복·가중치**에서 나온 지표이며, 제품의 품질·안전성·가성비를 직접 평가한 값이 아닙니다.
- ‘가성비’ 질문은 카테고리 질문 텍스트에서 ‘가성비·저렴·싸·이하·예산·비용·무료·합리’를 찾아 자동 선택합니다. 질문이 없는 카테고리는 가장 약한 질문으로 대체하며, 화면에 그 사실을 적습니다.
- 브랜드 개요의 ‘질문별 포함률·평균 순위’는 4주 포함률 상위 10개 질문까지만 제공되므로, 목록에 없는 질문은 “기록 없음(상위 10개 질문 밖)”으로 표시합니다(0%로 단정하지 않음).
- 가격은 방문자 입력값이며 실제 판매가·배송비·옵션은 구매처에서 확인해야 합니다.
- GenRank.com 상호 및 데이터의 권리는 GenRank.com 운영사에 있습니다. 이 서비스는 출처를 표시해 인용하며 GenRank.com의 보증을 받지 않습니다.

---

## 11. 배포 메모

- 기본 `SITE_URL`은 GitHub Pages 배포 주소 `https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker` 입니다. 다른 주소로 옮기면 `SITE_URL=... python3 scripts/build.py`로 다시 빌드해 canonical · og:image · sitemap URL을 맞춰 주세요.
- `dist/`를 그대로 정적 호스팅(GitHub Pages / Cloudflare Pages / Netlify / Vercel)에 올리면 됩니다. `dist/`에는 `noindex`가 없고 모든 링크가 상대 경로여서 하위 경로 배포(GitHub Pages 프로젝트 사이트)에서도 동작합니다.
- GitHub 공개 저장소에는 **API 키가 없는 상태**로 커밋합니다. (`.gitignore` 확인 → API 키 접두사 검색 0건 확인 후)
