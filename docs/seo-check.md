# 검색 노출 · 구조화 데이터 · 링크 자동 점검 (docs/seo-check.md)

- 측정 시각: 2026-12-23 12:58 (KST)
- 대상: `dist/` 정적 HTML **158장**(홈 1 · 카테고리 12 · 브랜드 58 · 질문 86 · 소개 1) + `404.html` 1장
- 재현: `python3 scripts/seo_check.py`

## 1. 모든 페이지 공통 태그 점검

| 점검 항목 | 통과 페이지 | 결과 |
|---|---:|---|
| <title> (빈 제목 없음) | 159 / 159 | 통과 |
| meta description | 159 / 159 | 통과 |
| link rel=canonical (절대 URL) | 159 / 159 | 통과 |
| og:url == canonical | 159 / 159 | 통과 |
| og:title | 159 / 159 | 통과 |
| og:description | 159 / 159 | 통과 |
| og:image (절대 URL, 1200×630) | 159 / 159 | 통과 |
| twitter:card = summary_large_image | 159 / 159 | 통과 |
| robots meta (404만 noindex) | 159 / 159 | 통과 |
| JSON-LD (@graph, 파싱 가능) | 159 / 159 | 통과 |
| 첫 HTML에 본문 텍스트 (SSG) | 159 / 159 | 통과 |

## 2. JSON-LD 구조화 데이터 (@type별 페이지 수)

| @type | 노드 수 | 넣은 페이지 |
|---|---:|---|
| `WebApplication` | 159 | 모든 페이지 (공통) |
| `BreadcrumbList` | 157 | 카테고리 12 · 브랜드 58 · 질문 86 · 소개 1 |
| `Dataset` | 13 | 홈 · 카테고리 12곳 |
| `AboutPage` | 1 | 소개 |
| `WebSite` | 1 | 홈 |

## 3. sitemap.xml · robots.txt

- `sitemap.xml` URL **158개** (홈 1 + 카테고리 12 + 브랜드 58 + 질문 86 + 소개 1 = 158)
- sitemap과 canonical 대조: 누락 0건 · 불필요 0건
- `robots.txt`: `User-agent: *` / `Allow: /` / `Sitemap: https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/sitemap.xml` → 통과
- `noindex`는 `404.html`에만(robots=noindex,follow), 나머지 158장 모두 `index,follow,max-image-preview:large`

## 4. 내부 링크 · API 키 · 이미지

- 점검한 내부 링크 3084개 중 깨진 링크 **0개**
- API 키 패턴 `grk_…` 검색: **0건** (저장소 전체, .git/demo 제외)
- 컬러 이모지: 0개 (모두 159장 합계)

## 5. URL 4종 SEO 메타 실측 예시 (README 표와 같은 값)

| 페이지 | URL | `<title>` | `<meta name="description">` | `<meta property="og:image">` |
|---|---|---|---|---|
| /c/products-baby-toys | https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/c/products-baby-toys/ | 장난감 AI 추천 1위 레고가 밀리는 가격 — 가격 역전 계산기 (GenRank.com 2026-52 주) | 장난감 GenRank.com AI 추천 1위 레고의 판독 결과: 2위와의 점수 차 3.6%, 거품 주의(체크 3개 중 3개 걸림). 1위 가격을 넣으면 2~5위의 손익분기 가격과 가성비 역전이 바로 계산됩니다. 측정 주 2026-52 주 · 출처: GenRank.com. | https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/assets/og/c/products-baby-toys.png |
| /e/레고 | https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/e/%EB%A0%88%EA%B3%A0/ | 레고 — 장난감 AI 추천 1위 (GenRank.com 2026-52 주) \| 가격 역전 계산기 | GenRank.com 장난감 AI 추천에서 2026-52 주 1위에 오른 레고의 기록. 점수 120.17, 지난주 2위. 4주 포함률 24.2%, 점수를 받은 질문 4개. AI가 어떤 질문에서 이 브랜드를 뽑았는지 봅니다. | https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/assets/og/e/01.png |
| / | https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/ | AI 추천 역전 · 내 예산 최고 점수 추천기 — AI 1위가 밀리는 가격표 (GenRank.com 2026-52 주) | AI 추천 역전 · 내 예산 최고 점수 추천기. GenRank.com AI 순위 1~5위의 점수에 내 예산·장바구니 가격을 붙여 예산 이하 최고 점수 후보와 1위가 밀리는 손익분기 가격을 30초 만에 계산합니다. AI 교차 대역전 발견 3선·이번 주 발견·카테고리 12곳 가격표·내 판독 기록. 측정 주 2026-52 주, 출처: GenRank.com. | https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/assets/og-image.png |
| /q/budget-friendly-toy-brands-ko | https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/q/budget-friendly-toy-brands-ko/ | ‘가성비 좋은 장난감 브랜드는?’ — GenRank.com AI 답변에서 장난감 상위 5개 브랜드는? \| 가격 역전 계산기 | GenRank.com이 AI 6곳에 묻는 장난감 질문 ‘가성비 좋은 장난감 브랜드는?’. 4주 답변에서 각 브랜드가 언급된 비율과 평균 순위를 GenRank.com 브랜드 개요에서 옮겼습니다. 측정 주 2026-52 주, 출처: GenRank.com. | https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/assets/og/q/06.png |

## 6. 결과

- 문제 **0건**
